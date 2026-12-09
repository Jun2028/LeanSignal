#!/usr/bin/env python3
"""Pre-registration step for 130: the reader's tuning on the training part alone, before the sealed part is read.

Loads only the bank's 'valid' (reader-training) split, checks the 129 freeze, and runs the frozen
within_reader.tune_reader on each condition exactly as within_reader.run_analysis does (mixed theorems of the
condition, same grid, seeds, MLP). Writes the chosen setting and the inner-CV table per condition, plus the
training counts. It never opens the 'test' split. The later frozen `within_reader.py analyze` recomputes the
same choice; this file records it in advance and lets the two be compared.

usage: train_only.py --run R --features D --tokenizer T --freeze J --out F
"""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import within_reader as wr  # noqa: E402
import numpy as np  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    for k in ('run', 'features', 'tokenizer', 'freeze', 'out'):
        ap.add_argument('--' + k, type=Path, required=True)
    a = ap.parse_args()
    t0, c0 = time.monotonic(), time.process_time()
    frozen = wr.check_freeze(a.freeze, a.run)
    detok = wr.ea.Detokenizer(a.tokenizer)
    theorems, data, _, _, report = wr.load(a.run, 'valid', 8, a.features, detok)
    out = dict(freeze=frozen, train=wr.counts(theorems), train_report=report, conditions={},
               tokenizer_sha256=wr.ea.sha_file(a.tokenizer))
    for c in wr.CONDITIONS:
        tr = data[c]
        if not tr['rows']:
            out['conditions'][c] = dict(skipped='no rows')
            continue
        m = wr.mixed_mask(tr['rows'])
        names = [r[0] for r in tr['rows']]
        y = np.array([r[2] for r in tr['rows']], bool)
        s = time.monotonic()
        best, table = wr.tune_reader(tr['hid'][m], y[m], [n for n, k in zip(names, m) if k])
        out['conditions'][c] = dict(train_rows=len(y), train_mixed_rows=int(m.sum()),
                                    train_mixed_theorems=len({n for n, k in zip(names, m) if k}),
                                    chosen=best, inner_cv=table, seconds=time.monotonic() - s)
        print(c, out['conditions'][c]['train_mixed_theorems'], best, flush=True)
    out['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - t0,
                          cpu_seconds=time.process_time() - c0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, gpu_seconds=0)
    with open(a.out, 'x') as f:
        json.dump(out, f, indent=1, default=float)
        f.write('\n')


if __name__ == '__main__':
    main()
