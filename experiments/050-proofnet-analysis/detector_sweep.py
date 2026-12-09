#!/usr/bin/env python3
"""Choose the loop detector on miniF2F-valid (development; outcomes already read in 006/036).

For each (tail, distinct) on a small grid: samples fired, verified samples fired (aborted proofs),
truncated samples fired, tokens after the first firing, and the 0.95 saving over the best cap
(no bootstrap). PLAN.md section 3 states the selection criterion. Usage: --run R --out F.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import early_abort as ea  # noqa: E402
import loop_abort as la  # noqa: E402

GRID = [(t, d) for t in (2000, 4000) for d in (100, 50, 25)]

ap = argparse.ArgumentParser()
ap.add_argument('--run', type=Path, required=True)
ap.add_argument('--out', type=Path, required=True)
a = ap.parse_args()
theorems, bank = ea.load_bank(a.run, 'valid', 16, keep_tokens=True)
rows = []
for tail, distinct in GRID:
    det = dict(tail=tail, distinct=distinct, start=max(2048, tail), stride=la.STRIDE)
    g = la.gate(theorems, boot=1, detector=det)
    rows.append(dict(det, fired=g['fired'], fired_verified=g['fired_verified'],
                     fired_truncated=g['fired_truncated'], tokens_after_fire=g['tokens_after_fire'],
                     saving_095=g['targets']['0.95']['saving_vs_best_cap'],
                     saving_090=g['targets']['0.90']['saving_vs_best_cap']))
    print(json.dumps(rows[-1]))
a.out.write_text(json.dumps(dict(bank_sha256=bank['input_sha256']['bank.json'], grid=rows), indent=1) + '\n')
