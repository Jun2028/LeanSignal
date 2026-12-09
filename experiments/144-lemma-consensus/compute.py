#!/usr/bin/env python3
"""Compute and harness accounting for 144 from the work directory (no label is read).

Usage: python3 compute.py work/ls144/work > compute.json
"""
import collections
import glob
import json
import sys
from pathlib import Path

work = Path(sys.argv[1])
out = {}
for bank_dir in sorted((work / 'lean').iterdir()):
    b = bank_dir.name
    r = dict(check_seconds=0.0, checks=0, skipped=0, contexts=0, ambiguous=0, done_keys=set(),
             batch_runs=0, batch_wall_seconds=0.0, batch_cpu_seconds=0.0, timeouts=0, main_timeouts=0,
             instrument_failed=0)
    for p in glob.glob(str(bank_dir / 'round*' / 'out-*.jsonl')):
        for line in open(p):
            try:
                x = json.loads(line)
            except json.JSONDecodeError:
                continue
            if 'ms' in x:
                r['check_seconds'] += x['ms'] / 1000
                r['checks'] += 1
            if x.get('result') == 'skipped':
                r['skipped'] += 1
            if x['check'] == 'context':
                r['contexts'] += 1
                r['ambiguous'] += not x['unambiguous']
            if x['check'] == 'done':
                r['done_keys'].add(x['key'])
    for m in glob.glob(str(bank_dir / 'round*' / 'meta-*.json')):
        meta = json.load(open(m))
        for run in meta['runs']:
            r['batch_runs'] += 1
            r['batch_wall_seconds'] += run['wall']
            r['batch_cpu_seconds'] += run['cpu']
            r['timeouts'] += run['rc'] == 'timeout'
        r['main_timeouts'] += len(meta.get('main_timeouts', []))
        r['instrument_failed'] += len(meta.get('instrument_failed', []))
    r['done_keys'] = len(r['done_keys'])
    out[b] = r
out['note'] = ('batch_* sums cover only the last run of each theorem file (a resumed theorem overwrote its meta '
               'file), so they are lower bounds; check_seconds covers every check line written.')
json.dump(out, sys.stdout, indent=1)
print()
