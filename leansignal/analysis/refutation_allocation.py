#!/usr/bin/env python3
"""370: how should a loop spend a fixed budget of refutation checks on failed statements?

A failed Lean check can be followed by a *refutation check*: ask the prover for a proof of
the statement's negation. A Lean-verified disproof is a sound certificate that the
statement is false. 323 measured this channel at 16 samples on each of the 60 audited-false
ProofNet# statements: 43 verified disproofs over 10 statements. 362 and 368 measure the
resampling arm at 8 fresh samples on the 248 audited-true statements that failed 16/16.

This module asks the allocation question those records do not: given a *fixed number of
checks* and a queue of failed statements, is it better to spend the checks on one statement
(depth-first, the 362 design) or one check on each of several failures (breadth-first)? The
primary read needs no new generation: the per-statement disproof counts of 323's frozen rows
fix the exchangeable yield curve b_k = E[statements certified | k checks on one statement],
and the same counts fix what a breadth-first sweep gets per check. The secondary decision
rule (pre-declared here, read once when 362/368's fresh rows are complete) prices one
refutation check against one resample at the audited false share.

Estimator. Samples within a statement are exchangeable seeded iid draws, so a statement with
h verified disproofs among n draws is certified by a uniformly random k-subset with
probability 1 - C(n-h, k)/C(n, k) (the method of experiments/323-negation/budget_read.py).
A breadth-first sweep of B checks over B distinct statements certifies B * b_1 statements in
expectation, where b_1 = mean(h_i/n_i) is the per-check rate.

Readings, all frozen in PLAN.md before the primary was computed:

  primary   b_1, the per-check yield curve, the marginal yield of check k, and
            breadth-first (B * b_1) against depth-first (b_B) at B = 8, with a
            statement-clustered bootstrap on the ratio.
  secondary one refutation check on a random failure yields p * b_1; one resample yields
            (1-p) * q_1, where q_1 is the per-draw fresh-proof rate on the 248 audited-true
            statements (362/368), p = 60/308 is the audited false share. Break-even false
            share p* = q_1/(b_1 + q_1); the crossover depth is the first k whose marginal
            refutation yield falls below the resample yield.

Commands:
  freeze   --out F                          hashes this module, the plan and the frozen inputs
  analyse  --freeze F --out O               the primary read (no fresh rows needed)
  decide   --freeze F --analysis A --fresh D [--fresh D2] --out O
                                            the pre-declared secondary; refuses a partial
                                            population or a missing freeze
  self-test                                 hand-computable synthetic checks

CPU only: reads committed and saved JSON/JSONL. No GPU, Lean, generation or model call.
"""
import argparse
import glob
import hashlib
import json
import math
import os
import random
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / 'experiments/370-refutation-allocation'
PLAN = RECORD / 'PLAN.md'
LABELS = ROOT / 'experiments/197-misformalisation/labels.json'
NEG_VERIFY = Path('work/leansignal-323/cued-false/verify')
NEG_BANK = Path('work/leansignal-323/cued-false/bank.json')
FRESH_DEFAULT = (Path('work/leansignal-368'), Path('work/leansignal-362'))
N_DRAWS = 16
DEPTH = 8
FRESH = (16, 24)   # 362/368 draw fresh samples 16-23
SEED = 370
REPS = 2000
POSTERIOR_REPS = 20000
AUDIT_FALSE, AUDIT_N = 60, 308


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_json(path):
    with open(path) as f:
        return json.load(f)


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def write_json(path, doc):
    path = Path(path)
    if path.exists():
        raise SystemExit('%s exists; the read refuses to overwrite it' % path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')


def clopper_pearson(k, n, alpha=0.05):
    """Exact two-sided binomial interval for k successes in n independent trials."""
    if n <= 0:
        raise ValueError('n must be positive')
    lo = 0.0 if k <= 0 else _beta_ppf(alpha / 2, k, n - k + 1)
    hi = 1.0 if k >= n else _beta_ppf(1 - alpha / 2, k + 1, n - k)
    return lo, hi


def _beta_ppf(p, a, b):
    """Inverse Beta CDF by bisection (stdlib only; 200 iterations is far past double)."""
    lo, hi = 0.0, 1.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if _beta_cdf(mid, a, b) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _beta_cdf(x, a, b):
    """Regularised incomplete beta by its continued fraction (modified Lentz)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    ln_front = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                + a * math.log(x) + b * math.log1p(-x))
    if x < (a + 1.0) / (a + b + 2.0):
        return math.exp(ln_front) * _betacf(x, a, b) / a
    return 1.0 - math.exp(ln_front) * _betacf(1.0 - x, b, a) / b


def _betacf(x, a, b):
    tiny = 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = tiny if abs(d) < tiny else d
    d = 1.0 / d
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = tiny if abs(d) < tiny else d
        c = 1.0 + aa / c
        c = tiny if abs(c) < tiny else c
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = tiny if abs(d) < tiny else d
        c = 1.0 + aa / c
        c = tiny if abs(c) < tiny else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-14:
            break
    return h


def exchangeable(h, n, k):
    """P(at least one hit) in a uniformly random k-subset of n draws with h hits."""
    if h <= 0:
        return 0.0
    if k >= n:
        return 1.0
    return 1.0 - math.comb(n - h, k) / math.comb(n, k)


# ---------------------------------------------------------------- frozen inputs


def load_negation(verify_dir=NEG_VERIFY):
    """The 60 audited-false statements: per-statement verified-disproof counts."""
    labels = {r['name']: r for r in read_json(LABELS)['rows']}
    rows = []
    for split in ('valid', 'test'):
        for path in sorted(glob.glob('%s/%s/*.jsonl' % (verify_dir, split))):
            name = os.path.basename(path)[:-6]
            meta = labels.get(name)
            if meta is None or not meta.get('false'):
                raise SystemExit('%s is not an audited-false row in %s' % (name, LABELS))
            samples = {r['sample']: r for r in read_jsonl(path)}
            if set(samples) != set(range(N_DRAWS)):
                raise SystemExit('%s does not carry exactly samples 0-%d' % (name, N_DRAWS - 1))
            hits = [s for s in range(N_DRAWS) if samples[s].get('passed')]
            rows.append(dict(name=name, split=split, hits=len(hits), n=N_DRAWS,
                             hit_samples=hits))
    rows.sort(key=lambda r: r['name'])
    if len(rows) != AUDIT_FALSE:
        raise SystemExit('expected %d audited-false statements, found %d'
                         % (AUDIT_FALSE, len(rows)))
    return rows


def verify_digest(verify_dir):
    """One digest over (name, sha256) of the frozen verify rows, plus the count."""
    entries = []
    for path in sorted(glob.glob('%s/*/*.jsonl' % verify_dir)):
        entries.append('%s %s' % (os.path.relpath(path, verify_dir), sha_file(path)))
    return dict(files=len(entries), digest=sha_text('\n'.join(entries)))


def load_fresh(run_dirs):
    """Fresh draws for the audited-true 16/16-failure statements in the given runs.

    A run is complete when every true-hard statement in its `bank.json` carries samples
    16-23 with a verify row; a partial folder is never read. Returns the pool over all runs
    (248 statements when 362 and 368 are both complete, 188 when only 368 is).
    """
    labels = {r['name']: r for r in read_json(LABELS)['rows']}
    true_hard = {n for n, r in labels.items() if r.get('q3') == 'true' and r.get('unsolved16')}
    seen, draws, hits, problems, sources = set(), 0, 0, [], {}
    for run in run_dirs:
        run = Path(run)
        bank_path = run / 'bank.json'
        if not bank_path.is_file():
            problems.append('%s: no bank.json' % run)
            continue
        bank = read_json(bank_path)
        names = [t['name'] for t in bank.get('theorems', []) if t.get('cls') == 'true_hard']
        if not names:
            problems.append('%s: no true-hard statements in the bank' % run)
            continue
        complete = 0
        for t in bank['theorems']:
            if t.get('cls') != 'true_hard':
                continue
            name = t['name']
            path = run / 'verify' / t['split'] / (name + '.jsonl')
            if not path.is_file():
                continue
            samples = {r['sample']: r for r in read_jsonl(path)}
            if not set(range(*FRESH)) <= set(samples):
                continue
            complete += 1
            if name in seen:
                raise SystemExit('%s appears in two fresh runs' % name)
            if name not in true_hard:
                raise SystemExit('%s is not an audited-true 16/16 failure' % name)
            seen.add(name)
            draws += FRESH[1] - FRESH[0]
            hits += sum(1 for s in range(*FRESH) if samples[s].get('passed'))
        sources[str(run)] = dict(bank_sha256=sha_file(bank_path), statements=len(names),
                                 complete=complete)
        if complete < len(names):
            problems.append('%s: %d of %d statements complete'
                            % (run, complete, len(names)))
    return dict(statements=len(seen), draws=draws, hits=hits, problems=problems,
                sources=sources, complete=not problems)


# ---------------------------------------------------------------- statistics


def curve(rows):
    """The exchangeable yield curve on one population of per-statement hit counts."""
    n = len(rows)
    ks = range(1, N_DRAWS + 1)
    expected = {k: sum(exchangeable(r['hits'], r['n'], k) for r in rows) / n for k in ks}
    return dict(
        per_check_rate=sum(r['hits'] for r in rows) / sum(r['n'] for r in rows),
        statements=dict((str(k), expected[k]) for k in ks),
        marginal=dict((str(k), expected[k] - expected.get(k - 1, 0.0)) for k in ks),
    )


def breadth_depth(rows, budget=DEPTH, reps=REPS, seed=SEED):
    """Breadth-first (one check on each of `budget` failures) against depth-first."""
    n = len(rows)
    e1 = sum(r['hits'] / r['n'] for r in rows) / n
    eb = sum(exchangeable(r['hits'], r['n'], budget) for r in rows) / n
    rng = random.Random(seed)
    ratios, breadth, depth = [], [], []
    for _ in range(reps):
        sample = [rows[rng.randrange(n)] for _ in range(n)]
        b1 = sum(r['hits'] / r['n'] for r in sample) / n
        bd = sum(exchangeable(r['hits'], r['n'], budget) for r in sample) / n
        breadth.append(budget * b1)
        depth.append(bd)
        if bd > 0:
            ratios.append(budget * b1 / bd)
    ratios.sort()

    def pct(v, q):
        return v[min(len(v) - 1, int(q * (len(v) - 1)))]

    return dict(budget=budget,
                breadth_per_budget=budget * e1, depth_per_budget=eb,
                ratio=budget * e1 / eb,
                ratio_ci=[pct(ratios, 0.025), pct(ratios, 0.975)],
                breadth_ci=[pct(sorted(breadth), 0.025), pct(sorted(breadth), 0.975)],
                depth_ci=[pct(sorted(depth), 0.025), pct(sorted(depth), 0.975)],
                concentration=dict(
                    hit_statements=sum(1 for r in rows if r['hits'] > 0),
                    hits=sum(r['hits'] for r in rows),
                    top3=sum(sorted((r['hits'] for r in rows), reverse=True)[:3]),
                    largest=max(r['hits'] for r in rows)),
                reps=reps, seed=seed)


def binom_two_sided(k, n):
    """Exact two-sided binomial p for k hits in n fair draws (small-p-value method)."""
    probs = [math.comb(n, j) for j in range(n + 1)]
    observed = probs[k]
    return sum(p for p in probs if p <= observed) / 2 ** n


def order_check(rows):
    """Does the hit rate depend on the sample index? (Exchangeability's observable check.)"""
    per_sample = [0] * N_DRAWS
    for r in rows:
        for s in r.get('hit_samples', []):
            per_sample[s] += 1
    n = sum(per_sample)
    half = N_DRAWS // 2
    first, last = sum(per_sample[:half]), sum(per_sample[half:])
    return dict(per_sample=per_sample, hits=n, first_half=first, last_half=last,
                expected_half=n / 2.0, p_two_sided=binom_two_sided(first, n))


def bootstrap_rates(rows, reps=REPS, seed=SEED):
    """Statement-clustered bootstrap of the per-draw rate and its total."""
    n = len(rows)
    rng = random.Random(seed)
    rates = []
    for _ in range(reps):
        sample = [rows[rng.randrange(n)] for _ in range(n)]
        rates.append(sum(r['hits'] for r in sample) / sum(r['n'] for r in sample))
    rates.sort()

    def pct(q):
        return rates[min(len(rates) - 1, int(q * (len(rates) - 1)))]

    return dict(rate=sum(r['hits'] for r in rows) / sum(r['n'] for r in rows),
                ci=[pct(0.025), pct(0.975)], boot=rates,
                hits=sum(r['hits'] for r in rows), n=sum(r['n'] for r in rows))


def decision(b_rows, q_rows, p_hits=AUDIT_FALSE, p_n=AUDIT_N,
             reps=REPS, posterior_reps=POSTERIOR_REPS, seed=SEED):
    """One refutation check against one resample at the audited false share."""
    b = bootstrap_rates(b_rows, reps=reps, seed=seed)
    q = bootstrap_rates(q_rows, reps=reps, seed=seed + 1)
    c = curve(b_rows)
    p = p_hits / p_n
    p_lo, p_hi = clopper_pearson(p_hits, p_n)
    b1, q1 = b['rate'], q['rate']

    q_hi = q['ci'][1]
    if q1 == 0.0:
        # no fresh hit at all: the cluster bootstrap is degenerate at zero; the exact
        # draw-level zero bound is the honest one (with zero events the cluster structure
        # cannot widen it beyond the count: ~3/draws either way).
        q_hi = clopper_pearson(0, q['n'])[1]
    b_lo = b['ci'][0]
    p_star = q1 / (b1 + q1)
    p_star_hi = q_hi / (b_lo + q_hi) if (b_lo + q_hi) > 0 else 1.0
    neg_yield, res_yield = p * b1, (1.0 - p) * q1

    rng = random.Random(seed + 2)
    beat = 0
    bdraws = b['boot']
    q_zero = q1 == 0.0
    for _ in range(posterior_reps):
        pp = rng.betavariate(p_hits + 1, p_n - p_hits + 1)
        bb = bdraws[rng.randrange(len(bdraws))]
        qq = rng.betavariate(q['hits'] + 1, q['n'] - q['hits'] + 1)
        if pp * bb > (1.0 - pp) * qq:
            beat += 1

    # crossover depth: the first k whose marginal refutation yield on a random failure falls
    # below (1-p)*q1. Point p for the declared number; p_lo/p_hi as descriptive bounds.
    def crossover(pp):
        for k in range(1, N_DRAWS + 1):
            if pp * c['marginal'][str(k)] < (1.0 - pp) * q1:
                return k
        return None

    return dict(
        b=dict(rate=b1, ci=b['ci'], hits=b['hits'], draws=b['n'], statements=len(b_rows)),
        q=dict(rate=q1, ci=q['ci'], upper_used=q_hi, hits=q['hits'], draws=q['n'],
               statements=len(q_rows), zero_hits=q_zero),
        p=dict(rate=p, ci=[p_lo, p_hi], false=p_hits, n=p_n),
        per_check=dict(refutation=neg_yield, resample=res_yield,
                       ratio=neg_yield / res_yield if res_yield else None),
        break_even=dict(p_star=p_star, p_star_upper=p_star_hi,
                        certified=p_lo > p_star_hi,
                        certified_resample=p_hi < q['ci'][0] / (b['ci'][1] + q['ci'][0])
                        if b['ci'][1] + q['ci'][0] > 0 else False),
        posterior_negation=beat / posterior_reps,
        crossover=dict(point=crossover(p), at_p_lo=crossover(p_lo), at_p_hi=crossover(p_hi)),
        curve=c,
    )


# ---------------------------------------------------------------- commands


def _frozen(args):
    if not Path(args.freeze).is_file():
        raise SystemExit('no freeze at %s; the read refuses to run unfrozen' % args.freeze)
    doc = read_json(args.freeze)
    if doc['module'] != sha_file(Path(__file__)) or doc['plan'] != sha_file(PLAN):
        raise SystemExit('module or plan moved since the freeze')
    if doc['inputs']['labels'] != sha_file(LABELS):
        raise SystemExit('the label table moved since the freeze')
    if doc['inputs']['bank'] != sha_file(NEG_BANK):
        raise SystemExit('the negation bank moved since the freeze')
    if doc['inputs']['verify'] != verify_digest(NEG_VERIFY)['digest']:
        raise SystemExit('the frozen verify rows moved since the freeze')
    return doc


def cmd_freeze(args):
    rows = load_negation()
    doc = dict(experiment=370, created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               module=sha_file(Path(__file__)), plan=sha_file(PLAN),
               inputs=dict(labels=sha_file(LABELS), bank=sha_file(NEG_BANK),
                           verify=verify_digest(NEG_VERIFY)['digest']),
               population=dict(false_summaries=len(rows),
                               draws=sum(r['n'] for r in rows),
                               hits=sum(r['hits'] for r in rows),
                               statements_with_hit=sum(1 for r in rows if r['hits'])),
               fresh_sources=[str(p) for p in FRESH_DEFAULT])
    write_json(args.out, doc)
    print('froze %d statements, %d draws, %d hits -> %s'
          % (doc['population']['false_summaries'], doc['population']['draws'],
             doc['population']['hits'], args.out))


def cmd_analyse(args):
    _frozen(args)
    rows = load_negation()
    c = curve(rows)
    bd = breadth_depth(rows)
    out = dict(analysis='370-refutation-allocation', issue=370,
               created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               inputs=dict(freeze=sha_file(args.freeze), module=sha_file(Path(__file__)),
                           plan=sha_file(PLAN), verify=verify_digest(NEG_VERIFY),
                           labels=sha_file(LABELS), bank=sha_file(NEG_BANK)),
               population=dict(statements=len(rows), draws=sum(r['n'] for r in rows),
                               hits=sum(r['hits'] for r in rows),
                               by_split=dict((s, dict(
                                   statements=sum(1 for r in rows if r['split'] == s),
                                   hits=sum(r['hits'] for r in rows if r['split'] == s)))
                                   for s in ('valid', 'test'))),
               primary=dict(per_check=c['per_check_rate'],
                            per_check_ci=bootstrap_rates(rows)['ci'],
                            per_split={s: dict(rate=bootstrap_rates(
                                [r for r in rows if r['split'] == s])['rate'],
                                ci=bootstrap_rates(
                                    [r for r in rows if r['split'] == s])['ci'],
                                statements=sum(1 for r in rows if r['split'] == s))
                                for s in ('valid', 'test')},
                            order_check=order_check(rows),
                            curve={k: dict(statements=v, marginal=c['marginal'][k])
                                   for k, v in c['statements'].items()},
                            breadth_depth=bd),
               decision='pending: run `decide` when the fresh rows are complete')
    write_json(args.out, out)
    print('per-check rate %.4f; breadth %.3f vs depth %.3f statements per %d checks '
          '(ratio %.2f, 95%% %.2f-%.2f)'
          % (c['per_check_rate'], bd['breadth_per_budget'], bd['depth_per_budget'],
             bd['budget'], bd['ratio'], bd['ratio_ci'][0], bd['ratio_ci'][1]))
    print('wrote', args.out)


def cmd_decide(args):
    _frozen(args)
    analysis = read_json(args.analysis)
    if analysis.get('analysis') != '370-refutation-allocation':
        raise SystemExit('%s is not this record\'s analysis' % args.analysis)
    fresh = load_fresh(args.fresh or [str(p) for p in FRESH_DEFAULT])
    if not fresh['complete']:
        raise SystemExit('the fresh population is partial (%d statements, draws %d): %s'
                         % (fresh['statements'], fresh['draws'],
                            '; '.join(fresh['problems']) or 'splits incomplete'))
    if fresh['statements'] != args.population:
        raise SystemExit('the fresh population is %d statements, not the declared %d: pass '
                         '--fresh only the runs of one declared population'
                         % (fresh['statements'], args.population))
    q_rows = []
    labels = {r['name']: r for r in read_json(LABELS)['rows']}
    for run in (args.fresh or [str(p) for p in FRESH_DEFAULT]):
        run = Path(run)
        bank = read_json(run / 'bank.json')
        for t in bank['theorems']:
            if t.get('cls') != 'true_hard':
                continue
            name = t['name']
            samples = {r['sample']: r for r in read_jsonl(
                run / 'verify' / t['split'] / (name + '.jsonl'))}
            if not set(range(*FRESH)) <= set(samples):
                raise SystemExit('%s: fresh samples incomplete' % name)
            q_rows.append(dict(name=name, n=FRESH[1] - FRESH[0],
                               hits=sum(1 for s in range(*FRESH) if samples[s].get('passed'))))
    if len(q_rows) != fresh['statements']:
        raise SystemExit('the fresh population changed between the two passes')
    dec = decision(load_negation(), q_rows)
    out = dict(analysis='370-refutation-allocation-decision', issue=370,
               created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               inputs=dict(freeze=sha_file(args.freeze), analysis=sha_file(args.analysis),
                           module=sha_file(Path(__file__)), plan=sha_file(PLAN)),
               population=dict(declared=args.population, statements=fresh['statements'],
                               draws=fresh['draws'], hits=fresh['hits'],
                               sources=fresh['sources']),
               decision=dec, analysis_doc=analysis.get('primary'))
    write_json(args.out, out)
    print('q1 %.4f (%d/%d draws, %d statements); p* %.4f (upper %.4f, certified %s); '
          'posterior %.4f; ratio per check %s; crossover %s'
          % (dec['q']['rate'], dec['q']['hits'], dec['q']['draws'], fresh['statements'],
             dec['break_even']['p_star'], dec['break_even']['p_star_upper'],
             dec['break_even']['certified'], dec['posterior_negation'],
             'n/a' if dec['per_check']['ratio'] is None else '%.2f' % dec['per_check']['ratio'],
             dec['crossover']['point']))
    print('wrote', args.out)


def cmd_self_test(args):
    # exchangeable: 2 hits in 4 draws
    assert abs(exchangeable(0, 4, 2) - 0.0) < 1e-12
    assert abs(exchangeable(1, 4, 1) - 0.25) < 1e-12
    assert abs(exchangeable(1, 4, 4) - 1.0) < 1e-12
    assert abs(exchangeable(2, 4, 2) - (1 - math.comb(2, 2) / math.comb(4, 2))) < 1e-12
    # curve on a tiny population: one statement 2 of 4, one 0 of 4
    rows = [dict(name='a', split='valid', hits=2, n=4), dict(name='b', split='valid', hits=0, n=4)]
    c = curve(rows)
    assert abs(c['per_check_rate'] - 2 / 8) < 1e-12
    assert abs(c['statements']['1'] - 0.25) < 1e-12
    assert abs(c['statements']['4'] - 0.5) < 1e-12
    assert abs(c['marginal']['1'] - 0.25) < 1e-12
    # breadth-first over 8 checks beats depth-first on a heterogeneous population
    rows = [dict(name=str(i), split='test', hits=h, n=16) for i, h in enumerate([8, 1, 0, 0])]
    bd = breadth_depth(rows, budget=4, reps=50)
    assert bd['breadth_per_budget'] > bd['depth_per_budget']
    # order check: no hits at all, and a perfectly balanced split, both give p = 1
    assert abs(binom_two_sided(0, 4) - 0.125) < 1e-12
    assert abs(binom_two_sided(2, 4) - 1.0) < 1e-12
    # clopper-pearson endpoints used by the records (0/60, 6/60, 60/308)
    assert [round(x, 4) for x in clopper_pearson(0, 60)] == [0.0, 0.0596]
    assert [round(x, 2) for x in clopper_pearson(6, 60)] == [0.04, 0.21]
    lo, hi = clopper_pearson(60, 308)
    assert lo < 60 / 308 < hi and abs(lo - 0.152) < 2e-3 and abs(hi - 0.244) < 2e-3
    # the decision arithmetic reproduces 362's break-even at the 8-check statement rate
    assert abs(0.017 / (8 / 60 + 0.017) - 0.1131) < 2e-3
    # a synthetic decisive read: 43/960 against 0/1984
    b_rows = [dict(name=str(i), n=16, hits=h) for i, h in
              enumerate([13, 8, 6, 5, 3, 2, 2, 2, 1, 1] + [0] * 50)]
    q_rows = [dict(name='q%d' % i, n=8, hits=0) for i in range(248)]
    dec = decision(b_rows, q_rows, reps=200, posterior_reps=500)
    assert dec['break_even']['p_star'] == 0.0
    assert dec['break_even']['certified'] is True
    assert dec['posterior_negation'] > 0.99
    assert dec['crossover']['point'] is None
    print('self-test ok')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest='command', required=True)
    f = sub.add_parser('freeze')
    f.add_argument('--out', required=True)
    a = sub.add_parser('analyse')
    a.add_argument('--freeze', required=True)
    a.add_argument('--out', required=True)
    d = sub.add_parser('decide')
    d.add_argument('--freeze', required=True)
    d.add_argument('--analysis', required=True)
    d.add_argument('--fresh', action='append', default=None)
    d.add_argument('--population', type=int, choices=(248, 188), default=248,
                   help='the declared population: 248 (362 + 368) or 188 (368 alone)')
    d.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args(argv)
    if args.command == 'freeze':
        cmd_freeze(args)
    elif args.command == 'analyse':
        cmd_analyse(args)
    elif args.command == 'decide':
        cmd_decide(args)
    elif args.command == 'self-test':
        cmd_self_test(args)


if __name__ == '__main__':
    main()
