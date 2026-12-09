#!/usr/bin/env python3
"""051 amendment 5: same-seed engine check of the miniF2F-test theorems whose loops clustered.

  prepare --root ROOT --out-run D   write D/bank.json (R's unchanged entries for the 7 clustered and
                                    7 control theorems, clustered first) and D/protocol.json (R's copy)
  generate --run D --model M --budget-seconds B
                                    GPU job: rollouts.py generate on D, arm S (samples 0-15, all 14
                                    theorems), then arm F (samples 16-31, the 7 clustered theorems)
                                    with whatever budget is left; F is skipped when too little is left
  analyze --root ROOT --run D --log F [--log F ...] --out J
                                    the frozen rule on arm S; arm F and the descriptive checks reported
  --self-test                       synthetic checks of the selection and the rule

R = ROOT/002-rollouts-v2-20261114. Reads generated text only (R/gen/test and D/gen/test) and the
job logs; never a verify/ file, a feature or a label. Loop and loop onset are loop_rule.py's (005's
loop definition). Thresholds are frozen in PLAN.md (amendment 5). Writes counts, rates and hashes;
no prompt, proof or model text.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
ROOT_REPO = HERE.parents[1]
R_NAME = '002-rollouts-v2-20261114'
SPLIT = 'test'
SAMPLES = 16                 # arm S: samples 0-15, the original seeds
FRESH = (16, 32)             # arm F: samples 16-31, fresh seeds
N_CLUSTERED = 7
N_CONTROLS = 7
PREFIX = 512                 # reported: share of arm-S samples whose first 512 tokens equal the original's
F_MIN_SECONDS = 900          # arm F is skipped when less than this is left of the job's budget
# Frozen thresholds (PLAN.md, amendment 5), on arm S. Original: 77 loops in the 7 clustered
# theorems' 112 samples, all 7 with >= 8/16 looping.
KEEP_LOOPS_MIN = 56          # >= 56 of 112 loop
KEEP_THEOREMS_MIN = 5        # >= 5 of the 7 theorems have >= 8/16 looping
KEEP_EARLY_MAX = 0.20        # share of those loops starting before token 2,000
CONTROL_LOOPS_MAX = 12       # controls: <= 12 of 112 loop
FAULT_LOOPS_MAX = 19         # engine fault: <= 19 of 112 loop ...
FAULT_THEOREMS_MAX = 1       # ... and <= 1 theorem has >= 8/16
PREEMPT = re.compile(r'preempt', re.I)


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha_text(s):
    return hashlib.sha256(s.encode()).hexdigest()


def lr():
    sys.path.insert(0, str(HERE))
    import loop_rule  # noqa: E402  (005's loop definition and loop_rule.py's onset)
    return loop_rule


def select(per_theorem_loops):
    """(clustered, controls): theorems with >= CLUSTER_MIN of 16 looping, in name order; and the
    first 7 by sha256(name) among the theorems with zero loops."""
    m = lr().CLUSTER_MIN
    clustered = sorted(k for k, v in per_theorem_loops.items() if v >= m)
    zero = sorted((k for k, v in per_theorem_loops.items() if v == 0), key=sha_text)
    return clustered, zero[:N_CONTROLS]


def original(root):
    L = lr()
    th, hashes, _ = L.bank_rows(root / R_NAME, SPLIT, require_complete=True)
    if len(th) != 244:
        sys.exit('R/gen/test does not hold 244 complete theorems')
    return th, hashes


def prepare(a):
    th, hashes = original(a.root)
    per = {k: sum(r['loop'] for r in v) for k, v in th.items()}
    clustered, controls = select(per)
    if len(clustered) != N_CLUSTERED or sum(per[k] for k in clustered) != 77:
        sys.exit('clustered theorems differ from loop-rule-test.json (7 theorems, 77 loops)')
    bank = json.loads((a.root / R_NAME / 'bank.json').read_text())
    by_name = {t['name']: t for t in bank['theorems'] if t['split'] == SPLIT}
    a.out_run.mkdir(parents=True, exist_ok=False)
    out = dict(sources=bank['sources'], theorems=[by_name[k] for k in clustered + controls])
    (a.out_run / 'bank.json').write_text(json.dumps(out, indent=1) + '\n')
    (a.out_run / 'protocol.json').write_bytes((a.root / R_NAME / 'protocol.json').read_bytes())
    rec = dict(clustered={k: per[k] for k in clustered}, controls={k: per[k] for k in controls},
               r_bank_sha256=sha_file(a.root / R_NAME / 'bank.json'),
               r_protocol_sha256=sha_file(a.root / R_NAME / 'protocol.json'),
               bank_sha256=sha_file(a.out_run / 'bank.json'), script_sha256=sha_file(__file__))
    (a.out_run / 'selection.json').write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec, indent=1))


def generate(a):
    """Both arms in one GPU job; each arm is one rollouts.py generate call with the test jobs' defaults."""
    rollouts = ROOT_REPO / 'scripts' / 'rollouts.py'
    print('rollouts.py sha256 %s' % sha_file(rollouts), flush=True)
    names = [t['name'] for t in json.loads((a.run / 'bank.json').read_text())['theorems']]
    t0 = time.monotonic()
    base = [sys.executable, str(rollouts), 'generate', '--run', str(a.run), '--split', SPLIT, '--model', str(a.model)]
    print('arm S: samples 0-%d, %d theorems' % (SAMPLES - 1, len(names)), flush=True)
    subprocess.run(base + ['--samples-start', '0', '--samples-end', str(SAMPLES),
                           '--max-seconds', str(int(a.budget_seconds))], check=True)
    left = a.budget_seconds - (time.monotonic() - t0)
    if left < F_MIN_SECONDS:
        print('arm F skipped: %.0f s of budget left' % left, flush=True)
        return
    # Arm F: only the clustered theorems, through a bank holding just them (R's entries, unchanged).
    frun = a.run / 'arm-f'
    frun.mkdir(exist_ok=True)
    bank = json.loads((a.run / 'bank.json').read_text())
    if not (frun / 'bank.json').exists():
        (frun / 'bank.json').write_text(json.dumps(dict(sources=bank['sources'],
                                                        theorems=bank['theorems'][:N_CLUSTERED]), indent=1) + '\n')
        (frun / 'protocol.json').write_bytes((a.run / 'protocol.json').read_bytes())
    print('arm F: samples %d-%d, %d theorems, %.0f s left' % (FRESH[0], FRESH[1] - 1, N_CLUSTERED, left), flush=True)
    base[base.index('--run') + 1] = str(frun)
    subprocess.run(base + ['--samples-start', str(FRESH[0]), '--samples-end', str(FRESH[1]),
                           '--max-seconds', str(int(left - 300))], check=True)


def decide(s_loops, s_clustered, s_early_share, c_loops, preemptions):
    controls_ok = c_loops <= CONTROL_LOOPS_MAX and preemptions == 0
    if (s_loops >= KEEP_LOOPS_MIN and s_clustered >= KEEP_THEOREMS_MIN and s_early_share <= KEEP_EARLY_MAX
            and controls_ok):
        return 'keep'
    if s_loops <= FAULT_LOOPS_MAX and s_clustered <= FAULT_THEOREMS_MAX and controls_ok:
        return 'engine-fault'      # regenerate the whole test bank (amendment 4)
    return 'other'                 # regenerate the whole test bank as frozen


def rows_by_sample(path):
    from rollouts import gen_samples  # noqa: E402  (imported via loop_rule's path setup)
    return {g['sample']: g for g in gen_samples(path)}


def analyze(a):
    L = lr()
    t0, c0 = time.monotonic(), time.process_time()
    sel = json.loads((a.run / 'selection.json').read_text())
    clustered, controls = list(sel['clustered']), list(sel['controls'])
    bank = json.loads((a.run / 'bank.json').read_text())
    if [t['name'] for t in bank['theorems']] != clustered + controls or sha_file(a.run / 'bank.json') != sel['bank_sha256']:
        sys.exit('diagnostic bank.json does not match selection.json')
    th, r_hashes = original(a.root)
    per = {k: sum(r['loop'] for r in v) for k, v in th.items()}
    if select(per) != (clustered, controls):
        sys.exit('selection does not reproduce from R/gen/test')

    def arm(run, names, lo, hi, require):
        out, hashes = {}, {}
        for k in names:
            p = run / 'gen' / SPLIT / (k + '.jsonl')
            got = rows_by_sample(p) if p.exists() else {}
            got = {s: g for s, g in got.items() if lo <= s < hi}
            if require and len(got) != hi - lo:
                sys.exit('%s has %d of samples %d-%d' % (k, len(got), lo, hi - 1))
            if p.exists():
                hashes['%s/gen/%s/%s.jsonl' % (run.name, SPLIT, k)] = sha_file(p)
            out[k] = got
        return out, hashes

    S, s_hashes = arm(a.run, clustered + controls, 0, SAMPLES, True)
    F, f_hashes = arm(a.run / 'arm-f', clustered, *FRESH, False)
    R = {k: {g_s: g for g_s, g in rows_by_sample(a.root / R_NAME / 'gen' / SPLIT / (k + '.jsonl')).items()}
         for k in clustered + controls}

    def loops(gens):
        res = []
        for s in sorted(gens):
            loop, _ = L.degeneracy(gens[s])
            res.append(dict(sample=s, loop=loop, onset=L.loop_onset(gens[s]['token_ids']) if loop else None,
                            truncated=gens[s]['finish_reason'] != 'stop', output_tokens=gens[s]['output_tokens']))
        return res

    sl = {k: loops(S[k]) for k in clustered + controls}
    s_loop_rows = [r for k in clustered for r in sl[k] if r['loop']]
    s_loops = len(s_loop_rows)
    s_clustered = sum(sum(r['loop'] for r in sl[k]) >= L.CLUSTER_MIN for k in clustered)
    s_early = sum(r['onset'] < L.EARLY_ONSET for r in s_loop_rows) / max(1, s_loops)
    c_loops = sum(r['loop'] for k in controls for r in sl[k])
    pre = {str(p): sum(bool(PREEMPT.search(line)) for line in Path(p).read_text(errors='replace').splitlines())
           for p in a.log}
    preemptions = sum(pre.values())
    verdict = decide(s_loops, s_clustered, s_early, c_loops, preemptions)
    checks = dict(
        clustered_loops=dict(value=s_loops, of=SAMPLES * N_CLUSTERED, keep_min=KEEP_LOOPS_MIN, fault_max=FAULT_LOOPS_MAX),
        theorems_8_of_16=dict(value=s_clustered, of=N_CLUSTERED, keep_min=KEEP_THEOREMS_MIN, fault_max=FAULT_THEOREMS_MAX),
        early_onset_share=dict(value=s_early, keep_max=KEEP_EARLY_MAX),
        control_loops=dict(value=c_loops, of=SAMPLES * N_CONTROLS, max=CONTROL_LOOPS_MAX),
        preemption_lines=dict(value=preemptions, max=0, per_log=pre))

    same_prefix = {k: sum(R[k][s]['token_ids'][:PREFIX] == S[k][s]['token_ids'][:PREFIX] for s in S[k])
                   for k in clustered + controls}
    order = [t['name'] for t in json.loads((a.root / R_NAME / 'bank.json').read_text())['theorems']
             if t['split'] == SPLIT]
    from statistics import median
    wait_all = median(g.get('wall_seconds_since_enqueue', 0) for k in order
                      for g in rows_by_sample(a.root / R_NAME / 'gen' / SPLIT / (k + '.jsonl')).values())
    timeline = {k: dict(bank_index=order.index(k), of=len(order),
                        median_wall_seconds_since_enqueue=median(g['wall_seconds_since_enqueue'] for g in R[k].values()),
                        file_mtime_unix=os.stat(a.root / R_NAME / 'gen' / SPLIT / (k + '.jsonl')).st_mtime)
                for k in clustered}

    per_theorem = {k: dict(role='clustered' if k in clustered else 'control', original_loops=per[k],
                           arm_s_loops=sum(r['loop'] for r in sl[k]),
                           arm_s_truncated=sum(r['truncated'] for r in sl[k]),
                           arm_s_loop_onsets=[r['onset'] for r in sl[k] if r['loop']],
                           arm_s_first_512_equal=same_prefix[k],
                           arm_f_samples=len(F.get(k, {})) if k in clustered else None,
                           arm_f_loops=sum(r['loop'] for r in loops(F[k])) if k in clustered else None)
                   for k in clustered + controls}
    n_all = SAMPLES * (N_CLUSTERED + N_CONTROLS)
    ru = resource.getrusage(resource.RUSAGE_SELF)
    res = dict(script='engine_check.py', script_sha256=sha_file(__file__),
               reads='gen/test text and job logs only; no verify file, feature or label',
               verdict=verdict, checks=checks,
               reported=dict(
                   arm_f_loops=sum(v['arm_f_loops'] for k, v in per_theorem.items() if k in clustered),
                   arm_f_samples=sum(v['arm_f_samples'] for k, v in per_theorem.items() if k in clustered),
                   arm_s_first_512_equal_share=sum(same_prefix.values()) / n_all,
                   original_median_wall_seconds_since_enqueue_all_test=wait_all,
                   original_timeline=timeline),
               per_theorem=per_theorem,
               inputs=dict(selection_sha256=sha_file(a.run / 'selection.json'), bank_sha256=sha_file(a.run / 'bank.json'),
                           r_bank_sha256=sha_file(a.root / R_NAME / 'bank.json'),
                           r_files_sha256=dict(sorted(r_hashes.items())),
                           diag_files_sha256=dict(sorted({**s_hashes, **f_hashes}.items())),
                           logs_sha256={str(p): sha_file(p) for p in a.log}),
               compute=dict(host=os.uname().nodename, wall_seconds=round(time.monotonic() - t0, 1),
                            cpu_seconds=round(time.process_time() - c0, 1), peak_rss_mb=round(ru.ru_maxrss / 1024, 1)))
    a.out.write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(dict(verdict=verdict, checks=checks, reported={k: v for k, v in res['reported'].items()
                                                                     if k != 'original_timeline'},
                          out_sha256=sha_file(a.out)), indent=1))


def self_test():
    assert decide(77, 7, 0.1, 0, 0) == 'keep'
    assert decide(56, 5, 0.2, 12, 0) == 'keep'
    assert decide(56, 5, 0.2, 13, 0) == 'other'          # control failure
    assert decide(77, 7, 0.1, 0, 1) == 'other'           # preemption
    assert decide(56, 4, 0.1, 0, 0) == 'other'
    assert decide(55, 7, 0.1, 0, 0) == 'other'
    assert decide(70, 7, 0.21, 0, 0) == 'other'          # early loops
    assert decide(19, 1, 0.5, 12, 0) == 'engine-fault'
    assert decide(19, 1, 0.5, 13, 0) == 'other'
    assert decide(10, 1, 0.0, 0, 2) == 'other'
    assert decide(20, 1, 0.0, 0, 0) == 'other' and decide(19, 2, 0.0, 0, 0) == 'other'
    per = {'a': 8, 'b': 15, 'c': 7, 'd': 0, 'e': 0, 'f': 1}
    for i in range(10):
        per['z%d' % i] = 0
    cl, co = select(per)
    assert cl == ['a', 'b'] and len(co) == N_CONTROLS and all(per[k] == 0 for k in co)
    assert co == sorted(co, key=sha_text) and co == sorted((k for k in per if per[k] == 0), key=sha_text)[:7]
    assert PREEMPT.search('WARNING ... is preempted by PreemptionMode.RECOMPUTE') and not PREEMPT.search('done 100')
    print('self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', nargs='?', choices=['prepare', 'generate', 'analyze'])
    p.add_argument('--root', type=Path, help='directory holding the run directories')
    p.add_argument('--out-run', type=Path)
    p.add_argument('--run', type=Path, help='the diagnostic run directory')
    p.add_argument('--model', type=Path)
    p.add_argument('--budget-seconds', type=float)
    p.add_argument('--log', type=Path, action='append', default=[])
    p.add_argument('--out', type=Path)
    p.add_argument('--self-test', action='store_true')
    a = p.parse_args()
    if a.self_test:
        return self_test()
    need = dict(prepare=('root', 'out_run'), generate=('run', 'model', 'budget_seconds'),
                analyze=('root', 'run', 'out'))
    if not a.mode or any(getattr(a, k) is None for k in need[a.mode]):
        p.error('mode and its required options are needed')
    if a.mode == 'analyze' and not a.log:
        p.error('analyze needs the GPU job logs (--log)')
    dict(prepare=prepare, generate=generate, analyze=analyze)[a.mode](a)


if __name__ == '__main__':
    main()
