#!/usr/bin/env python3
"""051 amendment 4: decide a loop-rate screen failure from text alone, against clean reference banks.

  reference --root ROOT --out F     the three reference banks (two clean, one corrupted) under the rule
  test --root ROOT --sealed S --out F
                                    the frozen rule on gen/test; cross-checks the loop rate against
                                    036's sealed screen output S; prints the verdict and the rates
  --self-test                       synthetic checks of the rule

Reads generated text only (gen/<split>/*.jsonl); never a verify/ file, a feature or a label.
Loop = 005's definition (fewer than 100 distinct token ids in the last 2,000). Loop onset = the
first window start, in steps of 250 output tokens (plus the final window), whose next 2,000 tokens hold fewer than 100
distinct ids (the same criterion, moved forward). Thresholds are frozen in PLAN.md (amendment 4).
Writes counts, rates and hashes; no prompt, proof or model text.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
from collections import Counter

ROOT_REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_REPO / 'scripts'))
sys.path.insert(0, str(ROOT_REPO / 'experiments' / '005-valid-bank'))
from rollouts import gen_samples  # noqa: E402
from bank_report import degeneracy, LOOP_TAIL, LOOP_DISTINCT  # noqa: E402  (005's frozen definitions)

SAMPLES = 16
ONSET_STEP = 250
CLUSTER_MIN = 8            # 036's clustered-theorem count: >= 8 of 16 samples
EARLY_ONSET = 2000         # a loop beginning within the first 2,000 output tokens
# Frozen thresholds (PLAN.md, amendment 4); the reference values they are set from are in
# loop-rule-reference.json.
LOOP_RATE_MAX = 278 / 2464          # ProofNet# valid, the highest clean-engine loop rate (0.1128)
CLUSTERED_LOOP_SHARE_MAX = 0.25     # clean 0.118 and 0.029; corrupted 0.951
EARLY_ONSET_SHARE_MAX = 0.20        # clean 0.060 and 0.054; corrupted 0.876

REFERENCES = (  # (name, run directory under ROOT, split, role)
    ('minif2f-valid', '002-rollouts-v2-20261114', 'valid', 'clean'),
    ('proofnet-valid', '038-proofnet-valid-20261114', 'valid', 'clean'),
    ('minif2f-valid-first-bank', '002-rollouts-20261113', 'valid', 'corrupted'),
)
TEST = ('minif2f-test', '002-rollouts-v2-20261114', 'test')


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def loop_onset(ids):
    last = max(0, len(ids) - LOOP_TAIL)
    for t in list(range(0, last, ONSET_STEP)) + [last]:   # the last window is 005's loop window
        if len(set(ids[t:t + LOOP_TAIL])) < LOOP_DISTINCT:
            return t
    return None


def bank_rows(run, split, require_complete):
    """Per-sample loop flags and onsets for theorems with 16 samples."""
    theorems, hashes, partial = {}, {}, 0
    for path in sorted((run / 'gen' / split).glob('*.jsonl')):
        gens = sorted(gen_samples(path), key=lambda g: g['sample'])
        if len(gens) != SAMPLES:
            if require_complete:
                sys.exit('%s has %d samples, not %d' % (path.name, len(gens), SAMPLES))
            partial += 1
            continue
        hashes['gen/%s/%s' % (split, path.name)] = sha_file(path)
        rows = []
        for g in gens:
            loop, _ = degeneracy(g)
            rows.append(dict(loop=loop, onset=loop_onset(g['token_ids']) if loop else None))
        theorems[path.stem] = rows
    return theorems, hashes, partial


def measures(theorems):
    per = {k: sum(r['loop'] for r in v) for k, v in theorems.items()}
    n = sum(len(v) for v in theorems.values())
    loops = sum(per.values())
    onsets = sorted(r['onset'] for v in theorems.values() for r in v if r['loop'])
    pick = lambda q: onsets[min(len(onsets) - 1, int(q * len(onsets)))] if onsets else None
    return dict(
        theorems=len(theorems), samples=n, loops=loops, loop_rate=loops / max(1, n),
        loops_per_theorem_histogram={str(k): v for k, v in sorted(Counter(per.values()).items())},
        theorems_with_any_loop=sum(v > 0 for v in per.values()),
        clustered_theorems=sum(v >= CLUSTER_MIN for v in per.values()),
        clustered_loop_share=sum(v for v in per.values() if v >= CLUSTER_MIN) / max(1, loops),
        early_onset_share=sum(o < EARLY_ONSET for o in onsets) / max(1, len(onsets)),
        onset_tokens=dict(p10=pick(.1), p25=pick(.25), p50=pick(.5), p75=pick(.75)),
    )


def decide(m):
    checks = dict(
        loop_rate=dict(value=m['loop_rate'], max=LOOP_RATE_MAX, ok=m['loop_rate'] <= LOOP_RATE_MAX),
        clustered_loop_share=dict(value=m['clustered_loop_share'], max=CLUSTERED_LOOP_SHARE_MAX,
                                  ok=m['clustered_loop_share'] <= CLUSTERED_LOOP_SHARE_MAX),
        early_onset_share=dict(value=m['early_onset_share'], max=EARLY_ONSET_SHARE_MAX,
                               ok=m['early_onset_share'] <= EARLY_ONSET_SHARE_MAX))
    signature = not (checks['clustered_loop_share']['ok'] and checks['early_onset_share']['ok'])
    if all(c['ok'] for c in checks.values()):
        verdict = 'proceed'
    elif signature:
        verdict = 'regenerate'     # the first bank's corruption signature: clustered or early loops
    else:
        verdict = 'investigate'    # loops spread and late, but more than any clean reference
    return checks, verdict


def compute(t0, c0):
    ru = resource.getrusage(resource.RUSAGE_SELF)
    return dict(host=os.uname().nodename, wall_seconds=round(time.monotonic() - t0, 1),
                cpu_seconds=round(time.process_time() - c0, 1), peak_rss_mb=round(ru.ru_maxrss / 1024, 1))


def self_test():
    def bank(per_theorem_loops, onset):
        return {'t%d' % i: [dict(loop=s < k, onset=onset if s < k else None) for s in range(SAMPLES)]
                for i, k in enumerate(per_theorem_loops)}
    clean_hard = bank([2] * 40 + [0] * 204, 5000)           # 80 / 3904 = 2%, spread, late
    assert decide(measures(clean_hard))[1] == 'proceed'
    many_spread = bank([3] * 160 + [0] * 84, 5000)          # 480 / 3904 = 12.3%, spread, late
    assert decide(measures(many_spread))[1] == 'investigate'
    clustered = bank([16] * 10 + [1] * 30 + [0] * 204, 5000)  # 6% loops, 84% in clustered theorems
    assert decide(measures(clustered))[1] == 'regenerate'
    early = bank([2] * 40 + [0] * 204, 0)                    # spread but from the first tokens
    assert decide(measures(early))[1] == 'regenerate'
    assert loop_onset([1] * 2000) == 0 and loop_onset(list(range(3000)) + [7] * 2000) == 3000
    assert loop_onset(list(range(5000))) is None and loop_onset(list(range(2100)) + [7] * 2000) == 2100
    m = measures(bank([8, 7] + [0] * 242, 5000))
    assert m['clustered_theorems'] == 1 and abs(m['clustered_loop_share'] - 8 / 15) < 1e-12
    print('self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('mode', nargs='?', choices=['reference', 'test'])
    p.add_argument('--root', type=Path, help='directory holding the run directories')
    p.add_argument('--sealed', type=Path, help="036's sealed screen output for gen/test (test mode)")
    p.add_argument('--out', type=Path)
    p.add_argument('--self-test', action='store_true')
    a = p.parse_args()
    if a.self_test:
        return self_test()
    if not (a.mode and a.root and a.out):
        p.error('mode, --root and --out are required')
    t0, c0 = time.monotonic(), time.process_time()
    res = dict(script='loop_rule.py', script_sha256=sha_file(__file__), mode=a.mode,
               reads='gen/<split> text only; no verify file, feature or label',
               thresholds=dict(loop_rate=LOOP_RATE_MAX, clustered_loop_share=CLUSTERED_LOOP_SHARE_MAX,
                               early_onset_share=EARLY_ONSET_SHARE_MAX, cluster_min=CLUSTER_MIN,
                               early_onset_tokens=EARLY_ONSET, onset_step=ONSET_STEP))
    if a.mode == 'reference':
        res['banks'] = {}
        for name, run, split, role in REFERENCES:
            th, hashes, partial = bank_rows(a.root / run, split, require_complete=False)
            m = measures(th)
            checks, verdict = decide(m)
            res['banks'][name] = dict(run=run, split=split, role=role, partial_theorems_skipped=partial,
                                      metrics=m, checks=checks, verdict=verdict,
                                      bank_sha256=sha_file(a.root / run / 'bank.json'),
                                      files_sha256=dict(sorted(hashes.items())))
    else:
        if not a.sealed:
            p.error('test mode needs --sealed')
        name, run, split = TEST
        sealed = json.loads(a.sealed.read_text())
        th, hashes, _ = bank_rows(a.root / run, split, require_complete=True)
        names = [t['name'] for t in json.loads((a.root / run / 'bank.json').read_text())['theorems']
                 if t['split'] == split]
        if sorted(th) != sorted(names):
            sys.exit('gen/test does not hold exactly the bank\'s test theorems')
        if any(sealed['inputs']['files_sha256'].get(k) is None for k in hashes):
            sys.exit('a test file is missing from the sealed screen\'s inputs')
        changed = sorted(k for k, h in hashes.items() if sealed['inputs']['files_sha256'][k] != h)
        m = measures(th)
        if m['loops'] != round(sealed['metrics']['loop_rate'] * sealed['metrics']['samples']):
            sys.exit('loop count disagrees with the sealed screen')
        checks, verdict = decide(m)
        res.update(bank=name, run=run, split=split, metrics=m, checks=checks, verdict=verdict,
                   sealed_screen=dict(path=str(a.sealed), sha256=sha_file(a.sealed), passed=sealed['passed'],
                                      metrics=sealed['metrics'], checks=sealed['checks']),
                   files_changed_since_screen=changed,
                   inputs=dict(bank_sha256=sha_file(a.root / run / 'bank.json'), files_sha256=dict(sorted(hashes.items()))))
    res['compute'] = compute(t0, c0)
    a.out.write_text(json.dumps(res, indent=1) + '\n')
    if a.mode == 'test':
        print(json.dumps(dict(verdict=verdict, checks=checks, out_sha256=sha_file(a.out)), indent=1))
    else:
        print(json.dumps({k: dict(verdict=v['verdict'], **{c: round(v['metrics'][c], 4) for c in
                                                           ('loop_rate', 'clustered_loop_share', 'early_onset_share')})
                          for k, v in res['banks'].items()}, indent=1))


if __name__ == '__main__':
    main()
