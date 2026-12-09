#!/usr/bin/env python3
"""371: can the prover's own confidence route the refutation search?

A failed Lean check can be followed by a refutation check: ask the prover for a proof of the
statement's negation and let Lean certify it. 323 generated 16 cued negation attempts for each
of 60 audited-false ProofNet# statements and Lean verified 43 of the 960 attempts, over 10
statements. Generation is the expensive part of a check (about 13,400 tokens per attempt against
seconds of Lean CPU), so a loop that has generated a batch can still choose which attempt to
verify; that saves Lean checks, not generation, and the saving is small in absolute cost. The
question here is the signal question behind that choice: does the prover's own chosen-token
confidence rank the attempts Lean accepts above the ones it rejects?

This module reads the frozen attempts' teacher-forced per-token probabilities (feature pass
`prefill-v1`, same model and prompt) and asks two questions, both frozen in PLAN.md before the
feature existed:

  read 1  does `confidence_body` (record 365's proof-body mean log-probability) rank a verified
          attempt above a failed one within a statement? Pair-weighted within-statement AUROC over
          the 10 statements with both classes, 2,000-replicate statement-clustered bootstrap.
  read 2  if the loop checks the first m attempts of each statement in confidence order, how many
          of the 60 statements are certified at m = 1? One-sided exact Poisson-binomial p under
          the null that the m-subset is uniform over a statement's aligned attempts. The free
          baselines (`body_tokens`, `code_frac`, `output_tokens`) and sample order are reported
          beside it.

Verdicts are fixed in PLAN.md: read 1 is USABLE at a lower bound of 0.55, ABOVE CHANCE above
0.50, else NOT DETECTED; read 2 is ROUTES iff p < 0.05 at m = 1.

Commands:
  freeze  --out F                  hashes this module, the plan and the frozen run inputs
  analyse --freeze F --out O       the read; refuses without the freeze and a complete feature set
  self-test                        hand-computable synthetic checks

CPU only: reads saved generations, verifier rows and the extracted per-token arrays. No GPU, Lean,
generation or model call.
"""
import argparse
import hashlib
import json
import math
import random
import time
from pathlib import Path

import numpy as np

from leansignal.analysis.body_confidence import MIN_BODY, block_span, body_span
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.harness.rollouts import read_jsonl

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / 'experiments/371-refutation-confidence'
PLAN = RECORD / 'PLAN.md'
RUN = Path('work/leansignal-323/cued-false')
FEATURES = dict(valid=Path('work/leansignal-371/features-valid'),
                test=Path('work/leansignal-371/features-test'))
SPLITS = ('valid', 'test')
N_STATEMENTS, N_ATTEMPTS = 60, 960
REPS, SEED = 2000, 371
BUDGETS = (1, 2, 4, 8)
KEYS = ('confidence_body', 'body_tokens', 'code_frac', 'output_tokens')
# direction +1: larger is better; -1: smaller is better. Fixed in PLAN.md.
DIRECTION = dict(confidence_body=1.0, body_tokens=-1.0, code_frac=1.0, output_tokens=-1.0)
PRIMARY = 'confidence_body'
ROUTER = 'confidence_body'


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_json(path):
    with open(path) as f:
        return json.load(f)


def write_json(path, doc):
    path = Path(path)
    if path.exists():
        raise SystemExit('%s exists; the read refuses to overwrite it' % path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')


def digest_files(paths, base=None):
    base = Path(RUN) if base is None else Path(base)
    entries = ['%s %s' % (Path(p).relative_to(base), sha_file(p)) for p in sorted(paths)]
    return dict(files=len(entries), digest=sha_text('\n'.join(entries)))


def run_inputs():
    bank, protocol = RUN / 'bank.json', RUN / 'protocol.json'
    if not bank.is_file() or not protocol.is_file():
        raise SystemExit('the frozen 323 run is not at %s' % RUN)
    gen = [p for split in SPLITS for p in sorted((RUN / 'gen' / split).glob('*.jsonl'))]
    verify = [p for split in SPLITS for p in sorted((RUN / 'verify' / split).glob('*.jsonl'))]
    return dict(bank=sha_file(bank), protocol=sha_file(protocol),
                gen=digest_files(gen), verify=digest_files(verify))


def load_verdicts():
    verdicts = {}
    for split in SPLITS:
        for path in sorted((RUN / 'verify' / split).glob('*.jsonl')):
            for r in read_jsonl(path):
                key = (path.stem, int(r['sample']))
                if key in verdicts:
                    raise SystemExit('duplicate verdict for %s/%d' % key)
                verdicts[key] = bool(r.get('passed'))
    return verdicts


def feature_index():
    """(name, sample) -> index row, over both splits and both feature directories."""
    index = {}
    for split in SPLITS:
        path = FEATURES[split] / split / 'index.jsonl'
        if not path.is_file():
            raise SystemExit('no feature index at %s; run the extraction first' % path)
        for r in read_jsonl(path):
            key = (r['name'], int(r['sample']))
            if key in index:
                raise SystemExit('duplicate feature row for %s/%d' % key)
            index[key] = dict(r, _file=str(FEATURES[split] / split / r['file']))
    if len(index) != N_ATTEMPTS:
        raise SystemExit('feature index covers %d of %d attempts' % (len(index), N_ATTEMPTS))
    return index


def attempts():
    """Compact per-attempt score rows; the large token lists are released per statement."""
    bank = read_json(RUN / 'bank.json')
    theorems = {t['name']: t for t in bank.get('theorems', [])}
    if len(theorems) != N_STATEMENTS:
        raise SystemExit('the run bank has %d statements, expected %d' % (len(theorems), N_STATEMENTS))
    verdicts = load_verdicts()
    index = feature_index()
    tb = token_bytes(TOKENIZERS['goedel'])
    rows, seen = [], set()
    for split in SPLITS:
        for path in sorted((RUN / 'gen' / split).glob('*.jsonl')):
            name = path.stem
            if name not in theorems:
                raise SystemExit('%s is not in the run bank' % name)
            for g in read_jsonl(path):
                key = (name, int(g['sample']))
                if key in seen:
                    raise SystemExit('duplicate generation row for %s/%d' % key)
                seen.add(key)
                if key not in verdicts:
                    raise SystemExit('no verify row for %s/%d' % key)
                row = dict(name=name, split=split, sample=key[1],
                           output_tokens=int(g['output_tokens']),
                           verified=verdicts[key], reason='ok')
                if key not in index:
                    row['reason'] = 'missing_feature'
                else:
                    idx = index[key]
                    if (idx['token_ids_sha256'] != sha_text(json.dumps(g['token_ids']))
                            or int(idx['prompt_tokens']) != int(g['prompt_tokens'])
                            or int(idx['output_tokens']) != len(g['token_ids'])):
                        row['reason'] = 'mismatch'
                    else:
                        lp = np.asarray(np.load(idx['_file'])['logprob'], dtype=float)
                        if len(lp) != len(g['token_ids']) or len(lp) != int(g['output_tokens']):
                            row['reason'] = 'mismatch'
                        else:
                            span, kspan = body_span(g['text'], g['token_ids'], tb), block_span(g['text'], g['token_ids'], tb)
                            if span is None or kspan is None:
                                row['reason'] = 'no_align'
                            elif span[1] - span[0] < MIN_BODY:
                                row['reason'] = 'short_body'
                            else:
                                t0, t1 = span
                                k0, k1 = kspan
                                body = lp[t0:t1]
                                row.update(
                                    confidence_body=float(body.mean()),
                                    body_tokens=float(t1 - t0),
                                    code_frac=float((k1 - k0) / len(lp)),
                                    output_tokens=float(len(lp)),
                                    confidence_whole=float(lp.mean()),
                                    confidence_early=float(body[:max(MIN_BODY, len(body) // 5)].mean()))
                rows.append(row)
    if len(rows) != N_ATTEMPTS:
        raise SystemExit('read %d attempts, expected %d' % (len(rows), N_ATTEMPTS))
    missing = set(verdicts) - seen
    if missing:
        raise SystemExit('%d verify rows have no generation row' % len(missing))
    if set(index) != seen:
        raise SystemExit('the feature index does not cover exactly the %d generation rows' % len(seen))
    for reason in ('missing_feature', 'mismatch'):
        bad = [r for r in rows if r['reason'] == reason]
        if bad:
            raise SystemExit('%d rows are %s; the read refuses a misaligned feature set (first: %s/%d)'
                             % (len(bad), reason, bad[0]['name'], bad[0]['sample']))
    return rows


def by_statement(rows):
    out = {}
    for r in rows:
        out.setdefault(r['name'], []).append(r)
    return out


def defined(rows):
    return [r for r in rows if r['reason'] == 'ok']


# ---------------------------------------------------------------- statistics


def auroc_contributions(groups, key):
    """Per-statement (AUROC, pairs) over verified-vs-failed aligned attempts."""
    out = []
    for name in sorted(groups):
        rs = defined(groups[name])
        vs = [r[key] for r in rs if r['verified']]
        fs = [r[key] for r in rs if not r['verified']]
        if not vs or not fs:
            continue
        pairs = len(vs) * len(fs)
        wins = sum(1.0 if (v - f) * DIRECTION[key] > 0 else 0.5 if v == f else 0.0
                   for v in vs for f in fs)
        out.append((name, wins / pairs, pairs))
    return out


def weighted(contribs):
    pairs = sum(p for _, _, p in contribs)
    if not pairs:
        return None
    return sum(a * p for _, a, p in contribs) / pairs


def bootstrap(contribs, reps=REPS, seed=SEED):
    if not contribs:
        return None
    rng = random.Random(seed)
    n = len(contribs)
    values = []
    for _ in range(reps):
        sample = [contribs[rng.randrange(n)] for _ in range(n)]
        values.append(weighted(sample))
    values.sort()

    def pct(q):
        return values[min(len(values) - 1, int(q * (len(values) - 1)))]

    return dict(point=weighted(contribs), ci95=[pct(0.025), pct(0.975)],
                pairs=sum(p for _, _, p in contribs), statements=n, reps=reps, seed=seed)


def read1(groups):
    result = {}
    for key in KEYS:
        result[key] = bootstrap(auroc_contributions(groups, key))
    # paired gains of the parameter statistic over each free baseline, same statements
    conf = {name: (a, p) for name, a, p in auroc_contributions(groups, PRIMARY)}
    for key in KEYS:
        if key == PRIMARY:
            continue
        base = {name: (a, p) for name, a, p in auroc_contributions(groups, key)}
        common = sorted(set(conf) & set(base))
        if not common:
            result['gain_over_' + key] = None
            continue
        contribs = []
        for name in common:
            a, p = conf[name]
            b, _ = base[name]
            contribs.append((name, a - b, p))
        result['gain_over_' + key] = bootstrap(contribs, seed=SEED + len(key))
    lo = result[PRIMARY]['ci95'][0] if result[PRIMARY] else None
    if lo is None:
        verdict = 'NO VERIFIED ATTEMPTS'
    elif lo >= 0.55:
        verdict = 'USABLE'
    elif lo > 0.50:
        verdict = 'ABOVE CHANCE'
    else:
        verdict = 'NOT DETECTED'
    return dict(verdict=verdict, auroc=result)


def ordered(rows, key):
    """The router's order: defined attempts by the statistic, then undefined by sample index."""
    good = [r for r in rows if r['reason'] == 'ok']
    bad = [r for r in rows if r['reason'] != 'ok']
    good.sort(key=lambda r: (-DIRECTION[key] * r[key], r['sample']))
    bad.sort(key=lambda r: r['sample'])
    return good + bad


def router(groups, key, m):
    observed, ps, rows_out = 0, [], []
    for name in sorted(groups):
        order = ordered(groups[name], key)[:m]
        hit = any(r['verified'] and r['reason'] == 'ok' for r in order)
        observed += hit
        good = defined(groups[name])
        n = len(good)
        h = sum(1 for r in good if r['verified'])
        if m <= n:
            p = 1.0 - (math.comb(n - h, m) / math.comb(n, m) if n - h >= m else 0.0)
        else:
            p = 1.0 if h > 0 else 0.0
        ps.append(p)
        rows_out.append(dict(name=name, certified=hit, p_null=p, hits=h, aligned=n))
    seed_observed = seed_router(groups, m)
    return dict(budget=m, key=key, observed=observed,
                null_mean=sum(ps), p_one_sided=poisson_binomial_upper(ps, observed),
                seed_observed=seed_observed,
                seed_p_one_sided=poisson_binomial_upper(ps, seed_observed),
                statements=rows_out)


def seed_router(groups, m):
    return sum(1 for name in groups
               if any(r['verified'] for r in groups[name] if r['sample'] < m))


def poisson_binomial_upper(ps, observed):
    """P(N >= observed) for independent Bernoulli(ps)."""
    if observed <= 0:
        return 1.0
    dist = [1.0]
    for p in ps:
        nxt = [0.0] * (len(dist) + 1)
        for k, v in enumerate(dist):
            nxt[k] += v * (1.0 - p)
            nxt[k + 1] += v * p
        dist = nxt
    return min(1.0, max(0.0, sum(dist[observed:])))


def read2(groups):
    out = {}
    for key in KEYS:
        out[key] = [router(groups, key, m) for m in BUDGETS]
    primary = out[ROUTER][0]
    verdict = 'ROUTES' if primary['p_one_sided'] < 0.05 else 'NO ROUTING DETECTED'
    return dict(verdict=verdict, routers=out)


def secondaries(groups):
    out = {}
    for key in ('confidence_whole', 'confidence_early'):
        contribs = []
        for name in sorted(groups):
            rs = defined(groups[name])
            vs = [r[key] for r in rs if r['verified']]
            fs = [r[key] for r in rs if not r['verified']]
            if vs and fs:
                wins = sum(1.0 if v > f else 0.5 if v == f else 0.0 for v in vs for f in fs)
                contribs.append((name, wins / (len(vs) * len(fs)), len(vs) * len(fs)))
        out[key] = bootstrap(contribs)
    test_groups = {n: g for n, g in groups.items() if g[0]['split'] == 'test'}
    out['test_half'] = dict(read1=read1(test_groups)['auroc'][PRIMARY],
                            read2=read2(test_groups)['routers'][ROUTER][0])
    first_vs_max = {}
    for name in sorted(groups):
        vs = [r for r in defined(groups[name]) if r['verified']]
        aligned = defined(groups[name])
        if vs and aligned:
            first = min(vs, key=lambda r: r['sample'])
            best = max(aligned, key=lambda r: r['confidence_body'])
            first_vs_max[name] = dict(first=first['confidence_body'],
                                      max=best['confidence_body'],
                                      first_is_max=first['sample'] == best['sample'])
    out['first_verified_vs_max'] = first_vs_max
    out['per_statement'] = {name: dict(
        attempts=len(groups[name]),
        aligned=len(defined(groups[name])),
        verified=sum(1 for r in groups[name] if r['verified']),
        confidence_mean_verified=(float(np.mean([r['confidence_body'] for r in defined(groups[name]) if r['verified']]))
                                  if any(r['verified'] for r in defined(groups[name])) else None),
        confidence_mean_failed=(float(np.mean([r['confidence_body'] for r in defined(groups[name]) if not r['verified']]))
                                if any(not r['verified'] for r in defined(groups[name])) else None),
        paired_outcomes=read1({name: groups[name]})['auroc'][PRIMARY],
        router_ranks=[i for i, r in enumerate(
            [x for x in ordered(groups[name], PRIMARY) if x['reason'] == 'ok'], 1)
            if r['verified']],
    ) for name in sorted(groups)}
    return out


def compute_block():
    records = [r for d in FEATURES.values() for r in sorted(Path(d).glob('extract-*.json'))]
    total_tokens = total_wall = 0.0
    tokens_known = wall_known = True
    gpus, jobs = set(), []
    for r in records:
        doc = read_json(r)
        if doc.get('tokens') is None:
            tokens_known = False
        else:
            total_tokens += float(doc['tokens'])
        if doc.get('wall_seconds') is None:
            wall_known = False
        else:
            total_wall += float(doc['wall_seconds'])
        if doc.get('gpu'):
            gpus.add(doc['gpu'])
        jobs.append(dict(job=doc.get('job'), split=doc.get('split'), tokens=doc.get('tokens'),
                         wall_seconds=doc.get('wall_seconds'), gpu=doc.get('gpu'),
                         host=doc.get('host')))
    files = [f for d in FEATURES.values() for f in Path(d).glob('*/*.npz')]
    return dict(feature_jobs=jobs,
                feature_tokens=total_tokens if tokens_known else None,
                feature_wall_seconds=total_wall if wall_known else None,
                gpu=sorted(gpus), feature_files=len(files),
                feature_bytes=sum(f.stat().st_size for f in files))


# ---------------------------------------------------------------- commands


def frozen(args):
    path = Path(args.freeze)
    if not path.is_file():
        raise SystemExit('no freeze at %s; the read refuses to run unfrozen' % path)
    doc = read_json(path)
    if doc['module'] != sha_file(Path(__file__)) or doc['plan'] != sha_file(PLAN):
        raise SystemExit('module or plan moved since the freeze')
    inputs = run_inputs()
    for key in ('bank', 'protocol'):
        if doc['inputs'][key] != inputs[key]:
            raise SystemExit('the run %s moved since the freeze' % key)
    for key in ('gen', 'verify'):
        if doc['inputs'][key] != inputs[key]:
            raise SystemExit('the %s rows moved since the freeze' % key)
    return doc


def cmd_freeze(args):
    doc = dict(experiment=371, created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               module=sha_file(Path(__file__)), plan=sha_file(PLAN),
               inputs=run_inputs())
    write_json(args.out, doc)
    print(json.dumps(doc, indent=1))


def cmd_analyse(args):
    frozen(args)
    started, cpu0 = time.monotonic(), time.process_time()
    rows = attempts()
    groups = by_statement(rows)
    if len(groups) != N_STATEMENTS:
        raise SystemExit('%d statements, expected %d' % (len(groups), N_STATEMENTS))
    reasons = {}
    for r in rows:
        reasons[r['reason']] = reasons.get(r['reason'], 0) + 1
    verified = sum(1 for r in rows if r['verified'])
    verified_statements = sum(1 for g in groups.values() if any(r['verified'] for r in g))
    one, two = read1(groups), read2(groups)
    doc = dict(experiment=371, created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               module=sha_file(Path(__file__)), plan=sha_file(PLAN),
               population=dict(statements=len(groups), attempts=len(rows), verified=verified,
                               verified_statements=verified_statements,
                               aligned=len(defined(rows)), reasons=reasons),
               read1=one, read2=two, secondaries=secondaries(groups), compute=compute_block())
    doc['compute'].update(analyse_wall_seconds=time.monotonic() - started,
                          analyse_process_cpu_seconds=time.process_time() - cpu0)
    write_json(args.out, doc)
    print(json.dumps(dict(read1=one['verdict'], read1_auroc=one['auroc'][PRIMARY],
                          read2=two['verdict'], router_m1=two['routers'][ROUTER][0]['observed'],
                          router_null=two['routers'][ROUTER][0]['null_mean'],
                          router_p=two['routers'][ROUTER][0]['p_one_sided']), indent=1))


def self_test():
    groups = {'a': [dict(sample=0, reason='ok', verified=True, confidence_body=0.9,
                         confidence_whole=0.8, confidence_early=0.7, split='valid',
                         body_tokens=10.0, code_frac=0.5, output_tokens=100.0),
                    dict(sample=1, reason='ok', verified=False, confidence_body=0.1,
                         confidence_whole=0.2, confidence_early=0.3, split='valid',
                         body_tokens=30.0, code_frac=0.4, output_tokens=200.0)],
              'b': [dict(sample=0, reason='ok', verified=False, confidence_body=0.2,
                         confidence_whole=0.3, confidence_early=0.4, split='valid',
                         body_tokens=20.0, code_frac=0.6, output_tokens=150.0),
                    dict(sample=1, reason='ok', verified=True, confidence_body=0.8,
                         confidence_whole=0.9, confidence_early=0.9, split='valid',
                         body_tokens=12.0, code_frac=0.7, output_tokens=120.0)]}
    a = auroc_contributions(groups, 'confidence_body')
    assert weighted(a) == 1.0, a
    flipped = {k: [dict(r, confidence_body=-r['confidence_body']) for r in v] for k, v in groups.items()}
    assert weighted(auroc_contributions(flipped, 'confidence_body')) == 0.0
    assert weighted(auroc_contributions(groups, 'body_tokens')) == 1.0
    assert weighted(auroc_contributions(groups, 'output_tokens')) == 1.0
    assert weighted(auroc_contributions(groups, 'code_frac')) == 1.0
    # a tie scores one half
    ties = {'t': [dict(sample=0, reason='ok', verified=True, confidence_body=0.5,
                       body_tokens=1.0, code_frac=1.0, output_tokens=1.0),
                  dict(sample=1, reason='ok', verified=False, confidence_body=0.5,
                       body_tokens=1.0, code_frac=1.0, output_tokens=1.0)]}
    assert weighted(auroc_contributions(ties, 'confidence_body')) == 0.5
    # Poisson-binomial against hand values
    assert abs(poisson_binomial_upper([0.5, 0.5], 2) - 0.25) < 1e-12
    assert abs(poisson_binomial_upper([0.5, 0.5], 1) - 0.75) < 1e-12
    assert abs(poisson_binomial_upper([1.0, 0.5], 1) - 1.0) < 1e-12
    assert poisson_binomial_upper([0.5, 0.5], 0) == 1.0
    assert poisson_binomial_upper([0.5, 0.5], -1) == 1.0
    # router: confidence puts each statement's verified attempt first; sample order does not
    r = router(groups, 'confidence_body', 1)
    assert r['observed'] == 2 and r['null_mean'] == 1.0 and r['p_one_sided'] < 0.5
    assert r['seed_observed'] == 1
    # an undefined verified attempt ranks after a defined failure
    with_none = {'b': [dict(groups['b'][0]), dict(groups['b'][1], reason='short_body')]}
    assert router(with_none, 'confidence_body', 1)['observed'] == 0
    # the sample-order arm carries its own p-value under the same null
    assert 'seed_p_one_sided' in r and 0.0 <= r['seed_p_one_sided'] <= 1.0
    # per-statement order statistics: statement 'a' verified attempt ranks 1 in confidence order
    assert secondaries(groups)['per_statement']['a']['router_ranks'] == [1]
    print('refutation_confidence self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['freeze', 'analyse', 'self-test'])
    p.add_argument('--freeze', type=Path)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    if a.phase == 'self-test':
        return self_test()
    if a.out is None or (a.phase == 'analyse' and a.freeze is None):
        p.error('--out is required; analyse also needs --freeze')
    return cmd_freeze(a) if a.phase == 'freeze' else cmd_analyse(a)


if __name__ == '__main__':
    main()
