#!/usr/bin/env python3
"""351: is the pool's agreement signal about the proof, or about the sampler?

340/344/347 showed that keeping the attempt whose proof text agrees most with its siblings
solves more mixed theorems than a uniform pick. Every such pool is single-model: sixteen samples
from one prover. That evidence fits two explanations equally well: a passing proof is written the
way the statement forces (the pool reads canonicality, and any competent prover's attempts can
serve as reference), or sibling similarity reads one sampler's idiom consistency (and would not
transfer across model families).

This read separates them on the two sealed miniF2F-test banks, which hold the **same 244 theorems**
from two different model families (Goedel-ProVer-V2-8B, DeepSeek-ProVer-V2-7B). All scores are
label-free and within one theorem:

  within   mean 5-word-shingle Jaccard with the attempt's own pool siblings (340's text5)
  cross    the same statistic against the OTHER model's attempts of the same theorem, and nothing else
  pooled   the same statistic against both pools (what sampling two models would buy)

Reads: within-theorem pass/fail AUROC, the keep-the-best policy in solved theorems, and the paired
cross-minus-within contrast on the same theorems. Frozen before the first score is computed; the
banks were already read by 340, so this is a descriptive re-analysis, never a new confirmation.

Commands:
  analyse --freeze F --out O   the one frozen read
  freeze --out F               hashes of this module, the plan and the sealed inputs
  self-test                    synthetic checks with hand-computed answers

Requires Python 3.9+ and numpy. No GPU, Lean or model call; reads only the sealed banks' saved
generations and verifier verdicts.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_consensus import _jaccard, shingles, theorem_features
from leansignal.analysis.attempt_shape import BANKS
from leansignal.analysis.attempt_shape_clean import clean_theorems
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
DIRECTIONS = ('goedel-minif2f-test', 'deepseek-minif2f-test')
KEYS = ('within', 'cross', 'pooled')
BOOT = 4000
SEED = 351
AUROC_BAR = 0.60
AUROC_FLOOR = 0.55
MARGIN = 0.10          # the paper's pre-declared equivalence margin, in AUROC units
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '351-cross-pool' / 'PLAN.md'
DEFINITION = ('within = mean 5-word-shingle Jaccard of an attempt proof body with its own pool\'s '
              'other attempts; cross = the same statistic against every attempt of the other '
              'model\'s pool for the same theorem; pooled = against both pools minus itself. '
              'auroc = within-theorem pass-vs-fail pair AUROC, ties 1/2, pooled over theorems by '
              'pair count. policy = keep the highest score and count a mixed theorem solved, '
              'against the theorem\'s own pass rate.')


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_pool(bank_name):
    """{theorem: {sample: dict(code, passed)}} over the bank's loaded attempts (144 population).

    Same population rule as 340 (finish_reason stop, restorable code, sha256 equal to the
    verifier row); unlike 340 it keeps every theorem, mixed or not, because a theorem that one
    model never solves can still be a reference pool for the other model's attempts."""
    run = Path(BANKS[bank_name])
    bank = json.loads((run / 'bank.json').read_text())['theorems']
    names = {t['name']: t for t in bank}
    verdict = {}
    for p in sorted((run / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    table, bad, loaded = {}, 0, 0
    for gen_path in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        name = gen_path.stem
        if names[name]['split'] != SPLIT:
            raise SystemExit('refusing a non-sealed theorem: ' + name)
        attempts = {}
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            v = verdict.get((name, s))
            if v is None:
                raise SystemExit('no verifier row for %s/%s' % (name, s))
            if g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(names[name]['lean4_code'], g['text'])
            if code is None:
                continue
            if v.get('code_sha256') != sha_text(code):
                bad += 1
                continue
            attempts[s] = dict(code=code, passed=v.get('passed') is True,
                               output_tokens=int(g['output_tokens']))
            loaded += 1
        if bad:
            raise SystemExit('%d attempts of %s do not hash to the verifier row' % (bad, name))
        if attempts:
            table[name] = attempts
    if len(table) != 244:
        raise SystemExit('expected 244 sealed test theorems in %s, got %d' % (bank_name, len(table)))
    return table, dict(loaded_attempts=loaded, theorems=len(table))


def theorem_rows(target_pool, ref_pool):
    """Per target attempt: passed and the three label-free scores; None below two attempts."""
    if len(target_pool) < 2 or not ref_pool:
        return None
    target_sh = {s: shingles(target_pool[s]['code']) for s in target_pool}
    ref_sh = [shingles(ref_pool[s]['code']) for s in sorted(ref_pool)]
    within = theorem_features(target_pool)[0]
    rows = []
    for s in sorted(target_pool):
        cross = sum(_jaccard(target_sh[s], r) for r in ref_sh) / len(ref_sh)
        peers = [t for t in target_sh if t != s]
        pooled = (sum(_jaccard(target_sh[s], target_sh[t]) for t in peers)
                  + sum(_jaccard(target_sh[s], r) for r in ref_sh)) / (len(peers) + len(ref_sh))
        rows.append(dict(sample=s, passed=target_pool[s]['passed'], within=within[s]['text5'],
                         cross=cross, pooled=pooled))
    return rows


def pair_auroc(rows, key):
    """(concordant pairs, pairs) over this theorem's pass/fail pairs, ties 1/2."""
    pos = [round(r[key], 12) for r in rows if r['passed']]
    neg = [round(r[key], 12) for r in rows if not r['passed']]
    if not pos or not neg:
        return 0.0, 0.0
    c = sum(1.0 if a > b else 0.5 if a == b else 0.0 for a in pos for b in neg)
    return c, float(len(pos) * len(neg))


def kept(rows, key):
    """(solved, uniform expectation) for the keep-the-highest-score policy on one theorem."""
    rate = sum(1 for r in rows if r['passed']) / len(rows)
    return (1.0 if max(rows, key=lambda r: round(r[key], 12))['passed'] else 0.0), rate


def boot_weights(n, boot=BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    return rng.multinomial(n, np.full(n, 1 / n), size=boot).astype(float)


def interval(reps, level=95.0):
    lo, hi = np.percentile(reps, [(100 - level) / 2, 100 - (100 - level) / 2])
    return float(lo), float(hi)


def per_theorem(rows):
    """{key: (C, P, solved, rate, mean score)} for one theorem."""
    return {key: pair_auroc(rows, key) + kept(rows, key) + (float(np.mean([r[key] for r in rows])),)
            for key in KEYS}


def summary(table, weights):
    """AUROCs, policies and the paired cross/pooled-minus-within contrasts over a theorem set."""
    names = sorted(table)
    n = len(names)
    C = {key: np.array([table[t][key][0] for t in names]) for key in KEYS}
    P = {key: np.array([table[t][key][1] for t in names]) for key in KEYS}
    diff = {key: np.array([table[t][key][2] - table[t][key][3] for t in names]) for key in KEYS}
    rate = {key: np.array([table[t][key][3] for t in names]) for key in KEYS}
    out = dict(theorems=n, pairs={key: int(P[key].sum()) for key in KEYS})
    for key in KEYS:
        a_rep = (weights @ C[key]) / (weights @ P[key])
        g_rep = 100 * (weights @ diff[key]) / n
        a80 = interval(a_rep, 80.0)
        out[key] = dict(
            auroc=dict(point=float(C[key].sum() / P[key].sum()), ci95=list(interval(a_rep)),
                       mde80=float((a80[1] - a80[0]) / 2)),
            policy=dict(solved=float(diff[key].sum() + rate[key].sum()),
                        expected=float(rate[key].sum()),
                        gain_pp=dict(point=float(100 * diff[key].mean()), ci95=list(np.percentile(g_rep, [2.5, 97.5])),
                                     mde80=float((np.percentile(g_rep, 90) - np.percentile(g_rep, 10)) / 2))),
            mean_score=float(np.mean([table[t][key][4] for t in names])))
    for key in ('cross', 'pooled'):
        d = np.array([table[t][key][0] - table[t]['within'][0] for t in names])
        d_rep = (weights @ d) / (weights @ P['within'])
        out[key]['vs_within_auroc'] = dict(point=float(d.sum() / P['within'].sum()),
                                           ci95=list(interval(d_rep)),
                                           mde80=float((interval(d_rep, 80.0)[1] - interval(d_rep, 80.0)[0]) / 2))
        dd = np.array([table[t][key][2] - table[t]['within'][2] for t in names])
        out[key]['vs_within_policy_pp'] = dict(point=float(100 * dd.mean()),
                                               ci95=list(np.percentile(100 * (weights @ dd) / n, [2.5, 97.5])))
    return out


def read_direction(target_pool, ref_pool):
    """The read for one direction (target attempts ranked against the other model's pool)."""
    table, ref_rates = {}, []
    for name in sorted(set(target_pool) & set(ref_pool)):
        pool = target_pool[name]
        passes = sum(1 for a in pool.values() if a['passed'])
        if not (0 < passes < len(pool)):
            continue
        rows = theorem_rows(pool, ref_pool[name])
        if rows is None:
            continue
        table[name] = per_theorem(rows)
        ref_rates.append(sum(1 for a in ref_pool[name].values() if a['passed']) / len(ref_pool[name]))
    stats = summary(table, boot_weights(len(table)))
    stats['reference_solved_share'] = float(np.mean(ref_rates)) if ref_rates else 0.0
    stats['verdict'], stats['tested'] = verdict(stats)
    return stats


def verdict(stats):
    p1 = stats['cross']['auroc']['point'] >= AUROC_BAR and stats['cross']['auroc']['ci95'][0] > AUROC_FLOOR
    p2 = stats['cross']['vs_within_auroc']['ci95'][0] > -MARGIN
    return ('PROOF-LEVEL' if p1 and p2 else 'PARTIAL' if p2 else 'UNRESOLVED'), dict(P1_cross_ranks=p1, P2_transfers=p2)


def analyse(args):
    doc = json.loads(Path(args.freeze).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if doc['banks'] != bank_digests():
        raise SystemExit('freeze mismatch: sealed inputs changed')

    pools, counts = {}, {}
    for bank in DIRECTIONS:
        pools[bank], counts[bank] = load_pool(bank)
    common = sorted(set(pools[DIRECTIONS[0]]) & set(pools[DIRECTIONS[1]]))
    clean = sorted(clean_theorems() & set(common))
    if len(common) != 244 or not clean:
        raise SystemExit('unexpected intersection')

    out = dict(definition=DEFINITION, split=SPLIT, banks=counts, intersection=len(common),
               clean_intersection=len(clean),
               rule=dict(auroc_bar=AUROC_BAR, auroc_floor=AUROC_FLOOR, margin=MARGIN,
                         verdict='PROOF-LEVEL iff cross AUROC point >= bar with 95% lower > floor '
                                 'and the paired cross-minus-within 95% lower > -margin'))
    for target, ref in ((DIRECTIONS[0], DIRECTIONS[1]), (DIRECTIONS[1], DIRECTIONS[0])):
        target_pool = {n: pools[target][n] for n in common}
        ref_pool = {n: pools[ref][n] for n in common}
        out[target] = dict(target=target, reference=ref, all=read_direction(target_pool, ref_pool),
                           clean=read_direction({n: target_pool[n] for n in clean},
                                                {n: ref_pool[n] for n in clean}))
    Path(args.out).write_text(json.dumps(out, indent=2) + '\n')
    print(json.dumps(out, indent=2))
    return 0


def bank_digests():
    out = {}
    for bank in DIRECTIONS:
        run = Path(BANKS[bank])
        files = sorted((run / 'gen' / SPLIT).glob('*.jsonl')) + sorted((run / 'verify' / SPLIT).glob('*.jsonl'))
        h = hashlib.sha256()
        for p in files:
            h.update(p.name.encode())
            h.update(sha_file(p).encode())
        out[bank] = dict(run=str(run), files=len(files), digest=h.hexdigest(),
                         bank_json=sha_file(run / 'bank.json'), protocol=sha_file(run / 'protocol.json'))
    return out


def freeze(args):
    doc = dict(module='leansignal/analysis/cross_pool.py', module_sha=sha_file(__file__),
               plan='experiments/351-cross-pool/PLAN.md', plan_sha=sha_file(PLAN), split=SPLIT,
               banks=bank_digests(), rule=dict(auroc_bar=AUROC_BAR, auroc_floor=AUROC_FLOOR, margin=MARGIN))
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def self_test():
    rows = [dict(passed=True, within=0.9, cross=0.9, pooled=0.9),
            dict(passed=False, within=0.1, cross=0.1, pooled=0.1)]
    assert pair_auroc(rows, 'cross') == (1.0, 1.0)
    assert kept(rows, 'cross') == (1.0, 0.5)
    rev = [dict(passed=True, within=0.1, cross=0.1, pooled=0.1),
           dict(passed=False, within=0.9, cross=0.9, pooled=0.9)]
    assert pair_auroc(rev, 'cross') == (0.0, 1.0) and kept(rev, 'cross') == (0.0, 0.5)
    tie = [dict(passed=True, within=0.5, cross=0.5, pooled=0.5), dict(passed=False, within=0.5, cross=0.5, pooled=0.5)]
    assert pair_auroc(tie, 'cross') == (0.5, 1.0)
    assert pair_auroc([dict(passed=True, within=1, cross=1, pooled=1)], 'cross') == (0.0, 0.0)
    body = 'theorem t : True := by\n  simp only [eq_self_iff_true, true_and, and_true]'
    table = {'t': {'0': dict(code=body, passed=True, output_tokens=3),
                   '1': dict(code=body, passed=False, output_tokens=3)}}
    r = theorem_rows(table['t'], {'0': dict(code=body, passed=True, output_tokens=3)})
    assert r[0]['within'] == 1.0 and r[0]['cross'] == 1.0 and r[0]['pooled'] == 1.0
    assert theorem_rows(table['t'], {}) is None
    two = {'t': per_theorem(rows), 'u': per_theorem(rev)}
    s = summary(two, boot_weights(2, boot=20, seed=1))
    assert abs(s['cross']['auroc']['point'] - 0.5) < 1e-12
    assert abs(s['cross']['vs_within_auroc']['point']) < 1e-12
    assert abs(s['within']['policy']['solved'] - 1.0) < 1e-12
    assert abs(s['within']['policy']['expected'] - 1.0) < 1e-12
    assert verdict(dict(cross=dict(auroc=dict(point=0.62, ci95=[0.58, 0.66]),
                                   vs_within_auroc=dict(ci95=[-0.03, 0.05]))))[0] == 'PROOF-LEVEL'
    assert verdict(dict(cross=dict(auroc=dict(point=0.55, ci95=[0.51, 0.59]),
                                   vs_within_auroc=dict(ci95=[-0.03, 0.05]))))[0] == 'PARTIAL'
    assert verdict(dict(cross=dict(auroc=dict(point=0.62, ci95=[0.58, 0.66]),
                                   vs_within_auroc=dict(ci95=[-0.15, -0.02]))))[0] == 'UNRESOLVED'
    print('cross_pool self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('analyse'); q.add_argument('--freeze', required=True); q.add_argument('--out', required=True)
    q = sub.add_parser('freeze'); q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.cmd == 'analyse':
        return analyse(args)
    if args.cmd == 'freeze':
        return freeze(args)
    self_test()
    return 0


if __name__ == '__main__':
    sys.exit(main())
