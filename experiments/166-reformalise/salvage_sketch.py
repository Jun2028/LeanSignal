#!/usr/bin/env python3
"""Join 165's per-attempt sketch features (s1-s3) to R1's salvage labels; within-theorem AUROC.

usage: salvage_sketch.py <work> <sketch_features.jsonl.gz> <scripts_dir> <out.json>
A failed in-scope sampled attempt is salvageable if any of its blocks verified (as in analyse).
Descriptive; added after the analysis because the frozen script did not implement the join.
"""
import collections
import gzip
import json
from pathlib import Path
import sys

work, table, out = Path(sys.argv[1]), sys.argv[2], sys.argv[4]
sys.path.insert(0, sys.argv[3])
import reformalise as R  # noqa: E402
from rollouts import read_jsonl  # noqa: E402

feats = {}
with gzip.open(table, 'rt') as f:
    for line in f:
        r = json.loads(line)
        feats[(r['bank'], r['theorem'], r['sample'])] = r
res = {}
for bank in R.BANKS:
    sal = collections.defaultdict(bool)
    for r in read_jsonl(work / ('verify-%s.jsonl' % bank)):
        sal[(r['theorem'], r['sample'])] |= r['passed'] is True
    rows = [r for r in R.load_sample(work) if r['bank'] == bank and r['in_scope'] and not r['passed']]
    out_b = dict(failed_in_scope=len(rows), joined=0)
    for name in ('s1', 's2', 's3_proved', 's3_refuted', 's3_labelled', 'neg_length', 'confidence'):
        g = collections.defaultdict(list)
        for r in rows:
            x = feats.get((bank, r['theorem'], r['sample']))
            if x is None or x.get(name) is None:
                continue
            g[r['theorem']].append((x[name], sal[(r['theorem'], r['sample'])]))
        a, pairs = R.auroc_within(g.values())
        out_b[name] = dict(auroc_within=a, pairs=pairs, attempts=sum(len(v) for v in g.values()))
    out_b['joined'] = sum(1 for r in rows if (bank, r['theorem'], r['sample']) in feats)
    res[bank] = out_b
Path(out).write_text(json.dumps(res, indent=1) + '\n')
print(json.dumps(res, indent=1))
