#!/usr/bin/env python3
"""Frozen text-only corruption screen for DeepSeek-Prover-V2-7B's miniF2F-test bank, with its loop rule.

  screen --run D --split valid|test --out F
                     036's five checks and 038's stop rule on gen/<split>; on a loop-only failure,
                     051 amendment 4's shape checks (loop_rule.py). Prints the verdict and the checks.
  engine-prepare --run D --screen F --out-run E
                     the fallback for a loop-only failure: E/bank.json with D's unchanged entries for the
                     target theorems, then the controls, and E/protocol.json (D's copy)
  engine-generate --run E --model M --budget-seconds B
                     GPU job: rollouts.py generate on E, samples 0-15 (the original seeds), 7 sequences
  engine-analyze --run D --check E --log L [--log L ...] --out J
                     the frozen keep rule on E against D
  --self-test        synthetic checks of every rule

Reads generated text only (gen/<split>/*.jsonl) and job logs; never a verify/ file, a feature or a
label. Loop, garbage and loop onset are 005's and loop_rule.py's definitions, imported unchanged.
Thresholds are frozen in PLAN.md beside this file. Writes counts, rates and hashes; no prompt, proof
or model text.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT_REPO = HERE.parents[1]
sys.path.insert(0, str(ROOT_REPO / 'scripts'))
sys.path.insert(0, str(ROOT_REPO / 'experiments' / '005-valid-bank'))
sys.path.insert(0, str(ROOT_REPO / 'experiments' / '036-clean-valid-health'))
sys.path.insert(0, str(ROOT_REPO / 'experiments' / '051-test-confirmation'))
from rollouts import gen_samples  # noqa: E402
from bank_report import degeneracy, quantiles  # noqa: E402  (005's loop and garbage definitions)
import loop_rule as LR  # noqa: E402  (051 amendment 4: onset, shape measures and thresholds)

SAMPLES = 16
THEOREMS = 244
# 036's screen (health.py SCREEN, CLUSTER_MIN); copied here and checked against health.py in the self-test,
# so this script does not import health.py's numpy-dependent module at screen time.
SCREEN = dict(truncation_rate=0.10, loop_rate=0.05, garbage_rate=0.05, duplicate_rate=0.05,
              clustered_theorem_share=0.05)
CLUSTER_MIN = 8
# 038's stop rule: a theorem with every sample degenerate whose degenerate samples show garbage or a loop
# within their first 2,000 tokens, or more than 10% of samples with garbage.
STOP_EARLY = 2000
STOP_GARBAGE = 0.10
# Engine check (fallback for a loop-only failure), generalised from 051 amendment 5 (7 clustered theorems,
# 77 original loops; keep needed >= 56 loops, >= 5 of 7 theorems reproduced, onset share <= 0.20, controls
# <= 12 of 112 loops, no preemption). The fractions below give exactly those numbers for 7 and 77.
TARGET_MAX = 7
KEEP_LOOP_FRACTION = 56 / 77          # arm S loops in the targets >= ceil(this x original loops)
KEEP_THEOREM_FRACTION = 5 / 7         # targets reproduced >= ceil(this x targets)
KEEP_EARLY_MAX = 0.20
CONTROL_LOOP_FRACTION = 12 / 112      # control loops <= floor(this x 16 x controls)
PREEMPT = re.compile(r'preempt', re.I)
MAX_NUM_SEQS = 7                      # 054's engine setting for this model


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def names_of(run, split):
    return sorted(t['name'] for t in json.loads((run / 'bank.json').read_text())['theorems'] if t['split'] == split)


# ------------------------------------------------------------------ measures
def sample_row(g):
    loop, garbage = degeneracy(g)
    trunc = g['finish_reason'] != 'stop'
    return dict(sample=g['sample'], tokens=g['output_tokens'], truncated=trunc, loop=loop, garbage_onset=garbage,
                loop_onset=LR.loop_onset(g['token_ids']) if loop else None,
                key=sha_text(json.dumps(g['token_ids'])), degenerate=trunc or loop or garbage is not None)


def read_bank(run, split, require_complete):
    """Per theorem, the rows of its first 16 samples (first written row per sample), and file hashes."""
    theorems, hashes, partial = {}, {}, []
    for name in names_of(run, split):
        path = run / 'gen' / split / (name + '.jsonl')
        gens = sorted((g for g in gen_samples(path) if g['sample'] < SAMPLES), key=lambda g: g['sample']) \
            if path.exists() else []
        if len(gens) != SAMPLES:
            partial.append(name)
            continue
        hashes['gen/%s/%s.jsonl' % (split, name)] = sha_file(path)
        theorems[name] = [sample_row(g) for g in gens]
    if require_complete and (partial or len(theorems) != THEOREMS):
        sys.exit('gen/%s is incomplete: %d complete theorems, %d partial or missing' % (split, len(theorems), len(partial)))
    return theorems, hashes, partial


def screen_036(theorems):
    """036's measures (health.screen_verdict) on complete theorems."""
    rows = [r for v in theorems.values() for r in v]
    n = max(1, len(rows))
    dup = sum(c - 1 for v in theorems.values() for c in Counter(r['key'] for r in v).values())
    flagged = {k: sum(r['loop'] or r['garbage_onset'] is not None for r in v) for k, v in theorems.items()}
    m = dict(samples=len(rows), theorems=len(theorems),
             truncation_rate=sum(r['truncated'] for r in rows) / n, loop_rate=sum(r['loop'] for r in rows) / n,
             garbage_rate=sum(r['garbage_onset'] is not None for r in rows) / n, duplicate_rate=dup / n,
             clustered_theorems=sum(v >= CLUSTER_MIN for v in flagged.values()),
             clustered_theorem_share=sum(v >= CLUSTER_MIN for v in flagged.values()) / max(1, len(theorems)),
             output_tokens=quantiles([r['tokens'] for r in rows]),
             output_tokens_total=sum(r['tokens'] for r in rows),
             garbage_onset_tokens=quantiles([r['garbage_onset'] for r in rows if r['garbage_onset'] is not None]))
    checks = {k: dict(value=m[k], max=v, ok=m[k] <= v) for k, v in SCREEN.items()}
    return m, checks


def stop_038(theorems):
    """038's stop rule: True if it fires."""
    rows = [r for v in theorems.values() for r in v]
    early = []
    for k, v in theorems.items():
        if all(r['degenerate'] for r in v):
            onsets = [o for r in v for o in (r['loop_onset'], r['garbage_onset']) if o is not None]
            if onsets and min(onsets) < STOP_EARLY:
                early.append(k)
    garbage = sum(r['garbage_onset'] is not None for r in rows) / max(1, len(rows))
    return dict(all_degenerate_early_theorems=early, garbage_rate=garbage, garbage_max=STOP_GARBAGE,
                fires=bool(early) or garbage > STOP_GARBAGE)


def loop_shape(theorems):
    """loop_rule.py's measures and amendment 4 verdict (proceed / regenerate / investigate)."""
    m = LR.measures({k: [dict(loop=r['loop'], onset=r['loop_onset']) for r in v] for k, v in theorems.items()})
    checks, verdict = LR.decide(m)
    return m, checks, verdict


def decide(checks036, stop, shape_verdict):
    """The frozen screen verdict. proceed: verify and featurize the bank. engine-check: a loop-only failure that
    amendment 4's shape checks do not clear; the same-seed engine check decides. stop: any other failure."""
    failed = sorted(k for k, c in checks036.items() if not c['ok'])
    if stop['fires']:
        return 'stop', '038 stop rule fires'
    if not failed:
        return 'proceed', '036 screen passes'
    if failed != ['loop_rate']:
        return 'stop', '036 checks fail beyond the loop rate: %s' % ', '.join(failed)
    if shape_verdict == 'proceed':
        return 'proceed', 'loop-only failure cleared by amendment 4 shape checks'
    return 'engine-check', 'loop-only failure; amendment 4 verdict %s' % shape_verdict


def screen(a):
    t0, c0 = time.monotonic(), time.process_time()
    th, hashes, partial = read_bank(a.run, a.split, require_complete=(a.split == 'test'))
    m, checks = screen_036(th)
    stop = stop_038(th)
    lm, lchecks, lverdict = loop_shape(th)
    verdict, why = decide(checks, stop, lverdict)
    per = {k: sum(r['loop'] for r in v) for k, v in th.items()}
    res = dict(script='ds_screen.py', script_sha256=sha_file(__file__), mode='screen', run=str(a.run), split=a.split,
               dependencies_sha256={f: sha_file(ROOT_REPO / f) for f in (
                   'scripts/rollouts.py', 'experiments/005-valid-bank/bank_report.py',
                   'experiments/051-test-confirmation/loop_rule.py')},
               reads='gen/%s text only; no verify file, feature or label' % a.split,
               partial_theorems_skipped=len(partial), metrics_036=m, checks_036=checks, stop_038=stop,
               loop_metrics=lm, loop_checks=lchecks, loop_verdict=lverdict, verdict=verdict, reason=why,
               loops_per_theorem={k: v for k, v in sorted(per.items()) if v},
               inputs=dict(bank_sha256=sha_file(a.run / 'bank.json'), files_sha256=dict(sorted(hashes.items()))),
               compute=compute(t0, c0))
    a.out.write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(dict(split=a.split, verdict=verdict, reason=why, checks_036={k: c['ok'] for k, c in checks.items()},
                          stop_038=stop['fires'], loop_verdict=lverdict, out_sha256=sha_file(a.out)), indent=1))


# -------------------------------------------------------------- engine check
def select(per_theorem_loops):
    """Targets: the theorems with >= 8 of 16 looping; if none, the TARGET_MAX theorems with the most loops (ties by
    sha256(name)), among theorems with any loop. Controls: as many, the first by sha256(name) with zero loops."""
    clustered = sorted(k for k, v in per_theorem_loops.items() if v >= CLUSTER_MIN)
    if clustered:
        targets = clustered
    else:
        looped = sorted((k for k, v in per_theorem_loops.items() if v > 0),
                        key=lambda k: (-per_theorem_loops[k], sha_text(k)))
        targets = sorted(looped[:TARGET_MAX])
    zero = sorted((k for k, v in per_theorem_loops.items() if v == 0), key=sha_text)
    return targets, zero[:len(targets)]


def thresholds(original_target_loops, n_targets):
    return dict(loops_min=math.ceil(KEEP_LOOP_FRACTION * original_target_loops - 1e-9),
                theorems_min=math.ceil(KEEP_THEOREM_FRACTION * n_targets - 1e-9),
                early_max=KEEP_EARLY_MAX,
                control_loops_max=math.floor(CONTROL_LOOP_FRACTION * SAMPLES * n_targets + 1e-9), preemptions_max=0)


def reproduced(original, rerun):
    """A target is reproduced when its same-seed rerun loops in at least min(8, original) of 16 samples (for a
    clustered original this is amendment 5's >= 8 of 16)."""
    return rerun >= min(CLUSTER_MIN, original)


def engine_decide(orig, rerun, early_share, control_loops, preemptions):
    """orig, rerun: per-target loop counts (dicts). keep: the original bank proceeds; regenerate: otherwise."""
    t = thresholds(sum(orig.values()), len(orig))
    n_rep = sum(reproduced(orig[k], rerun[k]) for k in orig)
    checks = dict(target_loops=dict(value=sum(rerun.values()), min=t['loops_min'], ok=sum(rerun.values()) >= t['loops_min']),
                  targets_reproduced=dict(value=n_rep, of=len(orig), min=t['theorems_min'], ok=n_rep >= t['theorems_min']),
                  early_onset_share=dict(value=early_share, max=t['early_max'], ok=early_share <= t['early_max']),
                  control_loops=dict(value=control_loops, max=t['control_loops_max'],
                                     ok=control_loops <= t['control_loops_max']),
                  preemption_lines=dict(value=preemptions, max=0, ok=preemptions == 0))
    return checks, 'keep' if all(c['ok'] for c in checks.values()) else 'regenerate'


def engine_prepare(a):
    sc = json.loads(a.screen.read_text())
    if sc['split'] != 'test' or sc['verdict'] != 'engine-check' or sc['script_sha256'] != sha_file(__file__):
        sys.exit('the screen output is not a test engine-check verdict of this script')
    th, hashes, _ = read_bank(a.run, 'test', require_complete=True)
    if hashes != sc['inputs']['files_sha256']:
        sys.exit('gen/test changed since the screen')
    per = {k: sum(r['loop'] for r in v) for k, v in th.items()}
    targets, controls = select(per)
    bank = json.loads((a.run / 'bank.json').read_text())
    by_name = {t['name']: t for t in bank['theorems'] if t['split'] == 'test'}
    a.out_run.mkdir(parents=True, exist_ok=False)
    (a.out_run / 'bank.json').write_text(json.dumps(dict(sources=bank['sources'], theorems=[
        by_name[k] for k in targets + controls]), indent=1) + '\n')
    (a.out_run / 'protocol.json').write_bytes((a.run / 'protocol.json').read_bytes())
    rec = dict(targets={k: per[k] for k in targets}, controls={k: per[k] for k in controls},
               thresholds=thresholds(sum(per[k] for k in targets), len(targets)),
               run_bank_sha256=sha_file(a.run / 'bank.json'), run_protocol_sha256=sha_file(a.run / 'protocol.json'),
               bank_sha256=sha_file(a.out_run / 'bank.json'), screen_sha256=sha_file(a.screen),
               script_sha256=sha_file(__file__))
    (a.out_run / 'selection.json').write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec, indent=1))


def engine_generate(a):
    rollouts = ROOT_REPO / 'scripts' / 'rollouts.py'
    print('rollouts.py sha256 %s' % sha_file(rollouts), flush=True)
    subprocess.run([sys.executable, str(rollouts), 'generate', '--run', str(a.run), '--split', 'test',
                    '--model', str(a.model), '--samples-start', '0', '--samples-end', str(SAMPLES),
                    '--max-seconds', str(int(a.budget_seconds)), '--max-num-seqs', str(MAX_NUM_SEQS)], check=True)


def engine_analyze(a):
    t0, c0 = time.monotonic(), time.process_time()
    sel = json.loads((a.check / 'selection.json').read_text())
    targets, controls = sorted(sel['targets']), sorted(sel['controls'])
    if sha_file(a.check / 'bank.json') != sel['bank_sha256']:
        sys.exit('diagnostic bank.json does not match selection.json')
    th, _, _ = read_bank(a.run, 'test', require_complete=True)
    per = {k: sum(r['loop'] for r in v) for k, v in th.items()}
    if select(per) != (targets, controls):
        sys.exit('selection does not reproduce from the test bank')
    rerun, hashes = {}, {}
    for k in targets + controls:
        p = a.check / 'gen' / 'test' / (k + '.jsonl')
        gens = sorted((g for g in gen_samples(p) if g['sample'] < SAMPLES), key=lambda g: g['sample']) if p.exists() else []
        if len(gens) != SAMPLES:
            sys.exit('%s has %d of 16 samples in the check run' % (k, len(gens)))
        rerun[k] = [sample_row(g) for g in gens]
        hashes[k] = sha_file(p)
    loops = [r for k in targets for r in rerun[k] if r['loop']]
    early = sum(r['loop_onset'] < LR.EARLY_ONSET for r in loops) / max(1, len(loops))
    pre = {str(p): sum(bool(PREEMPT.search(x)) for x in Path(p).read_text(errors='replace').splitlines()) for p in a.log}
    checks, verdict = engine_decide({k: per[k] for k in targets}, {k: sum(r['loop'] for r in rerun[k]) for k in targets},
                                    early, sum(r['loop'] for k in controls for r in rerun[k]), sum(pre.values()))
    same = sum(r['key'] == o['key'] for k in targets + controls for r, o in zip(rerun[k], th[k]))
    res = dict(script='ds_screen.py', script_sha256=sha_file(__file__), mode='engine-analyze', checks=checks,
               verdict=verdict, per_target={k: dict(original=per[k], rerun=sum(r['loop'] for r in rerun[k]))
                                            for k in targets},
               identical_outputs=same, logs=pre, check_files_sha256=hashes, compute=compute(t0, c0))
    a.out.write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(dict(verdict=verdict, checks=checks), indent=1))


def compute(t0, c0):
    ru = resource.getrusage(resource.RUSAGE_SELF)
    return dict(host=os.uname().nodename, wall_seconds=round(time.monotonic() - t0, 1),
                cpu_seconds=round(time.process_time() - c0, 1), peak_rss_mb=round(ru.ru_maxrss / 1024, 1))


# ----------------------------------------------------------------- self-test
def self_test():
    src = (ROOT_REPO / 'experiments' / '036-clean-valid-health' / 'health.py').read_text()
    assert "SCREEN = dict(truncation_rate=0.10, loop_rate=0.05, garbage_rate=0.05, duplicate_rate=0.05,\n" \
           "              clustered_theorem_share=0.05)" in src and 'CLUSTER_MIN = 8 ' in src
    assert LR.CLUSTER_MIN == CLUSTER_MIN and abs(LR.LOOP_RATE_MAX - 278 / 2464) < 1e-15

    def row(loop=False, onset=None, garbage=None, trunc=False, key=None):
        return dict(loop=loop, loop_onset=onset if loop else None, garbage_onset=garbage, truncated=trunc,
                    tokens=1000, key=key or os.urandom(8).hex(), degenerate=loop or trunc or garbage is not None)

    def bank(loops_per_theorem, onset=5000, n=THEOREMS):
        return {'t%03d' % i: [row(s < k, onset) for s in range(SAMPLES)]
                for i, k in enumerate(list(loops_per_theorem) + [0] * (n - len(loops_per_theorem)))}

    def verdict(th):
        m, c = screen_036(th)
        return decide(c, stop_038(th), loop_shape(th)[2])[0]
    assert verdict(bank([1] * 30)) == 'proceed'                                # 0.8% loops
    assert verdict(bank([2] * 150)) == 'proceed'                               # 7.7% loops, spread and late
    assert verdict(bank([16] * 7 + [2] * 100)) == 'engine-check'               # clustered: 0.32 > 0.25 (Goedel)
    assert verdict(bank([2] * 150, onset=100)) == 'engine-check'               # early onsets
    assert verdict(bank([4] * 120)) == 'engine-check'                          # 12.3%: rate above every clean bank
    th = bank([1] * 30)
    for r in th['t000']:
        r.update(garbage_onset=50, degenerate=True)
    assert verdict(th) == 'stop'                                               # 038: all degenerate, early garbage
    th = bank([1] * 30)
    for v in list(th.values())[:20]:
        for r in v[:3]:
            r['truncated'] = True
    assert screen_036(th)[1]['truncation_rate']['ok'] and verdict(th) == 'proceed'
    for v in list(th.values())[:200]:
        for r in v[:2]:
            r['truncated'] = True
    assert verdict(th) == 'stop'                                               # truncation 10.8% > 10%
    th = bank([2] * 150)
    for v in list(th.values())[:20]:
        v[0]['key'] = v[1]['key']
    assert abs(screen_036(th)[0]['duplicate_rate'] - 20 / 3904) < 1e-12
    # engine check: amendment 5's numbers for 7 targets and 77 loops
    t = thresholds(77, 7)
    assert t == dict(loops_min=56, theorems_min=5, early_max=0.2, control_loops_max=12, preemptions_max=0), t
    per = {'a': 16, 'b': 9, 'c': 3, 'd': 3, 'e': 0, 'f': 0, 'g': 1, 'h': 0}
    assert select(per) == (['a', 'b'], sorted(['e', 'f'], key=sha_text))
    per2 = dict(per, a=4, b=2)
    tg, ct = select(per2)
    assert tg == ['a', 'b', 'c', 'd', 'g'] and len(ct) == 3
    orig = {'a': 16, 'b': 9}
    assert engine_decide(orig, {'a': 15, 'b': 8}, 0.1, 0, 0)[1] == 'keep'
    assert engine_decide(orig, {'a': 15, 'b': 3}, 0.1, 0, 0)[1] == 'regenerate'   # b not reproduced (2 of 2 needed)
    assert engine_decide(orig, {'a': 15, 'b': 8}, 0.3, 0, 0)[1] == 'regenerate'
    assert engine_decide(orig, {'a': 15, 'b': 8}, 0.1, 4, 0)[1] == 'regenerate'   # controls: max floor(3.43) = 3
    assert engine_decide(orig, {'a': 15, 'b': 8}, 0.1, 0, 1)[1] == 'regenerate'
    assert reproduced(3, 3) and not reproduced(3, 2) and reproduced(12, 8) and not reproduced(12, 7)
    print('self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', nargs='?', choices=['screen', 'engine-prepare', 'engine-generate', 'engine-analyze'])
    p.add_argument('--run', type=Path)
    p.add_argument('--split', choices=['valid', 'test'])
    p.add_argument('--screen', type=Path)
    p.add_argument('--out-run', type=Path)
    p.add_argument('--check', type=Path)
    p.add_argument('--model', type=Path)
    p.add_argument('--budget-seconds', type=float)
    p.add_argument('--log', type=Path, action='append', default=[])
    p.add_argument('--out', type=Path)
    p.add_argument('--self-test', action='store_true')
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if a.mode == 'screen':
        if not (a.run and a.split and a.out):
            p.error('screen needs --run, --split and --out')
        return screen(a)
    if a.mode == 'engine-prepare':
        return engine_prepare(a)
    if a.mode == 'engine-generate':
        return engine_generate(a)
    if a.mode == 'engine-analyze':
        if not a.log:
            p.error('engine-analyze needs the check job logs (--log)')
        return engine_analyze(a)
    p.error('a mode or --self-test is required')


if __name__ == '__main__':
    main()
