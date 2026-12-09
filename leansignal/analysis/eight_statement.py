#!/usr/bin/env python3
"""358: does a free statement-text order already get what the hidden-state score gets?

356 measured the deployed eight-sample allocation gain (+71.41 solved of 488 at 122 checks per
bank) against a free prompt-length order: length gets +46.41 (65.0%) and the learned prompt-state
score adds +25.00 (+14.00 to +38.00). Length is the crudest free pre-generation observable. The
submission's central positive claim is that a *model-internal* read guides the allocation, so the
remaining control is a stronger free reader built from the statement itself: the Lean statement's
text, plus its length and source family, fitted on the valid split and never on a test label.

This module prices that reader at 355/356's exact unit:

  STMT   descending predicted pass rate of an L2 logistic fitted on the valid split's pass-rate
         labels (s/16). Features: the statement's unigram+bigram TF-IDF (sublinear tf, smooth
         idf, L2 rows, min_df 2), log prompt length, and source-family dummies; blocks centred
         on the training means, dense columns standardised, each block scaled to unit total
         variance (053's `prep` rule, without the encoder embedding).

Estimates, all at equal checks on the same rows as 356:

  STMT - RR      what the free statement reader buys over round-robin
  STMT - LEN     what it adds over the free length order
  RANK - STMT    what the learned hidden-state score adds over it (the open cell 356 names)
  RANK - RR      the deployed allocation gain (a reproduction)

This is a **descriptive control** on two sealed banks 355/356 already opened: no new frozen
claim, no new confirmation. Before any STMT number is written the replayed `FIRST` cells must
reproduce 356's `analysis.json` exactly and the RR/LEN/RANK contrasts must equal 356's. The
reader's never-vs-solvable AUROC on the sealed bank is reported beside the policy read as a
strength check against the published statement baselines (0.828/0.810 for length+source,
0.859/0.850 for the pinned STE reader); it is not a gate.

CPU only: saved labels, saved Lean verdicts, bank prompt text and the pinned features. No
generation, no Lean, no GPU, no API, no model call.

Commands:
  pilot                          load both splits, fit the reader, print sizes and the AUROC only
  analyse --freeze F --out A     the one read; refuses without a matching freeze
  freeze --out F                 hashes of this module, the plan, helpers, banks and the 356 read
  self-test
"""
import argparse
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
from leansignal.analysis import dissociation as ds  # noqa: E402
from leansignal.analysis import early_abort as ea  # noqa: E402
from leansignal.analysis import eight_length as el  # noqa: E402
from leansignal.analysis import sealed_ranking as sr  # noqa: E402
from leansignal.analysis import two_level as tl  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / 'experiments' / '358-eight-statement-control' / 'PLAN.md'
REFERENCE_356 = REPO / 'experiments' / '356-eight-length-control' / 'analysis.json'
CA_CACHE = tl.CA_CACHE

BANKS = el.BANKS
SPLIT = 'test'
DEPLOY = 8
POOL = 16
BUDGETS = el.BUDGETS
PRIMARY = el.PRIMARY
BOOT = el.BOOT
ORDERS = el.ORDERS
MDE_Z = el.MDE_Z
L2 = 1.0
MIN_DF = 2
POLICIES = ('RR', 'LEN', 'STMT', 'RANK')
HELPERS = el.HELPERS + ('leansignal/analysis/eight_length.py', 'leansignal/analysis/dissociation.py')
DEFINITION = (
    'STMT = descending predicted pass rate (L2 logistic, Newton, l2=1.0) of a reader fitted on the '
    'valid split only: [unigram+bigram TF-IDF of the Lean statement, min_df=2, sublinear tf, smooth '
    'idf, L2 rows; log prompt_chars; source-family dummies], blocks centred on the training means, '
    'dense columns standardised and each block scaled to unit total variance. One check per theorem, '
    'FIRST = sample id 0, B = round(b*n), 122 checks per bank at b=0.5. RR/LEN/RANK are 356\'s '
    'exact policies and draw on the same 200 seeded orders and bootstrap draws. STMT-RR, STMT-LEN, '
    'RANK-STMT and RANK-RR are the contrasts; intervals are theorem/statement-clustered paired '
    'bootstraps over the 244 unique miniF2F-test statements.')
GATE_TOL = 1e-9


def bkey(b):
    return '%g' % b


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------------------------------------------------------------- the reader

def block_prep(blocks, tr):
    """053's `prep`: centre on train, standardise dense columns, scale each block to unit variance."""
    parts = []
    for kind, x in blocks:
        mu = x[tr].mean(0)
        xc = x - mu
        if kind != 'tfidf':
            sd = xc[tr].std(0)
            xc = xc / np.where(sd > 0, sd, 1)
        tv = float((xc[tr] ** 2).sum(0).sum() / tr.sum())
        parts.append(xc / np.sqrt(tv) if tv > 0 else xc)
    return np.hstack(parts)


def statement_blocks(names, prompt_chars, prompts, tfidf):
    """The statement's free blocks: dense [log length, source dummies] then the TF-IDF rows."""
    dense = np.column_stack(
        [np.log(np.maximum(np.asarray(prompt_chars, float), 1.0))] +
        [np.array([float(ea.family(n) == f) for n in names]) for f in ea.FAMILIES])
    docs = [ds.lean_tokens(ds.statement_text(prompts[n])) for n in names]
    return [('dense', dense), ('tfidf', ds.tfidf_apply(tfidf, docs))]


def fit_reader(dev_names, dev_prompts, dev_chars, dev_rate, test_names, test_prompts, test_chars):
    """Fit the TF-IDF statement reader on the valid split; return the test theorems' pass-rate score."""
    docs = [ds.lean_tokens(ds.statement_text(dev_prompts[n])) for n in dev_names]
    tfidf = ds.tfidf_fit(docs, min_df=MIN_DF)
    n = len(dev_names)
    tr = np.r_[np.ones(n, bool), np.zeros(len(test_names), bool)]
    dev_blocks = statement_blocks(dev_names, dev_chars, dev_prompts, tfidf)
    test_blocks = statement_blocks(test_names, test_chars, test_prompts, tfidf)
    x = block_prep([(k, np.vstack([a, b])) for (k, a), (_, b) in zip(dev_blocks, test_blocks)], tr)
    rate = np.r_[dev_rate, np.zeros(len(test_names))]          # test rows: placeholders, never read
    w = ea.fit_logistic(x[tr], rate[tr], L2)
    return dict(score=ea.predict_logistic(w, x[~tr]), vocab=len(tfidf[0]), features=x.shape[1])


# ---------------------------------------------------------------- loading

def load_valid(dev):
    """Valid-split labels, prompt lengths and prompt text for one prover's development bank."""
    spec = tl.bank_spec(dev, 'valid')
    theorems, report = ea.load_bank(spec['run'], 'valid', POOL)
    names = [t.name for t in theorems]
    Y = np.zeros((len(theorems), POOL), bool)
    for i, t in enumerate(theorems):
        Y[i, [s.index for s in t.samples]] = [s.success for s in t.samples]
    bank = json.loads((Path(spec['run']) / 'bank.json').read_text())
    prompts = {t['name']: t['prompt'] for t in bank['theorems'] if t['split'] == 'valid'}
    return dict(names=names, Y=Y, s=Y.sum(1), prompt_chars=np.array([len(prompts[n]) for n in names]),
                prompts=prompts, report=report)


def load_test(bank):
    """The test side exactly as 356 loads it, plus the prompt text for the reader."""
    data = el.load_bank(bank)
    run = ca.BASE / sr.TEST_BANKS[bank]['run']
    bank_json = json.loads((run / 'bank.json').read_text())
    prompts = {t['name']: t['prompt'] for t in bank_json['theorems'] if t['split'] == SPLIT}
    return data, prompts


# ---------------------------------------------------------------- cells and gate

def cells(first, stmt_order, rr_order, len_order, rank_order, n):
    grid = {bkey(b): int(round(b * n)) for b in BUDGETS}
    out = {}
    for pol, order in (('RR', rr_order), ('LEN', len_order), ('STMT', stmt_order), ('RANK', rank_order)):
        out[pol] = {k: (tl.rr_solved_first(first, order, B) if pol == 'RR'
                        else tl.rank_solved_first(first, order, B))
                    for k, B in grid.items()}
    return dict(rr_order=rr_order, budget_checks=grid, solved=out)


def gate(bank, cell, reference):
    """Reproduce 356's RR/LEN/RANK cells for this bank at every budget."""
    ref = reference['banks'][bank]['solved']
    problems = []
    for pol in ('RR', 'LEN', 'RANK'):
        for b in BUDGETS:
            got, want = cell['solved'][pol][bkey(b)], ref[pol][bkey(b)]
            if abs(got - want) > GATE_TOL:
                problems.append('%s %s %s: %.12f, want %.12f' % (bank, pol, bkey(b), got, want))
    if problems:
        raise SystemExit('gate failed (the replay is not 356\'s):\n  ' + '\n  '.join(problems))
    return dict(bank=bank, passed=True, policies=list(('RR', 'LEN', 'RANK')),
                checks_primary=int(cell['budget_checks'][bkey(PRIMARY)]),
                tolerance=GATE_TOL)


# ---------------------------------------------------------------- bootstrap

def bootstrap(ctxs, banks, boot_reps=BOOT):
    """Statement-clustered paired bootstrap on 355/356's construction and seed."""
    union, per = ca.name_maps(ctxs, banks)
    U = len(union)
    draws = np.random.default_rng(ca.seed_int('eightboot-pooled', U)).integers(0, U, (boot_reps, U))
    vals = {pol: {bkey(b): np.zeros(boot_reps) for b in BUDGETS} for pol in POLICIES}
    for r in range(boot_reps):
        counts = np.bincount(draws[r], minlength=U)
        for bank in banks:
            m, ctx = per[bank], ctxs[bank]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % bank)
            order = np.argsort(m['pos'][:, m['idx'][rows]], axis=1, kind='stable')
            stmt = el.order_len(-ctx['stmt'][rows])          # descending predicted pass rate
            length = el.order_len(ctx['prompt_chars'][rows])
            rank = ca.rank_score_order(ctx['score'][rows])
            p = ctx['first'][rows]
            for b in BUDGETS:
                B = int(round(b * len(rows)))
                vals['RR'][bkey(b)][r] += tl.rr_solved_first(p, order, B)
                vals['LEN'][bkey(b)][r] += tl.rank_solved_first(p, length, B)
                vals['STMT'][bkey(b)][r] += tl.rank_solved_first(p, stmt, B)
                vals['RANK'][bkey(b)][r] += tl.rank_solved_first(p, rank, B)
    return dict(replicates=boot_reps, unique_statements=U, vals=vals)


def contrast(ctxs, banks, vals, a, b, budget):
    key = bkey(budget)
    point = float(sum(ctxs[n]['solved'][a][key] - ctxs[n]['solved'][b][key] for n in banks))
    draws = vals[a][key] - vals[b][key]
    return dict(point=point, low95=float(np.percentile(draws, 2.5)),
                high95=float(np.percentile(draws, 97.5)), se=float(draws.std(ddof=1)),
                mde=MDE_Z * float(draws.std(ddof=1)), draws_n=int(len(draws)))


# ---------------------------------------------------------------- one read

def analyse(freeze_path, out):
    started, cpu0 = time.monotonic(), time.process_time()
    check_freeze(Path(freeze_path))
    reference = json.loads(REFERENCE_356.read_text())
    result = dict(script='leansignal/analysis/eight_statement.py', mode='run', split=SPLIT,
                  bank_names=list(BANKS), deploy=DEPLOY, budgets=list(BUDGETS), primary=PRIMARY,
                  orders=ORDERS, boot=BOOT, policies=list(POLICIES), definition=DEFINITION,
                  reader=dict(l2=L2, min_df=MIN_DF), freeze=Path(freeze_path).name,
                  reference_356=REFERENCE_356.name)
    ctxs, gates = {}, {}
    for bank in BANKS:
        data, prompts = load_test(bank)
        dev = sr.TEST_BANKS[bank]['dev']
        valid = load_valid(dev)
        fit = fit_reader(valid['names'], valid['prompts'], valid['prompt_chars'],
                         valid['s'] / POOL, data['names'], prompts, data['prompt_chars'])
        n = data['n']
        stmt_order = el.order_len(-fit['score'])          # descending predicted pass rate
        cell = cells(data['first'], stmt_order, ca.theorem_orders(bank, n, ORDERS),
                     el.order_len(data['prompt_chars']), ca.rank_score_order(data['score']), n)
        gates[bank] = gate(bank, cell, reference)
        never = data['Y'][:, :DEPLOY].sum(1) == 0
        ctxs[bank] = dict(names=data['names'], score=data['score'], order=cell['rr_order'],
                          prompt_chars=data['prompt_chars'], stmt=fit['score'],
                          first=data['first'], solved=cell['solved'])
        result.setdefault('banks', {})[bank] = dict(
            n=n, dev_theorems=len(valid['names']), never8=int(never.sum()),
            reader=dict(vocab=fit['vocab'], features=fit['features'],
                        auroc_never=ea.auroc(fit['score'], ~never)),
            budget_checks=cell['budget_checks'], solved=cell['solved'])
    result['gate'] = gates
    pooled = bootstrap(ctxs, BANKS, boot_reps=BOOT)
    result['bootstrap'] = dict(replicates=pooled['replicates'],
                               unique_statements=pooled['unique_statements'],
                               seed_rule="sha256('eightboot-pooled', n_unique)[:63] (same as 355/356)")
    # instrument gate: RANK - RR must reproduce 356's A8-style number and its interval
    key = bkey(PRIMARY)
    a8 = contrast(ctxs, BANKS, pooled['vals'], 'RANK', 'RR', PRIMARY)
    want = reference['contrasts']['RANK_minus_RR'][key]
    instrument = dict(got=dict(point=a8['point'], low95=a8['low95'], high95=a8['high95']),
                      want=dict(point=want['point'], low95=want['low95'], high95=want['high95']))
    instrument['point_equal'] = abs(a8['point'] - want['point']) <= GATE_TOL
    instrument['interval_equal'] = (abs(a8['low95'] - want['low95']) <= 1e-6 and
                                    abs(a8['high95'] - want['high95']) <= 1e-6)
    if not instrument['point_equal']:
        raise SystemExit('gate failed: RANK - RR point %.6f != 356 %.6f'
                         % (a8['point'], want['point']))
    result['instrument_gate'] = instrument
    pairs = {'STMT_minus_RR': ('STMT', 'RR'), 'STMT_minus_LEN': ('STMT', 'LEN'),
             'RANK_minus_STMT': ('RANK', 'STMT'), 'RANK_minus_RR': ('RANK', 'RR')}
    result['contrasts'] = {name: {bkey(bud): contrast(ctxs, BANKS, pooled['vals'], a, b, bud)
                                  for bud in BUDGETS} for name, (a, b) in pairs.items()}
    result['per_bank'] = {}
    for bank in BANKS:
        pb = bootstrap({bank: ctxs[bank]}, (bank,), boot_reps=BOOT)
        result['per_bank'][bank] = {name: contrast({bank: ctxs[bank]}, (bank,), pb['vals'], a, b,
                                                   PRIMARY) for name, (a, b) in pairs.items()}
    c = result['contrasts']
    result['reading'] = dict(
        rule=('descriptive control on two already-read sealed banks: STMT is fitted on the valid split '
              'only and uses no test label; the contrast RANK - STMT is what the hidden state adds '
              'over a free statement-text reader; no new frozen claim, no new confirmation'),
        at_primary={name: dict(point=c[name][key]['point'], low95=c[name][key]['low95'],
                               high95=c[name][key]['high95'], mde=c[name][key]['mde'])
                    for name in pairs})
    result['compute'] = dict(host=os.uname().nodename,
                             wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(result, indent=2, default=float) + '\n')
    return result


# ---------------------------------------------------------------- freeze

def freeze(out):
    res = dict(script='leansignal/analysis/eight_statement.py', mode='freeze', split=SPLIT,
               banks=list(BANKS), deploy=DEPLOY, budgets=list(BUDGETS), primary=PRIMARY,
               orders=ORDERS, boot=BOOT, policies=list(POLICIES), reader=dict(l2=L2, min_df=MIN_DF),
               helpers={p: sha_file(REPO / p) for p in
                        HELPERS + ('leansignal/analysis/eight_statement.py',
                                   'experiments/358-eight-statement-control/PLAN.md')},
               reference_356=sha_file(REFERENCE_356),
               bank_manifests={b: tl.bank_manifest(b, SPLIT) for b in BANKS})
    Path(out).write_text(json.dumps(res, indent=2) + '\n')
    return res


def check_freeze(path):
    frozen = json.loads(Path(path).read_text())
    for p, want in frozen['helpers'].items():
        got = sha_file(REPO / p)
        if got != want:
            raise SystemExit('freeze mismatch: %s is %s, frozen %s' % (p, got[:12], want[:12]))
    if sha_file(REFERENCE_356) != frozen['reference_356']:
        raise SystemExit('freeze mismatch: the 356 read moved')
    for b in BANKS:
        got = tl.bank_manifest(b, SPLIT)
        if got['manifest_sha256'] != frozen['bank_manifests'][b]['manifest_sha256']:
            raise SystemExit('freeze mismatch: bank %s moved' % b)
    return frozen


# ---------------------------------------------------------------- pilot and self-test

def pilot():
    for bank in BANKS:
        data, prompts = load_test(bank)
        dev = sr.TEST_BANKS[bank]['dev']
        valid = load_valid(dev)
        fit = fit_reader(valid['names'], valid['prompts'], valid['prompt_chars'],
                         valid['s'] / POOL, data['names'], prompts, data['prompt_chars'])
        never = data['Y'][:, :DEPLOY].sum(1) == 0
        print('%s: valid %d, test %d, vocab %d, features %d, STMT AUROC never-vs-rest %.4f'
              % (bank, len(valid['names']), data['n'], fit['vocab'], fit['features'],
                 ea.auroc(fit['score'], ~never)))


def self_test():
    # block prep: train-centring, dense standardisation, unit-variance blocks
    blocks = [('dense', np.array([[0.0], [2.0], [4.0]])), ('tfidf', np.array([[1.0], [0.0], [0.0]]))]
    x = block_prep(blocks, np.array([True, True, False]))
    assert x.shape == (3, 2), x.shape
    assert abs(x[:2, 0].std() - 1.0) < 1e-9
    assert abs(float((x[:2, 1] ** 2).sum()) - 2.0) < 1e-9   # unit total variance over train
    # the statement reader's blocks: one column per family plus the log length, then TF-IDF
    tfidf = ds.tfidf_fit([['a', 'b'], ['a']], min_df=1)
    bl = statement_blocks(['n1'], [10], {'n1': '```lean4\ntheorem x : 1 = 1 := by rfl\n```'}, tfidf)
    assert bl[0][1].shape == (1, 1 + len(ea.FAMILIES)) and bl[1][1].shape[0] == 1
    # ordering: descending score means ascending -score
    stmt = np.array([0.2, 0.9, 0.5])
    assert list(el.order_len(-stmt)) == [1, 2, 0]
    print('eight_statement self-test passed')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('pilot')
    a = sub.add_parser('analyse')
    a.add_argument('--freeze', required=True)
    a.add_argument('--out', required=True)
    f = sub.add_parser('freeze')
    f.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args(argv)
    if args.cmd == 'pilot':
        return pilot()
    if args.cmd == 'analyse':
        analyse(args.freeze, args.out)
        return 0
    if args.cmd == 'freeze':
        freeze(args.out)
        return 0
    if args.cmd == 'self-test':
        return self_test()
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
