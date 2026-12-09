#!/usr/bin/env python3
"""Re-run F1's published replay (176) from the retained rows and check `analysis.json`.

The redraw text was reduced to per-block rows (`work/f1/blocks/`) and deleted after
the record merged, so the record's `analyse` cannot be re-run from its own work folder. This check
re-runs the same frozen analysis (200 seeded orderings, theorem-clustered bootstrap) from data that
is still on disk:

- the per-block rows: output tokens, finish reason and the Lean verdict of each generated block;
- a rebuildable cache of the three banks' own 16 attempts per theorem: output tokens and verdict.

Only the three loaders are replaced (`bank_gens`, `bank_verdicts`, `load_arm`); bounds, strata,
orderings, the replay and the bootstrap are the analysis code in this repository, so a change in
that code that moves a published number fails this check. The near-copy section is not re-derivable
(its text is gone) and is reported as absent; no headline field depends on it.

Run it in the study container from the repository root, e.g.:

    bash tests/run.sh --help                       # shows the container command
    singularity exec --cleanenv --bind "$PWD" --env PYTHONNOUSERSITE=1 \
      images/pytorch_2.6.0_cuda_12.8.sif \
      work/vllm/venvs/clean-pytorch_2.6.0_cuda_12.8_vllm_0.8.5/bin/python \
      experiments/176-f1-replication/replay_check.py

Exit status 0 means every published `rule` field reproduced exactly.
"""
import argparse
import json
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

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
FIELDS = ('point_pp', 'lo_pp', 'hi_pp', 'theorems', 'point_theorems')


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


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--work', type=Path, default=DEFAULT_WORK, help='F1 work folder (bounds, sample)')
    p.add_argument('--blocks', type=Path, default=DEFAULT_BLOCKS, help='per-block rows from reduce.py')
    p.add_argument('--cache', type=Path, default=None, help='fresh-attempt cache (built if absent)')
    p.add_argument('--replicates', type=int, default=200, help='orderings; the published run used 200')
    p.add_argument('--threads', type=int, default=32)
    args = p.parse_args()
    cache_path = args.cache or (args.work / 'fresh-cache.json')
    if cache_path.exists():
        cache = json.loads(cache_path.read_text())
    else:
        cache = build_cache(cache_path, args.threads)

    sys.path.insert(0, str(REPO))
    import leansignal.studies.reformalise_f1 as F
    from leansignal.harness.rollouts import read_jsonl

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

    tmp = Path(tempfile.mkdtemp()) / 'replay.json'
    F.analyse(SimpleNamespace(work=str(args.work), out=str(tmp), replicates=args.replicates))
    replay = json.loads(tmp.read_text())
    published = json.loads((RECORD / 'analysis.json').read_text())

    bad = 0
    groups = [('pooled_c0', published['rule']['pooled_c0'], replay['rule']['pooled_c0']),
              ('primary_c03', published['rule']['primary_c03'], replay['rule']['primary_c03'])]
    groups += [(bank, published['rule']['by_bank_c03'][bank], replay['rule']['by_bank_c03'][bank])
               for bank in sorted(published['rule']['by_bank_c03'])]
    for label, want, got in groups:
        diff = {k: (want.get(k), got.get(k)) for k in FIELDS if want.get(k) != got.get(k)}
        if diff:
            bad += 1
            print('DIFFERS %-40s %s' % (label, diff))
        else:
            print('identical %-39s %+.3f pp (%d theorems)' % (label, want['point_pp'], want['theorems']))
    print('REPLAY CHECK PASSED' if not bad else 'REPLAY CHECK FAILED (%d groups)' % bad)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
