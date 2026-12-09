#!/usr/bin/env python3
"""346: do the two levels compose? Allocation by the theorem, selection by the pool.

The theorem-level prompt score orders *which* theorems get a Lean check (236/268), and
proof-text agreement inside a completed 16-sample pool picks *which* attempt to check (340).
Both are established separately on the sealed miniF2F-test banks. This module asks whether the
two levers compose: at half a check per theorem, does the pool vote add solved theorems on top of
the score's allocation, and does the allocation add on top of the vote?

Design (frozen in experiments/346-two-level-loop/PLAN.md before the sealed read):

  2 x 2 at b = 0.5 checks/theorem, sealed miniF2F-test banks of 340 (244 theorems each):
    allocation  RR    round-robin over 200 seeded theorem orders (the exchangeable baseline)
                RANK  descending prompt score (the transfer score of 268; no sealed label)
    attempt     SEQ   236's frozen per-theorem attempt permutation
                VOTE  descending mean 5-word-shingle Jaccard with the same theorem's siblings
                      (340's text5, label-free; ties by sample id; unloaded attempts last)

  primary     C = RANK+VOTE - RANK+SEQ: the pool adds on top of the allocation (pooled,
              statement-clustered 95% lower bound > 0)
  secondary   A' = RANK+VOTE - RR+VOTE (allocation adds on top of the vote)
              S = RR+VOTE - RR+SEQ (the pool alone), I = C - S (interaction), T = RANK+VOTE - RR+SEQ

Every budget is at most one check per theorem, so a policy's solved count at budget B is the pass
of its chosen attempt over the first B theorems in the policy's order. The pool is treated as a
sunk cost (the currency is Lean checks, as in 236/268); the generation price of the pool is
341's, not this record's.

Commands:
  pilot --split valid|test                 plumbing: bank sizes, loaded attempts, pool coverage
  build-orders --split valid|test --out O  label-free text5 order per theorem (reads gen + verifier
                                           code hashes only; no pass flag is read)
  analyse --split valid|test --freeze F --orders O --out A   one read; refuses without the freeze
  freeze --split test --orders O --out F   hashes of this module, the plan, helpers, banks and orders
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, API, generation or model call.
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

from leansignal.analysis import attempt_consensus as ac  # noqa: E402
from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import early_abort as ea  # noqa: E402
from leansignal.analysis import sealed_ranking as sr  # noqa: E402
from leansignal.harness.rollouts import full_code, read_jsonl  # noqa: E402

BASE = ca.BASE
POOL = 16
BUDGETS = (0.1, 0.25, 0.5, 0.75, 1.0)
PRIMARY = 0.5
ORDERS = ca.ORDERS
BOOT = ca.BOOT
MIN_GAIN = ca.MIN_GAIN
MDE_Z = ca.MDE_Z
TEST_BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test')
VALID_BANKS = ('goedel-minif2f', 'deepseek-minif2f')
VARIANTS = ('SEQ', 'VOTE')
REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / 'experiments' / '346-two-level-loop' / 'PLAN.md'
DEFINITION = (
    'At budget B = round(b * n) the policy checks the first B theorems of its order once, using its '
    'chosen attempt; solved(B) counts theorems that pass. C = RANK+VOTE - RANK+SEQ, '
    "A' = RANK+VOTE - RR+VOTE, S = RR+VOTE - RR+SEQ; the interval is a theorem/statement-clustered "
    'paired bootstrap over the unique miniF2F-test statements.')


def bkey(b):
    return '%g' % b


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


# ---------------------------------------------------------------- banks and labels

def bank_spec(bank, split):
    """Run dir, family and (for the sealed split) the 268 test config of one bank."""
    if split == 'test':
        cfg = sr.TEST_BANKS[bank]
        return dict(run=Path(BASE) / cfg['run'], split='test', family=cfg['family'], cfg=cfg)
    cfg = ca.BANKS[bank]
    return dict(run=Path(BASE) / cfg['run'], split='valid', family=None, cfg=cfg)


def load_labels(bank, split):
    """Outcome matrix by sample id: Y[i, j] is attempt j of theorem i passing.

    The sealed split is opened only through `sealed_ok`; every record that reads it must be frozen.
    """
    spec = bank_spec(bank, split)
    theorems, report = ea.load_bank(spec['run'], split, POOL, sealed_ok=(split == 'test'),
                                    family=spec['family'])
    names = [t.name for t in theorems]
    Y = np.zeros((len(theorems), POOL), bool)
    loaded = np.zeros((len(theorems), POOL), bool)
    for i, t in enumerate(theorems):
        idx = [s.index for s in t.samples]
        if sorted(idx) != list(range(POOL)):
            raise SystemExit('theorem %s does not carry samples 0..%d' % (t.name, POOL - 1))
        Y[i, idx] = [s.success for s in t.samples]
        loaded[i, idx] = True
    return dict(bank=bank, split=split, names=names, Y=Y, loaded=loaded, report=report,
                n=len(names), s=Y.sum(1))


def read_codes(bank, split):
    """Restored attempt code per theorem and sample id, hash-checked against the verifier row."""
    spec = bank_spec(bank, split)
    run = spec['run']
    bank_json = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict = {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    codes, mismatched = {}, 0
    for gen_path in sorted((run / 'gen' / split).glob('*.jsonl')):
        name = gen_path.stem
        if name not in bank_json:
            raise SystemExit('gen file without a bank row: %s' % name)
        if bank_json[name]['split'] != split:
            raise SystemExit('refusing a non-%s theorem: %s' % (split, name))
        per = {}
        for g in read_jsonl(gen_path):
            if g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(bank_json[name]['lean4_code'], g['text'])
            if code is None:
                continue
            v = verdict.get((name, str(g['sample'])))
            if v is None:
                raise SystemExit('no verifier row for %s/%s' % (name, g['sample']))
            if v.get('code_sha256') != sha_text(code):
                mismatched += 1
                continue
            per[int(g['sample'])] = code
        codes[name] = per
    if mismatched:
        raise SystemExit('%d attempts do not hash to the verifier row' % mismatched)
    return codes


def build_orders(bank, split):
    """Label-free text5 order per theorem: descending mean Jaccard with the loaded siblings.

    Reads the generations and the verifier code hashes only; the pass flag is never touched, so
    this command can run before the freeze and before any outcome is joined.
    """
    codes = read_codes(bank, split)
    bank_json = {t['name']: t for t in json.loads(
        (bank_spec(bank, split)['run'] / 'bank.json').read_text())['theorems']}
    names = [t['name'] for t in bank_json.values() if t['split'] == split]
    names = sorted(names)
    out, counts = {}, dict(loaded_attempts=0, theorems=0, with_two=0)
    for name in names:
        per = codes.get(name, {})
        counts['theorems'] += 1
        counts['loaded_attempts'] += len(per)
        S = np.full(POOL, -1.0)
        if len(per) >= 2:
            sh = {s: ac.shingles(code) for s, code in per.items()}
            for a in per:
                peers = [b for b in per if b != a]
                S[a] = float(np.mean([jaccard(sh[a], sh[b]) for b in peers]))
            counts['with_two'] += 1
        order = np.argsort(-S, kind='stable')          # ties by sample id; unloaded (-1) last
        out[name] = [int(x) for x in order]
    return out, counts


def vote_score_matrix(orders):
    """The inverse of the order: rank position per sample (0 = most agreeing)."""
    n = len(orders)
    pos = np.zeros((n, POOL), int)
    for i, order in enumerate(orders):
        pos[i, np.asarray(order, int)] = np.arange(POOL)
    return pos


# ---------------------------------------------------------------- replay

def first_pass(Y, order):
    """(n,) pass of the attempt each policy would check first under `order` (n, POOL)."""
    return Y[np.arange(Y.shape[0]), order[:, 0]]


def rr_solved_first(p, orders, budget):
    """Averaged over seeded orders: the pass count over the first `budget` theorems."""
    return float(p[orders[:, :budget]].sum(1).mean())


def rank_solved_first(p, rank_order, budget):
    return float(p[rank_order[:budget]].sum())


def replay(labels, score, vote_orders, seq_orders):
    """The 2x2 at every budget for one bank. `vote_orders`/`seq_orders` are (n, POOL) int arrays."""
    n, Y = labels['n'], labels['Y']
    solvable = Y.sum(1) > 0
    theorem_orders = ca.theorem_orders(labels['bank'], n, ORDERS)
    rank_order = ca.rank_score_order(score)
    grid = [int(round(b * n)) for b in BUDGETS]
    solved = {v: {p: {} for p in ('RR', 'RANK')} for v in VARIANTS}
    flags = {}
    for v, order in (('SEQ', seq_orders), ('VOTE', vote_orders)):
        p = first_pass(Y, order)
        flags[v] = p
        for b, B in zip(BUDGETS, grid):
            solved[v]['RR'][bkey(b)] = rr_solved_first(p, theorem_orders, B)
            solved[v]['RANK'][bkey(b)] = rank_solved_first(p, rank_order, B)
    perfect = {bkey(b): float(min(B, int(solvable.sum()))) for b, B in zip(BUDGETS, grid)}
    per_bank = dict(
        bank=labels['bank'], split=labels['split'], n=n, s_max=int(solvable.sum()),
        never=int((Y.sum(1) == 0).sum()), always=int((Y.sum(1) == POOL).sum()),
        mixed=int(((Y.sum(1) > 0) & (Y.sum(1) < POOL)).sum()),
        budget_checks={bkey(b): int(round(b * n)) for b in BUDGETS},
        solved=solved, perfect=perfect,
        drop_report=dict(incomplete=len(labels['report']['incomplete_excluded']),
                         verdict_kinds=labels['report']['verdict_kinds']))
    ctx = dict(bank=labels['bank'], names=labels['names'], Y=Y, n=n, score=np.asarray(score, float),
               order=theorem_orders, rank_order=rank_order, flags=flags,
               orders={v: np.asarray(o, int) for v, o in (('SEQ', seq_orders), ('VOTE', vote_orders))},
               result=per_bank)
    return ctx


# ---------------------------------------------------------------- pooled bootstrap

def bootstrap_pooled(ctxs, banks, boot_reps=BOOT):
    """Statement-clustered paired bootstrap for the 2x2; one shared draw of the unique statements.

    The two miniF2F-test banks share all 244 statement names; resampling them independently would
    shrink the pooled interval. At most one check per theorem, so a replicate's solved count is the
    pass count over the first B rows of the policy's order (the fast form of `rr_solved`)."""
    union, per = ca.name_maps(ctxs, banks)
    U = len(union)
    draws = np.random.default_rng(ca.seed_int('checkboot-pooled', U)).integers(0, U, (boot_reps, U))
    vals = {(v, p): {bkey(b): np.zeros(boot_reps) for b in BUDGETS}
            for v in VARIANTS for p in ('RR', 'RANK')}
    for r in range(boot_reps):
        counts = np.bincount(draws[r], minlength=U)
        for bank in banks:
            m, ctx = per[bank], ctxs[bank]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % bank)
            order = np.argsort(m['pos'][:, m['idx'][rows]], axis=1, kind='stable')
            rank = ca.rank_score_order(ctx['score'][rows])
            Bs = {bkey(b): int(round(b * len(rows))) for b in BUDGETS}
            for v in VARIANTS:
                p = ctx['flags'][v][rows]
                for b in BUDGETS:
                    B = Bs[bkey(b)]
                    vals[(v, 'RR')][bkey(b)][r] += rr_solved_first(p, order, B)
                    vals[(v, 'RANK')][bkey(b)][r] += rank_solved_first(p, rank, B)
    summ = {}
    for v in VARIANTS:
        for pol in ('RR', 'RANK'):
            summ['%s+%s' % (v, pol)] = {}
            for b in BUDGETS:
                d = vals[(v, pol)][bkey(b)]
                summ['%s+%s' % (v, pol)][bkey(b)] = dict(
                    mean=float(d.mean()), sd=float(d.std(ddof=1)),
                    low95=float(np.percentile(d, 2.5)), high95=float(np.percentile(d, 97.5)))
    return dict(replicates=boot_reps, unique_statements=U,
                seed_rule="sha256('checkboot-pooled', n_unique)[:63]",
                summaries=summ, vals=vals)


def contrast(ctxs, banks, vals, a, b, budget):
    """Pooled paired contrast of two (variant, policy) cells at one budget."""
    key = bkey(budget)
    point = float(sum(ctxs[n]['result']['solved'][a[0]][a[1]][key] -
                      ctxs[n]['result']['solved'][b[0]][b[1]][key] for n in banks))
    draws = vals[a][key] - vals[b][key]
    return dict(point=point, low95=float(np.percentile(draws, 2.5)),
                high95=float(np.percentile(draws, 97.5)),
                se=float(draws.std(ddof=1)), mde=MDE_Z * float(draws.std(ddof=1)),
                draws_n=int(len(draws)))


# ---------------------------------------------------------------- one read

def prepare_bank(bank, split, orders_path, score_mode):
    labels = load_labels(bank, split)
    raw = json.loads(Path(orders_path).read_text())[bank]
    names = labels['names']
    if sorted(raw) != sorted(names):
        raise SystemExit('orders file does not cover exactly the %s theorems of %s' % (split, bank))
    vote_orders = np.stack([np.asarray(raw[nm], int) for nm in names])
    if vote_orders.shape != (labels['n'], POOL):
        raise SystemExit('orders file has the wrong shape for %s' % bank)
    for i in range(labels['n']):
        if sorted(vote_orders[i].tolist()) != list(range(POOL)):
            raise SystemExit('orders row is not a permutation: %s/%s' % (bank, names[i]))
    seq_orders = np.stack([ca.attempt_permutation(bank, nm, 0) for nm in names])
    if split == 'test':
        test = dict(name=bank, cfg=sr.TEST_BANKS[bank], names=names, s=labels['s'])
        feats = sr.test_features(test, cache=CA_CACHE)
        if score_mode == 'transfer':
            score = sr.transfer_score(test, feats, sr.TEST_BANKS[bank]['dev'], cache=CA_CACHE)
        else:
            score = sr.within_score(test, feats)
    else:
        if score_mode != 'within':
            raise SystemExit('a valid bank has no transfer score')
        prep = ca.prepare(bank, cache=CA_CACHE)
        if list(prep['data']['names']) != names:
            raise SystemExit('valid-label order differs from the orders file for %s' % bank)
        score = prep['oof']
    return labels, np.asarray(score, float), vote_orders, seq_orders


def analyse(banks, split, orders_path, score_mode='transfer', boot_reps=BOOT, out=None):
    started, cpu0 = time.monotonic(), time.process_time()
    result = dict(script='leansignal/analysis/two_level.py', mode='run', split=split,
                  bank_names=list(banks), budgets=list(BUDGETS), primary=PRIMARY, orders=ORDERS,
                  boot=boot_reps, variants=list(VARIANTS), score_mode=score_mode,
                  definition=DEFINITION, orders_file=Path(orders_path).name,
                  orders_sha256=sha_file(orders_path))
    ctxs = {}
    for bank in banks:
        labels, score, vote_orders, seq_orders = prepare_bank(bank, split, orders_path, score_mode)
        ctxs[bank] = replay(labels, score, vote_orders, seq_orders)
        result.setdefault('banks', {})[bank] = ctxs[bank]['result']
    pooled = bootstrap_pooled(ctxs, banks, boot_reps=boot_reps)
    result['unique_statements'] = pooled['unique_statements']
    result['bootstrap'] = dict(replicates=pooled['replicates'], seed_rule=pooled['seed_rule'],
                               summaries=pooled['summaries'])
    cells = {
        'C_selection_on_allocation': (('VOTE', 'RANK'), ('SEQ', 'RANK')),
        'Aprime_allocation_on_selection': (('VOTE', 'RANK'), ('VOTE', 'RR')),
        'S_selection_alone': (('VOTE', 'RR'), ('SEQ', 'RR')),
        'A_allocation_alone': (('SEQ', 'RANK'), ('SEQ', 'RR')),
        'T_total': (('VOTE', 'RANK'), ('SEQ', 'RR')),
    }
    result['contrasts'] = {}
    for name, (a, b) in cells.items():
        result['contrasts'][name] = {
            bkey(bud): contrast(ctxs, banks, pooled['vals'], a, b, bud) for bud in BUDGETS}
    C = result['contrasts']['C_selection_on_allocation'][bkey(PRIMARY)]
    A = result['contrasts']['Aprime_allocation_on_selection'][bkey(PRIMARY)]
    S = result['contrasts']['S_selection_alone'][bkey(PRIMARY)]
    I = dict(point=C['point'] - S['point'],
             low95=float(np.percentile(
                 pooled['vals'][('VOTE', 'RANK')][bkey(PRIMARY)]
                 - pooled['vals'][('SEQ', 'RANK')][bkey(PRIMARY)]
                 - pooled['vals'][('VOTE', 'RR')][bkey(PRIMARY)]
                 + pooled['vals'][('SEQ', 'RR')][bkey(PRIMARY)], 2.5)),
             high95=float(np.percentile(
                 pooled['vals'][('VOTE', 'RANK')][bkey(PRIMARY)]
                 - pooled['vals'][('SEQ', 'RANK')][bkey(PRIMARY)]
                 - pooled['vals'][('VOTE', 'RR')][bkey(PRIMARY)]
                 + pooled['vals'][('SEQ', 'RR')][bkey(PRIMARY)], 97.5)))
    result['interaction'] = I
    composes = C['low95'] > 0 and A['low95'] > 0
    partial = (C['low95'] > 0) != (A['low95'] > 0)
    result['decision'] = dict(
        rule=('COMPOSES iff C low95 > 0 and A-prime low95 > 0; PARTIAL iff exactly one; '
              'NOT DETECTED otherwise; a null keeps its MDE and closes nothing'),
        composes=bool(composes), partial=bool(partial),
        verdict=('COMPOSES' if composes else 'PARTIAL' if partial else 'NOT DETECTED'))
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(result, indent=2, default=float) + '\n')
    return result


# ---------------------------------------------------------------- freeze

HELPER_MODULES = (
    'leansignal/analysis/two_level.py',
    'experiments/346-two-level-loop/PLAN.md',
    'leansignal/analysis/check_allocation.py',
    'leansignal/analysis/sealed_ranking.py',
    'leansignal/analysis/early_abort.py',
    'leansignal/analysis/attempt_consensus.py',
)


def bank_manifest(bank, split):
    """Hash every sealed input without reading a verdict (bank, protocol, gen, verify)."""
    run = bank_spec(bank, split)['run']
    paths = [run / 'bank.json', run / 'protocol.json']
    paths += sorted((run / 'gen' / split).glob('*.jsonl'))
    paths += sorted((run / 'verify' / split).glob('*.jsonl'))
    rows = ['%s %s' % (p.relative_to(run), sha_file(p)) for p in paths]
    return dict(bank=bank, split=split, files=len(rows),
                manifest_sha256=hashlib.sha256('\n'.join(rows).encode()).hexdigest())


def freeze(banks, split, orders_path, out):
    res = dict(script='leansignal/analysis/two_level.py', mode='freeze', split=split,
               primary=PRIMARY, budgets=list(BUDGETS), orders=ORDERS, boot=BOOT,
               score_mode='transfer', definition=DEFINITION,
               hashes={p: sha_file(REPO / p) for p in HELPER_MODULES},
               orders_file=dict(file=Path(orders_path).name, sha256=sha_file(orders_path)),
               banks={b: bank_manifest(b, split) for b in banks})
    Path(out).write_text(json.dumps(res, indent=2) + '\n')
    return res


def check_freeze(path, banks, split, orders_path):
    frozen = json.loads(Path(path).read_text())
    if frozen.get('split') != split:
        raise SystemExit('freeze split does not match')
    if frozen['orders_file']['sha256'] != sha_file(orders_path):
        raise SystemExit('orders file does not match the freeze')
    for p, h in frozen['hashes'].items():
        if sha_file(REPO / p) != h:
            raise SystemExit('frozen file changed: %s' % p)
    for b in banks:
        man = bank_manifest(b, split)
        f = frozen['banks'][b]
        if man['manifest_sha256'] != f['manifest_sha256']:
            raise SystemExit('bank input manifest changed: %s' % b)
    return dict(ok=1, banks=len(banks), files=len(frozen['hashes']))


# ---------------------------------------------------------------- self-test

def self_test():
    """Hand-computable checks of the order, the first-round formula, and a label-flip probe."""
    # vote order: ties by sample id, unloaded attempts last
    orders = {0: [3, 1, 2, 0] + list(range(4, 16)),
              1: list(range(16))}
    pos = vote_score_matrix([orders[0], orders[1]])
    assert pos[0, 3] == 0 and pos[0, 1] == 1 and pos[0, 0] == 3
    assert pos[1, 0] == 0
    # first-round formula on a hand-computable set
    Y = np.zeros((4, POOL), bool)
    Y[0, 0] = True                       # theorem 0 passes on sample 0
    Y[1, 1] = True                       # theorem 1 passes on sample 1 only
    Y[2, 0] = True                       # theorem 2 always? no: one pass
    Y[2, 1] = True
    seq = np.stack([ca.attempt_permutation('t', 'th%d' % i) for i in range(4)])
    # force a known attempt order: theorem 0 sample 0 first, theorem 1 sample 1 first,
    # theorem 2 sample 2 first (fails), theorem 3 sample 0 first (fails)
    seq = np.stack([np.array([0] + [j for j in range(POOL) if j != 0]) for _ in range(4)])
    seq[1] = np.array([1, 0] + list(range(2, POOL)))
    seq[2] = np.array([2, 0, 1] + list(range(3, POOL)))
    seq[3] = np.array([0, 1] + list(range(2, POOL)))
    p = first_pass(Y, seq)
    assert p.tolist() == [True, True, False, False]
    R = np.stack([np.array([0, 1, 2, 3]), np.array([3, 2, 1, 0])])
    assert rr_solved_first(p, R, 2) == 1.0          # order 0: theorems 0,1 -> 2; order 1: 3,2 -> 0
    # order 0 gives 2, order 1 gives 0 -> mean 1.0
    rank = np.array([0, 1, 2, 3])
    assert rank_solved_first(p, rank, 2) == 2.0
    assert rank_solved_first(p, rank, 4) == 2.0
    # a pass/flip probe: flipping theorem 1's only pass moves the rank count by one
    Y2 = Y.copy()
    Y2[1] = False
    assert first_pass(Y2, seq).tolist() == [True, False, False, False]
    # the vote order derived from a J matrix picks the most agreeing attempt
    J = np.full((1, POOL, POOL), np.nan)
    J[0, 0, 1] = 0.9
    J[0, 2, 1] = 0.1
    S = np.full((1, POOL), -1.0)
    S[0, 0] = J[0, 0, 1]
    S[0, 2] = J[0, 2, 1]
    assert int(np.argsort(-S, kind='stable')[0, 0]) == 0
    print('two_level self-test passed')


# ---------------------------------------------------------------- commands

CA_CACHE = Path('work/two-level/cache')  # warmed by copying 268's feature npz files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('self-test')
    p.set_defaults(func=lambda a: self_test())
    p = sub.add_parser('pilot')
    p.add_argument('--split', default='valid', choices=('valid', 'test'))
    p.add_argument('--banks', default=','.join(VALID_BANKS))
    p.set_defaults(func=cmd_pilot)
    p = sub.add_parser('build-orders')
    p.add_argument('--split', default='valid', choices=('valid', 'test'))
    p.add_argument('--banks', default=','.join(VALID_BANKS))
    p.add_argument('--out', required=True)
    p.set_defaults(func=cmd_build_orders)
    p = sub.add_parser('analyse')
    p.add_argument('--split', default='test', choices=('valid', 'test'))
    p.add_argument('--banks', default=','.join(TEST_BANKS))
    p.add_argument('--score-mode', default='transfer', choices=('transfer', 'within'))
    p.add_argument('--freeze', default=None)
    p.add_argument('--orders', required=True)
    p.add_argument('--boot', type=int, default=BOOT)
    p.add_argument('--out', required=True)
    p.set_defaults(func=cmd_analyse)
    p = sub.add_parser('freeze')
    p.add_argument('--split', default='test', choices=('valid', 'test'))
    p.add_argument('--banks', default=','.join(TEST_BANKS))
    p.add_argument('--orders', required=True)
    p.add_argument('--out', required=True)
    p.set_defaults(func=cmd_freeze)
    args = ap.parse_args(argv)
    return args.func(args)


def cmd_pilot(args):
    banks = [b for b in args.banks.split(',') if b]
    CA_CACHE.mkdir(parents=True, exist_ok=True)
    out = {}
    for bank in banks:
        spec = bank_spec(bank, args.split)
        orders, counts = build_orders(bank, args.split)
        n = len(orders)
        row = dict(n=n, counts=counts)
        if args.split == 'valid':
            labels = load_labels(bank, args.split)
            row.update(s_max=int((labels['s'] > 0).sum()), never=int((labels['s'] == 0).sum()),
                       always=int((labels['s'] == POOL).sum()),
                       mixed=int(((labels['s'] > 0) & (labels['s'] < POOL)).sum()))
        out[bank] = row
    print(json.dumps(out, indent=2))
    return 0


def cmd_build_orders(args):
    banks = [b for b in args.banks.split(',') if b]
    out = {}
    for bank in banks:
        out[bank], counts = build_orders(bank, args.split)
        print('%s: %d theorems, %d loaded attempts' % (bank, counts['theorems'],
                                                       counts['loaded_attempts']))
    Path(args.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    return 0


def cmd_analyse(args):
    banks = [b for b in args.banks.split(',') if b]
    if args.split == 'test':
        if not args.freeze:
            raise SystemExit('the sealed read requires --freeze')
        check_freeze(args.freeze, banks, args.split, args.orders)
    res = analyse(banks, args.split, args.orders, score_mode=args.score_mode,
                  boot_reps=args.boot, out=args.out)
    print(json.dumps({k: res[k] for k in ('decision', 'contrasts', 'interaction')}, indent=2))
    return 0


def cmd_freeze(args):
    banks = [b for b in args.banks.split(',') if b]
    res = freeze(banks, args.split, args.orders, args.out)
    print(json.dumps({b: res['banks'][b]['manifest_sha256'] for b in banks}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
