"""Frozen sealed-bank test of experiment 236's check-budget theorem ranking, and its transfer.

236 measured the ranking gain on the three *valid* banks by fitting the prompt-state score out of
fold on the same bank. That is a predictiveness test, not a new-bank test: its own record names
"new-bank generalisation" as the missing check. This module evaluates the frozen 236 policy on the
three *sealed test* banks, in two pre-declared score modes, and writes one analysis:

  * A, within bank: 236's exact out-of-fold pipeline on the sealed bank itself (predictiveness
    replication; the bank's own labels fit the score out of fold, as in 236).
  * B, cross-bank transfer: the same pipeline fitted on the valid counterpart bank and applied to
    the sealed bank's prompt states (no sealed-bank label enters the fit; deployment-valid).

The test split is unsealed only here, through `early_abort.load_bank(..., sealed_ok=True)`, and
only after `check_freeze.py` has verified the frozen inputs. Nothing is tuned on a test bank: the
score pipeline, RANK policy, attempt permutation, budgets, placebo and bootstrap are 236's. The
only new choices are the two score modes, the test-bank configs and the pooled statement
clustering, all frozen in `experiments/268-sealed-ranking/freeze.json` before the outcome.

CPU only: saved features and saved Lean verdicts. No generation, no Lean, no GPU, no API.
"""
import argparse
import collections
import hashlib
import json
import os
import resource
import sys
import time
from pathlib import Path

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import early_abort as ea  # noqa: E402

BASE = ca.BASE
CACHE = Path('work/sealed-ranking/cache')

POOL = 16
FOLDS = 5
PCA_DIM = ca.PCA_DIM
L2 = ca.L2
ORDERS = ca.ORDERS
BOOT = ca.BOOT
CONTROLS = ca.CONTROL_SHUFFLES
ATTEMPTS = ca.ATTEMPT_PERMUTATIONS
BUDGETS = tuple(ca.BUDGETS)
PRIMARY = ca.PRIMARY
MIN_GAIN = ca.MIN_GAIN
MDE_Z = ca.MDE_Z
CURVE_STEP = ca.CURVE_STEP
CURVE_MAX = ca.CURVE_MAX

TEST_BANKS = collections.OrderedDict([
    ('goedel-minif2f-test', dict(
        run='002-rollouts-v2-20261114', split='test', family=None,
        features='002-features-v2-20261114/bank/test', layer=27,
        features_hash='3b05d7f2f5a41ee6f68856af48666e4fde8baa36c01aa81f57f0b6c384ab8003',
        dev='goedel-minif2f', prover='Goedel-Prover-V2-8B')),
    ('goedel-proofnet-test', dict(
        run='145-proofnet-test', split='test', family='proofnet',
        features='145-features/bank/test', layer=27,
        features_hash='3b05d7f2f5a41ee6f68856af48666e4fde8baa36c01aa81f57f0b6c384ab8003',
        dev='goedel-proofnet', prover='Goedel-Prover-V2-8B')),
    ('deepseek-minif2f-test', dict(
        run='054-second-prover-test-20261114', split='test', family=None,
        features='054-features-20261114/test/bank/test', layer=23,
        features_hash='025d7bea884110f0378c6a9a71584bb878cf537ae891062912c6298c16140c19',
        dev='deepseek-minif2f', prover='DeepSeek-Prover-V2-7B')),
])
MODES = ('within', 'transfer')


def bkey(b):
    return '%g' % b


def manifest_digest(rows):
    h = hashlib.sha256()
    for line in sorted(rows):
        h.update(line.encode() + b'\n')
    return h.hexdigest()


# ---------------------------------------------------------------- inputs

def load_test_bank(name):
    """The sealed bank's labels, lengths and statement lengths. The test split is read only through
    `sealed_ok`; this module is the frozen record that owns that door."""
    cfg = TEST_BANKS[name]
    theorems, report = ea.load_bank(BASE / cfg['run'], cfg['split'], POOL, sealed_ok=True,
                                    family=cfg['family'])
    data = dict(name=name, cfg=cfg, names=[t.name for t in theorems],
                Y=np.array([[s.success for s in t.samples] for t in theorems], bool),
                L=np.array([[s.length for s in t.samples] for t in theorems], float),
                T=np.array([[s.kind == 'truncated' for s in t.samples] for t in theorems], bool),
                prompt_chars=np.array([t.prompt_chars for t in theorems], float), report=report)
    data['n'] = len(data['names'])
    data['s'] = data['Y'].sum(1)
    return data


def test_features(data, cache=CACHE):
    """Pinned prompt-state features for the sealed bank (same loader and pins as 236's valid read)."""
    return ca.load_features(data, base=BASE, cache=cache)


def within_score(test, feats):
    """236's score on the sealed bank, out of fold over its own theorems."""
    oof, _, _ = ca.stage1_crossfit(feats['prompt'].astype(float), test['s'] / POOL, test['names'])
    return oof


def transfer_score(test, feats, dev_name, cache=CACHE):
    """The same pipeline fitted on the valid counterpart, applied to the sealed bank.

    `stage1` indexes one pooled feature matrix, so the valid rows are stacked in front of the sealed
    rows and only the valid rows are the training set; no sealed label enters `rate` or the fit."""
    dev = ca.prepare(dev_name, base=BASE, cache=cache)
    x_dev = dev['feats']['prompt'].astype(float)
    x_test = feats['prompt'].astype(float)
    if x_dev.shape[1] != x_test.shape[1]:
        raise SystemExit('feature dimension differs between %s and %s' % (dev_name, test['name']))
    x = np.vstack([x_dev, x_test])
    rate = np.concatenate([dev['s'] / POOL, np.zeros(len(x_test))])
    train = np.arange(len(x_dev))
    pred = np.arange(len(x_dev), len(x))
    return ca.stage1(x, rate, train, pred)


# ---------------------------------------------------------------- replay

def replay(test, score, mode, attempt_k=0):
    """The frozen 236 replay on one sealed bank: RR, RANK, ORACLE, PERFECT over the budget grid."""
    name, n = test['name'], test['n']
    Y = test['Y']
    perms = [ca.attempt_permutation(name, t, attempt_k) for t in test['names']]
    Yp = np.stack([Y[i][perms[i]] for i in range(n)])
    Lp = np.stack([test['L'][i][perms[i]] for i in range(n)])
    Tp = np.stack([test['T'][i][perms[i]] for i in range(n)])
    s = Y.sum(1)
    c = ca.rr_checks_needed(Yp)
    solvable = s > 0
    order = ca.theorem_orders(name, n, ORDERS)
    bmax = int(round(max(BUDGETS) * n))
    curve_max = int(round(CURVE_MAX * n))
    grid = sorted(set([int(round(g * n)) for g in np.arange(0.0, CURVE_MAX + 1e-9, CURVE_STEP)] +
                      [int(round(b * n)) for b in BUDGETS]))
    grid = [g for g in grid if g <= curve_max]
    curves = {'RR': ca.rr_curve(c, order, grid, solvable),
              'RANK': ca.rr_curve(c, ca.rank_score_order(score)[None, :], grid, solvable),
              'PERFECT': np.minimum(np.asarray(grid), int(solvable.sum())).astype(float)}
    q_or = np.broadcast_to((s[:, None] / (POOL - np.arange(POOL))[None, :]), (n, POOL)).copy()
    curves['ORACLE'] = ca.greedy_cum(q_or, Yp, order[0], curve_max)[np.asarray(grid)]
    solved_at = {p: {bkey(b): float(curves[p][grid.index(int(round(b * n)))]) for b in BUDGETS}
                 for p in curves}
    bank_a = ca.alloc.Bank(test['names'], Lp, Yp, Tp, test['prompt_chars'], orders=1, seed=0)
    wa = [np.ones(n)] + list(ca.boot_matrix(n, ca.AUC_BOOT, ca.seed_int('check-auc', name)))
    res = dict(
        bank=name, mode=mode, n=n, s_max=int(solvable.sum()), never=int((s == 0).sum()),
        always=int((s == POOL).sum()), attempts_per_theorem=POOL,
        checks_to_solve_all=int(np.minimum(c, POOL).sum()),
        budget_checks={bkey(b): int(round(b * n)) for b in BUDGETS},
        dropped=dict(count=len(test['report']['incomplete_excluded']),
                     names=test['report']['incomplete_excluded'][:20]),
        verdict_kinds=test['report']['verdict_kinds'],
        inputs_core={k: test['report']['input_sha256'][k] for k in ('bank.json', 'protocol.json')},
        solved_at=solved_at,
        curves={p: dict(budget=[round(g / n, 4) for g in grid], solved=curves[p].tolist()) for p in curves},
        diagnostics=dict(
            score_auroc_never_vs_solvable_j0=ca.alloc.step1_auroc(
                bank_a, np.broadcast_to(-score[:, None], (n, 1)), 0, wa),
            score_spearman_pass_rate=ca.alloc.spearman(score, s)),
    )
    ctx = dict(result=res, Yp=Yp, s=s, order=order, qs={}, curves=curves, grid=grid, n=n,
               budgets=BUDGETS, bmax=bmax, oof=score, names=list(test['names']))
    return ctx


def placebo(ctxs, banks, controls=CONTROLS):
    """236's score-permutation placebo for RANK - RR: shuffle the score within each bank."""
    real = {bkey(b): float(sum(ctxs[n]['result']['solved_at']['RANK'][bkey(b)] -
                               ctxs[n]['result']['solved_at']['RR'][bkey(b)] for n in banks))
            for b in BUDGETS}
    spread = {bkey(b): [] for b in BUDGETS}
    for k in range(controls):
        per_bank = {}
        for n in banks:
            ctx = ctxs[n]
            rng = np.random.default_rng(ca.seed_int('sealed-null', n, k))
            perm = rng.permutation(ctx['n'])
            cur = ca.rr_curve(ca.rr_checks_needed(ctx['Yp']),
                              ca.rank_score_order(ctx['oof'][perm])[None, :], ctx['grid'],
                              ctx['s'] > 0)
            per_bank[n] = {bkey(b): float(cur[ctx['grid'].index(int(round(b * ctx['n'])))])
                           for b in BUDGETS}
        for b in BUDGETS:
            kb = bkey(b)
            spread[kb].append(float(sum(per_bank[n][kb] - ctxs[n]['result']['solved_at']['RR'][kb]
                                        for n in banks)))
    summary = {}
    for b in BUDGETS:
        kb = bkey(b)
        d = np.asarray(spread[kb])
        summary[kb] = dict(
            real_point=real[kb], shuffled_mean=float(d.mean()), shuffled_sd=float(d.std(ddof=1)),
            shuffled_min=float(d.min()), shuffled_max=float(d.max()),
            delta=float(real[kb] - d.mean()),
            p=float((1 + int((d >= real[kb]).sum())) / (1 + len(d))),
            rule='POSITIVE iff delta >= min_gain theorems and one-sided p <= 0.05')
    return dict(shuffles=controls, seed_rule="sha256('sealed-null', bank, k)[:63]",
                policy_minus_rr={bkey(b): [float(x) for x in spread[bkey(b)]] for b in BUDGETS},
                summary=summary)


def joint_reading(decisions):
    a, b = decisions['within'], decisions['transfer']
    if a and b:
        text = ("Both co-primaries positive: the ranking gain replicates on sealed banks under 236's "
                "out-of-fold procedure, and a prior fitted on a different bank transfers to them.")
    elif a and not b:
        text = ("A positive, B null: the ranking gain is not a development-bank artifact, but the score "
                "needs the target bank's own labels. A deployment would have to collect labels on the "
                "target distribution; 236's gain is real but not transferable across banks as fitted.")
    elif (not a) and b:
        text = ("A null, B positive: the pooled within-bank replication misses the bar while the transfer "
                "clears it. Treat as bank-dependent evidence, not a replication; report both and do not "
                "promote the result.")
    else:
        text = ("Both co-primaries null: 236's ranking gain does not replicate on the three sealed test "
                "banks. The paper must scope the claim to the three development banks on which it was "
                "measured; the talk and claims map carry the sealed null beside it.")
    return dict(within=bool(a), transfer=bool(b), text=text)


def analyse(banks, cache=CACHE, boot_reps=BOOT, controls=CONTROLS, out=None):
    started, cpu0 = time.monotonic(), time.process_time()
    result = dict(script='leansignal/analysis/sealed_ranking.py', mode='run', split='test',
                  banks=list(banks), budgets=list(BUDGETS), primary=PRIMARY, orders=ORDERS,
                  folds=FOLDS, l2=L2, pca_dim=PCA_DIM, mde_z=MDE_Z, min_gain=MIN_GAIN,
                  control_shuffles=controls, attempt_permutations=ATTEMPTS, boot=boot_reps,
                  modes=list(MODES))
    tests, feats, ctxs = {}, {}, {m: {} for m in MODES}
    for n in banks:
        tests[n] = load_test_bank(n)
        feats[n] = test_features(tests[n], cache=cache)
        score_a = within_score(tests[n], feats[n])
        score_b = transfer_score(tests[n], feats[n], TEST_BANKS[n]['dev'], cache=cache)
        for mode, score in (('within', score_a), ('transfer', score_b)):
            ctxs[mode][n] = replay(tests[n], score, mode)
            result.setdefault(mode, {}).setdefault('banks', {})[n] = ctxs[mode][n]['result']
    result['unique_statements'] = len(set().union(*[set(tests[n]['names']) for n in banks]))
    result['dropped_total'] = int(sum(ctxs['within'][n]['result']['dropped']['count'] for n in banks))
    for mode in MODES:
        pooled = ca.bootstrap_pooled(ctxs[mode], banks, boot_reps=boot_reps)
        result[mode]['pooled_bootstrap'] = dict(
            replicates=pooled['replicates'], unique_statements=pooled['unique_statements'],
            seed_rule=pooled['seed_rule'], summaries=pooled['summaries'])
        result[mode]['primary'] = ca.contrast(ctxs[mode], banks, 'RANK', 'RR', PRIMARY,
                                              vals=pooled['vals'])
        result[mode]['primary']['interval'] = ('statement-clustered: one shared draw of the unique '
                                               'statements per replicate')
        result[mode]['primary']['pooled_checks'] = int(
            sum(ctxs[mode][n]['result']['budget_checks'][bkey(PRIMARY)] for n in banks))
        result[mode]['primary']['headroom_oracle'] = float(
            sum(ctxs[mode][n]['result']['solved_at']['ORACLE'][bkey(PRIMARY)] -
                ctxs[mode][n]['result']['solved_at']['RR'][bkey(PRIMARY)] for n in banks))
        result[mode]['primary']['headroom_perfect'] = float(
            sum(ctxs[mode][n]['result']['solved_at']['PERFECT'][bkey(PRIMARY)] -
                ctxs[mode][n]['result']['solved_at']['RR'][bkey(PRIMARY)] for n in banks))
        ctrl = placebo(ctxs[mode], banks, controls=controls)
        result[mode]['negative_control'] = ctrl
        placebo_row = ctrl['summary'][bkey(PRIMARY)]
        result[mode]['primary']['placebo'] = dict(
            delta=placebo_row['delta'], p=placebo_row['p'],
            shuffled_mean=placebo_row['shuffled_mean'], shuffled_sd=placebo_row['shuffled_sd'],
            rule=placebo_row['rule'])
        result[mode]['primary']['decision_positive'] = bool(
            placebo_row['delta'] >= MIN_GAIN and placebo_row['p'] <= 0.05)
        result[mode]['primary_all_budgets'] = {
            bkey(b): ca.contrast(ctxs[mode], banks, 'RANK', 'RR', b, vals=pooled['vals'])
            for b in BUDGETS}
        per_bank = {}
        for n in banks:
            narrow = dict(ctxs[mode][n])
            narrow['budgets'] = (PRIMARY,)
            boot1 = ca.bootstrap(narrow, boot_reps=boot_reps)
            at = narrow['result']['solved_at']
            kb = bkey(PRIMARY)
            head = at['ORACLE'][kb] - at['RR'][kb]
            gain = at['RANK'][kb] - at['RR'][kb]
            per_bank[n] = dict(
                rank_minus_rr=ca.contrast({n: dict(result=narrow['result'], boot=boot1)}, [n],
                                          'RANK', 'RR', PRIMARY),
                oracle_minus_rr=float(head), perfect_minus_rr=float(at['PERFECT'][kb] - at['RR'][kb]),
                captures_oracle_share=float(gain / head) if abs(head) > 1e-9 else None)
        result[mode]['primary_per_bank'] = per_bank
        # attempt-permutation sensitivity at the primary: a second within-theorem draw order
        ctx1 = {n: replay(tests[n], ctxs[mode][n]['oof'], mode, attempt_k=1) for n in banks}
        result[mode]['attempt_permutation_sensitivity'] = dict(
            rank_at_primary_perm0=float(sum(ctxs[mode][n]['result']['solved_at']['RANK'][bkey(PRIMARY)]
                                            for n in banks)),
            rank_at_primary_perm1=float(sum(ctx1[n]['result']['solved_at']['RANK'][bkey(PRIMARY)]
                                            for n in banks)),
            note='perm 1 uses attempt_permutation(..., k=1); a descriptive robustness read')
    decisions = {m: bool(result[m]['primary']['decision_positive']) for m in MODES}
    result['decisions'] = decisions
    result['joint_reading'] = joint_reading(decisions)
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(result, default=float) + '\n')
    return result


def check_inputs(banks, cache=CACHE, out=None):
    """Pin every input of both score modes: the sealed banks, the valid fits and the feature dirs."""
    started, cpu0 = time.monotonic(), time.process_time()
    res = dict(script='leansignal/analysis/sealed_ranking.py', mode='check-inputs', split='test',
               banks={}, dev={}, features={}, dev_features={})
    seen = set()
    for n in banks:
        test = load_test_bank(n)
        seen |= set(test['names'])
        h = test['report']['input_sha256']
        res['banks'][n] = dict(
            theorems=test['n'], attempts_per_theorem=POOL,
            dropped=len(test['report']['incomplete_excluded']),
            bank_json=h['bank.json'], protocol_json=h['protocol.json'],
            gen_manifest=manifest_digest(['%s %s' % (k, v) for k, v in h.items() if k.startswith('gen/')]),
            verify_manifest=manifest_digest(['%s %s' % (k, v) for k, v in h.items()
                                             if k.startswith('verify/')]), files=len(h))
        f = test_features(test, cache=cache)
        res['features'][n] = {k: f[k] for k in ('features_hash', 'layer', 'features_json_sha', 'index_sha',
                                                'npz_manifest_sha256', 'files', 'dir')}
        dev_name = TEST_BANKS[n]['dev']
        dev = ca.load_bank_data(dev_name, base=BASE, cache=cache)
        dh = dev['report']['input_sha256']
        res['dev'][dev_name] = dict(
            theorems=len(dev['names']),
            bank_json=dh['bank.json'], protocol_json=dh['protocol.json'],
            gen_manifest=manifest_digest(['%s %s' % (k, v) for k, v in dh.items() if k.startswith('gen/')]),
            verify_manifest=manifest_digest(['%s %s' % (k, v) for k, v in dh.items()
                                             if k.startswith('verify/')]), files=len(dh))
        df = ca.load_features(dev, base=BASE, cache=cache)
        res['dev_features'][dev_name] = {k: df[k] for k in ('features_hash', 'layer', 'features_json_sha',
                                                            'index_sha', 'npz_manifest_sha256', 'files', 'dir')}
    res['unique_statements'] = len(seen)
    res['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                          cpu_seconds=time.process_time() - cpu0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(res, default=float, indent=1) + '\n')
    return res


# ---------------------------------------------------------------- self-test

def self_test():
    rng = np.random.default_rng(7)
    n = 12
    Y = rng.random((n, POOL)) < rng.random(n)[:, None] * 0.8
    test = dict(name='self-test', n=n, names=['t%d' % i for i in range(n)], Y=Y,
                L=rng.random((n, POOL)) * 100, T=np.zeros((n, POOL), bool),
                prompt_chars=rng.random(n) * 50, s=Y.sum(1),
                report=dict(incomplete_excluded=[], verdict_kinds={},
                            input_sha256={'bank.json': 'x', 'protocol.json': 'y'}))
    score = test['s'].astype(float) + rng.normal(0, .3, n)
    ctx = replay(test, score, 'within')
    grid = np.asarray(ctx['grid'])
    assert grid[0] == 0 and np.all(np.diff(grid) > 0)
    rr = np.asarray(ctx['curves']['RR'])
    assert np.all(np.diff(rr) >= -1e-9)
    at1 = ctx['result']['solved_at']['RANK']['1'] - ctx['result']['solved_at']['RR']['1']
    assert abs(at1) < 1e-9, at1
    boot = ca.bootstrap_pooled({'self-test': ctx}, ['self-test'], boot_reps=25)
    assert boot['vals']['RANK']['0.5'].shape == (25,)
    c = ca.contrast({'self-test': ctx}, ['self-test'], 'RANK', 'RR', 0.5, vals=boot['vals'])
    assert c['point'] == ctx['result']['solved_at']['RANK']['0.5'] - ctx['result']['solved_at']['RR']['0.5']
    ctrl = placebo({'self-test': ctx}, ['self-test'], controls=5)
    assert len(ctrl['policy_minus_rr']['0.5']) == 5
    assert joint_reading({'within': False, 'transfer': True})['within'] is False
    assert joint_reading({'within': True, 'transfer': True})['text'].startswith('Both co-primaries positive')
    assert joint_reading({'within': True, 'transfer': False})['text'].startswith('A positive, B null')
    assert joint_reading({'within': False, 'transfer': False})['text'].startswith('Both co-primaries null')
    print('sealed_ranking self-test passed')


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('phase', choices=('check-inputs', 'run', 'self-test'))
    ap.add_argument('--cache', default=str(CACHE))
    ap.add_argument('--out')
    ap.add_argument('--banks', default=','.join(TEST_BANKS))
    ap.add_argument('--boot', type=int, default=BOOT)
    ap.add_argument('--controls', type=int, default=CONTROLS)
    a = ap.parse_args()
    if a.phase == 'self-test':
        return self_test()
    banks = [x for x in a.banks.split(',') if x]
    if any(x not in TEST_BANKS for x in banks):
        ap.error('unknown bank')
    if a.phase == 'check-inputs':
        res = check_inputs(banks, cache=a.cache, out=a.out)
        print(json.dumps({k: res[k] for k in ('unique_statements', 'compute')}, default=float))
        return 0
    if a.boot != BOOT or a.controls != CONTROLS:
        ap.error('run uses the frozen bootstrap and placebo counts')
    res = analyse(banks, cache=a.cache, out=a.out)
    print(json.dumps(dict(decisions=res['decisions'],
                          within=res['within']['primary'], transfer=res['transfer']['primary']),
                     default=float)[:2000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
