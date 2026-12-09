#!/usr/bin/env python3
"""Does the paper's measured-price cell move when the fitted price coefficients do?

336 read 250's fitted service form at its point estimate and found the prefix
charge near zero. That fit has three coefficients (a, b, d) on 54 Goedel timed
requests, and the record reported no coefficient uncertainty. This script asks
the two questions a reader will ask:

  1. How uncertain is the pure-prefill coefficient b (the one that *is* the
     prefix charge), and the fitted ratio b/a?
  2. Does the paper's measured-price reading move if b does?

Inputs, all read-only:

  experiments/250-measured-currency/analysis.json       the published fit + cells
  experiments/336-measured-charge/analysis.json        the measured cells to join
  work/g3/work2/timing-goedel.jsonl       250's 54 Goedel timed requests
  F1's retained candidate rows                        the replay (via 336's path)

The timing rows are outside Git; the script records their sha256 and refuses a
row count other than 54. Nothing is generated, measured or verified here: the
only new work is resampling the 54 rows and re-running the merged replay with
altered coefficients.

    python3 experiments/336-measured-charge/stress.py \
        [--timing work/g3/work2/timing-goedel.jsonl]

Writes experiments/336-measured-charge/stress.json.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.studies import measured_currency as mc
from leansignal.studies import reformalise as r1
from leansignal.studies import reformalise_f1 as f1

HERE = Path(__file__).resolve().parent
F250 = ROOT / 'experiments' / '250-measured-currency' / 'analysis.json'
F336 = HERE / 'analysis.json'
TIMING_DEFAULT = Path('work/g3/work2/timing-goedel.jsonl')
REPS = 200          # 336's replay replicates
BOOT = 4000         # row-bootstrap refits
SEED = 3362026      # declared before the bootstrap was read


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def design(rows):
    g = np.array([r['output_tokens'] for r in rows], float)
    p = np.array([r['input_tokens'] for r in rows], float)
    return np.stack([g, p, g * (p + g / 2) / 1e6], 1)


def service(row):
    return float(row['finished_time']) - float(row['first_scheduled_time'])


def fit(x, y):
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    return coef


def q(v, p):
    return float(np.quantile(np.asarray(v, float), p))


def row_bootstrap(x, y, reps, rng):
    """Refit on rows drawn with replacement; return the arrays of a, b, d, b/a."""
    a, b, d, ratio = [], [], [], []
    for _ in range(reps):
        idx = rng.integers(0, len(y), len(y))
        c = fit(x[idx], y[idx])
        a.append(c[0]); b.append(c[1]); d.append(c[2])
        if c[0] > 0:
            ratio.append(c[1] / c[0])
    return np.array(a), np.array(b), np.array(d), np.array(ratio)


def replay(budget, model):
    """336's measured replay at one budget under a supplied Goedel price model."""
    mc.BUDGET = budget
    out = {}
    for bank in f1.BANKS:
        m = model if mc.MODEL_OF[bank] == 'goedel' else json.loads(F250.read_text())['models']['deepseek']
        out[bank], _, _ = mc.replay_bank(bank, m, REPS)
    return out


def contrasts(per_bank, budget):
    out = {}
    for label, banks in mc.LABELS:
        parts = ('boot', label, 'U', 'fresh') if budget == 16 else ('boot', label, 'U', 'fresh', 'b%d' % budget)
        out[label] = r1.bootstrap(per_bank, 'U|measured', 'fresh|measured', banks,
                                  seed=mc.seed(*parts))
    return out


def cell(c):
    return dict(point_pp=c['point_pp'], lo_pp=c['lo_pp'], hi_pp=c['hi_pp'])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--timing', default=str(TIMING_DEFAULT))
    args = ap.parse_args()
    timing = Path(args.timing)
    rows = [json.loads(line) for line in timing.read_text().splitlines() if line.strip()]
    if len(rows) != 54:
        raise SystemExit('expected 250\'s 54 Goedel timed requests, got %d' % len(rows))

    x, y = design(rows), np.array([service(r) for r in rows], float)
    fitcoef = fit(x, y)
    published = json.loads(F250.read_text())['models']['goedel']
    for name, got in zip(('a', 'b', 'd'), fitcoef):
        if abs(got - published[name]) > 1e-9 * max(1.0, abs(published[name])):
            raise SystemExit('refit does not reproduce 250\'s %s: %.12g vs %.12g'
                             % (name, got, published[name]))

    rng = np.random.default_rng(SEED)
    a, b, d, ratio = row_bootstrap(x, y, BOOT, rng)
    boot = dict(
        reps=BOOT, seed=SEED,
        a=dict(q025=q(a, .025), q50=q(a, .5), q975=q(a, .975)),
        b=dict(q025=q(b, .025), q50=q(b, .5), q975=q(b, .975)),
        d=dict(q025=q(d, .025), q50=q(d, .5), q975=q(d, .975)),
        b_over_a=dict(q025=q(ratio, .025), q50=q(ratio, .5), q975=q(ratio, .975),
                      n_nonpositive_a=int(BOOT - len(ratio))),
    )

    batches = sorted({r['batch'] for r in rows})
    leave_out = {}
    for batch in batches:
        keep = [i for i, r in enumerate(rows) if r['batch'] != batch]
        c = fit(x[keep], y[keep])
        leave_out['drop_batch_%d' % batch] = dict(n=len(keep), a=float(c[0]), b=float(c[1]),
                                                  d=float(c[2]), b_over_a=float(c[1] / c[0]))

    # Sensitivity of the merged measured replay to the two coefficients b and d
    # whose bootstrap intervals include zero. The point fit must reproduce 336's
    # own cells, so a moved cell is the coefficient's doing, not the replay's.
    f336 = json.loads(F336.read_text())
    STRESS = (('fit', None, 1.0), ('b_zero', 'b', 0.0), ('b_three_x_fit', 'b', 3.0),
              ('d_zero', 'd', 0.0), ('d_three_x_fit', 'd', 3.0))
    sens = {}
    for name, changed, mult in STRESS:
        model = dict(published)
        if changed is not None:
            model[changed] = published[changed] * mult
        sens[name] = dict(coef=changed, mult=mult,
                          altered={k: model[k] for k in ('a', 'b', 'd')}, budgets={})
        for budget in (16, 4):
            cells = contrasts(replay(budget, model), budget)
            sens[name]['budgets'][str(budget)] = {k: cell(v) for k, v in cells.items()}
            if changed is None:
                for label, v in cells.items():
                    stored = f336['measured'][str(budget)][label]
                    for key in ('point_pp', 'lo_pp', 'hi_pp'):
                        if abs(v[key] - stored[key]) > 1e-9:
                            raise SystemExit('fit does not reproduce 336 %s|%s %s: %.12g vs %.12g'
                                             % (budget, label, key, v[key], stored[key]))
    moved = {}
    for name, changed, mult in STRESS[1:]:
        moved[name] = {}
        for budget in ('16', '4'):
            moved[name][budget] = {
                label: dict(point_delta=sens[name]['budgets'][budget][label]['point_pp']
                            - sens['fit']['budgets'][budget][label]['point_pp'],
                            lo_delta=sens[name]['budgets'][budget][label]['lo_pp']
                            - sens['fit']['budgets'][budget][label]['lo_pp'])
                for label in sens['fit']['budgets'][budget]}

    result = dict(
        analysis='measured-charge-uncertainty', post_hoc=True, descriptive=True,
        question='How well is 250\'s fitted prefill coefficient identified, and does 336\'s '
                 'measured-price reading move if it is altered?',
        timing=dict(path=str(timing), sha256=sha256(timing), n=len(rows),
                    batches=len(batches), per_batch=int(len(rows) / len(batches))),
        fit=dict(published={k: published[k] for k in ('a', 'b', 'd', 'n', 'r2')},
                 b_over_a=float(fitcoef[1] / fitcoef[0])),
        bootstrap=boot, leave_one_batch_out=leave_out,
        sensitivity=sens, sensitivity_vs_fit=moved,
        provenance=dict(f250=sha256(F250), f336=sha256(F336)),
        reading=(
            'b is weakly identified: the row bootstrap puts b/a at %.4f (95%% %.4f to %.4f), and '
            'dropping one of the three timing batches moves it to %.4f-%.4f; the per-candidate '
            'spread %.4f-%.4f is a population spread, not a coefficient interval. The measured '
            'replay is insensitive to the two coefficients whose intervals include zero: at b=0 '
            'and b=3x the fit the Goedel sixteen-attempt cell is %.2f / %.2f pp against %.2f, and '
            'at d=0 and d=3x it is %.2f / %.2f against %.2f; the four-attempt cell moves by at '
            'most %.2f pp. The reading (a measured price far below the 0.3 stress point, near the '
            'free-prefix end) does not depend on the point estimate. Report lambda as a point '
            'estimate with this sensitivity, not as a precise coefficient.'
            % (q(ratio, .5), q(ratio, .025), q(ratio, .975),
               min(v['b_over_a'] for v in leave_out.values()),
               max(v['b_over_a'] for v in leave_out.values()),
               f336['lambda_eff']['goedel']['q10'], f336['lambda_eff']['goedel']['q90'],
               sens['b_zero']['budgets']['16']['goedel']['point_pp'],
               sens['b_three_x_fit']['budgets']['16']['goedel']['point_pp'],
               sens['fit']['budgets']['16']['goedel']['point_pp'],
               sens['d_zero']['budgets']['16']['goedel']['point_pp'],
               sens['d_three_x_fit']['budgets']['16']['goedel']['point_pp'],
               sens['fit']['budgets']['16']['goedel']['point_pp'],
               max(abs(moved[n]['4'][label]['point_delta'])
                   for n in moved for label in moved[n]['4'])),
    ))
    (HERE / 'stress.json').write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    print('wrote', HERE / 'stress.json')
    print('b/a point %.5f  row-bootstrap 95%% %.5f to %.5f'
          % (fitcoef[1] / fitcoef[0], q(ratio, .025), q(ratio, .975)))
    print('leave-one-batch-out b/a:', {k: round(v['b_over_a'], 5) for k, v in leave_out.items()})
    for budget in ('16', '4'):
        print('budget', budget, {n: round(sens[n]['budgets'][budget]['goedel']['point_pp'], 3)
                                 for n in ('fit', 'b_zero', 'b_three_x_fit',
                                           'd_zero', 'd_three_x_fit')})


if __name__ == '__main__':
    main()
