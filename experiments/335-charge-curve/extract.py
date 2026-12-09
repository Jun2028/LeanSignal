#!/usr/bin/env python3
"""Extract F1's per-theorem replay values for the charge-curve record (335).

F1 (176) published only pooled and by-bank contrasts; its per-theorem replay values were computed
and thrown away. This script recomputes them from the rows that are still on disk, using the frozen
replay code in `leansignal.studies.reformalise_f1` and the same loader substitution as
`experiments/176-f1-replication/replay_check.py` (whose gate this script repeats on the extracted
numbers). Nothing is regenerated, no Lean runs, no GPU: saved rows only.

Per theorem it stores the five policies' values at both budgets and all four charges; the record's
`analyse` phase reads them and reports the curve, its bank heterogeneity and its zero crossing.

  extract.py --out per-theorem.json            every block (m = 4)
  extract.py --out halves-01.json --blocks 01  blocks k in {0, 1} only (split-half stability)
  extract.py --out halves-23.json --blocks 23  blocks k in {2, 3} only

Run it in the study container from the repository root (same command as tests/run.sh):
  singularity exec --cleanenv --bind "$PWD" --env PYTHONNOUSERSITE=1 \
    images/pytorch_2.6.0_cuda_12.8.sif \
    work/vllm/venvs/clean-pytorch_2.6.0_cuda_12.8_vllm_0.8.5/bin/python \
    experiments/335-charge-curve/extract.py --out experiments/335-charge-curve/per-theorem.json
"""
import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_WORK = Path('work/f1/work')
DEFAULT_BLOCKS = Path('work/f1/blocks')
BANKS = ('goedel-proofnet-test', 'goedel-minif2f-test', 'deepseek-minif2f-test')
FIELDS = ('point_pp', 'lo_pp', 'hi_pp', 'theorems', 'point_theorems')


def load(args):
    """Patch F1's three bank loaders with the retained rows, exactly as replay_check.py does."""
    sys.path.insert(0, str(REPO))
    from leansignal.harness.rollouts import read_jsonl
    import leansignal.studies.reformalise_f1 as F

    cache_path = DEFAULT_WORK / 'fresh-cache.json'
    if not cache_path.exists():
        raise SystemExit('missing ' + str(cache_path) + '; rebuild it with replay_check.py')
    cache = json.loads(cache_path.read_text())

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
    return F


def keep(blocks, ks):
    """Filter an attempt's block list to the indices in `ks` (None: keep every block)."""
    if ks is None:
        return blocks
    return {s: [b for i, b in enumerate(v) if i in ks] for s, v in blocks.items() if len(v) > max(ks)}


def scores_for(F, bank, ks, replicates, cut_blocks, cdrop):
    """{theorem: {policy|budget|charge: value}} for one bank, as F1's analyse computes them.

    The cut arm's blocks are passed for the sealed bank exactly as `analyse` does: they feed only
    the C policy, but `sequences` draws their permutations from the same generator, so passing an
    empty dict would move the U draws too. The replay gate caught that coupling.
    """
    gens_b, verd = F.bank_gens(bank), F.bank_verdicts(bank, unseal=True)
    bnds, gens, ver = F.load_arm(DEFAULT_WORK, bank)
    m, dropped = F.shrink(bnds, gens, ver)
    blocks_by = F.arm_blocks(bnds, gens, ver, m, dropped)
    out = {}
    for name, att in sorted(gens_b.items()):
        if name in dropped:
            continue
        c = [att[s]['output_tokens'] for s in range(F.SAMPLES)]
        y = [verd[name][s]['passed'] is True for s in range(F.SAMPLES)]
        blocks = keep(blocks_by.get(name, {}), ks)
        ins = sorted(blocks)[:F.CUT_ATTEMPTS]
        blocks4 = {s: blocks[s] for s in ins}
        cblocks = dict(cut_blocks.get(name, {})) if bank == F.CUT_SOURCE and name not in cdrop else {}
        out[name] = F.theorem_scores(bank, name, c, y, blocks, blocks4, cblocks, replicates)
    return out


def compact(per_theorem, replicates):
    """{theorems: [...], '<policy>|<budget>|<charge>': [...]} with values as exact counts of the
    `replicates` orderings (F1's values are k/replicates, so this is lossless)."""
    names = sorted(per_theorem)
    keys = sorted(k for k in per_theorem[names[0]]
                  if k.split('|')[0] in ('fresh', 'U') and len(k.split('|')) == 3)
    out = {'theorems': names, 'unit': 'counts of %d orderings' % replicates}
    for k in keys:
        out[k] = [int(round(per_theorem[n][k] * replicates)) for n in names]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', required=True, type=Path)
    ap.add_argument('--blocks', type=Path, default=DEFAULT_BLOCKS)
    ap.add_argument('--replicates', type=int, default=200, help='orderings; F1 used 200')
    ap.add_argument('--half', choices=('all', '01', '23'), default='all')
    ap.add_argument('--threads', type=int, default=3)
    args = ap.parse_args()
    if args.out.exists():
        raise SystemExit(str(args.out) + ' exists: the extraction runs once')
    ks = {'all': None, '01': {0, 1}, '23': {2, 3}}[args.half]
    F = load(args)
    cb, cg, cv = F.load_arm(DEFAULT_WORK, F.CUT)
    mc, cdrop = F.shrink(cb, cg, cv) if cb else (None, set())
    cut_blocks = F.arm_blocks(cb, cg, cv, mc, cdrop) if cb else {}
    out = {'half': args.half, 'replicates': args.replicates,
           'orderings': 'leansignal.studies.reformalise_f1.theorem_scores, seed_of("f1-replay", bank, name)',
           'banks': {}}
    with ThreadPoolExecutor(args.threads) as pool:
        futs = {b: pool.submit(scores_for, F, b, ks, args.replicates, cut_blocks, cdrop) for b in BANKS}
        for b, f in futs.items():
            out['banks'][b] = compact(f.result(), args.replicates)
            print('%s: %d theorems' % (b, len(out['banks'][b]['theorems'])), flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, sort_keys=True, separators=(',', ':')))
    print('wrote', args.out, '%.1f kB' % (args.out.stat().st_size / 1024))
    return 0


if __name__ == '__main__':
    sys.exit(main())
