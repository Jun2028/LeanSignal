#!/usr/bin/env python3
"""A (231): allocate re-formalisation retries within a theorem by the failed check's signature.

A theorem's 16 saved attempts are the fresh basket, already paid for and identical under every
policy. For each failed in-scope sampled attempt (samples 0-7) 166 saved four re-formalisation
blocks of that attempt's final Lean block. A retry budget, in fresh-sample equivalents, is spent
on the failed attempts in the order a policy gives; the four blocks of an attempt are spent one
at a time, k in all 24 orders, and the walk stops at the first block that would exceed the
budget. The scored outcome is whether the retry phase compiles a block within the budget:
``retry_solved``. ``total_solved`` (fresh pass@16 or retry) is reported beside it; it can only
move on never-solved theorems, so it is not the allocation question.

Signals come from the *failed attempt's own saved Lean diagnostic*:
  nerr   the number of ``error:`` occurrences visible in the saved, 4,000-character-truncated
         ``messages``. This is a monotone proxy for how far the failed proof was from
         compiling, not an error type; the record must say so in every sentence that uses it.
  class  the class of the first visible error site, under CLASS_RULES below.

Policies: RR (frozen attempt order), NERR (ascending nerr), CLASS (pre-declared class priority),
and ORACLE (the budget-optimal order, reported as an upper bound only, never as a policy).

usage:
  python3 -m leansignal.analysis.verdict_allocation analyse --out experiments/231-verdict-allocation/analysis.json
  python3 -m leansignal.analysis.verdict_allocation hash-inputs
  python3 -m leansignal.analysis.verdict_allocation --self-test
"""
import argparse
import collections
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import re
import resource
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
BANK_ROOT = Path('data')
BLOCK_ROOT = Path('work/r1/blocks')
FREEZE = ROOT / 'experiments' / '231-verdict-allocation' / 'freeze.json'
BANKS = {
    'goedel-minif2f': dict(run='002-rollouts-v2-20261114', blocks='blocks-goedel-minif2f.jsonl',
                           label='Goedel miniF2F-valid'),
    'goedel-proofnet': dict(run='038-proofnet-valid-20261114', blocks='blocks-goedel-proofnet.jsonl',
                            label='Goedel ProofNet#-valid'),
    'deepseek-minif2f': dict(run='054-second-prover-valid-20261114', blocks='blocks-deepseek-minif2f.jsonl',
                             label='DeepSeek miniF2F-valid'),
}
SPLIT = 'valid'
SAMPLES = 16
NESTED = 8
M = 4
BUDGETS = (4, 16)
CHARGES = (0.0, 0.1, 0.3, 1.0)
POLICIES = ('RR', 'NERR', 'CLASS', 'ORACLE')
PRIMARY = dict(policy='NERR', base='RR', budget=16, charge=0.3)
ORDERINGS = 24  # all 4! within-attempt block orders, exhaustive
BOOT = 2000
BOOT_SEED = 231
AUROC_SEED = 232
EFFECT_PP = 1.0
CLASSES = ('tactic', 'instance', 'heartbeat', 'type', 'unsolved', 'unknown', 'cpu_limit', 'other',
           'missing')
CLASS_RANK = {c: i for i, c in enumerate(CLASSES)}
# The first error HEADER line is classified by the first matching rule. Headers, not the 4,000-char
# segment, so a "Try this: simp" suggestion or a goal's context cannot relabel a structural error
# as a tactic failure. Heartbeats come first so a timed-out tactic is a resource failure, not a
# logic failure; then the execution failures the fix-not-resample result calls shallow; structural
# errors last.
CLASS_RULES = (
    ('heartbeat', re.compile(r'maximum number of heartbeats|\(deterministic\) timeout|timeout at|'
                             r'maximum recursion depth', re.I)),
    ('instance', re.compile(r'failed to synthesize|instance synthesis|synthesize instance|typeclass', re.I)),
    ('tactic', re.compile(r"tactic '[^']+' failed|\brfl tactic failed|function expected|invalid projection|"
                          r'unexpected token|not a positivity goal|failed to prove positivity|failed to unify|'
                          r'insufficient number of binders|unknown tactic|linarith failed|omega could not|'
                          r'simp failed|ring failed|norm_num failed', re.I)),
    ('type', re.compile(r'type mismatch|application type mismatch|mod_cast has type|'
                        r'has type.*expected to have type', re.I | re.S)),
    ('unsolved', re.compile(r'unsolved goals', re.I)),
    ('unknown', re.compile(r'unknown identifier|unknown constant|unknown namespace|unknown declaration|'
                           r'invalid field .*, the environment does not contain', re.I)),
)
LEAN_BLOCKS = (r'```lean4\n(.*?)\n```', r'```lean4\n(.*?)```', r'```lean\n(.*?)```')  # 166, rollouts.extract_code


def read_jsonl(path):
    rows = []
    with open(path) as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def manifest(base, paths):
    """One digest over a file set: relative path and sha256 of every file, sorted (224's form)."""
    base = Path(base)
    rows = sorted('%s %s\n' % (Path(p).relative_to(base), sha_file(p)) for p in paths)
    return dict(files=len(rows), sha256=hashlib.sha256(''.join(rows).encode()).hexdigest())


def hash_inputs():
    """Hashes of every input row set and of this module, for freeze.json."""
    out = {'banks': {}}
    for bank, spec in BANKS.items():
        run = BANK_ROOT / spec['run']
        out['banks'][bank] = dict(
            blocks=dict(path=str(BLOCK_ROOT / spec['blocks']), sha256=sha_file(BLOCK_ROOT / spec['blocks'])),
            verify=manifest(run / 'verify' / SPLIT, sorted((run / 'verify' / SPLIT).glob('*.jsonl'))),
            gen=manifest(run / 'gen' / SPLIT, sorted((run / 'gen' / SPLIT).glob('*.jsonl'))),
            bank_json=sha_file(run / 'bank.json'),
        )
    out['module'] = dict(path='leansignal/analysis/verdict_allocation.py',
                         sha256=sha_file(Path(__file__).resolve()))
    return out


def nerr(messages):
    """Visible error sites in the saved diagnostic, or None when the bank stored no message."""
    return None if messages is None else messages.count('error:')


def first_error_segment(messages):
    """From the first ``error:`` to the next one (or the end), capped at 4,000 characters."""
    if messages is None:
        return None
    i = messages.find('error:')
    if i < 0:
        return ''
    seg = messages[i:]
    j = seg.find('error:', 5)
    return (seg[:j] if j >= 0 else seg)[:4000]


def first_error_header(messages):
    """The first line of the first error segment: the error's own header, not its proof context."""
    seg = first_error_segment(messages)
    return '' if not seg else seg.split('\n', 1)[0].strip()[:4000]


def error_class(messages, kind):
    """The class of the first visible error site (see CLASS_RULES), or cpu_limit/missing/other."""
    if messages is None:
        return 'missing'
    header = first_error_header(messages)
    if not header:
        return 'cpu_limit' if kind == 'cpu_limit' else 'other'
    for name, pattern in CLASS_RULES:
        if pattern.search(header):
            return name
    return 'other'


def short_error_line(messages):
    """The first error line without the verifier's ephemeral temp path, for trace excerpts."""
    line = (first_error_segment(messages) or '').split('\n')[0][:240]
    return re.sub(r'/tmp/ls-verify-[^/]+/Candidate\.lean', 'Candidate.lean', line)


def in_scope(gen):
    """166's scope: stopped normally and at least two Lean blocks under extract_code's patterns."""
    if gen.get('finish_reason') != 'stop':
        return False
    for pattern in LEAN_BLOCKS:
        if len(list(re.finditer(pattern, gen.get('text', ''), re.DOTALL))) >= 2:
            return True
    return False


def load_bank(bank):
    """Rows for one bank: {theorem: {sample: dict(gen=..., ver=...)}}; 16 attempts each."""
    run = BANK_ROOT / BANKS[bank]['run']
    rows = {}
    for gp in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        gens = {r['sample']: r for r in read_jsonl(gp)}
        vers = {r['sample']: r for r in read_jsonl(run / 'verify' / SPLIT / gp.name)}
        if len(gens) != SAMPLES or set(gens) != set(vers):
            raise SystemExit('%s/%s: %d gen, %d verify rows' % (bank, gp.stem, len(gens), len(vers)))
        rows[gp.stem] = {s: dict(gen=gens[s], ver=vers[s]) for s in range(SAMPLES)}
    return rows


def load_blocks(bank):
    """{theorem: {sample: [k=0..3 rows, sorted by k]}} from 166's text-free reduced rows."""
    by = collections.defaultdict(dict)
    for r in read_jsonl(BLOCK_ROOT / BANKS[bank]['blocks']):
        by[r['theorem']].setdefault(r['sample'], []).append(r)
    out = {}
    for name, samples in by.items():
        out[name] = {}
        for s, blocks in samples.items():
            blocks.sort(key=lambda r: r['k'])
            if [r['k'] for r in blocks] != list(range(M)):
                raise SystemExit('%s/%s/%d: blocks k=%s' % (bank, name, s, [r['k'] for r in blocks]))
            out[name][s] = blocks
    return out


def theorem_rows(bank):
    """The analysis population of one bank, one row per theorem with a retry pool.

    Each row keeps the fresh basket's unit and pass@16, and the failed in-scope sampled attempts
    (samples 0-7) with their signal and four saved blocks. Scope is re-derived from the bank's
    generation text and asserted against the block rows.
    """
    rows, blocks = load_bank(bank), load_blocks(bank)
    out = []
    for name, attempts in sorted(rows.items()):
        unit = sum(attempts[s]['gen']['output_tokens'] for s in range(SAMPLES)) / SAMPLES
        fresh = any(attempts[s]['ver']['passed'] is True for s in range(SAMPLES))
        always = all(attempts[s]['ver']['passed'] is True for s in range(SAMPLES))
        pool = []
        for s in sorted(blocks.get(name, {})):
            ver = attempts[s]['ver']
            if ver['passed'] is not False or s >= NESTED:
                continue
            if not in_scope(attempts[s]['gen']):
                raise SystemExit('%s/%s/%d: block rows but not 166 scope' % (bank, name, s))
            pool.append(dict(
                sample=s,
                nerr=nerr(ver.get('messages')),
                cls=error_class(ver.get('messages'), ver.get('kind')),
                first_error=short_error_line(ver.get('messages')),
                blocks=[(r['output_tokens'], r['prefix_tokens'], r['passed'] is True)
                        for r in blocks[name][s]],
            ))
        out.append(dict(bank=bank, theorem=name, unit=unit, fresh=fresh, always=always, pool=pool))
    return out


def validate_population(rows):
    """Fail loudly if a row is not the frozen population (one retry pool per row, four blocks)."""
    names = collections.Counter()
    for row in rows:
        if not row['pool'] or any(len(a['blocks']) != M for a in row['pool']):
            raise SystemExit('bad retry pool: ' + row['bank'] + '/' + row['theorem'])
        names[row['theorem']] += 1
    return dict(rows=len(rows), unique_names=len(names))


def order_for(row, policy):
    """Attempts in the policy's order (ORACLE is a minimum over attempts, not an order)."""
    pool = row['pool']
    if policy == 'RR':
        return sorted(pool, key=lambda a: a['sample'])
    if policy == 'NERR':
        return sorted(pool, key=lambda a: (a['nerr'] is None, a['nerr'] or 0, a['sample']))
    if policy == 'CLASS':
        return sorted(pool, key=lambda a: (CLASS_RANK[a['cls']], a['sample']))
    raise ValueError(policy)


def first_pass(order, perm):
    """(generated, prefix) tokens to the first compiling block in this order, or None."""
    g = p = 0.0
    for attempt in order:
        for i in perm:
            bg, bp, ok = attempt['blocks'][i]
            g += bg
            p += bp
            if ok:
                return g, p
    return None


def oracle_first_pass(row, perm, charge):
    """The budget-optimal retry order: the cheapest attempt prefix to a compiling block."""
    best = None
    for attempt in row['pool']:
        got = first_pass([attempt], perm)
        if got is not None and (best is None or got[0] + charge * got[1] < best[0] + charge * best[1]):
            best = got
    return best


def walk_spend(row, order, perm, charge, budget):
    """(solved, charged tokens spent) for the frozen stop rule at one budget/charge."""
    cap = budget * row['unit'] * (1 + 1e-9)
    spent = 0.0
    for attempt in order:
        for i in perm:
            bg, bp, ok = attempt['blocks'][i]
            c = bg + charge * bp
            if spent + c > cap:
                return 0.0, spent
            spent += c
            if ok:
                return 1.0, spent
    return 0.0, spent


def row_scores(row):
    """First-pass token costs over all 24 within-attempt block orders, then solved shares."""
    perms = list(itertools.permutations(range(M)))
    first = {p: [] for p in ('RR', 'NERR', 'CLASS')}
    oracle = {c: [] for c in CHARGES}
    spend_keys = ((16, 0.3), (4, 0.3))
    spend = {tag: {p: [] for p in ('RR', 'NERR', 'CLASS')} for tag in spend_keys}
    for perm in perms:
        for policy in ('RR', 'NERR', 'CLASS'):
            order = order_for(row, policy)
            first[policy].append(first_pass(order, perm))
            for budget, charge in spend_keys:
                spend[(budget, charge)][policy].append(walk_spend(row, order, perm, charge, budget))
        for charge in CHARGES:
            oracle[charge].append(oracle_first_pass(row, perm, charge))
    out = {}
    for policy in POLICIES:
        for budget in BUDGETS:
            for charge in CHARGES:
                cap = budget * row['unit'] * (1 + 1e-9)
                costs = oracle[charge] if policy == 'ORACLE' else first[policy]
                solved = sum(1 for got in costs
                             if got is not None and got[0] + charge * got[1] <= cap)
                out[key(policy, budget, charge)] = solved / ORDERINGS
    row['spend'] = {tag: {p: sum(x[1] for x in spend[tag][p]) / ORDERINGS for p in spend[tag]}
                    for tag in spend}
    return out


def key(policy, budget, charge):
    return '%s|%d|%g' % (policy, budget, charge)


def contrast(rows, a, b, seed=BOOT_SEED, reps=BOOT, by_name=True):
    """Paired theorem-clustered bootstrap of mean(a - b), stratified by bank, in pp.

    by_name=True resamples the 292 unique names instead (the two miniF2F banks share statements);
    the point estimate and its denominator stay over the 388 bank rows.
    """
    if by_name:
        groups = collections.defaultdict(list)
        for row in rows:
            groups[row['theorem']].append(row['scores'][a] - row['scores'][b])
        units = list(groups.values())
        n = sum(len(v) for v in groups.values())
        point = 100.0 * sum(sum(v) for v in units) / n
        rng = np.random.default_rng(seed)
        totals = np.array([sum(v) for v in units])
        idx = rng.integers(0, len(units), size=(reps, len(units)))
        draws = 100.0 * totals[idx].sum(axis=1) / n
    else:
        by_bank = collections.defaultdict(list)
        for row in rows:
            by_bank[row['bank']].append(row['scores'][a] - row['scores'][b])
        n = sum(len(v) for v in by_bank.values())
        point = 100.0 * sum(sum(v) for v in by_bank.values()) / n
        rng = np.random.default_rng(seed)
        draws = np.zeros(reps)
        for bank, diffs in by_bank.items():
            d = np.asarray(diffs)
            idx = rng.integers(0, len(d), size=(reps, len(d)))
            draws += d[idx].sum(axis=1)
        draws = 100.0 * draws / n
    lo, hi = np.percentile(draws, [2.5, 97.5])
    below = int((draws <= 0).sum())
    above = int((draws >= 0).sum())
    p = min(1.0, 2.0 * min(below + 1, above + 1) / (reps + 1))
    return dict(point_pp=float(point), lo_pp=float(lo), hi_pp=float(hi), theorems=n,
                point_theorems=float(point * n / 100), se_pp=float(draws.std(ddof=1)),
                p_boot=float(p))


def bootstrap_values(rows, values, seed=BOOT_SEED, reps=BOOT, by_name=True):
    """Theorem-clustered paired bootstrap of per-row differences, in pp."""
    if by_name:
        groups = collections.defaultdict(list)
        for row, value in zip(rows, values):
            groups[row['theorem']].append(value)
        units = [sum(v) for v in groups.values()]
        n = sum(len(v) for v in groups.values())
        point = 100.0 * sum(units) / n
        rng = np.random.default_rng(seed)
        totals = np.asarray(units)
        idx = rng.integers(0, len(units), size=(reps, len(units)))
        draws = 100.0 * totals[idx].sum(axis=1) / n
    else:
        by_bank = collections.defaultdict(list)
        for row, value in zip(rows, values):
            by_bank[row['bank']].append(value)
        n = sum(len(v) for v in by_bank.values())
        point = 100.0 * sum(sum(v) for v in by_bank.values()) / n
        rng = np.random.default_rng(seed)
        draws = np.zeros(reps)
        for bank, diffs in by_bank.items():
            d = np.asarray(diffs)
            idx = rng.integers(0, len(d), size=(reps, len(d)))
            draws += d[idx].sum(axis=1)
        draws = 100.0 * draws / n
    lo, hi = np.percentile(draws, [2.5, 97.5])
    below, above = int((draws <= 0).sum()), int((draws >= 0).sum())
    return dict(point_pp=float(point), lo_pp=float(lo), hi_pp=float(hi), theorems=n,
                point_theorems=float(point * n / 100), se_pp=float(draws.std(ddof=1)),
                p_boot=min(1.0, 2.0 * min(below + 1, above + 1) / (reps + 1)))


def per_bank(rows, a, b, seed=BOOT_SEED):
    out = {}
    for bank in BANKS:
        sub = [r for r in rows if r['bank'] == bank]
        out[bank] = contrast(sub, a, b, seed=seed)
        out[bank]['rows'] = len(sub)
    return out


def auroc_numerator(rows, missing=0):
    """(concordant pairs, pairs) of nerr over within-theorem (compiling, non-compiling) pairs.

    Fewer visible error sites wins; ties count 0.5. missing=0 puts a bank row with no saved
    message at zero (the pilot's convention); missing=None drops it from the pairs.
    """
    num = den = 0.0
    both_rows = 0
    for row in rows:
        pos, neg = [], []
        for attempt in row['pool']:
            if attempt['nerr'] is None:
                if missing is None:
                    continue
                value = missing
            else:
                value = attempt['nerr']
            (pos if any(b[2] for b in attempt['blocks']) else neg).append(value)
        if not pos or not neg:
            continue
        both_rows += 1
        for a in pos:
            for b in neg:
                num += 1.0 if a < b else 0.5 if a == b else 0.0
                den += 1
    return num, den, both_rows


def auroc(rows, missing=0):
    num, den, both_rows = auroc_numerator(rows, missing)
    return (float(num / den) if den else float('nan')), int(den), both_rows


def auroc_boot(rows, missing=0, seed=AUROC_SEED, reps=BOOT, by_name=False):
    """Theorem-clustered bootstrap of the pair-weighted AUROC (rows, or unique names)."""
    if by_name:
        groups = collections.defaultdict(list)
        for row in rows:
            groups[row['theorem']].append(row)
        units = list(groups.values())
    else:
        units = [[r] for r in rows]
    per_unit = [auroc_numerator(unit, missing) for unit in units]
    den = sum(d for _, d, _ in per_unit)
    if not den:
        return dict(auroc=None, lo=None, hi=None, pairs=0, rows=sum(len(u) for u in units),
                    units=len(units))
    point = sum(n for n, _, _ in per_unit) / den
    rng = np.random.default_rng(seed)
    draws = np.empty(reps)
    for i in range(reps):
        idx = rng.integers(0, len(units), len(units))
        num = sum(per_unit[j][0] for j in idx)
        cap = sum(per_unit[j][1] for j in idx)
        draws[i] = num / cap if cap else float('nan')
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return dict(auroc=float(point), lo=float(lo), hi=float(hi), pairs=int(den),
                rows=sum(len(u) for u in units), units=len(units))


def between_auroc(rows, missing=0):
    """Attempt-level AUROC pooling theorems (the between-theorem difficulty gradient).

    ``fewer_wins`` orients the statistic so that fewer visible error sites predicting a compiling
    retry gives > 0.5. The pilot quoted the raw-``nerr`` orientation, which is 1 - fewer_wins.
    """
    pos, neg = [], []
    for row in rows:
        for attempt in row['pool']:
            if attempt['nerr'] is None:
                if missing is None:
                    continue
                value = missing
            else:
                value = attempt['nerr']
            (pos if any(b[2] for b in attempt['blocks']) else neg).append(value)
    if not pos or not neg:
        return dict(fewer_wins=None, nerr_score=None, pos=len(pos), neg=len(neg))
    fewer = sum(1.0 if a < b else 0.5 if a == b else 0.0 for a in pos for b in neg) / (len(pos) * len(neg))
    return dict(fewer_wins=float(fewer), nerr_score=float(1 - fewer), pos=len(pos), neg=len(neg))


def bucket_rates(rows, missing=0):
    """Any-of-four retry-compile rate by visible-error bucket; the pilot's table."""
    buckets = ('<=1', '2', '3-4', '5-8', '9+')
    acc = {b: [0, 0] for b in buckets + ('missing',)}
    for row in rows:
        for attempt in row['pool']:
            if attempt['nerr'] is None and missing is None:
                acc['missing'][1] += 1
                continue
            value = missing if attempt['nerr'] is None else attempt['nerr']
            b = ('<=1' if value <= 1 else '2' if value == 2 else '3-4' if value <= 4
                 else '5-8' if value <= 8 else '9+')
            acc[b][0] += any(x[2] for x in attempt['blocks'])
            acc[b][1] += 1
    return {b: dict(passed=acc[b][0], n=acc[b][1],
                    rate=float(acc[b][0] / acc[b][1]) if acc[b][1] else None) for b in acc}


def class_rates(rows):
    """Attempt counts and any-of-four retry-compile rates by first-error class (descriptive)."""
    acc = collections.defaultdict(lambda: [0, 0])
    for row in rows:
        for attempt in row['pool']:
            acc[attempt['cls']][0] += any(x[2] for x in attempt['blocks'])
            acc[attempt['cls']][1] += 1
    return {c: dict(passed=acc[c][0], n=acc[c][1], rate=float(acc[c][0] / acc[c][1]))
            for c in CLASSES if c in acc}


def cost(row, charge):
    return sum(bg + charge * bp for attempt in row['pool'] for bg, bp, _ in attempt['blocks'])


def movable(rows, budget, charge):
    """Upper bound on rows a policy order could move: any compiling attempt and a budget cut.

    Total cost above the budget is necessary, not sufficient (the cut must fall before the first
    compile under one order and after it under another). An all-pass row is kept: if the cut falls
    inside the first attempt, a cheaper attempt first can still change the outcome.
    """
    out = []
    for row in rows:
        if not any(any(b[2] for b in a['blocks']) for a in row['pool']):
            continue
        if cost(row, charge) > budget * row['unit']:
            out.append(row)
    return out


def variable(rows, budget, charge):
    """Exact rows whose family score varies: primary (NERR vs RR) and family (any of three)."""
    primary = family = 0
    for row in rows:
        vals = [row['scores'][key(p, budget, charge)] for p in ('RR', 'NERR', 'CLASS')]
        if abs(vals[0] - vals[1]) > 1e-12:
            primary += 1
        if max(vals) - min(vals) > 1e-12:
            family += 1
    return dict(primary=primary, family=family,
                max_primary_pp=100.0 * primary / len(rows),
                max_family_pp=100.0 * family / len(rows),
                mde_primary_pp=100.0 * 2.80 * math.sqrt(primary) / len(rows))


def effective_movable(rows, budget, charge):
    """Among the loose pool-cut rows, how many have NERR/CLASS means different from RR."""
    out = {}
    loose = {r['theorem'] + '|' + r['bank']: r for r in movable(rows, budget, charge)}
    for policy in ('NERR', 'CLASS'):
        n = sum(1 for r in loose.values()
                if abs(r['scores'][key(policy, budget, charge)] - r['scores'][key('RR', budget, charge)]) > 1e-12)
        out[policy] = dict(loose=len(loose), differing=n)
    return out


def cost_diagnostic(rows):
    """Charged tokens to the first compile (or the stop) at 16/0.3 and 4/0.3; lower is better."""
    out = {}
    for tag in ((16, 0.3), (4, 0.3)):
        key_tag = '%d|%g' % tag
        out[key_tag] = {}
        for policy in ('RR', 'NERR', 'CLASS'):
            per_row = [row['spend'][tag][policy] - row['spend'][tag]['RR'] for row in rows]
            out[key_tag][policy] = dict(
                vs_rr=bootstrap_values(rows, per_row),
                mean_charged_tokens=sum(row['spend'][tag][policy] for row in rows) / len(rows),
                mean_units=sum(row['spend'][tag][policy] / row['unit'] for row in rows) / len(rows),
            )
    return out


def auroc_equal(rows, missing=0):
    """Equal weight per both-outcome theorem (the policy weights theorems equally)."""
    vals = []
    for row in rows:
        num, den, both = auroc_numerator([row], missing)
        if both:
            vals.append(num / den)
    return dict(auroc=sum(vals) / len(vals) if vals else None, rows=len(vals))


def sign_flip(rows, a, b, seed=BOOT_SEED, reps=BOOT):
    """Two-sided paired sign-flip randomization p for the mean(a-b); a robustness diagnostic."""
    d = np.asarray([row['scores'][a] - row['scores'][b] for row in rows])
    point = d.mean()
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(reps, len(d)))
    means = (signs * d).mean(axis=1)
    p = float((np.abs(means) >= abs(point) - 1e-12).mean())
    return dict(p_two_sided=p, nonzero=int((d != 0).sum()), mean=float(point))


def flow_counts(all_rows):
    """The audit trail from 642 bank rows to the 388-row analysis population."""
    pool = [r for r in all_rows if r['pool']]
    excluded = [r for r in all_rows if not r['pool']]
    return dict(bank_rows_total=len(all_rows), with_pool=len(pool), excluded=len(excluded),
                excluded_always_solved=sum(1 for r in excluded if r['always']),
                excluded_mixed_solved=sum(1 for r in excluded if r['fresh'] and not r['always']),
                excluded_never_solved=sum(1 for r in excluded if not r['fresh']),
                fresh_solved=sum(1 for r in pool if r['fresh']),
                never_solved=sum(1 for r in pool if not r['fresh']))


def population(rows, flow):
    by_bank = collections.Counter(r['bank'] for r in rows)
    attempts = sum(len(r['pool']) for r in rows)
    compiles = sum(1 for r in rows for a in r['pool'] if any(b[2] for b in a['blocks']))
    both = [r for r in rows
            if any(any(b[2] for b in a['blocks']) for a in r['pool'])
            and not all(any(b[2] for b in a['blocks']) for a in r['pool'])]
    out = dict(rows=len(rows), unique_names=len({r['theorem'] for r in rows}),
               by_bank=dict(by_bank), failed_attempts=attempts, retry_compiles=compiles,
               retry_compile_rate=compiles / attempts if attempts else None,
               both_outcome_rows=len(both),
               both_outcome_names=len({r['theorem'] for r in both}),
               both_outcome_never=sum(1 for r in both if not r['fresh']),
               fresh_solved=flow['fresh_solved'], never_solved=flow['never_solved'],
               flow=flow)
    out['coverage'] = {}
    out['pool_cut'] = {}
    out['variable'] = {}
    for budget in BUDGETS:
        for charge in CHARGES:
            tag = '%d|%g' % (budget, charge)
            out['coverage'][tag] = sum(1 for r in rows if cost(r, charge) <= budget * r['unit'])
            m = movable(rows, budget, charge)
            out['pool_cut'][tag] = dict(rows=len(m), by_bank=dict(collections.Counter(r['bank'] for r in m)))
            v = variable(rows, budget, charge)
            v['primary_never'] = sum(
                1 for r in rows if not r['fresh']
                and abs(r['scores'][key('NERR', budget, charge)] - r['scores'][key('RR', budget, charge)]) > 1e-12)
            out['variable'][tag] = v
    primary_tag = '%d|%g' % (PRIMARY['budget'], PRIMARY['charge'])
    out['primary_variable_rows'] = [
        dict(bank=r['bank'], theorem=r['theorem'], fresh=r['fresh'],
             nerr=round(r['scores'][key('NERR', PRIMARY['budget'], PRIMARY['charge'])] -
                        r['scores'][key('RR', PRIMARY['budget'], PRIMARY['charge'])], 4))
        for r in rows if abs(r['scores'][key('NERR', PRIMARY['budget'], PRIMARY['charge'])] -
                             r['scores'][key('RR', PRIMARY['budget'], PRIMARY['charge'])]) > 1e-12]
    out['both_outcome'] = dict(
        rows=len(both), names=len({r['theorem'] for r in both}),
        pairs=sum(auroc_numerator([r], None)[1] for r in rows),
        pairs_missing0=sum(auroc_numerator([r], 0)[1] for r in rows),
    )
    return out


def holm(tests):
    """Holm-Bonferroni over {name: p}; returns the same keys with p_holm."""
    ordered = sorted(tests.items(), key=lambda kv: kv[1])
    m = len(ordered)
    running, out = 0.0, {}
    for i, (name, p) in enumerate(ordered):
        running = max(running, min(1.0, (m - i) * p))
        out[name] = running
    return out


def examples(rows, limit=6):
    """Short raw excerpts: attempt signals, block outcomes and the policy orders at the primary."""
    out = []
    picked = collections.Counter()
    for row in rows:
        if len(out) >= limit:
            break
        if picked[row['bank']] >= 2:
            continue
        passing = [any(b[2] for b in a['blocks']) for a in row['pool']]
        if not any(passing) or all(passing):
            continue
        picked[row['bank']] += 1
        out.append(dict(
            bank=row['bank'], theorem=row['theorem'], unit_tokens=round(row['unit'], 1),
            fresh_pass16=row['fresh'],
            attempts=[dict(sample=a['sample'], visible_error_sites=a['nerr'], error_class=a['cls'],
                           retry_blocks_pass=sum(1 for b in a['blocks'] if b[2]),
                           first_error_line=a['first_error']) for a in row['pool']],
            order=dict(RR=[a['sample'] for a in order_for(row, 'RR')],
                       NERR=[a['sample'] for a in order_for(row, 'NERR')],
                       CLASS=[a['sample'] for a in order_for(row, 'CLASS')]),
            primary=dict(NERR=row['scores'][key('NERR', 16, 0.3)],
                         RR=row['scores'][key('RR', 16, 0.3)],
                         CLASS=row['scores'][key('CLASS', 16, 0.3)],
                         ORACLE=row['scores'][key('ORACLE', 16, 0.3)]),
        ))
    return out


def analysis(rows, flow):
    """The one frozen analysis. Everything is computed from the rows loaded above."""
    t0 = time.time()
    population_rows = population(rows, flow)
    diagnostics = dict(
        bucket_rates=dict(with_missing_zero=bucket_rates(rows, 0), without_missing=bucket_rates(rows, None)),
        class_rates=class_rates(rows),
        between_auroc=dict(
            pooled_missing_zero=between_auroc(rows, 0),
            pooled_without_missing=between_auroc(rows, None),
            by_bank={b: between_auroc([r for r in rows if r['bank'] == b], 0) for b in BANKS}),
    )
    for missing, tag in ((0, 'missing_zero'), (None, 'missing_dropped')):
        value, pairs, both = auroc(rows, missing)
        diagnostics['auroc_within_' + tag] = dict(
            auroc=value, pairs=pairs, both_rows=both,
            by_bank={b: auroc([r for r in rows if r['bank'] == b], missing)[0] for b in BANKS})
    diagnostics['auroc_within_missing0_by_name'] = auroc_boot(rows, 0, by_name=True)
    diagnostics['auroc_within_missing0_by_row'] = auroc_boot(rows, 0, by_name=False)
    diagnostics['auroc_within_dropped_by_name'] = auroc_boot(rows, None, by_name=True)
    diagnostics['auroc_equal_weight_missing0'] = auroc_equal(rows, 0)
    diagnostics['auroc_equal_weight_by_bank'] = {
        b: auroc_equal([r for r in rows if r['bank'] == b], 0) for b in BANKS}
    contrasts = {}
    for policy in ('NERR', 'CLASS'):
        for budget in BUDGETS:
            for charge in CHARGES:
                k = key(policy, budget, charge)
                contrasts[k] = contrast(rows, k, key('RR', budget, charge))
    primary_key = key(PRIMARY['policy'], PRIMARY['budget'], PRIMARY['charge'])
    primary = contrasts[primary_key]
    primary.update(policy=PRIMARY['policy'], base=PRIMARY['base'], budget=PRIMARY['budget'],
                   charge=PRIMARY['charge'], clears_effect_pp=primary['point_pp'] >= EFFECT_PP,
                   read='POWERED' if primary['lo_pp'] > 0 else 'NULL')
    primary['by_name'] = contrast(rows, primary_key, key('RR', PRIMARY['budget'], PRIMARY['charge']),
                                  by_name=True)
    primary['by_row'] = contrast(rows, primary_key, key('RR', PRIMARY['budget'], PRIMARY['charge']),
                                 by_name=False)
    primary['sign_flip'] = sign_flip(rows, primary_key,
                                     key('RR', PRIMARY['budget'], PRIMARY['charge']))
    secondary = {k: v for k, v in contrasts.items() if k != primary_key}
    p_holm = holm({k: v['p_boot'] for k, v in secondary.items()})
    for k, v in secondary.items():
        v['p_holm'] = p_holm[k]
    oracle = {}
    for budget in BUDGETS:
        for charge in CHARGES:
            o = key('ORACLE', budget, charge)
            oracle['%d|%g' % (budget, charge)] = dict(
                vs_rr=contrast(rows, o, key('RR', budget, charge)),
                vs_nerr=contrast(rows, o, key('NERR', budget, charge)),
                vs_class=contrast(rows, o, key('CLASS', budget, charge)),
                by_bank={b: contrast([r for r in rows if r['bank'] == b], o,
                                     key('RR', budget, charge)) for b in BANKS},
            )
    never = [r for r in rows if not r['fresh']]
    total_never = {}
    for policy in ('NERR', 'CLASS', 'ORACLE'):
        for budget in BUDGETS:
            for charge in CHARGES:
                k = key(policy, budget, charge)
                total_never[k] = contrast(never, k, key('RR', budget, charge))
    total = {}
    for policy in ('NERR', 'CLASS', 'ORACLE'):
        for budget in BUDGETS:
            for charge in CHARGES:
                a = key(policy, budget, charge)
                b = key('RR', budget, charge)
                values = [max(float(row['fresh']), row['scores'][a])
                          - max(float(row['fresh']), row['scores'][b]) for row in rows]
                total[a] = bootstrap_values(rows, values)
    compute = dict(wall_seconds=time.time() - t0,
                   cpu_user_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                   cpu_sys_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                   max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return dict(
        design=dict(question='does the failed check allocate re-formalisation retries within a theorem '
                             'better than verifier-only round-robin at equal generated tokens?',
                    banks={b: BANKS[b]['label'] for b in BANKS},
                    population='theorem rows with >=1 failed in-scope sampled attempt (samples 0-7) '
                               'and its four saved re-formalisation blocks',
                    fresh_basket='the theorem\'s 16 saved attempts, already paid and identical under '
                                 'every policy; the retry budget is additional',
                    outcome='retry_solved: a compiling block is reached within the retry budget',
                    budgets=list(BUDGETS), charges=list(CHARGES), primary=PRIMARY,
                    policies=dict(RR='frozen attempt order',
                                  NERR='ascending visible error sites, missing last, ties by attempt order',
                                  CLASS='class priority %s, ties by attempt order' % (CLASSES,),
                                  ORACLE='budget-optimal order per block permutation; upper bound only'),
                    block_orderings='all %d within-attempt orders' % ORDERINGS,
                    cluster='292 unique theorem names; 388 bank rows as sensitivity',
                    currency='charge 0 is pure generated tokens; charge 0.3 adds 0.3*prefix (prefill)',
                    bootstrap=BOOT, effect_pp=EFFECT_PP),
        population=population_rows,
        diagnostics=diagnostics,
        primary=primary,
        secondary=secondary,
        per_bank={p: per_bank(rows, key(p, 16, 0.3), key('RR', 16, 0.3))
                  for p in ('NERR', 'CLASS')},
        per_bank_secondary={
            p: {('%d|%g' % (b, c)): per_bank(rows, key(p, b, c), key('RR', b, c))
                for b in BUDGETS for c in CHARGES}
            for p in ('NERR', 'CLASS')},
        oracle=oracle,
        total_solved=total,
        total_solved_never=total_never,
        cost=cost_diagnostic(rows),
        effective=dict(('%d|%g' % (b, c), effective_movable(rows, b, c))
                       for b in BUDGETS for c in CHARGES),
        examples=examples(rows),
        compute=compute,
    )


def check_freeze(path=FREEZE):
    """Refuse to compute unless the frozen module, plan and input rows are the ones on disk."""
    if not Path(path).exists():
        raise SystemExit('no freeze.json: the design is not frozen')
    frozen = json.loads(Path(path).read_text())
    now = hash_inputs()
    if now['module']['sha256'] != frozen['inputs']['module']['sha256']:
        raise SystemExit('module changed after the freeze')
    for bank in BANKS:
        for part in ('blocks', 'verify', 'gen', 'bank_json'):
            a, b = now['banks'][bank][part], frozen['inputs']['banks'][bank][part]
            if (a['sha256'] if isinstance(a, dict) else a) != (b['sha256'] if isinstance(b, dict) else b):
                raise SystemExit('input changed after the freeze: %s/%s' % (bank, part))
    plan = ROOT / 'experiments' / '231-verdict-allocation' / 'PLAN.md'
    if frozen.get('plan', {}).get('sha256') and sha_file(plan) != frozen['plan']['sha256']:
        raise SystemExit('PLAN.md changed after the freeze')
    return frozen


def self_test():
    # Signal
    assert nerr(None) is None
    assert nerr('a error: x\nb error: y\n') == 2
    assert first_error_segment('x error: one\n y error: two') == 'error: one\n y '
    cases = [
        ('/tmp/C.lean:1:1: error: linarith failed to find a contradiction', 'lean_error', 'tactic'),
        ('/tmp/C.lean:1:1: error: failed to synthesize instance\n  OfNat', 'lean_error', 'instance'),
        ('/tmp/C.lean:1:1: error: (deterministic) timeout at `simp`', 'lean_error', 'heartbeat'),
        ('/tmp/C.lean:1:1: error: unsolved goals\ncase h', 'lean_error', 'unsolved'),
        ('/tmp/C.lean:1:1: error: type mismatch\n  a b', 'lean_error', 'type'),
        ("/tmp/C.lean:1:1: error: unknown identifier 'foo'", 'lean_error', 'unknown'),
        ('', 'cpu_limit', 'cpu_limit'),
        (None, 'lean_error', 'missing'),
    ]
    for text, kind, want in cases:
        assert error_class(text, kind) == want, (text, kind, error_class(text, kind))
    # Ordering, including a missing signal last for NERR and the exact CLASS priority.
    row = dict(bank='x', theorem='t', unit=10.0, fresh=False, pool=[
        dict(sample=0, nerr=5, cls='type', blocks=[(3, 0, False)] * 4),
        dict(sample=2, nerr=1, cls='tactic', blocks=[(3, 0, True), (3, 0, False), (3, 0, False), (3, 0, False)]),
        dict(sample=3, nerr=None, cls='missing', blocks=[(3, 0, False)] * 4),
    ])
    assert [a['sample'] for a in order_for(row, 'RR')] == [0, 2, 3]
    assert [a['sample'] for a in order_for(row, 'NERR')] == [2, 0, 3]
    assert [a['sample'] for a in order_for(row, 'CLASS')] == [2, 0, 3]
    # Walk: the first compiling block costs 3 tokens; the stop rule never skips an expensive block.
    assert first_pass(order_for(row, 'NERR'), (0, 1, 2, 3)) == (3.0, 0.0)
    good = dict(bank='x', theorem='w', unit=1.0, fresh=False, pool=[
        dict(sample=0, nerr=9, cls='type', blocks=[(10, 0, False)] * 4),
        dict(sample=1, nerr=1, cls='tactic', blocks=[(1, 0, True)] + [(10, 0, False)] * 3),
    ])
    # RR spends all four 10-token blocks of sample 0 before reaching the pass (41 tokens);
    # NERR reaches the 1-token pass first.
    assert first_pass(order_for(good, 'RR'), (0, 1, 2, 3)) == (41.0, 0.0)
    assert first_pass(order_for(good, 'NERR'), (0, 1, 2, 3)) == (1.0, 0.0)
    assert score_row_simple(good, key('RR', 4, 0.0)) == 0.0
    assert score_row_simple(good, key('NERR', 4, 0.0)) == 1.0
    # AUROC: pairs, ties at 0.5; missing handling.
    a = dict(bank='x', theorem='a', unit=1.0, fresh=False, pool=[
        dict(sample=0, nerr=2, cls='tactic', blocks=[(1, 0, True)] * 4),
        dict(sample=1, nerr=2, cls='type', blocks=[(1, 0, False)] * 4),
        dict(sample=2, nerr=3, cls='type', blocks=[(1, 0, False)] * 4),
        dict(sample=3, nerr=None, cls='missing', blocks=[(1, 0, False)] * 4),
    ])
    num, den, both = auroc_numerator([a], None)
    assert both == 1 and den == 2 and abs(num / den - 0.75) < 1e-12
    num0, den0, _ = auroc_numerator([a], 0)
    assert den0 == 3 and abs(num0 / den0 - (1.0 + 0.5) / 3) < 1e-12
    # Bootstrap on a hand-checkable constant difference.
    fake = [dict(bank='b', theorem=str(i), scores={'a': 1.0, 'b': 0.0}) for i in range(4)]
    c = contrast(fake, 'a', 'b')
    assert abs(c['point_pp'] - 100.0) < 1e-9 and abs(c['lo_pp'] - 100.0) < 1e-9
    z = [dict(bank='b', theorem=str(i), scores={'a': 0.5, 'b': 0.5}) for i in range(4)]
    assert abs(contrast(z, 'a', 'b')['point_pp']) < 1e-12
    # Holm.
    assert holm({'a': 0.01, 'b': 0.04}) == {'a': 0.02, 'b': 0.04}
    # End-to-end plumbing on synthetic rows: every analysis path must run without touching data.
    synth = []
    for bank, name, fresh, passed in (
            ('goedel-minif2f', 't1', False, (True, False)),
            ('goedel-proofnet', 't2', False, (False, False)),
            ('deepseek-minif2f', 't3', True, (True, True))):
        row = dict(bank=bank, theorem=name, unit=1.0, fresh=fresh, always=False, pool=[
            dict(sample=i, nerr=1 if passed[i] else 5, cls='tactic' if passed[i] else 'type',
                 first_error='error: synthetic',
                 blocks=[(1, 0, passed[i])] + [(1, 0, False)] * 3) for i in range(2)])
        row['scores'] = row_scores(row)
        synth.append(row)
    flow = dict(bank_rows_total=3, with_pool=3, excluded=0, excluded_always_solved=0,
                excluded_mixed_solved=0, excluded_never_solved=0, fresh_solved=1, never_solved=2)
    result = analysis(synth, flow)
    assert result['primary']['read'] in ('POWERED', 'NULL')
    assert result['population']['rows'] == 3 and result['population']['both_outcome_rows'] >= 1
    assert 'cost' in result and 'total_solved_never' in result
    print('self-test ok')


def score_row_simple(row, k):
    """Score one row at one key without the permutation loop (used by the self-test)."""
    policy, budget, charge = k.split('|')
    budget, charge = int(budget), float(charge)
    got = first_pass(order_for(row, policy), (0, 1, 2, 3))
    cap = budget * row['unit'] * (1 + 1e-9)
    return 1.0 if got is not None and got[0] + charge * got[1] <= cap else 0.0


def analyse(args):
    check_freeze(args.freeze)
    out = Path(args.out)
    if out.exists():
        raise SystemExit('%s exists: the analysis runs once' % out)
    all_rows = [r for bank in BANKS for r in theorem_rows(bank)]
    flow = flow_counts(all_rows)
    rows = [r for r in all_rows if r['pool']]
    validate_population(rows)
    rows = [dict(row, scores=row_scores(row)) for row in rows]
    result = analysis(rows, flow)
    result['inputs'] = {'module_sha256': sha_file(Path(__file__).resolve()),
                        'freeze': str(args.freeze)}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + '\n')
    print(json.dumps(dict(primary=result['primary'],
                          population=result['population']['both_outcome'],
                          compute=result['compute']), indent=1))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--self-test', action='store_true')
    sub = p.add_subparsers(dest='cmd')
    a = sub.add_parser('analyse')
    a.add_argument('--out', required=True)
    a.add_argument('--freeze', default=str(FREEZE))
    a.set_defaults(func=analyse)
    h = sub.add_parser('hash-inputs')
    h.set_defaults(func=lambda args: print(json.dumps(hash_inputs(), indent=1)))
    args = p.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if not getattr(args, 'func', None):
        p.error('choose a command')
    args.func(args)


if __name__ == '__main__':
    main()
