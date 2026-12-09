#!/usr/bin/env python3
"""357: whose read orders the checks? A base model's prompt state versus the prover's, and length.

The submission's positive policy sentence is the deployed allocation read (355, decomposed by
356): at the eight samples the recipe recommends, ordering the theorems by the pre-attempt
hidden-state score and checking the first attempt solves 220 of 488 at 122 Lean checks per bank,
against 148.6 for the plain loop; 356 decomposes that gain on the same population and finds a
free prompt-length order gets 65% of it (pooled), with the learned score adding +25.

051 read the *same prompt* with an untrained Qwen3-8B and got a never-vs-solvable AUROC almost
equal to the prover's (0.912 against 0.920 on sealed Goedel). If the per-theorem score is really
readable by a model with no prover training, then the policy gain may be mostly the problem's, not
the prover's. This module asks the *policy* question at the deployed unit 356 fixed:

  PROVER   descending 268's transfer score (the prover's prompt state), the reference cell
  BASE     the same stage-1 pipeline and the same valid-bank fit, on Qwen3-8B's prompt state for
           the identical Goedel-rendered prompt (086's files)
  LEN      ascending prompt length, the crudest free order (356's LEN)

All three order the same 244 sealed Goedel theorems, check sample id 0 once per checked theorem
at b = 0.5 (122 checks), and use 355's 200 seeded round-robin orders as the reference.

Estimates: each RANK - RR, the paired BASE - PROVER, LEN - PROVER and BASE - LEN contrasts, and
the share of the PROVER gain a BASE read reproduces. The reading is **descriptive**: 355, 356
and 268 already opened these banks, no new sealed confirmation is declared, and the gate is the
one pre-declared number - PROVER - RR must reproduce 355's Goedel A8 (34.11) exactly before any
base-model number is written.

CPU only: saved labels, the pinned prompt-state features of both models, and the pinned prompt
lengths. No generation, no Lean, no GPU, no API, no model call.

Commands:
  pilot                         sizes and the gate only
  analyse --freeze F --out A    the one read; refuses without a matching freeze
  freeze --out F                hashes of this module, the plan, the helpers and every input
  self-test                     synthetic checks with hand-computed answers
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import sealed_ranking as sr  # noqa: E402
from leansignal.analysis import two_level as tl  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
BANK = 'goedel-minif2f-test'
SPLIT = 'test'
POOL = 16
PRIMARY = 0.5
BUDGETS = (0.1, 0.25, 0.5, 0.75, 1.0)
BOOT = ca.BOOT
ORDERS = ca.ORDERS
MDE_Z = ca.MDE_Z
SEED_TAG = 'base-allocation-357'
BASE_TEST = 'data/086-prompt-states/qwen3-8b-minif2f-test.npz'
BASE_VALID = 'data/086-prompt-states/qwen3-8b-minif2f-valid.npz'
BASE_LAYER = 27
REFERENCE_PROVER_MINUS_RR = 34.11      # 355's Goedel A8 at b = 0.5
HELPERS = ('leansignal/analysis/eight_pool.py', 'leansignal/analysis/two_level.py',
           'leansignal/analysis/check_allocation.py', 'leansignal/analysis/sealed_ranking.py',
           'leansignal/analysis/early_abort.py', 'leansignal/analysis/attempt_consensus.py',
           'leansignal/harness/rollouts.py')
DEFINITION = (
    'At budget B = round(b*n) a policy checks the first B theorems of its order once (sample id 0, '
    'loaded attempts only). PROVER = descending 268 transfer prompt-state score; BASE = the same '
    'stage-1 pipeline (PCA 32 + L2 logistic on fractional valid pass rates) fitted on Qwen3-8B '
    'prompt states of the identical Goedel-rendered prompt, valid bank to sealed test bank; LEN = '
    'ascending prompt_chars; RR = round-robin over 200 seeded theorem orders. Intervals are '
    'theorem-clustered paired bootstraps over the 244 sealed statements.')


def bkey(b):
    return '%g' % b


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_base_states(path, layer=BASE_LAYER):
    """{theorem: prompt-state vector at `layer`} from 086's npz, keyed by theorem name."""
    z = np.load(path, allow_pickle=True)
    idx = list(z['layers']).index(layer)
    return {str(n): z['hidden'][i, idx].astype(float) for i, n in enumerate(z['names'])}


def transfer(x_dev, x_test, rate):
    """268's stage-1 pipeline: fit on the valid rows, score the sealed test rows."""
    x = np.vstack([x_dev, x_test])
    r = np.concatenate([np.asarray(rate, float), np.zeros(len(x_test))])
    train = np.arange(len(x_dev))
    pred = np.arange(len(x_dev), len(x))
    return ca.stage1(x, r, train, pred)


def base_states_for(names_dev, names_test):
    """Qwen3-8B prompt states for the identical Goedel-rendered prompt, in the two name orders."""
    states_dev = load_base_states(BASE_VALID)
    states_test = load_base_states(BASE_TEST)
    missing = [n for n in names_dev if n not in states_dev] + \
              [n for n in names_test if n not in states_test]
    if missing:
        raise SystemExit('base states missing for %d theorems: %s' % (len(missing), missing[:5]))
    return np.stack([states_dev[n] for n in names_dev]), np.stack([states_test[n] for n in names_test])


def first_flags(data):
    return np.array([bool(data['loaded'][i, 0] and data['Y'][i][0]) for i in range(data['n'])])


def orders_for(data):
    return ca.theorem_orders(BANK, data['n'], ORDERS)


def cells(data, score, orders):
    """Solved counts at every budget for RR and the score's RANK order."""
    p = first_flags(data)
    rank = ca.rank_score_order(score)
    grid = {bkey(b): int(round(b * data['n'])) for b in BUDGETS}
    return dict(budget_checks=grid,
                RR={k: tl.rr_solved_first(p, orders, B) for k, B in grid.items()},
                RANK={k: tl.rank_solved_first(p, rank, B) for k, B in grid.items()},
                rank_order=rank)


def diagnostics(data, score):
    n = data['n']
    s = np.asarray(data['s'], float)
    never = s == 0
    bank = ca.alloc.Bank(data['names'], np.zeros((n, POOL)), data['Y'], np.zeros((n, POOL), bool),
                         data['prompt_chars'], orders=1, seed=0)
    wa = [np.ones(n)] + list(ca.boot_matrix(n, ca.AUC_BOOT, ca.seed_int('check-auc', BANK)))
    auroc = ca.alloc.step1_auroc(bank, np.broadcast_to(-np.asarray(score, float)[:, None], (n, 1)),
                                 0, wa)
    return dict(auroc_never_vs_solvable=auroc, spearman_pass_rate=ca.alloc.spearman(score, s),
                never=int(never.sum()), solvable=int((~never).sum()))


def rr_solved(data, orders, budget):
    return tl.rr_solved_first(first_flags(data), orders, int(round(budget * data['n'])))


def contrasts(cells_by_name, orders, data, boot_reps=BOOT):
    """Paired theorem-clustered bootstrap of the solved-count contrasts at every budget.

    RR and every RANK order are recomputed on each resampled theorem set, so the interval carries
    the order's own dependence on the sample, not only the pass flags.
    """
    n = data['n']
    rng = np.random.default_rng(ca.seed_int(SEED_TAG, n))
    draws = rng.integers(0, n, (boot_reps, n))
    names = list(cells_by_name)
    policies = names + ['RR']
    keys = [bkey(b) for b in BUDGETS]
    pairs = [(a, b) for a in policies for b in policies if a != b]
    vals = {p: {k: np.zeros(boot_reps) for k in keys} for p in pairs}
    score_names = list(cells_by_name)
    for r in range(boot_reps):
        rows = draws[r]
        p = first_flags(data)[rows]
        order = np.argsort(orders[:, rows], axis=1, kind='stable')
        ranks = {nm: ca.rank_score_order(np.asarray(cells_by_name[nm]['score'])[rows])
                 for nm in score_names}
        for budget in BUDGETS:
            B = int(round(budget * n))
            solved = {'RR': tl.rr_solved_first(p, order, B)}
            for nm in score_names:
                solved[nm] = tl.rank_solved_first(p, ranks[nm], B)
            for a, b in pairs:
                vals[(a, b)][bkey(budget)][r] = solved[a] - solved[b]
    first = names[0]

    def solved_of(policy, k):
        if policy == 'RR':
            return float(cells_by_name[first]['RR'][k])
        return float(cells_by_name[policy]['RANK'][k])

    out = {}
    for a, b in pairs:
        rows = {}
        for k in keys:
            d = vals[(a, b)][k]
            rows[k] = dict(point=solved_of(a, k) - solved_of(b, k),
                           low95=float(np.percentile(d, 2.5)),
                           high95=float(np.percentile(d, 97.5)),
                           se=float(d.std(ddof=1)), mde=MDE_Z * float(d.std(ddof=1)))
        out['%s_minus_%s' % (a, b)] = rows
    return out


def analyse(freeze_path, out):
    started, cpu0 = time.monotonic(), time.process_time()
    check_freeze(freeze_path)
    labels = tl.load_labels(BANK, SPLIT)
    test = dict(name=BANK, cfg=sr.TEST_BANKS[BANK], names=labels['names'], s=labels['s'])
    feats = sr.test_features(test, cache=tl.CA_CACHE)
    dev = ca.prepare(sr.TEST_BANKS[BANK]['dev'])
    x_dev = dev['feats']['prompt'].astype(float)
    rate = dev['s'] / float(POOL)
    x_test = feats['prompt'].astype(float)
    prover = transfer(x_dev, x_test, rate)
    xv, xt = base_states_for(dev['data']['names'], labels['names'])
    base = transfer(xv, xt, rate)
    lengths = sr.load_test_bank(BANK)
    if list(lengths['names']) != list(labels['names']):
        raise SystemExit('prompt-length bank order differs from the label order')
    data = dict(names=labels['names'], Y=labels['Y'], loaded=labels['loaded'], s=labels['s'],
                n=labels['n'], prompt_chars=np.asarray(lengths['prompt_chars'], float))
    print('loaded %s: %d theorems, %d never, %d solvable' %
          (BANK, data['n'], int((labels['s'] == 0).sum()),
           int((labels['s'] > 0).sum())), flush=True)
    orders = orders_for(data)
    scores = {'PROVER': np.asarray(prover, float), 'BASE': np.asarray(base, float),
              'LEN': -np.asarray(data['prompt_chars'], float)}
    cells_by_name = {}
    for name, score in scores.items():
        entry = cells(data, score, orders)
        entry['score'] = np.asarray(score, float)
        entry['diagnostics'] = diagnostics(data, score)
        cells_by_name[name] = entry
    gate_point = float(cells_by_name['PROVER']['RANK'][bkey(PRIMARY)] -
                       cells_by_name['PROVER']['RR'][bkey(PRIMARY)])
    gate_ok = abs(gate_point - REFERENCE_PROVER_MINUS_RR) <= 0.005
    if not gate_ok:
        raise SystemExit('gate failed: PROVER - RR = %.4f, want %.2f' %
                         (gate_point, REFERENCE_PROVER_MINUS_RR))
    boot = contrasts(cells_by_name, orders, data)
    result = dict(
        script='leansignal/analysis/base_allocation.py', mode='run', split=SPLIT, bank=BANK,
        budgets=list(BUDGETS), primary=PRIMARY, orders=ORDERS, boot=BOOT, seed_tag=SEED_TAG,
        definition=DEFINITION,
        gate=dict(quantity='PROVER - RR at b = 0.5', point=gate_point,
                  reference=REFERENCE_PROVER_MINUS_RR, passed=bool(gate_ok)),
        scores={name: dict(
            rank_minus_rr={k: float(cells_by_name[name]['RANK'][k] - cells_by_name[name]['RR'][k])
                           for k in cells_by_name[name]['RR']},
            solved_RR=cells_by_name[name]['RR'], solved_RANK=cells_by_name[name]['RANK'],
            diagnostics=cells_by_name[name]['diagnostics']) for name in cells_by_name},
        budget_checks=cells_by_name['PROVER']['budget_checks'],
        contrasts=boot,
        pool=dict(pool_size=POOL, first_attempt='sample id 0, loaded only',
                  orders=ORDERS, n=data['n']),
        compute=dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                     cpu_seconds=time.process_time() - cpu0,
                     peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                     gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False),
        freeze=json.loads(Path(freeze_path).read_text()))
    # share of the prover gain a base read reproduces; ratio of the two point estimates, with the
    # paired difference's interval reported beside it (a ratio bootstrap is unstable where the
    # prover gain is near zero, so it is not quoted)
    base_gain = float(cells_by_name['BASE']['RANK'][bkey(PRIMARY)] -
                      cells_by_name['BASE']['RR'][bkey(PRIMARY)])
    result['share_of_prover_gain_reproduced_by_base'] = dict(
        point=base_gain / gate_point, base_gain=base_gain, prover_gain=gate_point,
        note='ratio of point estimates; the paired BASE - PROVER contrast carries the interval')
    Path(out).write_text(json.dumps(result, default=float) + '\n')
    print(json.dumps(result['gate'], indent=1))
    for name in cells_by_name:
        d = result['scores'][name]
        print('%-6s RANK-RR b0.5=%7.2f  AUROC=%.3f  rho=%.3f' %
              (name, d['rank_minus_rr'][bkey(PRIMARY)],
               d['diagnostics']['auroc_never_vs_solvable']['auroc'],
               d['diagnostics']['spearman_pass_rate']))
    for k in ('BASE_minus_PROVER', 'LEN_minus_PROVER', 'LEN_minus_RR', 'BASE_minus_LEN'):
        row = result['contrasts'][k][bkey(PRIMARY)]
        print('%-16s %7.2f  [%.2f, %.2f]' % (k, row['point'], row['low95'], row['high95']))
    s = result['share_of_prover_gain_reproduced_by_base']
    print('share %.3f (base %.2f of prover %.2f)' %
          (s['point'], s['base_gain'], s['prover_gain']))
    return result


def freeze(out):
    """Hash the module, the plan, the helpers and every input the read touches."""
    module = Path(__file__).resolve()
    plan = REPO / 'experiments' / '357-base-allocation' / 'PLAN.md'
    inputs = {}
    run = ca.BASE / sr.TEST_BANKS[BANK]['run']
    for name in ('bank.json', 'protocol.json'):
        inputs['bank/' + name] = sha_file(run / name)
    for name in ('gen/test', 'verify/test'):
        files = sorted((run / name).glob('*.jsonl'))
        inputs[name + '/manifest'] = hashlib.sha256(
            ''.join(sha_file(p) for p in files).encode()).hexdigest()
        inputs[name + '/files'] = len(files)
    inputs['base/test'] = sha_file(BASE_TEST)
    inputs['base/valid'] = sha_file(BASE_VALID)
    inputs['base/layer'] = BASE_LAYER
    freezes = {'module': sha_file(module), 'plan': sha_file(plan),
               'helpers': {h: sha_file(REPO / h) for h in HELPERS}, 'inputs': inputs}
    Path(out).write_text(json.dumps(freezes, indent=1) + '\n')
    return freezes


def check_freeze(path):
    want = json.loads(Path(path).read_text())
    module = Path(__file__).resolve()
    if sha_file(module) != want['module']:
        raise SystemExit('module changed since the freeze')
    plan = REPO / 'experiments' / '357-base-allocation' / 'PLAN.md'
    if sha_file(plan) != want['plan']:
        raise SystemExit('plan changed since the freeze')
    for h, digest in want['helpers'].items():
        if sha_file(REPO / h) != digest:
            raise SystemExit('helper changed since the freeze: ' + h)
    run = ca.BASE / sr.TEST_BANKS[BANK]['run']
    for name in ('bank.json', 'protocol.json'):
        if sha_file(run / name) != want['inputs']['bank/' + name]:
            raise SystemExit('bank input changed since the freeze: ' + name)
    for name in ('gen/test', 'verify/test'):
        files = sorted((run / name).glob('*.jsonl'))
        digest = hashlib.sha256(''.join(sha_file(p) for p in files).encode()).hexdigest()
        if digest != want['inputs'][name + '/manifest']:
            raise SystemExit('sealed files changed since the freeze: ' + name)
    if sha_file(BASE_TEST) != want['inputs']['base/test']:
        raise SystemExit('base test features changed since the freeze')
    if sha_file(BASE_VALID) != want['inputs']['base/valid']:
        raise SystemExit('base valid features changed since the freeze')


def pilot():
    labels = tl.load_labels(BANK, SPLIT)
    n = labels['n']
    loaded0 = int(sum(bool(labels['loaded'][i, 0]) for i in range(n)))
    never = int((np.asarray(labels['s']) == 0).sum())
    print(json.dumps(dict(bank=BANK, theorems=n, never=never, solvable=n - never,
                          loaded_first=loaded0, pool=POOL, primary=PRIMARY,
                          reference=REFERENCE_PROVER_MINUS_RR), indent=1))


def self_test():
    """Synthetic checks with hand-computed answers: planted order, chance order, bootstrap."""
    n = 60
    rng = np.random.default_rng(0)
    Y = np.zeros((n, POOL), bool)
    # first 20 theorems: sample 0 passes and 12 of 16 pass; middle 20: half pass; last 20: none
    Y[:20, 0] = True
    Y[:20, 1:13] = True
    Y[20:40] = rng.random((20, POOL)) < 0.5
    data = dict(names=['t%03d' % i for i in range(n)], Y=Y,
                loaded=np.ones((n, POOL), bool), s=Y.sum(1), n=n,
                prompt_chars=np.arange(n, 0, -1) * 10.0)
    p = first_flags(data)
    orders = ca.theorem_orders('self-test', n, 20)
    # a score that ranks the 20 sample-0 passes first must beat round-robin at every budget <= 1/3
    perfect = np.asarray([10.0 if i < 20 else 0.0 for i in range(n)])
    for b in (0.1, 0.25):
        B = int(round(b * n))
        got = tl.rank_solved_first(p, ca.rank_score_order(perfect), B)
        ref = tl.rr_solved_first(p, orders, B)
        assert got > ref, (b, got, ref)
    # a random score carries no signal: the policy contrast stays inside a wide noise band
    noise = np.random.default_rng(0).normal(size=n)
    cells_noise = cells(data, noise, orders)
    assert abs(cells_noise['RANK'][bkey(PRIMARY)] - cells_noise['RR'][bkey(PRIMARY)]) < 15
    # a planted score separates never from solvable: AUROC near one
    planted = np.asarray([Y[i].mean() for i in range(n)])
    d = diagnostics(data, planted)
    assert d['auroc_never_vs_solvable']['auroc'] > 0.95, d
    # the paired bootstrap of a perfect score against RR is positive at b = 0.5
    conv = contrasts({'P': dict(score=perfect, **cells(data, perfect, orders))}, orders, data,
                     boot_reps=50)
    row = conv['P_minus_RR'][bkey(PRIMARY)]
    assert row['point'] > 0, row
    print('self-test ok')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('pilot')
    sub.add_parser('self-test')
    a = sub.add_parser('analyse')
    a.add_argument('--freeze', required=True)
    a.add_argument('--out', required=True)
    f = sub.add_parser('freeze')
    f.add_argument('--out', required=True)
    args = ap.parse_args(argv)
    if args.cmd == 'pilot':
        pilot()
    elif args.cmd == 'self-test':
        self_test()
    elif args.cmd == 'analyse':
        analyse(args.freeze, args.out)
    elif args.cmd == 'freeze':
        freeze(args.out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
