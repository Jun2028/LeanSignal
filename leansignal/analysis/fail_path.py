#!/usr/bin/env python3
"""350: after a failed check, does the pool tell the loop where to look next?

340/344/347 showed that the completed pool's proof-text agreement (`text5`) ranks the passing
attempt within a theorem, and every shipped read of that signal is one-shot: check the
most-agreeing attempt once and keep it. The top pick fails on about a third of the mixed theorems,
leaving unchecked siblings whose texts were already read. This module reads whether the agreement
order still guides the *next* check after a failure.

Reads (frozen in experiments/350-fail-path/PLAN.md):
  P1  on mixed theorems whose top-agreement attempt failed, the pass rate of the rank-2 attempt
      versus a uniformly chosen remaining attempt (`q2 - u2`), theorem-clustered 95% interval
  P2  at two checks per theorem, the top-two agreement order versus two uniform draws without
      replacement (`A2 - E2`), same interval
  curves  solved at m checks per theorem for agreement order, generation order and the uniform
      expectation; conditional marginals for ranks 1-8; the same on all theorems with a pool

This is a descriptive re-analysis: the four banks' outcomes are already read (340, 344, 347), so
no number here is a new sealed confirmation. The m = 1 row must reproduce the frozen policy counts
before any new statistic is interpreted.

Commands:
  pilot                                  plumbing only: extraction yield, no outcome
  analyse --freeze F --out O             the one read; refuses without a matching freeze
  freeze --out F                         hashes of this module, the plan, helpers and bank inputs
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, API, generation or model call.
"""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_consensus import theorem_features
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
ROOT = Path('data')
BANKS = {
    'goedel-minif2f-test': dict(run=ROOT / '002-rollouts-v2-20261114', sealed=True,
                                reference=dict(solved=80.0, expected=73.549, mixed=121)),
    'deepseek-minif2f-test': dict(run=ROOT / '054-second-prover-test-20261114', sealed=True,
                                  reference=dict(solved=67.0, expected=56.969, mixed=94)),
    'lean-workbook-test': dict(run=ROOT / '129-lean-workbook' / 'bank', sealed=True,
                               reference=dict(solved=52.0, expected=44.339, mixed=85)),
    'proofnet-test': dict(run=ROOT / '145-proofnet-test', sealed=False,
                          reference=dict(solved=17.0, expected=11.53, mixed=26)),
}
POOLED = ('goedel-minif2f-test', 'deepseek-minif2f-test')
MS16 = (1, 2, 3, 4, 5, 6, 8, 12, 16)
MS8 = (1, 2, 3, 4, 5, 6, 8)
RANKS = (1, 2, 3, 4, 5, 6, 8)
BOOT = 4000
SEED = 350
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '350-fail-path' / 'PLAN.md'
HELPERS = ('leansignal/analysis/attempt_consensus.py', 'leansignal/analysis/lemma_extract.py',
           'leansignal/harness/rollouts.py')
DEFINITION = ('agreement order = text5 descending, ties by the loader row order (sample id '
              'lexicographic), which reproduces 340\'s keep-max tie-break; generation order = '
              'sample id numeric; solved(m) = at least one pass among the first m attempts of an '
              'order; uniform(m) = 1 - C(n-p,m)/C(n,m), the chance of a pass in m uniform draws '
              'without replacement; q_r = pass rate of the rank-r agreement attempt conditional on '
              'ranks 1..r-1 failing; u_r = p/(n-r+1), the uniform remaining rate.')


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_run(run, split=SPLIT):
    """{theorem: [row, ...]} over 144's loaded population, all theorems with >= 2 attempts.

    Row = dict(sample, passed, text5). The population and feature are 340's, unchanged:
    finish_reason stop, code restorable through full_code, sha256 equal to the verifier row's
    code_sha256; text5 from attempt_consensus.theorem_features. The loaders in the frozen 340/344
    modules are pinned by their own freezes, so this module carries its own copy of the same rule
    rather than editing them.
    """
    run = Path(run)
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict = {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    table, bad, loaded, skipped = {}, 0, 0, collections.Counter()
    for gen_path in sorted((run / 'gen' / split).glob('*.jsonl')):
        name = gen_path.stem
        if names[name]['split'] != split:
            raise SystemExit('refusing a non-sealed theorem: ' + name)
        attempts, passed = {}, {}
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            v = verdict.get((name, s))
            if v is None:
                raise SystemExit('no verifier row for %s/%s' % (name, s))
            if g['finish_reason'] != 'stop':
                skipped['finish:' + str(g['finish_reason'])] += 1
                continue
            code, reason = full_code(names[name]['lean4_code'], g['text'])
            if code is None:
                skipped[reason] += 1
                continue
            if v.get('code_sha256') != sha_text(code):
                bad += 1
                continue
            attempts[s] = dict(code=code, output_tokens=int(g['output_tokens']))
            passed[s] = v.get('passed') is True
            loaded += 1
        if bad:
            raise SystemExit('%d attempts of %s do not hash to the verifier row' % (bad, name))
        if len(attempts) < 2:
            continue
        feats, _ = theorem_features(attempts)
        table[name] = [dict(sample=s, passed=passed[s], text5=feats[s]['text5'])
                       for s in sorted(attempts)]
    count = dict(theorems=len(names),
                 gen_files=len(list((run / 'gen' / split).glob('*.jsonl'))),
                 verify_files=len(list((run / 'verify' / split).glob('*.jsonl'))),
                 loaded_attempts=loaded, skipped=dict(skipped), theorems_with_pool=len(table))
    return table, count


def mixed(rows):
    passes = sum(1 for r in rows if r['passed'])
    return 0 < passes < len(rows)


def agreement_order(rows):
    """text5 descending; stable, so the loader's sample-sorted row order breaks ties like 340."""
    return sorted(rows, key=lambda r: -round(r['text5'], 12))


def generation_order(rows):
    return sorted(rows, key=lambda r: int(r['sample']))


def passes(rows):
    return sum(1 for r in rows if r['passed'])


def solved_at(rows, m):
    order = agreement_order(rows)
    return 1.0 if any(r['passed'] for r in order[:min(m, len(order))]) else 0.0


def generation_solved_at(rows, m):
    order = generation_order(rows)
    return 1.0 if any(r['passed'] for r in order[:min(m, len(order))]) else 0.0


def uniform_at(rows, m):
    n, p = len(rows), passes(rows)
    if p == 0:
        return 0.0
    k = min(m, n)
    return 1.0 - math.comb(n - p, k) / math.comb(n, k)


def boot_interval(values, boot=BOOT, seed=SEED):
    """Theorem-clustered 95% interval for the mean, resampling theorems (multinomial weights)."""
    x = np.asarray(values, dtype=float)
    n = len(x)
    if n == 0:
        return [None, None]
    rng = np.random.default_rng(seed)
    w = rng.multinomial(n, np.full(n, 1 / n), size=boot).astype(float)
    reps = (w @ x) / n
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return [float(lo), float(hi)]


def contrast(theorems, order_fn, baseline_fn):
    """Per-theorem difference and its theorem-clustered point/interval."""
    diffs = [order_fn(rows) - baseline_fn(rows) for rows in theorems]
    point = float(np.mean(diffs)) if diffs else None
    return dict(point=point, ci95=boot_interval(diffs), n=len(diffs))


def conditional(theorems, rank):
    """q_r, u_r and their difference over theorems that reached rank r with ranks < r failed."""
    den, num, diffs = 0, 0, []
    for rows in theorems:
        if len(rows) < rank:
            continue
        order = agreement_order(rows)
        if any(r['passed'] for r in order[:rank - 1]):
            continue
        p, n = passes(rows), len(rows)
        den += 1
        hit = 1.0 if order[rank - 1]['passed'] else 0.0
        num += int(hit)
        diffs.append(hit - p / (n - rank + 1))
    if den == 0:
        return dict(n=0, q=None, u=None, diff=dict(point=None, ci95=[None, None]))
    return dict(n=den, q=num / den, u=float(np.mean([passes(rows) / (len(rows) - rank + 1)
                                                   for rows in theorems
                                                   if len(rows) >= rank
                                                   and not any(r['passed']
                                                               for r in agreement_order(rows)[:rank - 1])])),
                diff=dict(point=float(np.mean(diffs)), ci95=boot_interval(diffs)))


def curves(theorems, ms):
    out = {}
    for m in ms:
        a = [solved_at(rows, m) for rows in theorems]
        g = [generation_solved_at(rows, m) for rows in theorems]
        e = [uniform_at(rows, m) for rows in theorems]
        d_ae = [x - y for x, y in zip(a, e)]
        d_ag = [x - y for x, y in zip(a, g)]
        out[str(m)] = dict(agreement=float(np.mean(a)), generation=float(np.mean(g)),
                           uniform=float(np.mean(e)),
                           solved_agreement=float(np.sum(a)),
                           solved_generation=float(np.sum(g)),
                           solved_uniform=float(np.sum(e)),
                           agreement_minus_uniform=dict(point=float(np.mean(d_ae)),
                                                        ci95=boot_interval(d_ae)),
                           agreement_minus_generation=dict(point=float(np.mean(d_ag)),
                                                           ci95=boot_interval(d_ag)))
    return out


def headroom(theorems):
    """Among theorems whose top-agreement pick failed: how many the next rank and the pool solve."""
    failed = 0
    rank2 = rank3 = 0
    for rows in theorems:
        order = agreement_order(rows)
        if order[0]['passed']:
            continue
        failed += 1
        rank2 += int(any(r['passed'] for r in order[:2]))
        rank3 += int(any(r['passed'] for r in order[:3]))
    return dict(first_pick_failed=failed, solved_by_rank2=rank2, solved_by_rank3=rank3,
                share_by_rank2=(rank2 / failed if failed else None))


def population_read(theorems, ms):
    p2 = contrast(theorems, lambda rows: solved_at(rows, 2), lambda rows: uniform_at(rows, 2))
    p1 = conditional(theorems, 2)
    return dict(
        n=len(theorems),
        P1=dict(estimand='q2 - u2', **p1['diff'], q=p1['q'], u=p1['u'], conditional_n=p1['n'],
                verdict=('RESOLVED' if p1['diff']['ci95'][0] is not None
                         and p1['diff']['ci95'][0] > 0 else 'UNRESOLVED')),
        P2=dict(estimand='mean(A2 - E2)', point=p2['point'], ci95=p2['ci95'],
                verdict=('RESOLVED' if p2['ci95'][0] is not None and p2['ci95'][0] > 0
                         else 'UNRESOLVED')),
        curves=curves(theorems, ms),
        conditional={str(r): conditional(theorems, r) for r in RANKS},
        headroom=headroom(theorems),
    )


def reference_gate(tables):
    """The m = 1 row must reproduce each frozen policy count, else refuse."""
    doc = {}
    for bank, spec in BANKS.items():
        rows = [r for r in tables[bank].values() if mixed(r)]
        solved = float(sum(solved_at(r, 1) for r in rows))
        expected = float(sum(uniform_at(r, 1) for r in rows))
        ref = spec['reference']
        ok = (len(rows) == ref['mixed'] and abs(solved - ref['solved']) < 1e-9
              and abs(expected - ref['expected']) < 1e-3)
        doc[bank] = dict(mixed=len(rows), solved=solved, expected=round(expected, 3),
                         reference=ref, match=ok)
        if not ok:
            raise SystemExit('reproduction gate failed on %s: got %s, want %s'
                             % (bank, doc[bank], ref))
    return doc


def bank_digests(banks):
    out = {}
    for bank in banks:
        run = Path(BANKS[bank]['run'])
        files = sorted((run / 'gen' / SPLIT).glob('*.jsonl')) + \
            sorted((run / 'verify' / SPLIT).glob('*.jsonl'))
        h = hashlib.sha256()
        for p in files:
            h.update(p.name.encode())
            h.update(sha_file(p).encode())
        out[bank] = dict(run=str(run), files=len(files), digest=h.hexdigest(),
                         bank_json=sha_file(run / 'bank.json'),
                         protocol=(sha_file(run / 'protocol.json')
                                   if (run / 'protocol.json').exists() else None))
    return out


def analyse(args):
    banks = args.banks.split(',')
    check_freeze(args.freeze, banks)
    tables, counts = {}, {}
    for bank in banks:
        tables[bank], counts[bank] = load_run(BANKS[bank]['run'])
    ref = reference_gate(tables)
    read = {}
    for bank in banks:
        mixed_rows = {name: rows for name, rows in tables[bank].items() if mixed(rows)}
        ms = MS8 if bank == 'lean-workbook-test' else MS16
        read[bank] = dict(count=counts[bank], mixed=len(mixed_rows),
                          sealed=BANKS[bank]['sealed'],
                          mixed_read=population_read(list(mixed_rows.values()), ms),
                          all_read=population_read([rows for rows in tables[bank].values()
                                                    if len(rows) >= 2], ms))
    pooled = []
    for bank in POOLED:
        if bank in tables:
            pooled += [rows for rows in tables[bank].values() if mixed(rows)]
    result = dict(definition=DEFINITION, split=SPLIT, rule=dict(
        P1='q2-u2 95% theorem-clustered lower bound > 0 on the pooled sealed miniF2F banks',
        P2='mean(A2-E2) 95% lower bound > 0 on the pooled sealed miniF2F banks',
        bootstrap=dict(replicates=BOOT, seed=SEED, unit='theorem'),
        status='descriptive re-analysis on already-read banks; not a new sealed confirmation'),
        reference=ref, banks=read,
        pooled=population_read(pooled, MS16) if pooled else None)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def freeze(args):
    banks = args.banks.split(',')
    doc = dict(module='leansignal/analysis/fail_path.py', module_sha=sha_file(__file__),
               plan='experiments/350-fail-path/PLAN.md', plan_sha=sha_file(PLAN),
               helpers={p: sha_file(PLAN.parents[2] / p) for p in HELPERS},
               split=SPLIT, banks=bank_digests(banks),
               rule=dict(P1='q2-u2 > 0', P2='mean(A2-E2) > 0',
                         bootstrap=dict(replicates=BOOT, seed=SEED, unit='theorem')))
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path, banks):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if doc['helpers'] != {p: sha_file(PLAN.parents[2] / p) for p in HELPERS}:
        raise SystemExit('freeze mismatch: helper module changed')
    if sorted(doc['banks']) != sorted(banks):
        raise SystemExit('freeze mismatch: bank set')
    if doc['banks'] != bank_digests(banks):
        raise SystemExit('freeze mismatch: bank inputs changed')


def pilot(args):
    """Plumbing only: extraction yield, no pass label printed."""
    for bank in args.banks.split(','):
        _, count = load_run(BANKS[bank]['run'])
        print(bank, json.dumps(count, sort_keys=True))
    return 0


def self_test():
    def rows(*pairs):
        return [dict(sample=str(i), passed=p, text5=t) for i, (p, t) in enumerate(pairs)]
    mixed_bank = [rows((True, 0.9), (False, 0.1), (False, 0.2)),
                  rows((False, 0.9), (True, 0.8), (False, 0.1))]
    # orders: ties keep the loader row order; generation order is numeric
    r = rows((False, 0.5), (True, 0.5), (False, 0.1))
    assert [x['sample'] for x in agreement_order(r)] == ['0', '1', '2']
    r2 = [dict(sample=s, passed=False, text5=0.5) for s in ('0', '1', '10', '2')]
    assert [x['sample'] for x in generation_order(r2)] == ['0', '1', '2', '10']
    # solved/expected cells
    assert solved_at(mixed_bank[0], 1) == 1.0 and solved_at(mixed_bank[1], 1) == 0.0
    assert solved_at(mixed_bank[1], 2) == 1.0
    assert abs(uniform_at(mixed_bank[0], 1) - 1 / 3) < 1e-12
    assert abs(uniform_at(mixed_bank[0], 2) - 2 / 3) < 1e-12
    assert uniform_at(mixed_bank[0], 3) == 1.0
    # P2 mean difference: 1-2/3 on both theorems
    p2 = contrast(mixed_bank, lambda x: solved_at(x, 2), lambda x: uniform_at(x, 2))
    assert abs(p2['point'] - 1 / 3) < 1e-12
    # conditional rank 2: only theorem 2 qualifies; q=1, u=1/2
    c2 = conditional(mixed_bank, 2)
    assert c2['n'] == 1 and c2['q'] == 1.0 and abs(c2['u'] - 0.5) < 1e-12
    assert abs(c2['diff']['point'] - 0.5) < 1e-12
    # conditional rank 1: both qualify; q=1/2, u=1/3
    c1 = conditional(mixed_bank, 1)
    assert c1['n'] == 2 and abs(c1['q'] - 0.5) < 1e-12 and abs(c1['u'] - 1 / 3) < 1e-12
    # headroom: exactly one theorem's top pick fails and rank 2 solves it
    h = headroom(mixed_bank)
    assert h == dict(first_pick_failed=1, solved_by_rank2=1, solved_by_rank3=1, share_by_rank2=1.0)
    # all-pass / all-fail are excluded from mixed but usable in the all population
    assert not mixed(rows((True, 0.9), (True, 0.8)))
    assert uniform_at(rows((False, 0.9), (False, 0.8)), 2) == 0.0
    print('fail_path self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('pilot'); q.add_argument('--banks', default=','.join(BANKS))
    q = sub.add_parser('analyse'); q.add_argument('--banks', default=','.join(BANKS))
    q.add_argument('--freeze', required=True); q.add_argument('--out', required=True)
    q = sub.add_parser('freeze'); q.add_argument('--banks', default=','.join(BANKS))
    q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.cmd == 'analyse':
        return analyse(args)
    if args.cmd == 'freeze':
        return freeze(args)
    if args.cmd == 'pilot':
        return pilot(args)
    self_test()
    return 0


if __name__ == '__main__':
    sys.exit(main())
