#!/usr/bin/env python3
"""Post hoc addendum to F1 (176): how many final-block redraws per failed attempt?

The frozen replay interleaves four redraws after every failed sampled attempt (`M = 4` in
`leansignal.studies.reformalise`).  This script asks a policy question the frozen record does not
answer: at the same 16-fresh-attempt token budget, does the U/R gain grow with the number of
redraws spent per failed attempt, or does it saturate (or turn over) before four?  The four blocks
were already generated for the frozen record, so the sweep costs no GPU and no Lean: it drops blocks
from the existing per-attempt sets (the first m of the frozen seeded order, m = 0..4) and replays.

Design (post hoc, descriptive):
- Same loaders, banks, sample, unit and item costs as `replay_check.py`; the frozen `M = 4` cell is
  reproduced first and must equal `analysis.json`'s published `rule` fields.
- Paired across m: one set of 200 orderings per (bank, theorem) is drawn once and shared by every
  m, so the difference between two m values uses the same orderings with fewer blocks, not a fresh
  Monte Carlo.
- Contrasts: R(m) - Fresh and R(m) - R(4) at 16 units, charge 0 and charge 0.3 (the frozen primary
  charge), on the sealed bank and pooled over the two Goedel banks; theorem-clustered paired
  bootstrap (2,000 replicates), stratified by bank for the pooled rows.
- `m = 0` is Fresh by construction (no blocks), a self-check on the pairing.

This changes no frozen number and enters no paper claim; it is a policy sensitivity for the record.
Run it from the repository root:

    python3 experiments/176-f1-replication/intensity.py --work work/f1/work \
        --blocks work/f1/blocks --cache work/f1/work/fresh-cache.json

Writes `intensity.json` beside this script (CPU only; no GPU and no Lean).
"""
import argparse
import collections
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RECORD = Path(__file__).resolve().parent
BANK_ROOT = Path('data')
BANKS = {
    'goedel-proofnet-test': BANK_ROOT / '145-proofnet-test',
    'goedel-minif2f-test': BANK_ROOT / '002-rollouts-v2-20261114',
    'deepseek-minif2f-test': BANK_ROOT / '054-second-prover-test-20261114',
}
SPLIT = 'test'
DEFAULT_WORK = Path('work/f1/work')
DEFAULT_BLOCKS = Path('work/f1/blocks')
GOEDEL = ('goedel-proofnet-test', 'goedel-minif2f-test')
M_VALUES = (0, 1, 2, 3, 4)
BUDGET = 16
CHARGES = (0.0, 0.3)
REPLICATES = 200
BOOT = 2000


def _first_sample(path):
    out = {}
    with open(path, encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            out.setdefault(row['sample'], row)
    return path.stem, out


def build_cache(path, threads):
    """{bank: {theorem: {sample: {'tokens': n, 'passed': bool}}}} from the banks' own rows."""
    cache = {}
    with ThreadPoolExecutor(threads) as pool:
        for bank, run in BANKS.items():
            gp = sorted((run / 'gen' / SPLIT).glob('*.jsonl'))
            vp = sorted((run / 'verify' / SPLIT).glob('*.jsonl'))
            gens = dict(pool.map(_first_sample, gp))
            vers = dict(pool.map(_first_sample, vp))
            cache[bank] = {name: {int(s): dict(tokens=g['output_tokens'],
                                               passed=vers[name][s].get('passed') is True)
                                  for s, g in per.items()}
                           for name, per in gens.items()}
            print('%s: %d theorems' % (bank, len(cache[bank])), flush=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, sort_keys=True))
    return cache


def draw_order(blocks, blocks4, cblocks, rng):
    """The frozen draw stream, shared by every m: attempts, own blocks, then the cut arms' pools."""
    order = list(rng.permutation(8)) + list(8 + rng.permutation(16 - 8))
    kperm = {s: list(rng.permutation(len(v))) for s, v in sorted(blocks.items())}
    pool = sorted(blocks)
    sigma = [pool[i] for i in rng.permutation(len(pool))] if pool else []
    pool4 = sorted(blocks4)
    rng.permutation(len(pool4)) if pool4 else None
    poolc = sorted(cblocks)
    rng.permutation(len(poolc)) if poolc else None
    for _s, v in sorted(cblocks.items()):
        rng.permutation(len(v))
    return order, kperm, sigma


def sequences_m(c, y, blocks, order, kperm, sigma, m):
    """Fresh, R and U item lists for one shared ordering; both redraw arms keep the first m blocks."""
    fresh, r_items, u_items = [], [], []
    slot = 0
    for s in order:
        it = (c[s], 0, y[s])
        fresh.append(it)
        r_items.append(it)
        u_items.append(it)
        if not y[s] and s in blocks:
            r_items.extend(blocks[s][k] for k in kperm[s][:m])
            q = sigma[slot]
            slot += 1
            u_items.extend(blocks[q][k] for k in kperm[q][:m])
    return fresh, r_items, u_items


def first_success_cost(items):
    """(generated, prefix) tokens spent to the first passing item, or None."""
    g = p = 0
    for gi, pi, ok in items:
        g += gi
        p += pi
        if ok:
            return g, p
    return None


def walk_counts(items, budget, charge):
    """(solved, fresh attempts reached, blocks reached) before success or the budget."""
    total = 0.0
    nf = nb = 0
    for g, p, ok in items:
        total += g + charge * p
        if total > budget * (1 + 1e-9):
            return 0, nf, nb
        if p == 0:
            nf += 1
        else:
            nb += 1
        if ok:
            return 1, nf, nb
    return 0, nf, nb


def walks(bank, name, c, y, blocks, blocks4, cblocks, replicates, seed_of):
    """Mean solved and realised composition per (policy, m, charge), one theorem.

    The draws are the frozen `sequences` stream, so m = 4 reproduces `theorem_scores` exactly while
    every m shares the same orderings (paired across m)."""
    import numpy as np
    rng = np.random.default_rng(seed_of('f1-replay', bank, name))
    unit = sum(c) / len(c)
    acc = collections.defaultdict(float)
    for _ in range(replicates):
        order, kperm, sigma = draw_order(blocks, blocks4, cblocks, rng)
        for m in M_VALUES:
            fresh, r_items, u_items = sequences_m(c, y, blocks, order, kperm, sigma, m)
            for pol, items in (('fresh', fresh), ('R', r_items), ('U', u_items)):
                fc = first_success_cost(items)
                for lam in CHARGES:
                    acc['%s|%d|%g|m%d' % (pol, BUDGET, lam, m)] += (
                        fc is not None and fc[0] + lam * fc[1] <= BUDGET * unit * (1 + 1e-9))
                if pol == 'R':
                    solved, nf, nb = walk_counts(items, BUDGET * unit, 0.0)
                    acc['R|%d|0|m%d|nf' % (BUDGET, m)] += nf
                    acc['R|%d|0|m%d|nb' % (BUDGET, m)] += nb
    return {k: v / replicates for k, v in acc.items()}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--work', type=Path, default=DEFAULT_WORK)
    p.add_argument('--blocks', type=Path, default=DEFAULT_BLOCKS)
    p.add_argument('--cache', type=Path, default=None)
    p.add_argument('--replicates', type=int, default=REPLICATES)
    p.add_argument('--out', type=Path, default=RECORD / 'intensity.json')
    args = p.parse_args()
    if args.out.exists():
        raise SystemExit('%s exists: the addendum runs once' % args.out)
    started = time.monotonic()
    cache_path = args.cache or (args.work / 'fresh-cache.json')
    cache = json.loads(cache_path.read_text()) if cache_path.exists() else build_cache(cache_path, 32)

    sys.path.insert(0, str(REPO))
    import leansignal.studies.reformalise_f1 as F
    from leansignal.harness.rollouts import read_jsonl
    from leansignal.studies.reformalise import bootstrap as r1_bootstrap
    from leansignal.studies.reformalise import seed_of

    def bank_gens(bank):
        return {name: {int(s): dict(output_tokens=v['tokens'], text='')
                       for s, v in per.items()} for name, per in cache[bank].items()}

    def bank_verdicts(bank, unseal=False):
        return {name: {int(s): dict(passed=v['passed']) for s, v in per.items()}
                for name, per in cache[bank].items()}

    def load_arm(work, bank):
        bnds = F.r1.load_boundaries(work, bank) if (Path(work) / ('boundary-%s.jsonl' % bank)).exists() else {}
        gens, ver = {}, {}
        bp = args.blocks / ('blocks-%s.jsonl' % bank)
        if bp.exists():
            for r in read_jsonl(bp):
                key = (r['theorem'], r['sample'], r['k'])
                gens[key] = dict(output_tokens=r['output_tokens'], finish_reason=r['finish_reason'], text='')
                ver[key] = r
        return bnds, gens, ver

    F.bank_gens, F.bank_verdicts, F.load_arm = bank_gens, bank_verdicts, load_arm

    cb, cg, cv = F.load_arm(args.work, F.CUT)
    mc, cdrop = F.shrink(cb, cg, cv) if cb else (None, set())
    cut_blocks = F.arm_blocks(cb, cg, cv, mc, cdrop) if cb else {}

    def inputs(bank):
        bnds, gens, ver = F.load_arm(args.work, bank)
        m, dropped = F.shrink(bnds, gens, ver) if gens else (None, set())
        blocks_by = F.arm_blocks(bnds, gens, ver, m, dropped) if gens else {}
        return F.bank_gens(bank), F.bank_verdicts(bank, unseal=True), blocks_by, dropped, m

    # The sweep. m = 4 runs the frozen draw stream on the full block sets, so it is also the anchor.
    per_bank = {bank: {} for bank in BANKS}
    for bank in BANKS:
        gb, vb, blocks_by, dropped, m = inputs(bank)
        print('%s: %d theorems, frozen m = %s ...' % (bank, len(gb), m), flush=True)
        for name, att in sorted(gb.items()):
            if name in dropped:
                continue
            c = [att[s]['output_tokens'] for s in range(F.SAMPLES)]
            y = [vb[name][s]['passed'] is True for s in range(F.SAMPLES)]
            blocks = blocks_by.get(name, {})
            ins = sorted(blocks)[:F.CUT_ATTEMPTS]
            blocks4 = {s: blocks[s] for s in ins}
            cblocks = dict(cut_blocks.get(name, {})) if bank == F.CUT_SOURCE and name not in cdrop else {}
            per_bank[bank][name] = walks(bank, name, c, y, blocks, blocks4, cblocks,
                                         args.replicates, seed_of)

    pub = json.loads((RECORD / 'analysis.json').read_text())
    anchor_bad = []
    for lam, want in (('0', pub['rule']['pooled_c0']), ('0.3', pub['rule']['primary_c03'])):
        vals = [t['U|16|%s|m4' % lam] - t['fresh|16|%s|m4' % lam]
                for bank in GOEDEL for t in per_bank[bank].values()]
        got = 100 * sum(vals) / len(vals)
        if abs(got - want['point_pp']) > 1e-6:
            anchor_bad.append(dict(key='pooled c%s' % lam, want=want['point_pp'], got=got))
    by_bank = {}
    for bank in BANKS:
        vals = [t['U|16|0.3|m4'] - t['fresh|16|0.3|m4'] for t in per_bank[bank].values()]
        by_bank[bank] = 100 * sum(vals) / len(vals)
    for bank, want in pub['rule']['by_bank_c03'].items():
        if abs(by_bank[bank] - want['point_pp']) > 1e-6:
            anchor_bad.append(dict(key='by_bank ' + bank, want=want['point_pp'], got=by_bank[bank]))
    if anchor_bad:
        raise SystemExit('m=4 does not reproduce the published rule: %r' % anchor_bad)
    print('anchor: m=4 reproduces the published rule exactly', flush=True)

    contrasts = {}
    for lam in CHARGES:
        for label, banks in (('sealed', ('goedel-proofnet-test',)), ('pooled-goedel', GOEDEL)):
            for m in M_VALUES:
                contrasts['R_m%d-fresh|16|%g|%s' % (m, lam, label)] = r1_bootstrap(
                    per_bank, 'R|16|%g|m%d' % (lam, m), 'fresh|16|%g|m%d' % (lam, m), banks,
                    seed=seed_of('f1-intensity', label, lam, m, 'fresh'))
                contrasts['R_m%d-R_m4|16|%g|%s' % (m, lam, label)] = r1_bootstrap(
                    per_bank, 'R|16|%g|m%d' % (lam, m), 'R|16|%g|m4' % lam, banks,
                    seed=seed_of('f1-intensity', label, lam, m, 'm4'))
                contrasts['U_m%d-fresh|16|%g|%s' % (m, lam, label)] = r1_bootstrap(
                    per_bank, 'U|16|%g|m%d' % (lam, m), 'fresh|16|%g|m%d' % (lam, m), banks,
                    seed=seed_of('f1-intensity', label, lam, m, 'U'))
    composition = {}
    for bank in BANKS:
        n = len(per_bank[bank])
        for m in M_VALUES:
            composition['%s|m%d' % (bank, m)] = dict(
                fresh_attempts=sum(t['R|16|0|m%d|nf' % m] for t in per_bank[bank].values()) / n,
                blocks=sum(t['R|16|0|m%d|nb' % m] for t in per_bank[bank].values()) / n)
    doc = dict(
        question='does the final-block-redraw gain grow, saturate or turn over with the number of '
                 'redraws per failed attempt, at the same 16-fresh-attempt token budget?',
        status='post hoc descriptive sensitivity; the frozen policy is m=4; no paper claim changes',
        anchor=dict(published_rule_reproduced=True, by_bank_c03=by_bank, tolerance='1e-6 pp'),
        design=dict(banks=sorted(BANKS), budget=BUDGET, charges=list(CHARGES), m=list(M_VALUES),
                    replicates=args.replicates, boot=BOOT, orderings='shared across m (paired)'),
        contrasts=contrasts, composition=composition,
        compute=dict(cpu='host python3, no GPU, no Lean',
                     wall_seconds=round(time.monotonic() - started, 1)),
    )
    args.out.write_text(json.dumps(doc, indent=1) + '\n')
    for label in ('sealed', 'pooled-goedel'):
        for lam in CHARGES:
            print('\n%s, charge %g, budget %d (R - Fresh, pp; 95%%)' % (label, lam, BUDGET))
            for m in M_VALUES:
                c = contrasts['R_m%d-fresh|16|%g|%s' % (m, lam, label)]
                d = contrasts['R_m%d-R_m4|16|%g|%s' % (m, lam, label)]
                print('  m=%d  %+.2f (%+.2f, %+.2f)   vs m4 %+.2f (%+.2f, %+.2f)' % (
                    m, c['point_pp'], c['lo_pp'], c['hi_pp'], d['point_pp'], d['lo_pp'], d['hi_pp']))
    for bank in BANKS:
        print('\n%s composition at budget %d, charge 0 (per theorem):' % (bank, BUDGET))
        for m in M_VALUES:
            z = composition['%s|m%d' % (bank, m)]
            print('  m=%d  %.2f fresh attempts, %.2f blocks' % (m, z['fresh_attempts'], z['blocks']))
    print('\nwrote %s' % args.out)


if __name__ == '__main__':
    main()
