#!/usr/bin/env python3
"""A1 sensitivity: does the prompt-state signal survive an unseen textbook?

`analysis.json` reports the pooled leave-one-textbook-out truth read (secondary, declared before
the test read) and the shared-book valid -> test transfer. This script adds the two things needed to
read the difference: the **same leave-one-textbook-out split for the difficulty control** (solved vs
hard-true) and the per-textbook class counts. It re-derives the truth LOTO and fails if it does not
match `analysis.json`, so the two files cannot drift.

Post hoc sensitivity of the frozen A1 record; no new population, representation or reading. CPU only.

    python3 experiments/197-prompt-state/sensitivity_control_loto.py \
      --labels experiments/197-misformalisation/labels.json \
      --bank-run <false bank> --valid-run <038> --test-run <145> \
      --features-valid <038 features> --features-test <145 features> \
      --states-false <prompt-states> --analysis experiments/197-prompt-state/analysis.json \
      --out experiments/197-prompt-state/sensitivity.json
"""
import argparse
import collections
import json
import os
import resource
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from leansignal.analysis import early_abort as ea
from leansignal.analysis import misformalised as mf
from leansignal.analysis.prompt_truth import (PRIMARY_LAYER, build_states, load_false_states,
                                              loto_folds, oof_state_scores, population)


def main():
    started, cpu0 = time.monotonic(), time.process_time()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--labels', type=Path, required=True)
    ap.add_argument('--bank-run', type=Path, required=True)
    ap.add_argument('--valid-run', type=Path, required=True)
    ap.add_argument('--test-run', type=Path, required=True)
    ap.add_argument('--features-valid', type=Path, required=True)
    ap.add_argument('--features-test', type=Path, required=True)
    ap.add_argument('--states-false', type=Path, required=True)
    ap.add_argument('--analysis', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()

    items = population(a.labels)
    false = load_false_states(a.states_false)
    states = build_states(items, false, a.features_valid, a.features_test)
    x = states[PRIMARY_LAYER]
    prim = [it for it in items if it['cls'] in ('false', 'hard')]
    xp = x[[i for i, it in enumerate(items) if it['cls'] in ('false', 'hard')]]
    y = np.asarray([it['cls'] == 'false' for it in prim])
    folds = [np.where(f)[0] for f in loto_folds(prim, y)]
    truth, _ = oof_state_scores(xp, y, folds)

    ctrl = [i for i, it in enumerate(items) if it['cls'] in ('hard', 'solved')]
    xc = x[ctrl]
    yc = np.asarray([items[i]['cls'] == 'solved' for i in ctrl])
    cfolds = [np.where(f)[0] for f in loto_folds([items[i] for i in ctrl], yc)]
    control, _ = oof_state_scores(xc, yc, cfolds)

    frozen = json.loads(a.analysis.read_text())
    frozen_truth = frozen['secondary']['pooled_loto']['auroc']['state']['point']
    got = float(ea.auroc(truth, y))
    if abs(got - frozen_truth) > 1e-9:
        raise SystemExit('truth LOTO moved: %.6f != %.6f' % (got, frozen_truth))
    counts = collections.Counter((it['textbook'], it['cls']) for it in prim)
    out = dict(
        truth_loto=dict(auroc=got, rows=len(prim), folds=len(folds)),
        control_loto=dict(auroc=float(ea.auroc(control, yc)), rows=len(ctrl), folds=len(cfolds),
                          question='solved vs hard-true, same layer/head'),
        per_book={book: dict(false=counts[(book, 'false')], hard=counts[(book, 'hard')])
                  for book in sorted({b for b, _ in counts})},
        note='post hoc sensitivity of analysis.json; the truth LOTO must reproduce that file exactly',
        compute=dict(host=os.uname().nodename, wall_seconds=round(time.monotonic() - started, 1),
                     cpu_seconds=round(time.process_time() - cpu0, 1),
                     peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1),
                     gpu_seconds=0, lean_processes=0, api_calls=0, tokens_generated=0))
    a.out.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps({k: v for k, v in out.items() if k != 'per_book'}, indent=1))
    print(json.dumps(out['per_book'], indent=1))


if __name__ == '__main__':
    main()
