#!/usr/bin/env python3
"""Summarize a frozen hard bank into a small committed manifest: hashes, counts, drops, cost table.

Reads only bank.json and statement-check*.json (statements and compile checks); no rollout outcome.
Usage: manifest.py BANK_DIR OUT.json
"""
import collections
import hashlib
import json
import sys
from pathlib import Path

run, out = Path(sys.argv[1]), Path(sys.argv[2])
raw = (run / 'bank.json').read_bytes()
bank = json.loads(raw)
checks = [json.loads(p.read_text()) for p in sorted(run.glob('statement-check-*.json'))]
cache = [json.loads(l) for l in (run / 'statement-check.jsonl').read_text().splitlines()]
kept = bank['theorems']
counts = collections.Counter((t['family'], t['split']) for t in kept)
drops = collections.Counter((d.get('family', 'proofnet'), d['reason']) for d in bank['dropped'])
by_name = {t['name']: t for t in kept}


def gpu_hours(n, samples, tokens, rate):
    return round(n * samples * tokens / rate / 3600, 1)


# Scenarios, not measurements on these banks: mean output tokens per sample, and the completed-token rate per GPU
# seen in the study 002 valid job (867-1,566 tok/s in its first 98 minutes; it falls as long traces finish).
TOKENS = (10000, 20000, 30000, 40000)
RATES = (900, 1500)
cost = {}
for fam in ('mobench', 'proofnet'):
    for split in ('valid', 'test'):
        n = counts[(fam, split)]
        cost['%s/%s' % (fam, split)] = {
            '%d samples' % k: {'%d tok' % t: [gpu_hours(n, k, t, r) for r in RATES] for t in TOKENS}
            for k in (16, 64)}
manifest = dict(
    bank_sha256=hashlib.sha256(raw).hexdigest(), bank_bytes=len(raw), bank_path=str(run / 'bank.json'),
    sources=bank['sources'], split_rule=bank['split_rule'],
    kept={'%s/%s' % k: v for k, v in sorted(counts.items())},
    dropped={'%s/%s' % k: v for k, v in sorted(drops.items())},
    dropped_names=sorted((d.get('family', 'proofnet'), d['reason'], d['name']) for d in bank['dropped']),
    proofnet_unaudited_kept=sorted(t['name'] for t in kept if t['family'] == 'proofnet' and not t['audited']),
    mobench_categories={s: dict(collections.Counter(
        json.loads(l)['category'] for l in Path(bank['sources']['mobench']['file']).read_text().splitlines()
        if json.loads(l)['name'] in by_name and by_name[json.loads(l)['name']]['split'] == s)) for s in ('valid', 'test')},
    statement_sha256={t['name']: t['statement_sha256'] for t in kept},
    statement_check=dict(runs=checks, compiled=len(cache),
                         lean_cpu_seconds=round(sum(c['cpu_seconds'] for c in cache), 1),
                         lean_wall_seconds_sum=round(sum(c['wall_seconds'] for c in cache), 1)),
    cost_gpu_hours=dict(
        note='theorems x samples x mean output tokens / aggregate tokens per second, one GPU; each cell lists '
             'the rate assumptions %s tok/s. Token means are scenarios (cap 40,960 minus prompt), not measured '
             'on these banks.' % (RATES,), table=cost))
out.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + '\n')
print(json.dumps(dict(kept=manifest['kept'], dropped=manifest['dropped']), indent=1))
