#!/usr/bin/env python3
"""Can agreement between attempts rank the passing attempt inside a theorem?

The paper's attempt-level null covers signals read from one attempt (confidence, a hidden-state
probe, a sketch's type-check, the error count). This module tests the one family that is not read
from the attempt alone: how much an attempt agrees with its sibling attempts of the same theorem.
It is the attempt-level analogue of 144's lemma agreement and of DeepConf-style voting, and it is
the 2026-11-16 candidate direction at the unit where the paper's claim lives.

Attempts are the saved generation of a development bank whose code block restores to exactly the
code the verifier compiled (`lemma_bank.attempts`, the 144 population). Features are label-free.
The read is within a theorem: among the passing and failing attempts of one theorem, does the
feature rank a passing attempt above a failing one?

Commands:
  pilot --bank B [--theorems N]          plumbing only: extraction yield, feature distributions, no outcome
  power --banks B1,B2 --out F            equivalence/detection power on the observed pair structure
  analyse --banks B1,B2 --freeze F --out O  the frozen read; refuses without a matching freeze file
  freeze --banks B1,B2 --out F           hashes of this module, the plan and the bank inputs
  self-test                              synthetic checks with hand-computed answers

Requires Python 3.9+ and numpy. Development (valid) splits only; no GPU, Lean or model call.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis import lemma_bank
from leansignal.analysis.lemma_extract import (MIN_CHARS, compact_len, normalise, parse_haves,
                                               parse_header, theorem_header_end)
from leansignal.harness.rollouts import read_jsonl

SPLIT = 'valid'
GOEDEL = ('goedel-minif2f', 'goedel-proofnet', 'goedel-leanworkbook')
REPLICATION = ('deepseek-minif2f',)
KEYS = ('support', 'jacc', 'text5')
BASELINES = ('n_lemmas', 'output_tokens', 'position')
PRIMARY = 'support'
BOOT = 2000
SEED = 339
NGRAM = 5
MARGIN = 0.10          # the paper's pre-declared equivalence margin
GO_POINT = 0.60
GO_FLOOR = 0.55
GO_GAIN = 0.03
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '339-attempt-consensus' / 'PLAN.md'
DEFINITION = ('support = mean over an attempt\'s normalised non-trivial `have` lemmas of the '
              'fraction of the other loaded attempts of the theorem that state it (0 with no lemma); '
              'jacc = mean Jaccard of the attempt\'s lemma set with each sibling\'s; '
              'text5 = mean Jaccard of the attempt proof body\'s 5-word shingles with each sibling\'s')


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def lemma_set(code):
    """Normalised non-trivial `have` lemma statements of one attempt, exactly as 144 extracted them."""
    end = theorem_header_end(code)
    if end is None:
        return frozenset()
    binders, concl = parse_header(code)
    hyp = {normalise(ty) for names, ty in binders if names}
    goal = normalise(concl)
    haves, _ = parse_haves(code[end:])
    out = set()
    for h in haves:
        if h['statement'] is None:
            continue
        norm = normalise((h['binders'] + ' : ' if h['binders'] else '') + h['statement'])
        if compact_len(norm) <= MIN_CHARS or norm in hyp or norm == goal:
            continue
        out.add(norm)
    return frozenset(out)


def shingles(code, n=NGRAM):
    end = theorem_header_end(code)
    body = code[end:] if end is not None else code
    toks = body.split()
    if len(toks) < n:
        return frozenset()
    return frozenset(' '.join(toks[i:i + n]) for i in range(len(toks) - n + 1))


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def theorem_features(attempts):
    """attempts: {sample: dict(code=, output_tokens=)}; returns ({sample: {feature: value}}, lemma sets)."""
    samples = sorted(attempts)
    n = len(samples)
    lem = {s: lemma_set(attempts[s]['code']) for s in samples}
    sh = {s: shingles(attempts[s]['code']) for s in samples}
    stating = collections.defaultdict(set)
    for s in samples:
        for x in lem[s]:
            stating[x].add(s)
    feats = {}
    for s in samples:
        L = lem[s]
        support = (sum(len(stating[x] - {s}) / (n - 1) for x in L) / len(L)) if L else 0.0
        peers = [t for t in samples if t != s]
        jacc = sum(_jaccard(L, lem[t]) for t in peers) / (n - 1) if peers else 0.0
        text5 = sum(_jaccard(sh[s], sh[t]) for t in peers) / (n - 1) if peers else 0.0
        feats[s] = dict(support=support, jacc=jacc, text5=text5, n_lemmas=float(len(L)),
                        output_tokens=float(attempts[s]['output_tokens']), position=float(s))
    return feats, lem


_TOKENS = {}


def _output_tokens(run, name, sample):
    key = (str(run), name)
    if key not in _TOKENS:
        _TOKENS[key] = {str(r['sample']): int(r['output_tokens'])
                        for r in read_jsonl(Path(run) / 'gen' / SPLIT / (name + '.jsonl'))}
    return _TOKENS[key][sample]


def load_bank(bank):
    """Loaded attempts and Lean verdicts of one development bank.

    Returns {theorem: {sample: dict(code, output_tokens, passed)}} over the 144 population
    (finish_reason stop, restorable code). Every loaded attempt must have a verifier row whose code
    hash equals the restored code hash, else the read refuses."""
    run = Path(lemma_bank.BANKS[bank]['run'])
    if not (run / 'bank.json').exists():
        raise SystemExit('missing bank manifest for %s: %s' % (bank, run / 'bank.json'))
    verdict = {}
    for p in sorted((run / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    out = collections.defaultdict(dict)
    bad = checked = 0
    for name, thm, sample, code in lemma_bank.attempts(bank):
        s = str(sample)
        v = verdict.get((name, s))
        if v is None:
            raise SystemExit('no verifier row for %s/%s in %s' % (name, s, bank))
        if v.get('code_sha256') != sha_text(code):
            bad += 1
            continue
        checked += 1
        out[name][s] = dict(code=code, output_tokens=_output_tokens(run, name, s),
                            passed=v.get('passed') is True)
    if bad:
        raise SystemExit('%d attempts in %s do not hash to the verifier row' % (bad, bank))
    return out


def build(banks):
    """Per-bank theorem tables: {bank: {theorem: [row, ...]}} plus counts (no feature read)."""
    table, stats = {}, {}
    for bank in banks:
        loaded = load_bank(bank)
        rows, mixed, lemmas = {}, [], 0
        for name in sorted(loaded):
            attempts = {s: dict(code=r['code'], output_tokens=r['output_tokens'])
                        for s, r in loaded[name].items()}
            if len(attempts) < 2:
                continue
            feats, lem = theorem_features(attempts)
            npass = sum(1 for r in loaded[name].values() if r['passed'])
            lemmas += sum(len(x) for x in lem.values())
            rows[name] = [dict(feats[s], passed=loaded[name][s]['passed'], empty=not lem[s])
                          for s in sorted(attempts)]
            if 0 < npass < len(attempts):
                mixed.append(name)
        table[bank] = rows
        stats[bank] = dict(theorems=len(rows), attempts=sum(len(v) for v in rows.values()),
                           mixed_theorems=len(mixed), nontrivial_lemmas=lemmas,
                           pairs=sum(sum(1 for r in rows[t] if r['passed'])
                                     * sum(1 for r in rows[t] if not r['passed']) for t in mixed))
    return table, stats


ROUND = 12   # ties are exact at this precision; without it, set-iteration order moved a few


def contributions(table, banks, key, flip=1.0, nonempty=False):
    """Per-theorem (contribution, pairs) of the within-theorem AUROC for one score key."""
    out = {}
    for bank in banks:
        for name, rows in table[bank].items():
            pos = [flip * round(r[key], ROUND) for r in rows if r['passed'] and (not nonempty or not r['empty'])]
            neg = [flip * round(r[key], ROUND) for r in rows if not r['passed'] and (not nonempty or not r['empty'])]
            if not pos or not neg:
                continue
            c = 0.0
            for a in pos:
                for b in neg:
                    c += 1.0 if a > b else 0.5 if a == b else 0.0
            out[(bank, name)] = (c, float(len(pos) * len(neg)))
    return out


def pooled(stats_t):
    c = sum(v[0] for v in stats_t.values())
    p = sum(v[1] for v in stats_t.values())
    return (c / p) if p else float('nan')


def boot_pooled(stats_t, boot=BOOT, seed=SEED):
    """Theorem-clustered bootstrap of the pooled AUROC: exact via per-theorem sufficient statistics."""
    names = sorted(stats_t)
    C = np.array([stats_t[n][0] for n in names], float)
    P = np.array([stats_t[n][1] for n in names], float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=boot).astype(float)
    return ((W @ C) / (W @ P)).tolist()


def interval(reps, level=95.0):
    lo, hi = np.percentile(reps, [(100 - level) / 2, 100 - (100 - level) / 2])
    return float(lo), float(hi)


def auroc_stats(table, banks, key, boot=BOOT, seed=SEED, nonempty=False):
    t = contributions(table, banks, key, nonempty=nonempty)
    reps = boot_pooled(t, boot=boot, seed=seed)
    return dict(point=pooled(t), ci95=list(interval(reps, 95)), ci90=list(interval(reps, 90)),
                pairs=int(sum(v[1] for v in t.values())), theorems=len(t))


def orient(table, banks, key):
    """Flip a baseline in the direction its own data favours (the project's baseline convention).

    Returns (flip, raw stats, oriented point): the oriented point is max(point, 1 - point), which is
    the number that decides which baseline is best."""
    a = auroc_stats(table, banks, key)
    flip = 1.0 if a['point'] >= 0.5 else -1.0
    return flip, a, max(a['point'], 1.0 - a['point'])


def paired_gain(table, banks, key, base_key, flip_base, boot=BOOT, seed=SEED):
    a = contributions(table, banks, key)
    b = contributions(table, banks, base_key, flip=flip_base)
    d = {k: (a[k][0] - b[k][0], a[k][1]) for k in a}
    reps = boot_pooled(d, boot=boot, seed=seed)
    return dict(point=pooled(d), ci95=list(interval(reps, 95)),
                pairs=int(sum(v[1] for v in d.values())))


def verdict(primary_auroc, gain):
    lo90, hi90 = primary_auroc['ci90']
    go = (primary_auroc['point'] >= GO_POINT and primary_auroc['ci95'][0] > GO_FLOOR
          and gain['point'] >= GO_GAIN and gain['ci95'][0] > 0)
    equivalent = lo90 > 0.5 - MARGIN and hi90 < 0.5 + MARGIN
    return 'GO' if go else 'EQUIVALENT-TO-CHANCE' if equivalent else 'UNDECIDED'


def analyse(args):
    banks = tuple(args.banks.split(','))
    check_freeze(args.freeze, banks)
    table, stats = build(banks)
    go = auroc_stats(table, GOEDEL, PRIMARY)
    base, flips, oriented = {}, {}, {}
    for k in BASELINES:
        flips[k], base[k], oriented[k] = orient(table, GOEDEL, k)
    best = max(BASELINES, key=lambda k: oriented[k])
    gain = paired_gain(table, GOEDEL, PRIMARY, best, flips[best])
    aurocs = {k: auroc_stats(table, GOEDEL, k) for k in KEYS + BASELINES}
    for k in BASELINES:
        aurocs[k]['oriented'] = oriented[k]
    per_bank = {b: {k: auroc_stats(table, [b], k) for k in KEYS + BASELINES} for b in banks}
    result = dict(
        definition=DEFINITION, banks=list(banks), go_auroc=go, verdict=verdict(go, gain),
        rule=dict(margin=MARGIN, go_point=GO_POINT, go_floor=GO_FLOOR, go_gain=GO_GAIN),
        go_gain_over_best_baseline=dict(baseline=best, gain=gain, flipped=flips[best] < 0,
                                        oriented_auroc=oriented[best]),
        go_aurocs=aurocs, per_bank=per_bank,
        deepseek_replication=auroc_stats(table, REPLICATION, PRIMARY),
        sensitivity_nonempty_pairs={k: auroc_stats(table, GOEDEL, k, seed=SEED + 1, nonempty=True)
                                   for k in KEYS},
        empty_lemma_share={b: float(np.mean([r['empty'] for rows in table[b].values() for r in rows]))
                           if table[b] else None for b in banks},
        stats=stats)
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def _probit_shift(target):
    from statistics import NormalDist
    return float(np.sqrt(2.0) * NormalDist().inv_cdf(target))


def power(args):
    """Equivalence and detection power on the observed theorem/pair structure; plants a latent score."""
    banks = tuple(args.banks.split(','))
    table, stats = build(banks)
    rng = np.random.default_rng(SEED + 7)
    out = {}
    for target in (0.50, 0.55, 0.60, 0.65):
        shift = _probit_shift(target)
        go = eq = 0
        reps = 200
        for rep in range(reps):
            sim = {}
            for bank in banks:
                for name, rows in table[bank].items():
                    pos = [r for r in rows if r['passed']]
                    neg = [r for r in rows if not r['passed']]
                    if not pos or not neg:
                        continue
                    z = rng.normal(size=len(pos) + len(neg))
                    zp, zn = z[:len(pos)] + shift, z[len(pos):]
                    c = sum(1.0 if a > b else 0.5 if a == b else 0.0 for a in zp for b in zn)
                    sim[(bank, name)] = (c, float(len(pos) * len(neg)))
            reps_boot = boot_pooled(sim, boot=500, seed=SEED + rep)
            lo, _ = interval(reps_boot, 95)
            lo90, hi90 = interval(reps_boot, 90)
            go += pooled(sim) >= GO_POINT and lo > GO_FLOOR
            eq += lo90 > 0.5 - MARGIN and hi90 < 0.5 + MARGIN
        out['%.2f' % target] = dict(go_rate=go / reps, equivalent_rate=eq / reps, reps=reps)
    result = dict(power=out, stats=stats)
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def pilot(args):
    """Plumbing only: extraction yield and feature distributions, no outcome joined."""
    loaded = load_bank(args.bank)
    names = sorted(loaded)[:args.theorems]
    feats_all = []
    for name in names:
        attempts = {s: dict(code=r['code'], output_tokens=r['output_tokens'])
                    for s, r in loaded[name].items()}
        if len(attempts) < 2:
            continue
        feats, lem = theorem_features(attempts)
        feats_all += list(feats.values())
    arr = {k: np.array([f[k] for f in feats_all]) for k in ('support', 'jacc', 'text5', 'n_lemmas')}
    out = {k: dict(mean=float(v.mean()), sd=float(v.std()),
                   q10=float(np.percentile(v, 10)), q50=float(np.percentile(v, 50)),
                   q90=float(np.percentile(v, 90))) for k, v in arr.items()}
    out['theorems'] = len(names)
    out['attempts'] = len(feats_all)
    out['empty_share'] = float(np.mean(arr['n_lemmas'] == 0))
    print(json.dumps(out, indent=2))
    return 0


def bank_digests(banks):
    out = {}
    for bank in banks:
        run = Path(lemma_bank.BANKS[bank]['run'])
        h = hashlib.sha256()
        files = sorted((run / 'gen' / SPLIT).glob('*.jsonl')) + sorted((run / 'verify' / SPLIT).glob('*.jsonl'))
        for p in files:
            h.update(p.name.encode())
            h.update(hashlib.sha256(p.read_bytes()).digest())
        out[bank] = dict(bank_json=sha_text((run / 'bank.json').read_text()),
                         protocol=sha_text((run / 'protocol.json').read_text()),
                         gen_verify_digest=h.hexdigest(), files=len(files))
    return out


def freeze(args):
    banks = tuple(args.banks.split(','))
    doc = dict(module='leansignal/analysis/attempt_consensus.py',
               module_sha=sha_text(Path(__file__).read_text()),
               plan='experiments/339-attempt-consensus/PLAN.md',
               plan_sha=sha_text(PLAN.read_text()),
               banks=bank_digests(banks), split=SPLIT, go=dict(margin=MARGIN, point=GO_POINT,
                                                              floor=GO_FLOOR, gain=GO_GAIN))
    amendment = PLAN.parent / 'AMENDMENT.md'
    if amendment.exists():
        doc['amendment'] = str(amendment.relative_to(PLAN.parents[1]))
        doc['amendment_sha'] = sha_text(amendment.read_text())
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path, banks):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_text(Path(__file__).read_text()):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_text(PLAN.read_text()):
        raise SystemExit('freeze mismatch: plan changed')
    if doc.get('amendment') and doc['amendment_sha'] != sha_text((PLAN.parent / 'AMENDMENT.md').read_text()):
        raise SystemExit('freeze mismatch: amendment changed')
    if tuple(doc['banks']) != tuple(banks):
        raise SystemExit('freeze mismatch: bank set')
    if doc['banks'] != bank_digests(banks):
        raise SystemExit('freeze mismatch: bank inputs changed')


def self_test():
    ls = lemma_set('theorem t (x : ℝ) : x + 0 + 0 = x := by\n  have h1 : x + 0 + 0 = x + 0 := by ring\n  exact h1')
    assert ls == frozenset({'x + 0 + 0 = x + 0'}), ls
    assert lemma_set('theorem t (x : ℝ) : x + 0 + 0 = x := by\n  ring') == frozenset()
    a = frozenset({'x = 1', 'y = 2'})
    b = frozenset({'x = 1'})
    assert _jaccard(a, b) == 0.5 and _jaccard(a, frozenset()) == 0.0
    assert shingles('a b c d e f', 5) == frozenset({'a b c d e', 'b c d e f'})
    A = 'theorem t (x : ℝ) : x + 0 + 0 = x := by\n  have h1 : x + 0 + 0 = x + 0 := by ring\n  exact h1'
    C = 'theorem t (x : ℝ) : x + 0 + 0 = x := by\n  ring'
    attempts = {'0': dict(code=A, output_tokens=10), '1': dict(code=A, output_tokens=20),
                '2': dict(code=C, output_tokens=5)}
    feats, lem = theorem_features(attempts)
    assert len(lem['0']) == 1 and feats['0']['support'] == 0.5, feats
    assert feats['0']['jacc'] == 0.5 and feats['2']['support'] == 0.0 and feats['2']['jacc'] == 0.0
    assert feats['0']['n_lemmas'] == 1.0 and feats['0']['output_tokens'] == 10.0
    rows = {'t': [dict(passed=True, support=1.0, empty=False), dict(passed=False, support=0.0, empty=False)],
            'u': [dict(passed=True, support=0.0, empty=False), dict(passed=False, support=0.0, empty=False)]}
    t = contributions({'b': rows}, ['b'], 'support')
    assert t[('b', 't')] == (1.0, 1.0) and t[('b', 'u')] == (0.5, 1.0), t
    assert abs(pooled(t) - 0.75) < 1e-12
    reps = boot_pooled(t, boot=50, seed=1)
    assert len(reps) == 50 and all(0.5 <= r <= 1.0 for r in reps)
    assert boot_pooled(t, boot=10, seed=1) == boot_pooled(t, boot=10, seed=1)
    ok = dict(point=0.62, ci95=[0.56, 0.68], ci90=[0.57, 0.67])
    assert verdict(ok, dict(point=0.05, ci95=[0.01, 0.09])) == 'GO'
    eq = dict(point=0.52, ci95=[0.46, 0.58], ci90=[0.47, 0.57])
    assert verdict(eq, dict(point=0.01, ci95=[-0.01, 0.03])) == 'EQUIVALENT-TO-CHANCE'
    assert verdict(dict(point=0.57, ci95=[0.52, 0.62], ci90=[0.53, 0.61]),
                   dict(point=0.02, ci95=[-0.01, 0.05])) == 'UNDECIDED'
    print('attempt_consensus self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('pilot'); q.add_argument('--bank', required=True); q.add_argument('--theorems', type=int, default=40)
    q = sub.add_parser('power'); q.add_argument('--banks', default=','.join(GOEDEL + REPLICATION)); q.add_argument('--out')
    q = sub.add_parser('analyse'); q.add_argument('--banks', required=True); q.add_argument('--freeze', required=True); q.add_argument('--out', required=True)
    q = sub.add_parser('freeze'); q.add_argument('--banks', default=','.join(GOEDEL + REPLICATION)); q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.cmd == 'pilot':
        return pilot(args)
    if args.cmd == 'power':
        return power(args)
    if args.cmd == 'analyse':
        return analyse(args)
    if args.cmd == 'freeze':
        return freeze(args)
    self_test()
    return 0


if __name__ == '__main__':
    sys.exit(main())
