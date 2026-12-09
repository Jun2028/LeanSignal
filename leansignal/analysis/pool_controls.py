#!/usr/bin/env python3
"""353: what carries the pool's agreement signal - length, generic style, or theorem-specific consensus?

Descriptive control read of 340's `text5` on the same already-read sealed banks (two miniF2F-test
pools and the sealed Lean Workbook pool). No new outcome-bearing measurement: the reads are fixed
in experiments/353-pool-controls/PLAN.md before the run and no verdict here is confirmatory.

Features (label-free, saved generation only):
  text5         340's instrument: mean Jaccard of the proof body's 5-word shingles with the
                attempt's siblings of the same theorem (statement excluded)
  body          proof-body whitespace-token count, read as a negative-length signal
  text5_cross   the same instrument against a fixed seeded reference set of 16 proofs of OTHER
                theorems of the same bank (generic-style probe)
  text5_specific text5 - text5_cross

Reads:
  gate          reproduce 340/344's text5 and body AUROCs and keep-max-text5 solved counts exactly
  length        within-theorem Spearman(text5, log body); residual text5 on log body; pass/fail
                pairs matched on body ratio in [0.8, 1.25]
  cross         within-theorem AUROC of text5_cross; paired bootstrap of text5 - text5_cross
  policies      keep max text5, keep shortest body, equal-weight within-theorem rank sum

Commands:
  freeze --out F                     hashes this module, the plan and the three bank inputs
  analyse --freeze F --out O         the one declared read; refuses without a matching freeze
  self-test                          hand-computed synthetic checks

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean, generation, API or model call.
"""
import argparse
import hashlib
import json
import math
import random
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_consensus import shingles
from leansignal.analysis.attempt_shape import body_tokens
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
BANKS = {
    'goedel-minif2f-test': Path('data/002-rollouts-v2-20261114'),
    'deepseek-minif2f-test': Path('data/054-second-prover-test-20261114'),
    'lean-workbook-test': Path('data/129-lean-workbook/bank'),
}
# Reproduction gate: the committed values of 340 / 344 on the same populations.
GATE = {
    'goedel-minif2f-test': dict(text5=0.6230243485689876, body=0.5774241777018368,
                                solved=80.0, expected=73.549),
    'deepseek-minif2f-test': dict(text5=0.6694033935413246, body=0.5617131910235359,
                                  solved=67.0, expected=56.969),
    'lean-workbook-test': dict(text5=0.6207253886010363, body=0.5694300518134715,
                               solved=52.0, expected=44.339),
}
REFERENCE_THEOREMS = 16
REFERENCE_SEED = 353
MATCH_LO, MATCH_HI = 0.8, 1.25          # matched pairs: body ratio inside this interval
BOOT = 4000
SEED = 353
POINT_BAR = 0.55                        # the project's AUROC floor for a survival read
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '353-pool-controls' / 'PLAN.md'
DEFINITION = (
    'text5 = mean Jaccard of the attempt proof body\'s 5-word shingles with each sibling\'s of the '
    'same theorem; body = proof-body token count, oriented shorter-higher; text5_cross = the same '
    'mean against 16 fixed proofs of other theorems; auroc = within-theorem pass-vs-fail pair AUROC, '
    'ties 1/2; policy = keep the best score and count a mixed theorem solved against its own pass '
    'rate. This is a declared post-hoc control read, not a frozen confirmation.')


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load_bank(run):
    """{theorem: [dict(sample, code, passed, output_tokens)]} over 144's loaded population.

    Same rule as 340/344: finish_reason stop, restorable code, restored sha256 equal to the
    verifier row's code_sha256. Only mixed theorems are returned (one pass and one failure)."""
    run = Path(run)
    bank = json.loads((run / 'bank.json').read_text())['theorems']
    names = {t['name']: t for t in bank}
    verdict = {}
    for p in sorted((run / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    table, loaded, bad = {}, 0, 0
    for gen_path in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        name = gen_path.stem
        if names[name]['split'] != SPLIT:
            raise SystemExit('refusing a non-sealed theorem: ' + name)
        rows = []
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
            rows.append(dict(sample=s, code=code, passed=v.get('passed') is True,
                             output_tokens=int(g['output_tokens'])))
            loaded += 1
        if bad:
            raise SystemExit('%d attempts of %s do not hash to the verifier row' % (bad, name))
        if len(rows) < 2:
            continue
        if 0 < sum(1 for r in rows if r['passed']) < len(rows):
            table[name] = sorted(rows, key=lambda r: r['sample'])
    count = dict(theorems=len(names), loaded_attempts=loaded, mixed_theorems=len(table),
                 attempts=sum(len(v) for v in table.values()))
    return table, count


def reference_set(table):
    """One attempt from each of 16 seeded mixed theorems: the other-theorem reference pool."""
    names = sorted(table)
    rng = random.Random(REFERENCE_SEED)
    picked = rng.sample(names, min(REFERENCE_THEOREMS, len(names)))
    refs = []
    for name in picked:
        row = table[name][0]
        refs.append(dict(theorem=name, sample=row['sample'], shingles=shingles(row['code'])))
    return refs


def features(table, refs):
    """Per-theorem rows with text5, body, text5_cross and text5_specific (all label-free)."""
    out = {}
    for name, rows in table.items():
        sh = {r['sample']: shingles(r['code']) for r in rows}
        samples = sorted(sh)
        for r in rows:
            s = r['sample']
            peers = [t for t in samples if t != s]
            text5 = sum(jaccard(sh[s], sh[t]) for t in peers) / len(peers)
            cross_refs = [x for x in refs if x['theorem'] != name]
            cross = sum(jaccard(sh[s], x['shingles']) for x in cross_refs) / len(cross_refs)
            r['text5'] = text5
            r['body'] = body_tokens(r['code'])
            r['text5_cross'] = cross
            r['text5_specific'] = text5 - cross
        out[name] = rows
    return out


def _pairs(rows, score, negative=False, matched=False):
    """(concordance, pair count) of pass-vs-fail pairs of one theorem, ties 1/2."""
    pos = [r for r in rows if r['passed']]
    neg = [r for r in rows if not r['passed']]
    c = 0.0
    n = 0
    for a in pos:
        sa = round(-a[score] if negative else a[score], 12)
        for b in neg:
            if matched:
                ratio = a['body'] / b['body'] if b['body'] else float('inf')
                if ratio > MATCH_HI:
                    ratio = 1.0 / ratio
                    if ratio < MATCH_LO:
                        continue
                elif ratio < MATCH_LO:
                    continue
            sb = round(-b[score] if negative else b[score], 12)
            c += 1.0 if sa > sb else 0.5 if sa == sb else 0.0
            n += 1
    return c, n


def pair_table(table, score, negative=False, matched=False):
    return {name: _pairs(rows, score, negative, matched) for name, rows in table.items()
            if _pairs(rows, score, negative, matched)[1] > 0}


def auroc_summary(pairs, boot=BOOT, seed=SEED):
    names = sorted(pairs)
    C = np.array([pairs[n][0] for n in names], dtype=float)
    P = np.array([pairs[n][1] for n in names], dtype=float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=boot).astype(float)
    reps = (W @ C) / (W @ P)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point=float(C.sum() / P.sum()), ci95=[float(lo), float(hi)],
                pairs=int(P.sum()), theorems=len(names))


def delta_summary(pa, pb, boot=BOOT, seed=SEED):
    """Paired paired-pair AUROC difference on the same theorem set."""
    names = sorted(set(pa) & set(pb))
    Ca = np.array([pa[n][0] for n in names], dtype=float)
    Cb = np.array([pb[n][0] for n in names], dtype=float)
    P = np.array([pa[n][1] for n in names], dtype=float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=boot).astype(float)
    reps = (W @ (Ca - Cb)) / (W @ P)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point=float((Ca.sum() - Cb.sum()) / P.sum()), ci95=[float(lo), float(hi)],
                pairs=int(P.sum()), theorems=len(names))


def policy(table, key, negative=False):
    diffs, solved, expected = {}, 0.0, 0.0
    for name, rows in table.items():
        rate = sum(1 for r in rows if r['passed']) / len(rows)
        score = (lambda r: -r[key]) if negative else (lambda r: r[key])
        kept = max(rows, key=lambda r: round(score(r), 12))
        solved += 1.0 if kept['passed'] else 0.0
        expected += rate
        diffs[name] = (1.0 if kept['passed'] else 0.0) - rate
    return diffs, solved, expected


def ranksum_policy(table):
    def ranks(vals):
        order = sorted(range(len(vals)), key=lambda i: vals[i])
        out = [0.0] * len(vals)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
                j += 1
            avg = (i + j) / 2.0
            for k in range(i, j + 1):
                out[order[k]] = avg
            i = j + 1
        return out
    diffs, solved, expected = {}, 0.0, 0.0
    for name, rows in table.items():
        rate = sum(1 for r in rows if r['passed']) / len(rows)
        rt = ranks([r['text5'] for r in rows])
        rs = ranks([-r['body'] for r in rows])  # shorter ranks higher
        kept = max(range(len(rows)), key=lambda i: rt[i] + rs[i])
        solved += 1.0 if rows[kept]['passed'] else 0.0
        expected += rate
        diffs[name] = (1.0 if rows[kept]['passed'] else 0.0) - rate
    return diffs, solved, expected


def boot_mean(diffs, boot=BOOT, seed=SEED):
    names = sorted(diffs)
    D = np.array([diffs[n] for n in names], dtype=float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=boot).astype(float)
    reps = (W @ D) / len(names)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point=float(np.mean(D)), ci95=[float(lo), float(hi)], theorems=len(names))


def policy_summary(table, key, negative=False):
    diffs, solved, expected = policy(table, key, negative)
    b = boot_mean(diffs)
    return dict(key=key, solved=float(solved), expected=round(float(expected), 3), **b)


def ranksum_summary(table):
    diffs, solved, expected = ranksum_policy(table)
    b = boot_mean(diffs)
    return dict(key='rank(text5) + rank(-body)', solved=float(solved),
                expected=round(float(expected), 3), **b)


def _rank(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    out = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0
        for k in range(i, j + 1):
            out[order[k]] = avg
        i = j + 1
    return out


def spearman(xs, ys):
    if len(xs) < 3:
        return None
    rx, ry = _rank(xs), _rank(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def residual_text5(table):
    """Within-theorem residual of text5 after a linear fit on log(body)."""
    out = {}
    for name, rows in table.items():
        xs = [math.log(r['body']) if r['body'] > 0 else 0.0 for r in rows]
        ys = [r['text5'] for r in rows]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        b = (sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx) if sxx > 0 else 0.0
        for r, x, y in zip(rows, xs, ys):
            r['text5_resid'] = y - (my + b * (x - mx))
        out[name] = rows
    return out


def analyse_bank(table, refs):
    table = features(table, refs)
    text5_pairs = pair_table(table, 'text5')
    body_pairs = pair_table(table, 'body', negative=True)
    cross_pairs = pair_table(table, 'text5_cross')
    resid_pairs = pair_table(residual_text5(table), 'text5_resid')
    matched_pairs = pair_table(table, 'text5', matched=True)
    corr = [spearman([r['text5'] for r in rows], [math.log(r['body']) if r['body'] > 0 else 0.0
                                                 for r in rows]) for rows in table.values()]
    corr = [c for c in corr if c is not None]
    out = dict(
        text5=auroc_summary(text5_pairs),
        body=auroc_summary(body_pairs),
        text5_cross=auroc_summary(cross_pairs),
        delta_within_minus_cross=delta_summary(text5_pairs, cross_pairs),
        auroc_resid_text5=auroc_summary(resid_pairs),
        auroc_matched_text5=auroc_summary(matched_pairs),
        corr_text5_logbody=dict(point=float(np.mean(corr)), theorems=len(corr)),
        policy_text5=policy_summary(table, 'text5'),
        policy_shortest=policy_summary(table, 'body', negative=True),
        policy_ranksum=ranksum_summary(table),
        policy_cross=policy_summary(table, 'text5_cross'),
    )
    return out


def check_gate(bank, out):
    g = GATE[bank]
    bad = []
    if abs(out['text5']['point'] - g['text5']) > 1e-9:
        bad.append('text5 %.12f != %.12f' % (out['text5']['point'], g['text5']))
    if abs(out['body']['point'] - g['body']) > 1e-9:
        bad.append('body %.12f != %.12f' % (out['body']['point'], g['body']))
    if abs(out['policy_text5']['solved'] - g['solved']) > 1e-9:
        bad.append('solved %.3f != %.3f' % (out['policy_text5']['solved'], g['solved']))
    if abs(out['policy_text5']['expected'] - g['expected']) > 1e-9:
        bad.append('expected %.3f != %.3f' % (out['policy_text5']['expected'], g['expected']))
    if bad:
        raise SystemExit('REPRODUCTION GATE FAILED for %s: %s' % (bank, '; '.join(bad)))


def reading(banks):
    """The pre-declared interpretation rules from PLAN.md, applied to the two sealed miniF2F banks."""
    sealed = ['goedel-minif2f-test', 'deepseek-minif2f-test']
    len_ok = all(banks[b]['auroc_resid_text5']['point'] >= POINT_BAR and
                 banks[b]['auroc_resid_text5']['ci95'][0] > 0.50 and
                 banks[b]['auroc_matched_text5']['point'] >= POINT_BAR and
                 banks[b]['auroc_matched_text5']['ci95'][0] > 0.50 for b in sealed)
    cross_ok = all(banks[b]['text5_cross']['point'] < POINT_BAR and
                   banks[b]['delta_within_minus_cross']['ci95'][0] > 0 for b in sealed)
    return dict(
        length=('SURVIVES LENGTH' if len_ok else 'ATTENUATED UNDER LENGTH CONTROL'),
        cross=('THEOREM-SPECIFIC' if cross_ok else 'PARTLY GENERIC STYLE'),
        note='descriptive; the sealed miniF2F pair decides both words; the workbook bank is reported '
             'beside them, not pooled')


def bank_digests():
    out = {}
    for bank, run in BANKS.items():
        files = (sorted((run / 'gen' / SPLIT).glob('*.jsonl')) +
                 sorted((run / 'verify' / SPLIT).glob('*.jsonl')))
        h = hashlib.sha256()
        for p in files:
            h.update(p.name.encode())
            h.update(sha_file(p).encode())
        out[bank] = dict(run=str(run), files=len(files), digest=h.hexdigest(),
                         bank_json=sha_file(run / 'bank.json'),
                         protocol=sha_file(run / 'protocol.json'))
    return out


def freeze(args):
    doc = dict(module='leansignal/analysis/pool_controls.py', module_sha=sha_file(__file__),
               plan='experiments/353-pool-controls/PLAN.md', plan_sha=sha_file(PLAN),
               split=SPLIT, banks=bank_digests(),
               reference=dict(theorems=REFERENCE_THEOREMS, seed=REFERENCE_SEED),
               gate=GATE, boot=BOOT, seed=SEED)
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('module changed since freeze')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('plan changed since freeze')
    now = bank_digests()
    for bank, d in doc['banks'].items():
        if now[bank]['digest'] != d['digest']:
            raise SystemExit('bank inputs changed since freeze: ' + bank)


def analyse(args):
    check_freeze(args.freeze)
    out = {}
    for bank, run in BANKS.items():
        table, count = load_bank(run)
        refs = reference_set(table)
        res = analyse_bank(table, refs)
        check_gate(bank, res)
        res['count'] = count
        res['reference'] = dict(theorems=len(refs),
                                names=[x['theorem'] for x in refs])
        out[bank] = res
        print('%s ok: text5 %.6f body %.6f cross %.6f resid %.6f matched %.6f' % (
            bank, res['text5']['point'], res['body']['point'], res['text5_cross']['point'],
            res['auroc_resid_text5']['point'], res['auroc_matched_text5']['point']))
    result = dict(definition=DEFINITION, split=SPLIT, status='declared post-hoc control read',
                  reference=dict(theorems=REFERENCE_THEOREMS, seed=REFERENCE_SEED),
                  rules=dict(point_bar=POINT_BAR, matched_body_ratio=[MATCH_LO, MATCH_HI],
                             boot=BOOT, seed=SEED),
                  banks=out, reading=reading(out))
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result['reading'], indent=2))
    return 0


def self_test():
    """Hand-computed checks of the pair AUROC, matched filter, policy and rank sum."""
    rows = [dict(passed=True, body=10.0, text5=0.9, text5_cross=0.2),
            dict(passed=False, body=10.0, text5=0.1, text5_cross=0.8),
            dict(passed=False, body=100.0, text5=0.2, text5_cross=0.2)]
    c, n = _pairs(rows, 'text5')
    assert (c, n) == (2.0, 2), (c, n)          # 0.9>0.1, 0.9>0.2
    c, n = _pairs(rows, 'text5', matched=True)
    assert (c, n) == (1.0, 1), (c, n)          # only the 10/10 pair survives
    c, n = _pairs(rows, 'text5_cross')
    assert (c, n) == (0.5, 2), (c, n)          # 0/1 against 0.8, tie against 0.2
    rows2 = [dict(passed=True, body=10.0, text5=0.5), dict(passed=False, body=10.0, text5=0.5)]
    assert _pairs(rows2, 'text5') == (0.5, 1)
    # policy: keep the max text5 -> one solved of one theorem, expected = 1/2
    diffs, solved, expected = policy({'t': rows}, 'text5')
    assert solved == 1.0 and abs(expected - 1 / 3) < 1e-12, (solved, expected)
    diffs, solved, expected = ranksum_policy({'t': rows})
    assert solved == 1.0, solved
    # residual: constant body -> residual equals text5 minus mean
    rt = residual_text5({'t': [dict(body=10.0, text5=1.0), dict(body=10.0, text5=3.0)]})
    assert abs(rt['t'][0]['text5_resid'] + 1.0) < 1e-12
    # spearman of a monotone map is 1
    assert abs(spearman([1, 2, 3], [10, 20, 30]) - 1.0) < 1e-12
    print('self-test ok')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    f = sub.add_parser('freeze')
    f.add_argument('--out', required=True)
    f.set_defaults(func=freeze)
    a = sub.add_parser('analyse')
    a.add_argument('--freeze', required=True)
    a.add_argument('--out', required=True)
    a.set_defaults(func=analyse)
    s = sub.add_parser('self-test')
    s.set_defaults(func=lambda _: self_test())
    args = ap.parse_args()
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
