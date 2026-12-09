#!/usr/bin/env python3
"""Declared secondaries and power for the DeepSeek-Prover-V2-7B extension of the frozen 051 analysis.

The primaries (the within-theorem null; B1-B3) are scripts/dissociation_test.py analyze with --layer 23 and
--train-pool K. This script adds what PLAN.md beside it declares, with every model fitted on DeepSeek's valid
bank unless a row says otherwise:

  pool --valid-run DV --valid-features FV --out F
            the frozen sample-count rule: K = 16 if every valid theorem has 16 samples, 16 verdicts and 16
            feature files when the run starts, else 8 (samples 0-7)
  power --valid-run DV --goedel-run R --out F
            label-only planted-signal power of the within-theorem rule, at DeepSeek valid's 8-sample and
            Goedel test's mixed-theorem counts (the bounds for DeepSeek test)
  analyze --valid-run DV --valid-features FV --test-run DT --test-features FT --goedel-run R
          --goedel-features GF --qwen Q --encoder E --freeze J --pool F --out F
            (a) cross-prover prompt states; (b) Goedel's test pass rate; (c) K-fold refit on DeepSeek test;
            (d) allocation with STE:cv as a prior; (e) valid vs test solve shares; and the run-time power rule
            for the within-theorem null
  analyze ... --dry-run insample|holdout
            DeepSeek valid as if it were test (no test file is opened); (b) and the Goedel rows of (e)
            use Goedel's valid labels in place of its test labels
  freeze --goedel-run R --goedel-features GF --qwen Q --exclude L --out J
            pin the scripts, the encoder, the exclusion list and every foreign input
  --self-test

Requires numpy; analyze also needs scikit-learn, torch and transformers (B3's encoder) like the primary run.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT_REPO = HERE.parents[1]
sys.path.insert(0, str(ROOT_REPO / 'scripts'))
import dissociation_test as dt  # noqa: E402
import early_abort as ea  # noqa: E402
import allocation as al  # noqa: E402
import dissociation as ds  # noqa: E402

LAYERS_DEEPSEEK = 30
LAYER = dt.third_quarter_layer(LAYERS_DEEPSEEK)       # 23
FOREIGN_LAYER = dt.third_quarter_layer(36)            # 27: Goedel-Prover-V2-8B and Qwen3-8B both have 36 layers
POOL = 16
POOL_FALLBACK = 8
BOOT = dt.BOOT
POWER_MIN = 0.80
POWER_AUROC = 0.70
POWER_REPS, POWER_BOOT = 500, 1000
BUDGETS = (dt.ALLOC_BUDGET,) + dt.DESCRIPTIVE_BUDGETS
FREEZE_FILES = dt.FROZEN_FILES + ('experiments/107-deepseek-test/ds_extension.py',
                                  'experiments/107-deepseek-test/ds_screen.py',
                                  'experiments/051-test-confirmation/loop_rule.py',
                                  'experiments/005-valid-bank/bank_report.py')
EXCLUDE = ROOT_REPO / 'experiments' / '051-test-confirmation' / 'public-solutions.json'
QWEN_FILES = {'valid': 'qwen3-8b-minif2f-valid.npz', 'test': 'qwen3-8b-minif2f-test.npz'}


# ------------------------------------------------------------------ inputs
def pool_rule(valid_run, valid_features):
    """K = 16 iff every valid theorem has 16 generated samples, 16 verdict rows and 16 feature files."""
    names = sorted(t['name'] for t in json.loads((valid_run / 'bank.json').read_text())['theorems']
                   if t['split'] == 'valid')
    idx = valid_features / 'index.jsonl'
    feats = {}
    if idx.exists():
        for r in ea.read_jsonl(idx, tolerate_partial_tail=True):
            feats.setdefault(r['name'], set()).add(r['sample'])
    short = dict(gen=0, verify=0, features=0)
    for n in names:
        for kind, path in (('gen', valid_run / 'gen' / 'valid' / (n + '.jsonl')),
                           ('verify', valid_run / 'verify' / 'valid' / (n + '.jsonl'))):
            got = {r['sample'] for r in ea.read_jsonl(path, tolerate_partial_tail=True)} if path.exists() else set()
            short[kind] += not set(range(POOL)) <= got
        short['features'] += not set(range(POOL)) <= feats.get(n, set())
    k = POOL if not any(short.values()) else POOL_FALLBACK
    return dict(pool=k, theorems=len(names), theorems_short_of_16=short,
                rule='16 if every valid theorem has samples 0-15 generated, verified and featurized, else 8')


def prompt_state(names, feat_dir, layer):
    """Mean prompt_last state at `layer` over a theorem's prefill-v1 feature files (label-free; 045's definition)."""
    spec = json.loads((feat_dir.parent / 'features.json').read_text())
    if not dt.check_spec(spec):
        raise SystemExit('Feature version or hash differs from prefill-v1 in %s' % feat_dir)
    li = spec['features']['layers'].index(layer)
    rows = {}
    for r in ea.read_jsonl(feat_dir / 'index.jsonl'):
        rows.setdefault(r['name'], []).append(r)
    out = []
    for n in names:
        rs = sorted(rows.get(n, []), key=lambda r: r['sample'])[:POOL]
        if len(rs) != POOL:
            raise SystemExit('%s has %d feature files in %s' % (n, len(rs), feat_dir))
        acc = None
        for r in rs:
            z = np.load(feat_dir / r['file'])
            h = z['hidden'][list(z['positions']).index('prompt_last'), li].astype(np.float64)
            acc = h if acc is None else acc + h
        out.append(acc / len(rs))
    return np.stack(out), dict(dir=str(feat_dir), index_sha256=ea.sha_file(feat_dir / 'index.jsonl'), layer=layer)


def pass_rates(run, split, names, sealed_ok):
    """Another prover's solved samples per theorem (16 per theorem, 016 labels)."""
    ths, rep = ea.load_bank(run, split, POOL, sealed_ok=sealed_ok)
    s = {t.name: t.solved_samples for t in ths}
    if set(names) - set(s):
        raise SystemExit('%s/%s lacks %d of these theorems' % (run, split, len(set(names) - set(s))))
    return np.array([s[n] for n in names], float), rep


def bank_digest(rep):
    return hashlib.sha256(json.dumps(rep['input_sha256'], sort_keys=True)
                          .encode()).hexdigest()


# ------------------------------------------------------------- statistics
def labelled(d, a, b):
    if d['low95'] > 0:
        return '%s above %s' % (a, b)
    if d['high95'] < 0:
        return '%s above %s' % (b, a)
    return 'not resolved'


def between_rows(scores, evalb, boot=BOOT):
    """Never-vs-solvable AUROC per score and own ('prompt') minus each, on 051's part-2 resamples (seed 1)."""
    s = np.array([t.solved_samples for t in evalb])
    never = s == 0
    W = np.vstack([np.ones(len(evalb)), al.boot_matrix(len(evalb), boot, dt.SEED + 1)])
    a = dt.auroc_boot(scores, never, W)
    out = dict(never=int(never.sum()), solvable=int((~never).sum()))
    for k in scores:
        out[k] = dt.interval(a[k])
        if k != 'prompt':
            out['prompt_minus_' + k] = dt.interval(a['prompt'] - a[k])
    return out, a


def fit_states(train, evalb, tf_states, ef_states):
    """Stage 1 of 045 (PCA-32, L2 = 1 logistic on s/K) fitted on the training theorems for each state; score =
    minus the log-odds (higher = never solved)."""
    rate = dt.theorem_rates(train)
    return {k: -dt.rate_model(tf_states[k], rate, pca=True)(ef_states[k]) for k in tf_states}


def ste_oof(theorems, st):
    """053's out-of-fold STE:cv predicted pass rate (folds fold_of(name), inner folds fold_of('inner:' + name);
    dissociation.oof_scores' loop, except that a fold with no theorem is skipped, as in a holdout dry run)."""
    names = [t.name for t in theorems]
    rate = dt.theorem_rates(theorems)
    folds = np.array([ea.fold_of(n) for n in names])
    inner = np.array([ea.fold_of('inner:' + n) for n in names])
    S = dt.statement_matrix(theorems)
    toks = [st[n][0] for n in names]
    emb = np.stack([st[n][1] for n in names])
    pred, chosen = np.full(len(theorems), np.nan), []
    for f in range(5):
        tr, te = folds != f, folds == f
        if not te.any():
            continue
        x = ds.prep([('dense', S), ('tfidf', ds.tfidf_apply(ds.tfidf_fit([toks[i] for i in np.flatnonzero(tr)]), toks)),
                     ('dense', emb)], tr, colscale=True)
        pred[te], C = ds.fit_cv_head(x, rate, rate == 0, tr, te, inner)
        chosen.append(C)
    return pred, chosen


def oof_test(evalb, ef_states, st, ef_hid, boot=BOOT):
    """(c) theorem-level 5-fold refit on the evaluation bank itself (folds early_abort.fold_of, inner folds
    fold_of('inner:' + name), 051's heads and hyperparameters): out-of-fold scores."""
    names = [t.name for t in evalb]
    rate = dt.theorem_rates(evalb)
    folds = np.array([ea.fold_of(n) for n in names])
    S = dt.statement_matrix(evalb)
    sc = {k: np.zeros(len(evalb)) for k in list(ef_states) + ['statement']}
    for f in range(5):
        tr, te = folds != f, folds == f
        if not te.any():
            continue
        for k, x in ef_states.items():
            sc[k][te] = -dt.rate_model(x[tr], rate[tr], True)(x[te])
        sc['statement'][te] = -dt.rate_model(S[tr], rate[tr], False)(S[te])
    pred, chosen = ste_oof(evalb, st)
    sc['statement_text'] = -pred
    # within: the theorem-centred probe refitted on the other folds' at-risk samples
    rows = dt.at_risk(evalb)
    probe = np.zeros(len(rows))
    rf = np.array([ea.fold_of(r[0]) for r in rows])
    for f in range(5):
        tr_th = [t for t in evalb if ea.fold_of(t.name) != f]
        idx = np.flatnonzero(rf == f)
        if len(idx):
            probe[idx] = dt.probe_score(dt.probe_fit(tr_th, ef_hid), [rows[i] for i in idx], ef_hid)
    return sc, probe, rows, dict(statement_text_chosen_C=chosen)


def within_power(theorems, sizes, aurocs=(0.5, POWER_AUROC), reps=POWER_REPS, boot=POWER_BOOT, seed=0):
    """051's planted-signal power (dissociation_test.equivalence_power) on these theorems' real at-risk labels."""
    return dt.equivalence_power(theorems, sizes=sizes, aurocs=aurocs, reps=reps, boot=boot, seed=seed)


def power_rule(theorems):
    """Run-time rule (PLAN.md): detection power at a planted within AUROC 0.70, at the bank's own count of mixed
    theorems at risk. Under 0.80 the within-theorem null is reported as inconclusive, not confirmed."""
    n = dt.equivalence_power(theorems, (1,), (0.5,), reps=1, boot=2)['pool_mixed_theorems']
    if n == 0:
        return dict(mixed_at_risk=0, power_at_070=0.0, null_reading='inconclusive (no mixed theorem at risk)')
    p = within_power(theorems, (n,))
    pw = p['table']['%.2f' % POWER_AUROC][str(n)]['detected']
    return dict(mixed_at_risk=n, power_at_070=pw, equivalence_power_at_050=p['table']['0.50'][str(n)],
                power_min=POWER_MIN, table=p,
                null_reading='as frozen' if pw >= POWER_MIN else 'inconclusive (underpowered)')


def share_rows(s, k):
    s = np.asarray(s)
    return dict(theorems=len(s), never=int((s == 0).sum()), mixed=int(((s > 0) & (s < k)).sum()),
                always=int((s == k).sum()), mean_pass_rate=float(s.mean() / k))


def contamination(ds_valid_s, k_valid, ds_test_s16, gd_valid_s, gd_test_s, boot=BOOT, seed=dt.SEED + 4):
    """(e) descriptive: never-solved and always-solved shares, valid vs test, DeepSeek at K (test at its first K
    samples and at 16) and Goedel at 16; DeepSeek's test-minus-valid never share minus Goedel's, with an
    independent theorem bootstrap per split."""
    ds_test_sk = np.asarray(ds_test_s16['first_k'])
    out = dict(deepseek_valid=share_rows(ds_valid_s, k_valid), deepseek_test_first_k=share_rows(ds_test_sk, k_valid),
               deepseek_test_16=share_rows(ds_test_s16['all'], POOL), goedel_valid=share_rows(gd_valid_s, POOL),
               goedel_test=share_rows(gd_test_s, POOL), k=k_valid)
    a, b = out['deepseek_valid'], out['deepseek_test_first_k']
    out['fisher_p_never_deepseek'] = dt.fisher_two_sided(a['never'], a['theorems'] - a['never'],
                                                         b['never'], b['theorems'] - b['never'])
    out['fisher_p_always_deepseek'] = dt.fisher_two_sided(a['always'], a['theorems'] - a['always'],
                                                          b['always'], b['theorems'] - b['always'])
    rng = np.random.default_rng(seed)

    def share(v, n_):
        return (np.asarray(v)[rng.integers(0, len(v), (boot, len(v)))] == 0).mean(1) if n_ else None
    dv, dtk = np.asarray(ds_valid_s), ds_test_sk
    gv, gt = np.asarray(gd_valid_s), np.asarray(gd_test_s)
    pts = ((dtk == 0).mean() - (dv == 0).mean(), (gt == 0).mean() - (gv == 0).mean())
    bd = share(dtk, 1) - share(dv, 1)
    bg = share(gt, 1) - share(gv, 1)
    out['never_share_test_minus_valid'] = dict(
        deepseek=dict(point=float(pts[0]), low95=float(np.percentile(bd, 2.5)), high95=float(np.percentile(bd, 97.5))),
        goedel=dict(point=float(pts[1]), low95=float(np.percentile(bg, 2.5)), high95=float(np.percentile(bg, 97.5))),
        deepseek_minus_goedel=dict(point=float(pts[0] - pts[1]), low95=float(np.percentile(bd - bg, 2.5)),
                                   high95=float(np.percentile(bd - bg, 97.5))))
    return out


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def alloc_with_ste(train, tf, evalb, ef, st, ste_eval_pred, boot=BOOT):
    """(d) 051's allocation replay plus M_STE: statement scalars plus STE:cv's log-odds as a theorem prior
    (training rows out of fold on 053's folds, evaluation rows from the fit on all training theorems)."""
    tb, eb = al.Bank.from_theorems(train), al.Bank.from_theorems(evalb)
    rate = dt.theorem_rates(train)
    oof_ste, chosen = ste_oof(train, st)
    oof, _ = al.stage1_crossfit(tb, tf['prompt'], np.arange(tb.n))
    prompt_m = dt.rate_model(tf['prompt'], rate, pca=True)
    st_tr, st_ev = al.statement_scalars(tb), al.statement_scalars(eb)
    m1 = 'M1_prompt_l%d' % LAYER
    curves = dict(U=al.cap_curve(eb))
    for name, tr, ev in (('S+L', st_tr + al.trace_scalars(tb), st_ev + al.trace_scalars(eb)),
                         (m1, st_tr + [(oof[:, None, None], None)], st_ev + [(prompt_m(ef['prompt'])[:, None, None], None)]),
                         ('M_STE', st_tr + [(logit(oof_ste)[:, None, None], None)],
                          st_ev + [(logit(ste_eval_pred)[:, None, None], None)])):
        q, c = dt.transfer_hazard(tb, eb, tr, ev)
        curves[name] = al.index_curve(eb, q / c)
    W = np.vstack([np.ones(eb.n), al.boot_matrix(eb.n, boot, dt.SEED)])
    pts = dt.budget_points(eb, curves, W, BUDGETS)
    out = dict(solved={n: {'%.1f' % b: float(v[b][0]) for b in BUDGETS} for n, v in pts.items()},
               statement_text_oof_chosen_C=chosen, comparisons={})
    for a_, b_ in (('M_STE', 'U'), ('M_STE', 'S+L'), (m1, 'M_STE')):
        for bud in BUDGETS:
            out['comparisons']['%s_over_%s@%.1f' % (a_, b_, bud)] = dt.interval(pts[a_][bud] - pts[b_][bud])
    return out


# ------------------------------------------------------------------ freeze
def file_hashes():
    return {f: ea.sha_file(ROOT_REPO / f) for f in FREEZE_FILES}


def foreign_pins(goedel_run, goedel_features, qwen):
    gv = ea.load_bank(goedel_run, 'valid', POOL)[1]
    gt = ea.load_bank(goedel_run, 'test', POOL, sealed_ok=True)[1]
    return dict(goedel_valid_bank=bank_digest(gv), goedel_test_bank=bank_digest(gt),
                goedel_features_index={s: ea.sha_file(goedel_features / 'bank' / s / 'index.jsonl')
                                       for s in ('valid', 'test')},
                qwen={s: ea.sha_file(qwen / f) for s, f in QWEN_FILES.items()})


def check_freeze(path, pins):
    d = json.loads(path.read_text())
    now = file_hashes()
    bad = [f for f in FREEZE_FILES if d['sha256'].get(f) != now[f]]
    if bad:
        raise SystemExit('Not the frozen extension: %s differ from %s' % (', '.join(bad), path))
    if d.get('foreign_sha256') != pins:
        raise SystemExit('Foreign inputs (Goedel labels or features, Qwen states) differ from the freeze')
    return now


# --------------------------------------------------------------- self-test
def self_test():
    rng = np.random.default_rng(5)
    assert LAYER == 23 and FOREIGN_LAYER == 27
    assert set(dt.FROZEN_FILES) <= set(FREEZE_FILES)
    assert labelled(dict(low95=0.01, high95=0.1), 'own', 'foreign') == 'own above foreign'
    assert labelled(dict(low95=-0.1, high95=-0.01), 'own', 'foreign') == 'foreign above own'
    assert labelled(dict(low95=-0.1, high95=0.1), 'own', 'foreign') == 'not resolved'

    def bank(n, prefix, hard_share=0.25, k=POOL):
        ths, hid = [], {}
        for i in range(n):
            hard = bool(rng.random() < hard_share)
            p = 0.0 if hard else rng.uniform(0.2, 0.9)
            smp = []
            for j in range(k):
                ok = bool(rng.random() < p)
                smp.append(ea.Sample(j, int(rng.integers(3000, 9000)), ok))
                hid[('%s_%d' % (prefix, i), j)] = (rng.normal(size=6) + 1.0 * ok * np.eye(6)[0]).astype(np.float32)
            ths.append(ea.Theorem('%s_%d' % (prefix, i), smp, int(rng.integers(100, 400))))
        return ths, hid
    tr, htr = bank(120, 'mathd_algebra_tr')
    ev, hev = bank(80, 'mathd_algebra_ev')

    def states(ths, own, foreign):
        nev = np.array([t.solved_samples == 0 for t in ths], float)
        return dict(prompt=own * nev[:, None] * np.eye(40)[0] + rng.normal(size=(len(ths), 40)),
                    goedel=foreign * nev[:, None] * np.eye(40)[1] + rng.normal(size=(len(ths), 40)))
    sc = fit_states(tr, ev, states(tr, 3.0, 0.0), states(ev, 3.0, 0.0))
    rows, _ = between_rows(sc, ev, 200)
    assert rows['prompt']['point'] > 0.85 and labelled(rows['prompt_minus_goedel'], 'own', 'foreign') == 'own above foreign'
    # (c) the refit recovers a planted prompt signal and a planted within-theorem direction out of fold
    st = {t.name: (['theorem', 'x'] + (['hardtok'] if t.solved_samples == 0 else ['easytok']), rng.normal(size=4))
          for t in ev}
    osc, probe, prow, info = oof_test(ev, states(ev, 3.0, 0.0), st, hev, 200)
    nev = np.array([t.solved_samples == 0 for t in ev])
    assert ea.auroc(osc['prompt'], nev) > 0.85 and ea.auroc(osc['statement_text'], nev) > 0.85
    w = dt.within_interval(probe, [r[2] for r in prow], [r[0] for r in prow], 200)
    assert w['within'] > 0.65, w
    # power rule: a bank with many mixed theorems at risk has detection power near 1 at 0.70
    pr = dt.equivalence_power(ev, (30,), (0.7,), reps=40, boot=200)
    assert pr['table']['0.70']['30']['detected'] > 0.8, pr
    # (e) counts and the Goedel-relative difference
    c = contamination([0, 0, 3, 8], 8, dict(first_k=[0, 0, 0, 8], all=[0, 0, 1, 16]), [0, 5, 16, 16], [0, 0, 5, 16], 200)
    assert c['deepseek_valid']['never'] == 2 and c['deepseek_test_first_k']['never'] == 3
    assert c['deepseek_test_16']['never'] == 2 and c['deepseek_valid']['always'] == 1
    assert abs(c['never_share_test_minus_valid']['deepseek_minus_goedel']['point'] - (0.25 - 0.25)) < 1e-12
    # (d) allocation with an STE prior runs on 8 training draws against 16 evaluation draws
    tr8 = [ea.Theorem(t.name, t.samples[:8], t.prompt_chars) for t in tr]
    st_all = dict({t.name: (['theorem'] + (['hardtok'] if t.solved_samples == 0 else ['easytok']) +
                            list(rng.choice(['a', 'b', 'c'], 2)), rng.normal(size=4)) for t in tr8}, **st)
    pred, _ = dt.ste_fit_apply(tr8, ev, st_all)
    s8 = states(tr8, 3.0, 0.0)
    out = alloc_with_ste(tr8, dict(prompt=s8['prompt']), ev, dict(prompt=states(ev, 3.0, 0.0)['prompt']), st_all, pred, 50)
    assert out['solved']['M_STE']['0.1'] > out['solved']['U']['0.1'], out['solved']
    print('self-test passed')


# -------------------------------------------------------------------- main
def compute(t0, c0):
    return dict(host=os.uname().nodename, wall_seconds=time.monotonic() - t0, cpu_seconds=time.process_time() - c0,
                peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, gpu_seconds=0, api_calls=0,
                lean_processes=0)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', nargs='?', choices=('pool', 'power', 'analyze', 'freeze'))
    ap.add_argument('--self-test', action='store_true')
    for k in ('valid-run', 'valid-features', 'test-run', 'test-features', 'goedel-run', 'goedel-features', 'qwen',
              'encoder', 'freeze', 'pool', 'exclude', 'out'):
        ap.add_argument('--' + k, type=Path)
    ap.add_argument('--dry-run', choices=('insample', 'holdout'))
    ap.add_argument('--boot', type=int, default=BOOT)
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    t0, c0 = time.monotonic(), time.process_time()
    if a.command == 'pool':
        res = pool_rule(a.valid_run, a.valid_features)
        res.update(valid_run=str(a.valid_run), valid_features=str(a.valid_features), checked_at=time.time(),
                   script_sha256=ea.sha_file(__file__))
        a.out.write_text(json.dumps(res, indent=1) + '\n')
        print(json.dumps(res, indent=1))
        return
    if a.command == 'freeze':
        d = dict(sha256=file_hashes(), encoder_sha256=dt.ENCODER_SHA256, exclude_sha256=ea.sha_file(a.exclude),
                 foreign_sha256=foreign_pins(a.goedel_run, a.goedel_features, a.qwen),
                 recorded_not_checked={f: ea.sha_file(ROOT_REPO / f) for f in (
                     'scripts/rollouts.py', 'scripts/prefill_features.py',
                     'experiments/036-clean-valid-health/health.py')})
        a.out.write_text(json.dumps(d, indent=1) + '\n')
        return
    if a.command == 'power':
        dv, rep = ea.load_bank(a.valid_run, 'valid', POOL_FALLBACK)
        gt, grep_ = ea.load_bank(a.goedel_run, 'test', POOL, sealed_ok=True)
        res = dict(script_sha256=ea.sha_file(__file__), note='label-only planted-signal power (051 power.json method)',
                   deepseek_valid_8=dict(bank=dict(theorems=rep['theorems'])), goedel_test_16={})
        n_ds = dt.equivalence_power(dv, (1,), (0.5,), reps=1, boot=2)['pool_mixed_theorems']
        n_gt = dt.equivalence_power(gt, (1,), (0.5,), reps=1, boot=2)['pool_mixed_theorems']
        sizes = tuple(sorted({n_ds, n_gt, 20, 30, 49}))
        res['bounds'] = dict(deepseek_valid_8_mixed_at_risk=n_ds, goedel_test_mixed_at_risk=n_gt)
        res['deepseek_valid_8']['power'] = within_power(dv, sizes)
        res['goedel_test_16']['power'] = within_power(gt, sizes)
        res['compute'] = compute(t0, c0)
        a.out.write_text(json.dumps(res, indent=1) + '\n')
        print(json.dumps(res['bounds'], indent=1))
        return
    if a.command != 'analyze':
        ap.error('a command or --self-test is required')
    pool = json.loads(a.pool.read_text())
    now = pool_rule(a.valid_run, a.valid_features)
    if now['pool'] != pool['pool']:
        raise SystemExit('The sample-count rule now gives %d, the pool file %d' % (now['pool'], pool['pool']))
    k = pool['pool']
    train, trep = ea.load_bank(a.valid_run, 'valid', k, keep_tokens=True)
    if trep['incomplete_excluded']:
        raise SystemExit('DeepSeek valid incomplete at %d samples' % k)
    tf = dt.load_features(train, a.valid_features, layer=LAYER)
    st, _ = dt.statement_inputs(train, a.valid_run, 'valid', a.encoder)
    dt.check_encoder(a.encoder)
    res = dict(script='experiments/107-deepseek-test/ds_extension.py', layer=LAYER, foreign_layer=FOREIGN_LAYER,
               train_pool=k, pool_rule=now, train_bank=trep, script_sha256=file_hashes())
    names_tr = [t.name for t in train]
    tf_states = dict(prompt=tf['prompt'],
                     goedel=prompt_state(names_tr, a.goedel_features / 'bank' / 'valid', FOREIGN_LAYER)[0],
                     qwen=dt.load_base(train, a.qwen / QWEN_FILES['valid'], FOREIGN_LAYER)[0])
    if a.dry_run:
        evalb, ef = train, tf
        ef_states = tf_states
        gd_split, gd_sealed = 'valid', False
        if a.dry_run == 'holdout':
            rest = tuple(f for f in range(5) if f not in dt.DRY_RUN_TRAIN_FOLDS)
            keep_e = np.array([ea.fold_of(n) in rest for n in names_tr])
            evalb, ef = dt.subset(train, tf, rest)
            train, tf = dt.subset(train, tf, dt.DRY_RUN_TRAIN_FOLDS)
            ef_states = {kk: v[keep_e] for kk, v in tf_states.items()}
            tf_states = {kk: v[~keep_e] for kk, v in tf_states.items()}
        res['dry_run'] = a.dry_run
        res['note'] = 'DRY RUN on DeepSeek valid as if it were test: not evidence; Goedel rows use its valid labels'
        test_s16 = None
    else:
        pins = foreign_pins(a.goedel_run, a.goedel_features, a.qwen)
        res['freeze'] = dict(file=str(a.freeze), sha256=check_freeze(a.freeze, pins))
        evalb, erep = ea.load_bank(a.test_run, 'test', POOL, keep_tokens=True, sealed_ok=True)
        if erep['incomplete_excluded']:
            raise SystemExit('DeepSeek test incomplete')
        ef = dt.load_features(evalb, a.test_features, layer=LAYER)
        est, _ = dt.statement_inputs(evalb, a.test_run, 'test', a.encoder)
        st = dict(st, **est)
        names_ev = [t.name for t in evalb]
        ef_states = dict(prompt=ef['prompt'],
                         goedel=prompt_state(names_ev, a.goedel_features / 'bank' / 'test', FOREIGN_LAYER)[0],
                         qwen=dt.load_base(evalb, a.qwen / QWEN_FILES['test'], FOREIGN_LAYER)[0])
        gd_split, gd_sealed = 'test', True
        res['eval_bank'] = erep
        test_s16 = dict(all=[t.solved_samples for t in evalb],
                        first_k=[sum(s.success for s in t.samples if s.index < k) for t in evalb])
    names_ev = [t.name for t in evalb]
    # (a) cross-prover prompt states, all fitted on DeepSeek's valid labels
    sc = fit_states(train, evalb, tf_states, ef_states)
    ste_pred, ste_info = dt.ste_fit_apply(train, evalb, st)
    sc['statement_text'] = -ste_pred
    sc['statement'] = -dt.rate_model(dt.statement_matrix(train), dt.theorem_rates(train), pca=False)(
        dt.statement_matrix(evalb))                                  # B2's statement baseline, as in the primary
    # (b) Goedel's measured difficulty on the same theorems (no fitting)
    gd_s, gd_rep = pass_rates(a.goedel_run, gd_split, names_ev, gd_sealed)
    sc['goedel_pass_rate'] = -gd_s / POOL
    rows, _ = between_rows(sc, evalb, a.boot)
    never = np.array([t.solved_samples == 0 for t in evalb])
    res['cross_prover'] = dict(
        rows=rows, statement_text_model=ste_info,
        labels={kk: labelled(rows['prompt_minus_' + kk], 'own', kk) for kk in ('goedel', 'qwen', 'goedel_pass_rate')},
        never_overlap=dict(deepseek_never=int(never.sum()), goedel_never=int((gd_s == 0).sum()),
                           both=int((never & (gd_s == 0)).sum())))
    # (c) refit on the evaluation bank itself
    osc, probe, prow, info = oof_test(evalb, ef_states, st, ef['hid'], a.boot)
    s = np.array([t.solved_samples for t in evalb])
    W = np.vstack([np.ones(len(evalb)), al.boot_matrix(len(evalb), a.boot, dt.SEED + 1)])
    av = dt.auroc_boot({kk: sc[kk] for kk in osc}, s == 0, W)
    ar = dt.auroc_boot(osc, s == 0, W)
    wr = dt.within_interval(probe, [r[2] for r in prow], [r[0] for r in prow], a.boot)
    res['refit'] = dict(between={kk: dict(refit=dt.interval(ar[kk]), refit_minus_valid_fit=dt.interval(ar[kk] - av[kk]))
                                 for kk in osc},
                        refit_prompt_minus_statement_text=dt.interval(ar['prompt'] - ar['statement_text']),
                        within_probe=dict(stats=wr, **dt.equivalence_verdict(wr)), **info)
    # (d) allocation with STE:cv as a prior
    res['alloc_ste'] = alloc_with_ste(train, tf, evalb, ef, st, ste_pred, a.boot)
    # (e) contamination, descriptive
    if test_s16 is not None:
        gd_valid_s = pass_rates(a.goedel_run, 'valid', [t.name for t in ea.load_bank(a.goedel_run, 'valid', POOL)[0]],
                                False)[0]
        res['contamination'] = contamination([t.solved_samples for t in train], k, test_s16, gd_valid_s, gd_s, a.boot)
    # run-time power rule for the within-theorem null
    res['within_power_rule'] = power_rule(evalb)
    import sklearn
    import torch
    import transformers
    res['versions'] = dict(numpy=np.__version__, sklearn=sklearn.__version__, torch=torch.__version__,
                           transformers=transformers.__version__)
    res['compute'] = compute(t0, c0)
    a.out.write_text(json.dumps(res, indent=1, default=float) + '\n')
    print(json.dumps(dict(command='analyze', dry_run=a.dry_run, compute=res['compute']), indent=1))


if __name__ == '__main__':
    sys.exit(main())
