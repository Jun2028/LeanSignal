#!/usr/bin/env python3
"""E (213): per-stratum arm levels and GPU-seconds per solved-theorem equivalent.

Two quantities in PLAN.md's "Reported, not in the reading" list are not in `analysis.json`:
per-stratum totals (never / mixed) and GPU-seconds per solved theorem. This record script computes
both from the frozen work folder with the frozen replay, and changes no reading.

  stratum  from sample.jsonl (`never` = no fresh attempt solved, `mixed` otherwise)
  level    mean over theorems of the 8-candidate policy score (share of 200 orderings solved)
  GPU-s    PBS scheduler walltime / the arm's solved-theorem equivalents (sum of its levels); the
           equivalent is the arm's total solve share, so a policy that solves half of 248 theorems
           has 124 equivalents.

Usage: python3 experiments/213-e-revision/strata.py --work work/e/work \
         --out experiments/213-e-revision/strata.json
"""
import argparse
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.studies import reformalise as r1
from leansignal.studies import e_revision as e
from leansignal.harness.rollouts import read_jsonl

GPU_WALL_SECONDS = 6 * 3600 + 17 * 60 + 17      # PBS 1234567 resources_used.walltime


def main(work, out):
    work = Path(work)
    smp = read_jsonl(work / 'sample.jsonl')
    stratum = {r['theorem']: r['stratum'] for r in smp}
    acc = collections.defaultdict(lambda: collections.defaultdict(float))
    n = collections.Counter()
    for bank in e.BANKS:
        rows = r1.bank_rows(bank)
        blocks = e.load_blocks(work, bank)
        for name in sorted({n for (n, _s) in blocks['U4']}):
            c = [rows[name][s][0]['output_tokens'] for s in range(e.SAMPLES)]
            y = [rows[name][s][1]['passed'] is True for s in range(e.SAMPLES)]
            bl = {arm: {s: v[(name, s)] for (nn, s) in v if nn == name} for arm, v in blocks.items()}
            sc = e.theorem_scores_e(bank, name, c, y, bl)
            for where in (bank, stratum[name], 'goedel'):
                n[where] += 1
                for arm in e.ARMS:
                    acc[where][arm] += sc['%s|cand' % arm]
    res = {}
    for where, arms in acc.items():
        res[where] = dict(theorems=n[where],
                          levels={arm: arms[arm] / n[where] for arm in e.ARMS},
                          solved_equivalents={arm: arms[arm] for arm in e.ARMS},
                          gpu_seconds_per_solved={arm: GPU_WALL_SECONDS / arms[arm] if arms[arm] else None
                                                  for arm in e.ARMS})
    res['gpu_wall_seconds'] = GPU_WALL_SECONDS
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({k: ({a: round(v, 3) for a, v in x['levels'].items()}
                          if isinstance(x, dict) and 'levels' in x else x)
                      for k, x in res.items()}, indent=1))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--work', default='work/e/work')
    p.add_argument('--out', default=str(Path(__file__).resolve().parent / 'strata.json'))
    a = p.parse_args()
    main(a.work, a.out)
