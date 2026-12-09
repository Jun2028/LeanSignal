#!/usr/bin/env python3
"""Freeze 325's probe sample: 12 timed attempts per development bank, 4 from each saved-CPU tercile.

The sample is selected from rows that exist today (code + a timed 016-policy verdict), so the probe
re-verifies a fixed population rather than a fresh one. The selection is seeded by a fixed string;
`probe.py` re-reads each row's code from the bank and refuses a code whose sha256 differs from the
one frozen here. Writes `probe-sample.json`; a file at that path must not already exist.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import numpy as np  # noqa: E402

from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.harness import rollouts  # noqa: E402

SEED = 'wall-price-probe-v1'
BANKS = ('goedel-minif2f', 'goedel-proofnet', 'deepseek-minif2f')
PER_TERCILE = 4


def sha(data):
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def bank_rows(bank):
    """Every timed 016 attempt of one bank: theorem, sample, code, code sha, saved timings, pass."""
    run = ca.BASE / ca.BANKS[bank]['run']
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    gen = {}
    for path in sorted((run / 'gen' / 'valid').glob('*.jsonl')):
        for line in gen_samples(path):
            gen[(path.stem, line['sample'])] = line
    rows = []
    for path in sorted((run / 'verify' / 'valid').glob('*.jsonl')):
        name = path.stem
        for line in open(path):
            r = json.loads(line)
            if 'code_sha256' not in r or 'cpu_seconds' not in r or 'wall_seconds' not in r:
                continue
            g = gen.get((name, r['sample']))
            if g is None or g.get('finish_reason') != 'stop':
                continue
            code, why = rollouts.full_code(theorems[name]['lean4_code'], g['text'])
            if code is None or sha(code) != r['code_sha256']:
                continue
            rows.append(dict(bank=bank, theorem=name, sample=int(r['sample']), code_sha256=r['code_sha256'],
                             expected_passed=bool(r['passed']), kind=r.get('kind'),
                             saved_cpu_s=float(r['cpu_seconds']), saved_wall_s=float(r['wall_seconds'])))
    return rows


def gen_samples(path):
    for line in open(path):
        yield json.loads(line)


def select(rows):
    """Pick PER_TERCILE rows from each saved-CPU tercile of one bank, seeded and reproducible."""
    rows = sorted(rows, key=lambda r: (r['saved_cpu_s'], r['theorem'], r['sample']))
    n, chosen = len(rows), []
    for t in range(3):
        part = rows[t * n // 3:(t + 1) * n // 3]
        if len(part) < PER_TERCILE:
            raise SystemExit('tercile %d of a bank has %d rows' % (t, len(part)))
        seed = int(hashlib.sha256(('%s|%s|%d' % (SEED, rows[0]['bank'], t)).encode()).hexdigest()[:16], 16)
        rng = np.random.default_rng(seed)
        for i in rng.choice(len(part), PER_TERCILE, replace=False):
            chosen.append(part[int(i)])
    return chosen


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out', default='experiments/325-wall-price/probe-sample.json')
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        raise SystemExit('%s exists: the probe sample is frozen once' % out)
    picks = []
    for bank in BANKS:
        rows = bank_rows(bank)
        picks += select(rows)
    picks.sort(key=lambda r: (BANKS.index(r['bank']), r['saved_cpu_s'], r['theorem'], r['sample']))
    doc = dict(seed=SEED, banks=list(BANKS), per_tercile=PER_TERCILE, rows=picks,
               digest=sha(json.dumps(picks, sort_keys=True)))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, indent=1) + '\n')
    by_bank = {b: sum(1 for r in picks if r['bank'] == b) for b in BANKS}
    print(json.dumps(dict(rows=len(picks), by_bank=by_bank, digest=doc['digest'], out=str(out))))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
