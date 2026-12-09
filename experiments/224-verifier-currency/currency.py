#!/usr/bin/env python3
"""Re-price F1's (176) frozen Fresh/R/U replay in the verifier's currencies.

F1 froze the re-formalisation (U) arm and its draw order and read the gain in generated
tokens: +2.93 pp on the sealed ProofNet# test bank at the 0.3 prefix charge. This script keeps
the arms, seeds, orderings and bootstrap and changes only the budget currency:

  tokens   generated tokens + charge * prefix tokens (F1's rule; charge 0 is the control)
  calls    one Lean check per candidate whose compile ran, 0 when no code block existed
  cpu      the candidate's measured compile CPU-seconds

Revision 2 (2026-11-24): two defects in revision 1 are fixed. (a) A block row's
`kind` was not carried, so `checkable('stop', finish)` was always true and 132 sealed / 48
Goedel-miniF2F truncated blocks (plus 44 DeepSeek search_tactic blocks and 27 fresh
search_tactic rejections) were charged a call and CPU for a compile that never ran. (b) The
replay advanced the RNG only through Fresh/R/U; F1's `reformalise_f1.sequences` also draws the
U4 and C arms, so every ordering after the first diverged from F1's published run. Both are
repaired here and a hard reproduction gate asserts F1's published totals.

usage: currency.py run --out currency.json
       currency.py self-test

Inputs are read-only and hash-pinned by the record's freeze.json. The analysis is post hoc and
descriptive: F1 already opened the sealed bank's verdicts; nothing here is confirmatory.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from leansignal.studies import reformalise as r1
from leansignal.studies import reformalise_f1 as f1
F1 = ROOT / 'experiments' / '176-f1-replication'
RUNS = Path('data')
BLOCKS = Path('work/f1/blocks')
BANK_RUNS = {
    'goedel-proofnet-test': '145-proofnet-test',
    'goedel-minif2f-test': '002-rollouts-v2-20261114',
    'deepseek-minif2f-test': '054-second-prover-test-20261114',
}
BANKS = tuple(BANK_RUNS)
SEALED = 'goedel-proofnet-test'
GOEDEL = ('goedel-proofnet-test', 'goedel-minif2f-test')
CALL_BUDGETS = (4, 8, 16)
CPU_BUDGETS = (16,)
TOKEN_BUDGET = 16
TOKEN_CHARGE = 0.3
M = 4
LABELS = (('goedel', list(GOEDEL)), ('sealed', [SEALED]),
          ('minif2f', ['goedel-minif2f-test']), ('deepseek', ['deepseek-minif2f-test']))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manifest(base, paths):
    """One digest over a file set: relative path and sha256 of every file, sorted."""
    base = Path(base)
    rows = sorted('%s %s\n' % (Path(p).relative_to(base), sha(p)) for p in paths)
    return dict(files=len(rows), sha256=hashlib.sha256(''.join(rows).encode()).hexdigest())


def scheme():
    out = [('tokens', TOKEN_BUDGET, 0.0), ('tokens', TOKEN_BUDGET, TOKEN_CHARGE)]
    out += [('calls', b, None) for b in CALL_BUDGETS]
    out += [('cpu', b, None) for b in CPU_BUDGETS]
    return out


def key(pol, mode, budget, charge):
    return '%s|%s|%d|%g' % (pol, mode, budget, charge or 0.0) if mode == 'tokens' else \
        '%s|%s|%d' % (pol, mode, budget)


# A Lean call is paid only when a code block existed and a compile ran. The bank logs exactly
# these four kinds for a real compile; truncated/no_theorem/search_tactic rows produced no code.
CHECKED = ('verified', 'lean_error', 'cpu_limit', 'silence')


def checkable(kind):
    return kind in CHECKED


def load_blocks(bank):
    """({theorem: {sample: [(generated, prefix, passed, cpu, finish_reason)] * 4}}, recorded CPUs)."""
    by = collections.defaultdict(dict)
    recorded = []
    for line in open(BLOCKS / ('blocks-%s.jsonl' % bank)):
        d = json.loads(line)
        by[d['theorem']].setdefault(d['sample'], []).append(d)
        if d.get('cpu') is not None:
            recorded.append(float(d['cpu']))
    out = {}
    for name, samples in by.items():
        out[name] = {}
        for s, rows in samples.items():
            rows.sort(key=lambda r: r['k'])
            if len(rows) != M:
                raise SystemExit('%s/%s has %d blocks, not %d' % (bank, name, len(rows), M))
            out[name][s] = [(r['output_tokens'], r['prefix_tokens'], r['passed'] is True,
                             r.get('cpu'), r['kind']) for r in rows]
    return out, recorded


def load_cut_counts(bank):
    """{theorem: [cut blocks per sample in sorted sample order]} for the sealed cut arm. F1's
    draw stream advances over these even though this replay does not score the C arm."""
    if bank != f1.CUT_SOURCE:
        return {}
    path = BLOCKS / ('blocks-%s-cut.jsonl' % f1.CUT_SOURCE)
    if not path.exists():
        return {}
    by = collections.defaultdict(dict)
    for line in open(path):
        d = json.loads(line)
        by[d['theorem']][d['sample']] = by[d['theorem']].get(d['sample'], 0) + 1
    return {name: [n for _, n in sorted(samples.items())] for name, samples in by.items()}


def theorem_data(bank):
    """Per theorem: attempts, verdicts, checkability, priced CPU and the four U blocks."""
    gens = f1.bank_gens(bank)
    verd = f1.bank_verdicts(bank, unseal=True)
    blocks, block_cpu = load_blocks(bank)
    cut = load_cut_counts(bank)
    fresh_cpu = [v['cpu_seconds'] for by in verd.values() for v in by.values()
                 if checkable(v.get('kind')) and v.get('cpu_seconds') is not None]
    fmean, bmean = sum(fresh_cpu) / len(fresh_cpu), sum(block_cpu) / len(block_cpu)
    data, cov = {}, collections.Counter()
    for name, att in sorted(gens.items()):
        c = [att[s]['output_tokens'] for s in range(r1.SAMPLES)]
        y = [verd[name][s]['passed'] is True for s in range(r1.SAMPLES)]
        chk = [checkable(verd[name][s].get('kind')) for s in range(r1.SAMPLES)]
        cpu = []
        for s in range(r1.SAMPLES):
            v, got = verd[name][s], verd[name][s].get('cpu_seconds')
            if not chk[s]:
                cpu.append(0.0)
                cov['fresh_nocode'] += 1
                cov['fresh_nocode_' + str(v.get('kind'))] += 1
            elif got is not None:
                cpu.append(float(got))
                cov['fresh_cpu_recorded'] += 1
            else:
                cpu.append(fmean)
                cov['fresh_cpu_imputed'] += 1
        priced = {}
        for s, rows in blocks.get(name, {}).items():
            vals = []
            for g, p, ok, got, kind in rows:
                if not checkable(kind):
                    vals.append((g, p, ok, 0.0, False))
                    cov['block_nocode'] += 1
                    cov['block_nocode_' + str(kind)] += 1
                elif got is not None:
                    vals.append((g, p, ok, float(got), True))
                    cov['block_cpu_recorded'] += 1
                else:
                    vals.append((g, p, ok, bmean, True))
                    cov['block_cpu_imputed'] += 1
            priced[s] = vals
        data[name] = dict(c=c, y=y, cpu=cpu, check=chk, blocks=priced,
                          cut=cut.get(name, []))
    cov['fresh_cpu_per_attempt'] = fmean
    cov['block_cpu_per_block'] = bmean
    return data, dict(cov), len(gens)


def sequences(t, rng):
    """F1's exact draw stream, with each item's costs attached. The U4 and C arms' draws are
    consumed but unused: they advance the RNG that the next ordering's first draws depend on."""
    c, y, cpu, chk, blocks = t['c'], t['y'], t['cpu'], t['check'], t['blocks']
    order = list(rng.permutation(r1.NESTED)) + list(r1.NESTED + rng.permutation(r1.SAMPLES - r1.NESTED))
    kperm = {s: list(rng.permutation(len(v))) for s, v in sorted(blocks.items())}
    pool = sorted(blocks)
    sigma = [pool[i] for i in rng.permutation(len(pool))] if pool else []
    ins = sorted(blocks)[:f1.CUT_ATTEMPTS]
    if ins:
        rng.permutation(len(ins))  # F1's sigma4
    cut = t.get('cut') or []
    if cut:
        rng.permutation(len(cut))  # F1's sigmac over this theorem's cut samples
        for n in cut:
            rng.permutation(n)     # F1's kpermc
    pol = {k: [] for k in ('fresh', 'R', 'U')}
    slot = 0
    for s in order:
        it = (c[s], 0.0, y[s], cpu[s], chk[s])
        for v in pol.values():
            v.append(it)
        if not y[s] and s in blocks:
            pol['R'].extend(blocks[s][k] for k in kperm[s])
            q = sigma[slot]
            slot += 1
            pol['U'].extend(blocks[q][k] for k in kperm[q])
    return pol


def cost(item, mode, charge):
    g, p, ok, cpu, chk = item
    if mode == 'tokens':
        return g + charge * p
    if mode == 'calls':
        return 1.0 if chk else 0.0
    return cpu


def walk(items, budget, mode, charge):
    """(solved, generated tokens, Lean calls, Lean CPU) spent up to the first success or the
    first item that would exceed the budget."""
    total = gen = calls = cpu = 0.0
    for it in items:
        total += cost(it, mode, charge)
        if total > budget * (1 + 1e-9):
            return 0, gen, calls, cpu
        gen += it[0]
        calls += 1.0 if it[4] else 0.0
        cpu += it[3]
        if it[2]:
            return 1, gen, calls, cpu
    return 0, gen, calls, cpu


def analyse(replicates):
    per_bank, spend, coverage = {}, {}, {}
    for bank in BANKS:
        data, coverage[bank], n = theorem_data(bank)
        scores, spent = {}, collections.defaultdict(lambda: collections.defaultdict(float))
        for name, t in sorted(data.items()):
            rng = np.random.default_rng(r1.seed_of('f1-replay', bank, name))
            unit = sum(t['c']) / len(t['c'])
            cpu_budget = sum(t['cpu'])
            acc = collections.defaultdict(float)
            for _ in range(replicates):
                for pol, items in sequences(t, rng).items():
                    for mode, b, charge in scheme():
                        budget = b * unit if mode == 'tokens' else (
                            float(b) if mode == 'calls' else cpu_budget * b / TOKEN_BUDGET)
                        solved, g, calls, cpu = walk(items, budget, mode, charge or 0.0)
                        k = key(pol, mode, b, charge)
                        acc[k] += solved
                        spent[k]['tokens'] += g
                        spent[k]['calls'] += calls
                        spent[k]['cpu'] += cpu
            scores[name] = {k: v / replicates for k, v in acc.items()}
        per_bank[bank] = scores
        spend[bank] = {k: {m: v / (replicates * n) for m, v in d.items()} for k, d in spent.items()}
    return per_bank, spend, coverage


def contrasts(per_bank):
    out = {}
    for mode, b, charge in scheme():
        for pa, pb in (('U', 'fresh'), ('R', 'fresh'), ('U', 'R')):
            for label, banks in LABELS:
                a, c = key(pa, mode, b, charge), key(pb, mode, b, charge)
                out.setdefault('%s-%s|%s|%d|%g' % (pa, pb, mode, b, charge or 0.0), {})[label] = \
                    r1.bootstrap(per_bank, a, c, banks,
                                 seed=r1.seed_of('currency-boot', label, mode, b, pa, pb))
    return out


def reproduction(per_bank):
    published = json.load(open(F1 / 'analysis.json'))['totals']
    out = {}
    for pol in ('fresh', 'R', 'U'):
        for b in (TOKEN_BUDGET,):
            for charge in (0.0, TOKEN_CHARGE):
                for bank in BANKS:
                    pub = published['%s|%s|%d|%g' % (bank, pol, b, charge)]
                    got = sum(t[key(pol, 'tokens', b, charge)] for t in per_bank[bank].values())
                    out['%s|%s|%d|%g' % (bank, pol, b, charge)] = dict(
                        published=pub, recomputed=got, delta=got - pub)
    return out


GATE = (
    ('goedel-proofnet-test', 'U', 0.3, '34.575'),
    ('goedel-proofnet-test', 'R', 0.3, '34.21'),
    ('goedel-proofnet-test', 'U', 0.0, '36.125'),
    ('goedel-proofnet-test', 'R', 0.0, '35.975'),
    ('goedel-minif2f-test', 'U', 0.3, '199.855'),
)


def reproduction_gate(per_bank):
    """Assert F1's published held-out totals before any output is written. This one gate catches
    both revision-1 defects: a wrong call/CPU price moves nothing here, but a diverged RNG does."""
    published = json.load(open(F1 / 'analysis.json'))['totals']
    out, bad = {}, []
    for bank, pol, charge, _ in GATE:
        k = key(pol, 'tokens', TOKEN_BUDGET, charge)
        got = sum(t[k] for t in per_bank[bank].values())
        name = '%s|%s|%d|%g' % (bank, pol, TOKEN_BUDGET, charge)
        want = published[name]
        out[name] = dict(got=got, published=want, delta=got - want)
        if abs(got - want) > 1e-6:
            bad.append((name, got, want))
    if bad:
        raise SystemExit('reproduction gate failed: ' + ', '.join(
            '%s got %.9f published %.9f' % b for b in bad))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=('run', 'self-test'))
    ap.add_argument('--out', default=str(HERE / 'currency.json'))
    ap.add_argument('--replicates', type=int, default=r1.REPLICATES)
    a = ap.parse_args()
    if a.phase == 'self-test':
        return self_test()
    freeze = json.load(open(HERE / 'freeze.json'))
    gens_verify = [p for run in BANK_RUNS.values()
                   for sub in ('gen/test', 'verify/test')
                   for p in sorted((RUNS / run / sub).glob('*.jsonl'))]
    want = freeze['inputs']
    if manifest(RUNS, gens_verify)['sha256'] != want['gens_verify']['sha256']:
        raise SystemExit('the bank gen/verify rows drifted from freeze.json')
    if manifest(BLOCKS, sorted(BLOCKS.glob('blocks-*.jsonl')))['sha256'] != want['blocks']['sha256']:
        raise SystemExit('the reduced block rows drifted from freeze.json')
    per_bank, spend, coverage = analyse(a.replicates)
    gate = reproduction_gate(per_bank)
    con = contrasts(per_bank)
    primary = con['U-fresh|calls|%d|0' % CALL_BUDGETS[-1]]['sealed']
    token = con['U-fresh|tokens|%d|%g' % (TOKEN_BUDGET, TOKEN_CHARGE)]['sealed']
    survived = primary['point_pp'] >= 1.0 and primary['lo_pp'] > 0
    out = dict(
        analysis='verifier-currency', revision=2, date='2026-11-24', post_hoc=True,
        replicates=a.replicates,
        question="Does F1's token-priced gain survive when both arms get the same verifier budget?",
        definitions=dict(
            tokens='generated tokens + charge * prefix tokens (F1 rule); budget 16 * mean attempt tokens',
            calls='1 per candidate whose compile ran (kind in verified/lean_error/cpu_limit/silence), '
                  '0 for no code block; budget b',
            cpu='measured compile cpu_seconds per candidate; no-code rows cost 0; cache hits at the bank mean',
            cpu_budget='16 * mean fresh-attempt cpu_seconds over the theorem\'s 16 attempts (= its sum / 16)',
            replay='F1 exact draw stream (reformalise_f1.sequences), seed_of("f1-replay", bank, theorem), '
                   '200 orderings',
            bootstrap='theorem-clustered paired, 2000 replicates, 95% percentile',
            gate='F1 published totals reproduced to < 1e-6 theorem (sealed U/R at 16|0.3 and 16|0, '
                 'miniF2F U at 16|0.3)',
        ),
        amendment='Revision 2: carried kind so no-code rows cost no call/CPU (132 sealed + '
                  '48 Goedel-miniF2F truncated blocks, 44 DeepSeek search_tactic blocks, 27 fresh '
                  'search_tactic rejections), and consumed F1\'s full draw stream including the U4/C arms. '
                  'The frozen primary and reading are unchanged.',
        primary=dict(bank=SEALED, currency='calls', budget=CALL_BUDGETS[-1],
                     bar="F1's CONFIRMED bar (+1.0 pp and lower > 0)",
                     verdict='SURVIVES' if survived else 'DOES NOT SURVIVE',
                     contrast=primary, token_control=token),
        contrasts=con, spend=spend, coverage=coverage, reproduction=reproduction(per_bank),
        reproduction_gate=gate,
        inputs=want,
    )
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(dict(primary=out['primary'], token=token), indent=1))


def self_test():
    """Known-answer checks on the three cost functions and the walk, no data."""
    t = (10, 100, False, 1.0, True)
    b = (10, 100, True, 2.0, True)
    trunc = (10, 100, True, 0.0, False)
    assert cost(t, 'tokens', 0.3) == 40
    assert cost(t, 'calls', 0) == 1
    assert cost(trunc, 'calls', 0) == 0
    assert cost(b, 'cpu', 0) == 2.0
    assert walk([t, b], 2, 'calls', 0) == (1, 20, 2.0, 3.0)
    assert walk([t, b], 1, 'calls', 0) == (0, 10, 1.0, 1.0)
    assert walk([t, b], 30, 'tokens', 0.3)[0] == 0
    assert walk([t, b], 80, 'tokens', 0.3)[0] == 1
    assert walk([trunc], 0, 'calls', 0)[0] == 1
    assert walk([t, b], 2, 'cpu', 0) == (0, 10, 1.0, 1.0)
    assert walk([t, b], 3, 'cpu', 0)[0] == 1
    # revision 2: a call is paid only for a real compile, and the draw stream is F1's
    assert not checkable('truncated') and not checkable('search_tactic') and not checkable('no_theorem')
    assert checkable('verified') and checkable('cpu_limit') and checkable('silence')
    g = np.random.default_rng(9)
    c = [int(x) for x in g.integers(100, 4000, 16)]
    y = [bool(x) for x in g.integers(0, 2, 16)]
    raw = {s: tuple((int(g.integers(20, 500)), int(g.integers(100, 3000)), bool(g.integers(0, 2)))
                    for _ in range(4)) for s in range(16) if not y[s]}
    ins = sorted(raw)[:4]
    cbl = {s: tuple((int(g.integers(20, 500)), int(g.integers(100, 3000)), bool(g.integers(0, 2)))
                    for _ in range(4)) for s in ins}
    t2 = dict(c=c, y=y, cpu=[1.0] * 16, check=[True] * 16,
              blocks={s: tuple((a, b, ok, 1.0, True) for a, b, ok in v) for s, v in raw.items()},
              cut=[len(cbl[s]) for s in sorted(cbl)])
    want = f1.sequences(c, y, raw, {s: raw[s] for s in ins}, cbl, np.random.default_rng(5))
    got = sequences(t2, np.random.default_rng(5))
    for k in ('fresh', 'R', 'U'):
        assert [(a, b, ok) for a, b, ok, _ in want[k]] == [(a, b, ok) for a, b, ok, _, _ in got[k]], k
    r1_, r2_ = np.random.default_rng(5), np.random.default_rng(5)
    f1.sequences(c, y, raw, {s: raw[s] for s in ins}, cbl, r1_)
    sequences(t2, r2_)
    assert r1_.random() == r2_.random(), 'C must consume exactly F1 draws'
    print('self-test: ok')


if __name__ == '__main__':
    main()
