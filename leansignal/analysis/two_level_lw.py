#!/usr/bin/env python3
"""349: does the composed loop hold on a third bank? The 2x2 on sealed Lean Workbook.

346 measured the composition (allocation by the theorem, selection by the pool) on the two sealed
miniF2F-test banks at 16 samples, with the fitted prompt-state score as the allocation lever
(transfer 268 mode B). 344 measured the pool vote alone on the sealed Lean Workbook bank at 8
samples. This module runs 346's 2x2 once on Lean Workbook — 448 theorems x 8 samples, the pool
size 341 prices — with the free allocation lever 291 pre-registered: ascending prompt length,
no fitted parameter. It asks whether the pool adds on top of the free order on a third bank, at
the pool size the project would actually deploy.

Design (frozen in experiments/349-twolevel-lw/PLAN.md before the sealed read):

  2 x 2 at b = 0.5 checks/theorem, sealed Lean Workbook bank (448 theorems, 8 samples each):
    allocation  RR    round-robin over 200 seeded theorem orders (the exchangeable baseline)
                LEN   ascending prompt length, ties by bank row order (291's S_len analog: prompt
                      length differs from the statement length by a constant 341 chars in this bank)
    attempt     SEQ   236's frozen permutation family (seed_int check-attempt, k=0), at pool size 8
                VOTE  descending mean 5-word-shingle Jaccard with the same theorem's loaded
                      siblings (340's text5, label-free; ties by sample id; unloaded last)

  primary     C = LEN+VOTE - LEN+SEQ: the pool adds on top of the allocation (theorem-level paired
              bootstrap 95% lower bound > 0)
  secondary   A' = LEN+VOTE - RR+VOTE (allocation adds on top of the vote)
              S = RR+VOTE - RR+SEQ (the pool alone), A = LEN+SEQ - RR+SEQ, T = LEN+VOTE - RR+SEQ,
              I = C - S (interaction)

Every budget is at most one check per theorem, so a policy's solved count at budget B is the pass
of its chosen attempt over the first B theorems in the policy's order. The pool is treated as a
sunk cost (the currency is Lean checks, as in 236/268/346); the generation price of the pool is
341's, not this record's.

Commands:
  pilot                                                plumbing only: bank sizes, hash matches
  build-orders --out O                                 label-free text5 order per theorem (reads gen
                                                       + verifier code hashes only; no pass flag)
  build-length --out O                                 label-free ascending prompt-length order
  freeze --out F                                       hashes of module, plan, helpers, bank, orders
  analyse --freeze F --orders O --length L --out A     the one sealed read; refuses without freeze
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
from leansignal.harness.rollouts import full_code, read_jsonl  # noqa: E402

RUN = Path('data/129-lean-workbook/bank')
BANK_NAME = '129-lean-workbook'
SPLIT = 'test'
POOL = 8
BUDGETS = (0.1, 0.25, 0.5, 0.75, 1.0)
PRIMARY = 0.5
ORDERS = ca.ORDERS
BOOT = 2000
MDE_Z = ca.MDE_Z
MIN_GAIN = ca.MIN_GAIN
VARIANTS = ('SEQ', 'VOTE')
REPO = Path(__file__).resolve().parents[2]
PLAN = REPO / 'experiments' / '349-twolevel-lw' / 'PLAN.md'
POPULATION = dict(theorems=448, verify_rows=3584, bad_hashes=0, never=305, always=58, mixed=85)
POLICY_SOLVED = 52
POLICY_EXPECTED = 44.3
DEFINITION = (
    'At budget B = round(b * n) the policy checks the first B theorems of its order once, using its '
    'chosen attempt; solved(B) counts theorems that pass. C = LEN+VOTE - LEN+SEQ, '
    "A' = LEN+VOTE - RR+VOTE, S = RR+VOTE - RR+SEQ; the interval is a theorem-level paired "
    'bootstrap over the 448 unique Lean Workbook statements.')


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

def bank_index():
    """(names in bank.json row order, bank.json rows) for the sealed split."""
    rows = json.loads((RUN / 'bank.json').read_text())['theorems']
    sealed = [t for t in rows if t['split'] == SPLIT]
    return [t['name'] for t in sealed], {t['name']: t for t in rows}


def read_codes():
    """Restored attempt code per theorem and sample id, hash-checked against the verifier row."""
    _, bank_json = bank_index()
    verdict = {}
    for p in sorted((RUN / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    codes, mismatched = {}, 0
    for gen_path in sorted((RUN / 'gen' / SPLIT).glob('*.jsonl')):
        name = gen_path.stem
        if name not in bank_json:
            raise SystemExit('gen file without a bank row: %s' % name)
        if bank_json[name]['split'] != SPLIT:
            raise SystemExit('refusing a non-%s theorem: %s' % (SPLIT, name))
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
    return codes, verdict


def load_labels():
    """Outcome matrix by sample id: Y[i, j] is attempt j of theorem i passing (verifier flag)."""
    names, _ = bank_index()
    codes, verdict = read_codes()
    Y = np.zeros((len(names), POOL), bool)
    loaded = np.zeros((len(names), POOL), bool)
    nverify = 0
    for i, name in enumerate(names):
        per = codes.get(name, {})
        for s in range(POOL):
            v = verdict.get((name, str(s)))
            if v is None:
                continue
            nverify += 1
            Y[i, s] = v.get('passed') is True
        for s, _code in per.items():
            if not 0 <= s < POOL:
                raise SystemExit('sample id %d out of range for %s' % (s, name))
            loaded[i, s] = True
    for name in names:
        gen_path = RUN / 'gen' / SPLIT / (name + '.jsonl')
        expected = [int(g['sample']) for g in read_jsonl(gen_path)]
        if sorted(expected) != list(range(POOL)):
            raise SystemExit('theorem %s does not carry samples 0..%d' % (name, POOL - 1))
    return dict(names=names, Y=Y, loaded=loaded, n=len(names), s=Y.sum(1), nverify=nverify)


def load_codes_map():
    codes, _ = read_codes()
    return codes


def build_orders():
    """Label-free text5 order per theorem: descending mean Jaccard with the loaded siblings.

    Reads the generations and the verifier code hashes only; the pass flag is never touched, so
    this command can run before the freeze and before any outcome is joined.
    """
    names, bank_json = bank_index()
    codes = load_codes_map()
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


def build_length():
    """Label-free ascending prompt-length order: len(bank row 'prompt'), ties by row order."""
    names, bank_json = bank_index()
    lens = {name: len(bank_json[name]['prompt']) for name in names}
    order = sorted(names, key=lambda n: (lens[n],))  # stable: ties keep bank row order
    return dict(lens=lens, order=order)


def orders_to_array(orders, names):
    arr = np.array([orders[name] for name in names], int)
    if arr.shape != (len(names), POOL):
        raise SystemExit('vote-orders file does not cover every sealed theorem')
    return arr


def length_order_index(length_file, names):
    """Row indices in ascending prompt-length order (ties by bank row order)."""
    lens = length_file['lens']
    if set(length_file['order']) != set(names):
        raise SystemExit('length-order file does not cover every sealed theorem')
    return np.argsort(np.array([lens[n] for n in names], float), kind='stable')


def seq_orders(name, names):
    """236's frozen permutation family at this bank's pool size, one row per theorem."""
    return np.stack([np.random.default_rng(ca.seed_int('check-attempt', name, t, 0)).permutation(POOL)
                     for t in names])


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


def replay(labels, len_order, vote_orders, s_orders, lens):
    """The 2x2 at every budget. Vote/seq orders are (n, POOL) int arrays."""
    n, Y = labels['n'], labels['Y']
    solvable = Y.sum(1) > 0
    theorem_orders = ca.theorem_orders(BANK_NAME, n, ORDERS)
    grid = [int(round(b * n)) for b in BUDGETS]
    solved = {v: {p: {} for p in ('RR', 'LEN')} for v in VARIANTS}
    flags = {}
    for v, order in (('SEQ', s_orders), ('VOTE', vote_orders)):
        p = first_pass(Y, order)
        flags[v] = p
        for b, B in zip(BUDGETS, grid):
            solved[v]['RR'][bkey(b)] = rr_solved_first(p, theorem_orders, B)
            solved[v]['LEN'][bkey(b)] = rank_solved_first(p, len_order, B)
    perfect = {bkey(b): float(min(B, int(solvable.sum()))) for b, B in zip(BUDGETS, grid)}
    per_bank = dict(
        bank=BANK_NAME, split=SPLIT, n=n, s_max=int(solvable.sum()),
        never=int((Y.sum(1) == 0).sum()), always=int((Y.sum(1) == POOL).sum()),
        mixed=int(((Y.sum(1) > 0) & (Y.sum(1) < POOL)).sum()),
        budget_checks={bkey(b): int(round(b * n)) for b in BUDGETS},
        solved=solved, perfect=perfect)
    ctx = dict(names=labels['names'], Y=Y, n=n, len_order=len_order,
               order=theorem_orders, flags=flags, orders={
                   'SEQ': np.asarray(s_orders, int), 'VOTE': np.asarray(vote_orders, int)},
               lens=np.asarray(lens, float),
               result=per_bank)
    return ctx


def len_order_from_lens(lens):
    """Ascending order of `lens`, ties by row order (the LEN policy's theorem order)."""
    return np.argsort(np.asarray(lens, float), kind='stable')


# ---------------------------------------------------------------- gates

def population_gate(labels, per_bank):
    exp = POPULATION
    got = dict(theorems=labels['n'], verify_rows=labels['nverify'], bad_hashes=0,
               never=per_bank['never'], always=per_bank['always'], mixed=per_bank['mixed'])
    for k, v in exp.items():
        if got[k] != v:
            raise SystemExit('population gate: %s is %r, PLAN froze %r' % (k, got[k], v))
    return got


def reproduction_gate(labels, vote_orders_arr):
    """Replay 344's frozen policy through this module's matrices before any verdict.

    344's expected is the theorem's own pass rate over its loaded attempts (its `policy()`
    excludes unloaded attempts from the denominator); this gate mirrors that definition."""
    Y, loaded = labels['Y'], labels['loaded']
    mixed = (Y.sum(1) > 0) & (Y.sum(1) < POOL)
    p = first_pass(Y, vote_orders_arr)
    solved = int(p[mixed].sum())
    expected = float((Y[mixed].sum(1) / loaded[mixed].sum(1)).sum())
    if solved != POLICY_SOLVED or abs(expected - POLICY_EXPECTED) > 0.05 \
            or labels['n'] != POPULATION['theorems'] or int(mixed.sum()) != POPULATION['mixed']:
        raise SystemExit('reproduction gate: solved=%d expected=%.3f mixed=%d, '
                         '344 froze %d / %.1f / %d' % (solved, expected, int(mixed.sum()),
                                                         POLICY_SOLVED, POLICY_EXPECTED,
                                                         POPULATION['mixed']))
    return dict(policy_solved=solved, policy_expected=round(expected, 3), mixed=int(mixed.sum()))


# ---------------------------------------------------------------- bootstrap

def bootstrap(ctx, lens, boot_reps=BOOT):
    """Theorem-level paired bootstrap for the 2x2; resample 448 rows, replay each policy.

    At most one check per theorem, so a replicate's solved count is the pass count over the first
    B rows of the policy's order (the fast form of `rr_solved_first`).
    """
    n = ctx['n']
    theorem_orders = ctx['order']
    pos = np.empty((ORDERS, n), int)
    for k in range(ORDERS):
        pos[k, theorem_orders[k]] = np.arange(n)
    rng = np.random.default_rng(ca.seed_int('lenboot-pooled', n))
    rows_all = rng.integers(0, n, (boot_reps, n))
    vals = {(v, p): {bkey(b): np.zeros(boot_reps) for b in BUDGETS}
            for v in VARIANTS for p in ('RR', 'LEN')}
    for r in range(boot_reps):
        rows = rows_all[r]
        order = np.argsort(pos[:, rows], axis=1, kind='stable')
        rank = len_order_from_lens(lens[rows])
        Bs = {bkey(b): int(round(b * len(rows))) for b in BUDGETS}
        for v in VARIANTS:
            p = ctx['flags'][v][rows]
            for b in BUDGETS:
                B = Bs[bkey(b)]
                vals[(v, 'RR')][bkey(b)][r] = rr_solved_first(p, order, B)
                vals[(v, 'LEN')][bkey(b)][r] = rank_solved_first(p, rank, B)
    summ = {}
    for v in VARIANTS:
        for pol in ('RR', 'LEN'):
            summ['%s+%s' % (v, pol)] = {}
            for b in BUDGETS:
                d = vals[(v, pol)][bkey(b)]
                summ['%s+%s' % (v, pol)][bkey(b)] = dict(
                    mean=float(d.mean()), sd=float(d.std(ddof=1)),
                    low95=float(np.percentile(d, 2.5)), high95=float(np.percentile(d, 97.5)))
    return dict(replicates=boot_reps, vals=vals, summaries=summ)


def contrast(ctx, vals, a, b, budget):
    """Paired contrast of two (variant, policy) cells at one budget."""
    key = bkey(budget)
    point = float(ctx['result']['solved'][a[0]][a[1]][key] -
                  ctx['result']['solved'][b[0]][b[1]][key])
    draws = vals[a][key] - vals[b][key]
    return dict(point=point, low95=float(np.percentile(draws, 2.5)),
                high95=float(np.percentile(draws, 97.5)),
                se=float(draws.std(ddof=1)), mde=MDE_Z * float(draws.std(ddof=1)))


def analyse(freeze_path, orders_path, length_path, out=None):
    check_freeze(freeze_path)
    started, cpu0 = time.monotonic(), time.process_time()
    froze = json.loads(Path(freeze_path).read_text())
    if sha_file(orders_path) != froze['order_files']['vote_sha256']:
        raise SystemExit('vote-orders file differs from the freeze')
    if sha_file(length_path) != froze['order_files']['length_sha256']:
        raise SystemExit('length-order file differs from the freeze')
    vote_orders_file = json.loads(Path(orders_path).read_text())
    length_file = json.loads(Path(length_path).read_text())

    labels = load_labels()
    names = labels['names']
    vote_orders_arr = orders_to_array(vote_orders_file, names)
    len_order = length_order_index(length_file, names)
    lens = np.array([length_file['lens'][n] for n in names], float)

    # The two pre-registered gates run before the verdict is written.
    gate = reproduction_gate(labels, vote_orders_arr)

    s_orders = seq_orders(BANK_NAME, names)
    ctx = replay(labels, len_order, vote_orders_arr, s_orders, lens)

    pop_gate = population_gate(labels, ctx['result'])
    boot = bootstrap(ctx, lens, boot_reps=froze['boot'])
    vals, summ = boot['vals'], boot['summaries']

    cells = {
        'C_selection_on_allocation': (('VOTE', 'LEN'), ('SEQ', 'LEN')),
        'Aprime_allocation_on_selection': (('VOTE', 'LEN'), ('VOTE', 'RR')),
        'S_selection_alone': (('VOTE', 'RR'), ('SEQ', 'RR')),
        'A_allocation_alone': (('SEQ', 'LEN'), ('SEQ', 'RR')),
        'T_total': (('VOTE', 'LEN'), ('SEQ', 'RR')),
    }
    contrasts = {}
    for k, (a, b) in cells.items():
        contrasts[k] = {bkey(bud): contrast(ctx, vals, a, b, bud) for bud in BUDGETS}
    C = contrasts['C_selection_on_allocation'][bkey(PRIMARY)]
    A = contrasts['Aprime_allocation_on_selection'][bkey(PRIMARY)]
    S = contrasts['S_selection_alone'][bkey(PRIMARY)]
    I = dict(point=C['point'] - S['point'],
             low95=float(np.percentile(
                 vals[('VOTE', 'LEN')][bkey(PRIMARY)] - vals[('SEQ', 'LEN')][bkey(PRIMARY)]
                 - vals[('VOTE', 'RR')][bkey(PRIMARY)] + vals[('SEQ', 'RR')][bkey(PRIMARY)], 2.5)),
             high95=float(np.percentile(
                 vals[('VOTE', 'LEN')][bkey(PRIMARY)] - vals[('SEQ', 'LEN')][bkey(PRIMARY)]
                 - vals[('VOTE', 'RR')][bkey(PRIMARY)] + vals[('SEQ', 'RR')][bkey(PRIMARY)], 97.5)))
    composes = C['low95'] > 0 and A['low95'] > 0
    partial = (C['low95'] > 0) != (A['low95'] > 0)
    result = dict(
        script='leansignal/analysis/two_level_lw.py', mode='run', split=SPLIT,
        budgets=list(BUDGETS), primary=PRIMARY, orders=ORDERS, boot=froze['boot'],
        variants=list(VARIANTS), allocation='LEN (ascending prompt length)',
        definition=DEFINITION,
        orders_file=Path(orders_path).name, orders_sha256=sha_file(orders_path),
        length_file=Path(length_path).name, length_sha256=sha_file(length_path),
        gates=dict(population=pop_gate, reproduction=gate),
        bank=ctx['result'], bootstrap=dict(replicates=boot['replicates'], summaries=summ),
        contrasts=contrasts, interaction=I,
        decision=dict(
            rule=('COMPOSES iff C low95 > 0 and A-prime low95 > 0; PARTIAL iff exactly one; '
                  'NOT DETECTED otherwise; a null keeps its MDE and closes nothing'),
            composes=bool(composes), partial=bool(partial),
            verdict=('COMPOSES' if composes else 'PARTIAL' if partial else 'NOT DETECTED')),
        compute=dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                     cpu_seconds=time.process_time() - cpu0,
                     peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                     gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False))
    if out:
        Path(out).write_text(json.dumps(result, indent=2, default=float) + '\n')
    return result


# ---------------------------------------------------------------- freeze

HELPERS = ('leansignal/analysis/two_level_lw.py',
           'experiments/349-twolevel-lw/PLAN.md',
           'leansignal/analysis/attempt_consensus.py',
           'leansignal/analysis/check_allocation.py',
           'leansignal/harness/rollouts.py')


def bank_manifest():
    """Hash every sealed input without reading a verdict (bank, protocol, gen, verify)."""
    paths = [RUN / 'bank.json', RUN / 'protocol.json']
    paths += sorted((RUN / 'gen' / SPLIT).glob('*.jsonl'))
    paths += sorted((RUN / 'verify' / SPLIT).glob('*.jsonl'))
    rows = ['%s %s' % (p.relative_to(RUN), sha_file(p)) for p in paths]
    return dict(bank=BANK_NAME, split=SPLIT, files=len(rows),
                manifest_sha256=hashlib.sha256('\n'.join(rows).encode()).hexdigest())


def freeze(orders_path, length_path, out):
    res = dict(script='leansignal/analysis/two_level_lw.py', mode='freeze', split=SPLIT,
               primary=PRIMARY, budgets=list(BUDGETS), orders=ORDERS, boot=BOOT,
               pool=POOL, bank=BANK_NAME,
               helpers={h: sha_file(REPO / h) for h in HELPERS},
               bank_manifest=bank_manifest(),
               order_files=dict(vote_sha256=sha_file(orders_path),
                           length_sha256=sha_file(length_path)))
    Path(out).write_text(json.dumps(res, indent=2) + '\n')
    print(json.dumps(res, indent=2))
    return 0


def check_freeze(freeze_path):
    froze = json.loads(Path(freeze_path).read_text())
    res = froze.get('helpers', {})
    for h in HELPERS:
        if res.get(h) != sha_file(REPO / h):
            raise SystemExit('check_freeze: %s differs from the freeze' % h)
    if froze.get('bank_manifest') != bank_manifest():
        raise SystemExit('check_freeze: the sealed bank differs from the freeze')
    for k, v in (('primary', PRIMARY), ('boot', BOOT), ('orders', ORDERS), ('pool', POOL)):
        if froze.get(k) != v:
            raise SystemExit('check_freeze: %s is %r, the freeze froze %r' % (k, froze.get(k), v))
    print('freeze OK: %d helper hashes, %d bank files, 2 order files'
          % (len(res), froze['bank_manifest']['files']))
    return True


# ---------------------------------------------------------------- self-test

def self_test():
    """Hand-computable checks of the order, the first-round formula, and a label-flip probe."""
    pos = vote_score_matrix([[3, 1, 2, 0, 4, 5, 6, 7], list(range(8))])
    assert pos[0, 3] == 0 and pos[0, 1] == 1 and pos[0, 0] == 3
    Y = np.zeros((4, POOL), bool)
    Y[0, 0] = True
    Y[1, 1] = True
    Y[2, 0] = True
    Y[2, 1] = True
    seq = np.stack([np.array([0] + [j for j in range(POOL) if j != 0]) for _ in range(4)])
    seq[1] = np.array([1, 0] + list(range(2, POOL)))
    seq[2] = np.array([2, 0, 1] + list(range(3, POOL)))
    seq[3] = np.array([0, 1] + list(range(2, POOL)))
    p = first_pass(Y, seq)
    assert p.tolist() == [True, True, False, False]
    R = np.stack([np.array([0, 1, 2, 3]), np.array([3, 2, 1, 0])])
    assert rr_solved_first(p, R, 2) == 1.0
    rank = np.array([0, 1, 2, 3])
    assert rank_solved_first(p, rank, 2) == 2.0 and rank_solved_first(p, rank, 4) == 2.0
    rank_rev = np.array([3, 2, 1, 0])
    assert rank_solved_first(p, rank_rev, 2) == 0.0
    Y2 = Y.copy()
    Y2[1] = False
    assert first_pass(Y2, seq).tolist() == [True, False, False, False]
    # the ascending length order: shorter first, ties by row order
    lens = np.array([30.0, 10.0, 10.0, 20.0])
    assert len_order_from_lens(lens).tolist() == [1, 2, 3, 0]
    # the vote order derived from a J matrix picks the most agreeing attempt
    S = np.full(POOL, -1.0)
    S[0] = 0.9
    S[2] = 0.1
    assert int(np.argsort(-S, kind='stable')[0]) == 0
    # seq_orders and theorem_orders are deterministic for a fixed (bank, name)
    a = seq_orders('t', ['th0', 'th1'])
    b2 = seq_orders('t', ['th0', 'th1'])
    assert np.array_equal(a, b2)
    t1 = ca.theorem_orders('t', 5, 3)
    t2 = ca.theorem_orders('t', 5, 3)
    assert np.array_equal(t1, t2)
    print('self-test OK')


# ---------------------------------------------------------------- cli

def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    sub.add_parser('pilot')
    sub.add_parser('self-test')
    bo = sub.add_parser('build-orders')
    bo.add_argument('--out', required=True)
    bl = sub.add_parser('build-length')
    bl.add_argument('--out', required=True)
    fz = sub.add_parser('freeze')
    fz.add_argument('--orders', default=None)
    fz.add_argument('--length', default=None)
    fz.add_argument('--out', required=True)
    an = sub.add_parser('analyse')
    an.add_argument('--freeze', required=True)
    an.add_argument('--orders', required=True)
    an.add_argument('--length', required=True)
    an.add_argument('--out', required=True)
    args = ap.parse_args(argv)
    if args.cmd == 'self-test':
        self_test()
    elif args.cmd == 'pilot':
        names, _ = bank_index()
        codes, verdict = read_codes()
        loaded = sum(len(v) for v in codes.values())
        print('sealed theorems: %d (pilot)' % len(names))
        print('loaded attempts: %d; verify rows: %d; theorems with >=2 loaded: %d'
              % (loaded, len(verdict), sum(1 for v in codes.values() if len(v) >= 2)))
    elif args.cmd == 'build-orders':
        orders, counts = build_orders()
        Path(args.out).write_text(json.dumps(orders, indent=2) + '\n')
        print(json.dumps(counts) + '\n-> ' + args.out)
    elif args.cmd == 'build-length':
        lens = build_length()
        Path(args.out).write_text(json.dumps(lens, indent=2) + '\n')
        print('length order: %d theorems -> %s' % (len(lens['order']), args.out))
    elif args.cmd == 'freeze':
        orders_path = args.orders or str(REPO / 'experiments/349-twolevel-lw/vote-orders.json')
        length_path = args.length or str(REPO / 'experiments/349-twolevel-lw/length-order.json')
        return freeze(orders_path, length_path, args.out)
    elif args.cmd == 'analyse':
        result = analyse(args.freeze, args.orders, args.length, args.out)
        print(json.dumps(dict(gates=result['gates'], decision=result['decision'],
                              contrasts=result['contrasts'][bkey(PRIMARY)],
                              interaction=result['interaction']), indent=2, default=float))
    return 0


if __name__ == '__main__':
    sys.exit(main())
