#!/usr/bin/env python3
"""355 post-hoc check: is 346's random-attempt baseline a fair random baseline?

The record's decomposition compares the pool against the first attempt (`FIRST`) and against
346's `SEQ`, a seeded per-theorem permutation of the 16 attempts. If a theorem's `SEQ` first pick
is an attempt that 144's rule does not load (truncated or unhashable), then `SEQ` spends that
theorem's check on an attempt that cannot pass, and the +12 solved gap between `RANK+FIRST` and
`RANK+SEQ16` would partly be truncation waste rather than the first attempt being a stronger
default. This script counts those cases and re-reads `RANK+SEQ16` with the first *loaded* attempt
of the same permutation (skip-truncated), at the record's primary budget.

Read-only; CPU only; no GPU, Lean, API, generation or model call.

    python3 experiments/355-eight-composition/posthoc.py --out experiments/355-eight-composition/posthoc.json
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import eight_pool as ep  # noqa: E402
from leansignal.analysis import two_level as tl  # noqa: E402

PRIMARY = 0.5


def read_bank(bank):
    data = ep.load_bank(bank)
    n, B = data['n'], int(round(PRIMARY * data['n']))
    rank = ca.rank_score_order(data['score'])
    seq_pass = np.zeros(n, bool)
    skip_pass = np.zeros(n, bool)
    unloaded = np.zeros(n, bool)
    for i, name in enumerate(data['names']):
        perm = ca.attempt_permutation(bank, name, 0)
        seq_pass[i] = bool(data['loaded'][i, perm[0]] and data['Y'][i, perm[0]])
        unloaded[i] = not data['loaded'][i, perm[0]]
        pick = next((int(s) for s in perm if data['loaded'][i, s]), None)
        skip_pass[i] = bool(pick is not None and data['Y'][i, pick])
    in_b = rank[:B]
    orders = ca.theorem_orders(bank, n, ca.ORDERS)
    return dict(
        bank=bank, budget_checks=int(B),
        rank_seq_first=float(tl.rank_solved_first(seq_pass, rank, B)),
        rank_seq_skip_truncated=float(tl.rank_solved_first(skip_pass, rank, B)),
        unloaded_seq_first_in_budget=int(unloaded[in_b].sum()),
        unloaded_seq_first_all=int(unloaded.sum()),
        rr_seq_first=float(tl.rr_solved_first(seq_pass, orders, B)),
        rr_seq_skip_truncated=float(tl.rr_solved_first(skip_pass, orders, B)),
        rr_unloaded_per_budget_mean=float(np.mean([unloaded[o[:B]].sum() for o in orders])))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', required=True)
    a = p.parse_args()
    banks = {b: read_bank(b) for b in ep.BANKS}
    first = sum(banks[b]['rank_seq_first'] for b in ep.BANKS)
    skip = sum(banks[b]['rank_seq_skip_truncated'] for b in ep.BANKS)
    clean = skip == first and not any(banks[b]['unloaded_seq_first_all'] for b in ep.BANKS)
    reading = (
        'clean: no theorem draws an unloaded SEQ first pick (0 of 244 on both banks, 0 of the 122 '
        'allocated rows), and the skip-truncated replay changes no solved count; the gap is the '
        'first attempt being a stronger default than a random attempt'
        if clean else
        'the truncated SEQ picks move the baseline by %.1f solved; the decomposition must use the '
        'skip-truncated cells' % (skip - first))
    res = dict(
        question=('Are any SEQ first picks unloaded, so that the +12 gap between RANK+FIRST (220) '
                  'and RANK+SEQ16 (208) is truncation waste?'),
        primary=PRIMARY, banks=banks,
        pooled=dict(rank_seq_first=first, rank_seq_skip_truncated=skip, delta=skip - first,
                    unloaded_seq_first_any=any(banks[b]['unloaded_seq_first_all']
                                               for b in ep.BANKS)),
        reading=reading)
    Path(a.out).write_text(json.dumps(res, indent=2) + '\n')
    print(json.dumps(res, indent=2))


if __name__ == '__main__':
    main()
