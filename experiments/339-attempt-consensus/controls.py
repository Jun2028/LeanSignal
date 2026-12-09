#!/usr/bin/env python3
"""Post-hoc controls for 339, written after the frozen read; moves no frozen claim.

Three questions the frozen read does not answer:

1. Is the descriptive text agreement (`text5`, 0.677 on the Goedel development banks) more than a
   proof-length proxy? The read repeats every AUROC on pass/fail pairs whose *proof bodies* are
   within 20% and 10% of each other in length.
2. Is the proof body's own length (`body`, the whitespace tokens after `:= by`) a within-theorem
   attempt signal, and does it beat the generation length (`output_tokens`, 165's length baseline)
   on the same pairs?
3. Is any of it decision-relevant? For each mixed theorem the policy keeps the *shortest* attempt
   (the first attempt a loop would trust); its solved count is compared with the theorem's own pass
   rate (the expected count when the attempt is picked at random).

Commands:
  analyse --out F
  self-test

Requires Python 3.9+ and numpy. Development banks only; no GPU, Lean or model call.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis import attempt_consensus as ac
from leansignal.analysis.lemma_extract import theorem_header_end

BANKS = ac.GOEDEL + ac.REPLICATION
KEYS = ('support', 'jacc', 'text5', 'body', 'n_lemmas', 'output_tokens')
SHORT = ('body', 'n_lemmas', 'output_tokens')
RATIOS = (None, 0.20, 0.10)


def body_tokens(code):
    end = theorem_header_end(code)
    return float(len(code[end:].split()) if end is not None else len(code.split()))


def build(bank):
    """{theorem: [row, ...]} for mixed theorems, adding the proof body's token count."""
    loaded = ac.load_bank(bank)
    table = {}
    for name in sorted(loaded):
        attempts = {s: dict(code=r['code'], output_tokens=r['output_tokens'])
                    for s, r in loaded[name].items()}
        if len(attempts) < 2:
            continue
        feats, lem = ac.theorem_features(attempts)
        npass = sum(1 for r in loaded[name].values() if r['passed'])
        if not 0 < npass < len(attempts):
            continue
        table[name] = [dict(feats[s], passed=loaded[name][s]['passed'], empty=not lem[s],
                            body=body_tokens(attempts[s]['code'])) for s in sorted(attempts)]
    return table


def pair_stats(tables, banks, key, max_log_ratio=None):
    """Per-theorem (contribution, pairs) of the within-theorem AUROC, optionally length-matched."""
    out = {}
    for bank in banks:
        for name, rows in tables[bank].items():
            pos = [r for r in rows if r['passed']]
            neg = [r for r in rows if not r['passed']]
            if not pos or not neg:
                continue
            c = n = 0.0
            for a in pos:
                for b in neg:
                    if max_log_ratio is not None and abs(np.log(a['body'] / b['body'])) > max_log_ratio:
                        continue
                    c += 1.0 if round(a[key], 12) > round(b[key], 12) else \
                        0.5 if round(a[key], 12) == round(b[key], 12) else 0.0
                    n += 1.0
            if n:
                out[(bank, name)] = (c, n)
    return out


def read(tables, banks, key, ratio=None):
    t = pair_stats(tables, banks, key, ratio)
    if not t:
        return dict(point=None, ci95=None, pairs=0, theorems=0)
    reps = ac.boot_pooled(t, boot=1000, seed=ac.SEED)
    lo, hi = ac.interval(reps, 95)
    return dict(point=ac.pooled(t), ci95=[lo, hi], pairs=int(sum(v[1] for v in t.values())),
                theorems=len(t))


def policy(tables, banks):
    """Solved theorems when the loop keeps the shortest attempt, versus picking one at random."""
    solved = expected = 0
    n = 0
    for bank in banks:
        for rows in tables[bank].values():
            n += 1
            solved += 1 if min(rows, key=lambda r: r['body'])['passed'] else 0
            expected += sum(1 for r in rows if r['passed']) / len(rows)
    return dict(mixed_theorems=n, shortest_solved=solved, random_expected=round(expected, 3))


def analyse(args):
    tables = {b: build(b) for b in BANKS}
    go, deep = ac.GOEDEL, ac.REPLICATION
    numbers = {}
    for ratio in RATIOS:
        label = 'all pairs' if ratio is None else 'length-matched %.2f' % ratio
        numbers[label] = {k: read(tables, go, k, ratio) for k in KEYS}
    per_bank = {b: {k: read(tables, (b,), k) for k in KEYS} for b in BANKS}
    result = dict(note='post-hoc controls written after the frozen read; see README',
                  go_pooled=numbers, deepseek={k: read(tables, deep, k) for k in KEYS},
                  per_bank=per_bank, policy_shortest={b: policy(tables, (b,)) for b in BANKS},
                  policy_shortest_goedel=policy(tables, go))
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def self_test():
    rows = {'t': [dict(passed=True, body=10.0, support=1.0), dict(passed=False, body=20.0, support=0.0)],
            'u': [dict(passed=True, body=10.0, support=0.0), dict(passed=False, body=10.0, support=0.0)]}
    t = pair_stats({'b': rows}, ('b',), 'support')
    assert t[('b', 't')] == (1.0, 1.0) and t[('b', 'u')] == (0.5, 1.0), t
    assert pair_stats({'b': rows}, ('b',), 'support', 0.20)[('b', 'u')] == (0.5, 1.0)
    assert ('b', 't') not in pair_stats({'b': rows}, ('b',), 'support', 0.20)
    assert abs(float(np.log(20 / 10))) > 0.2
    print('attempt_consensus controls self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('analyse'); q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    return analyse(args) if args.cmd == 'analyse' else (self_test() or 0)


if __name__ == '__main__':
    sys.exit(main())
