#!/usr/bin/env python3
"""Pi's bank loader: C's per-theorem record without parsing the generation rows (254).

C's `theorem_data` also reads every `gen/test` row for its output-token count — about 600 MB of
JSON on these three banks, and the reason the first Pi run spent minutes in the loader. The CPU-mode
replay never reads the generated column (`walk(..., mode='cpu')` uses cost and verdict only, and
`sequences`' order is drawn from the RNG, not from token counts), so this loader builds the same
record with zero token counts and C's block pricing unchanged. The cap-300 join gate in run.py
reproduces C's published CPU row from this record, which is what proves the omission is inert.

Everything else is C's: `checkable`, `load_blocks`, `load_cut_counts`, the mean-priced block
fallback and the 16-sample layout.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'experiments' / '224-verifier-currency'))

import currency as C  # noqa: E402
from leansignal.studies import reformalise as r1  # noqa: E402

EXPECTED = {'goedel-proofnet-test': 156, 'goedel-minif2f-test': 244, 'deepseek-minif2f-test': 244}


def load(bank):
    """(C's data dict with zero token counts, {kind: measured costs}, loader diagnostics)."""
    verd = C.f1.bank_verdicts(bank, unseal=True)
    blocks, block_cpu = C.load_blocks(bank)
    cut = C.load_cut_counts(bank)
    fresh_cpu = [v['cpu_seconds'] for by in verd.values() for v in by.values()
                 if C.checkable(v.get('kind')) and v.get('cpu_seconds') is not None]
    fmean = sum(fresh_cpu) / len(fresh_cpu)
    bmean = sum(block_cpu) / len(block_cpu)
    data, kinds, imputed = {}, {}, 0
    for name, by in sorted(verd.items()):
        samples = sorted(by)
        if samples != list(range(r1.SAMPLES)):
            raise SystemExit('%s: %d samples, not the 16 the replay indexes' % (name, len(samples)))
        y = [by[s]['passed'] is True for s in samples]
        chk = [C.checkable(by[s].get('kind')) for s in samples]
        cpu = []
        for s in samples:
            v, got = by[s], by[s].get('cpu_seconds')
            kinds.setdefault(v.get('kind') or '?', [])
            if got is not None:
                kinds[v.get('kind') or '?'].append(float(got))
            if not C.checkable(v.get('kind')):
                cpu.append(0.0)
            elif got is not None:
                cpu.append(float(got))
            else:
                cpu.append(fmean)
                imputed += 1
        priced = {}
        for s, rows in blocks.get(name, {}).items():
            vals = []
            for g, p, ok, got, kind in rows:
                if not C.checkable(kind):
                    vals.append((g, p, ok, 0.0, False))
                elif got is not None:
                    vals.append((g, p, ok, float(got), True))
                else:
                    vals.append((g, p, ok, bmean, True))
            priced[s] = vals
        data[name] = dict(c=[0.0] * len(samples), y=y, cpu=cpu, check=chk, blocks=priced,
                          cut=cut.get(name, []))
    if len(data) != EXPECTED[bank]:
        raise SystemExit('%s: %d theorems, expected %d' % (bank, len(data), EXPECTED[bank]))
    diag = dict(theorems=len(data), fresh_cpu_per_attempt=fmean, block_cpu_per_block=bmean,
                fresh_cpu_imputed=imputed, cut_theorems=len(cut), blocks_theorems=len(blocks))
    return data, kinds, diag


def self_test():
    """The loader's contract on the three frozen banks: counts and no imputed fresh CPU."""
    for bank in EXPECTED:
        data, kinds, diag = load(bank)
        assert diag['theorems'] == EXPECTED[bank], (bank, diag)
        assert diag['fresh_cpu_imputed'] == 0, (bank, diag)
        assert all(len(t['cpu']) == r1.SAMPLES and len(t['c']) == r1.SAMPLES
                   for t in data.values()), bank
    print('loader self-test: ok')


if __name__ == '__main__':
    self_test()
