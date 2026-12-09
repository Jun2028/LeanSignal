#!/usr/bin/env python3
"""The audited label table for record 197: which ProofNet# statements are provability-false.

Sources (pinned in experiments/009-hard-bank/manifest.json, re-hashed here):
  proofnet-sharp-{valid,test}.jsonl        PAug/ProofNetSharp@a8da405 rows as JSONL
  audit.jsonl                              marcusm117/ProofNet-Verified@1604143 error_taxonomy
  verified-index.jsonl                     marcusm117/ProofNet-Verified@1604143 index -> name

The audit labels each statement on four questions; `q3_provability` is the label this study uses:
`false` means the audit proved the negation in Lean, so the statement as formalised has no proof.
The audit's `q1_informal_status` separates the two kinds of false row: a true informal claim whose
formalisation is wrong (`true_and_unambiguous`, a *mis-formalisation*) and a wrong informal claim
(`nl_wrong`). The project's 009 bank builder drops every `q3_provability == false` row from the
frozen hard bank; `in_bank` here says whether a row is one of the 310 kept rows, and for those the
table also records the Goedel-ProVer-V2-8B 16-sample outcome the merged records already hold
(038 for valid, 145 for test) -- read-only from their verify directories.

Commands:
  build --out F      write F (the committed labels.json)
  check --labels F   recompute and compare with F; exit 1 on any difference
"""
import argparse
import collections
import glob
import hashlib
import json
import os
from pathlib import Path

SOURCES = Path('data/009-hard-bank/sources')
RUNS = {  # merged records that already hold the 16-sample outcomes of the kept rows
    'valid': Path('data/038-proofnet-valid-20261114'),
    'test': Path('data/145-proofnet-test'),
}
SAMPLES = 16


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def audit_table():
    """One row per statement name. The audit has two rows for Rudin_exercise_4_8a that disagree
    (`nl_wrong`/false at ProofNet# index 168, `faithful`/true at index 351); the 009 bank builder
    treated the union of the audit's false keys as unprovable, so the false label wins here and the
    row is flagged `conflict`, which excludes it from this study's primary class."""
    index = {r['index']: r['name'] for r in read_jsonl(SOURCES / 'verified-index.jsonl')}
    grouped = collections.defaultdict(list)
    for a in read_jsonl(SOURCES / 'audit.jsonl'):
        grouped[index[int(a['stem'].split('-')[1])].replace('-', '_')].append(a)
    table = {}
    for key, rows in grouped.items():
        a = next((r for r in rows if r.get('q3_provability') == 'false'), rows[0])
        table[key] = dict(q1=a.get('q1_informal_status'), q2=a.get('q2_faithfulness'),
                          q3=a.get('q3_provability'), q4=a.get('q4_error_type'),
                          false=any(r.get('q3_provability') == 'false' for r in rows),
                          nl_wrong=a.get('q1_informal_status') == 'nl_wrong',
                          conflict=len({r.get('q3_provability') for r in rows}) > 1,
                          audit_rows=len(rows))
    return table


def outcomes():
    """Per split: {theorem name: (passing samples of 16)} from the merged banks' verify rows."""
    out = {}
    for split, run in RUNS.items():
        per = {}
        for path in glob.glob(str(run / 'verify' / split / '*.jsonl')):
            rows = read_jsonl(path)
            per[Path(path).stem] = sum(1 for r in rows if r.get('passed') is True)
        out[split] = per
    return out


def build():
    table, runs = audit_table(), outcomes()
    rows = []
    for split, source in (('valid', 'proofnet-sharp-valid.jsonl'), ('test', 'proofnet-sharp-test.jsonl')):
        for r in read_jsonl(SOURCES / source):
            key = r['id'].replace('|', '_').replace('-', '_')
            name = 'proofnet_' + key
            a = table.get(key, {})
            passed = runs[split].get(name)
            in_bank = passed is not None
            if a.get('false') and in_bank:
                raise SystemExit('audit-unprovable row kept in the bank: ' + name)
            rows.append(dict(
                key=key, name=name, split=split, q1=a.get('q1'), q2=a.get('q2'), q3=a.get('q3'),
                q4=a.get('q4'), false=bool(a.get('false')), nl_wrong=bool(a.get('nl_wrong')),
                conflict=bool(a.get('conflict')), audit_rows=a.get('audit_rows', 0),
                in_bank=in_bank, solved16=passed,
                unsolved16=(passed == 0) if in_bank else None))
    rows.sort(key=lambda r: (r['split'], r['name']))
    counts = collections.Counter()
    for r in rows:
        tag = '%s/%s' % (r['split'], 'false' if r['false'] else ('true' if r['q3'] == 'true' else 'none'))
        counts[tag] += 1
        if r['in_bank']:
            counts['%s/%s/%s' % (r['split'], 'true' if r['q3'] == 'true' else 'none',
                                 'solved' if r['solved16'] else 'unsolved')] += 1
        if r['false'] and not r['nl_wrong'] and not r['conflict']:
            counts['%s/misformalised' % r['split']] += 1
        if r['conflict']:
            counts['%s/audit_conflict' % r['split']] += 1
    return dict(
        note='q3_provability from marcusm117/ProofNet-Verified@1604143; false means the audit proved the '
             'negation in Lean. solved16/in_bank are the merged 038/145 rows; the 61 false rows are outside '
             'the 009 bank by construction and have no sample yet.',
        samples_per_theorem=SAMPLES,
        sources={name: dict(file=str(SOURCES / name), sha256=sha(SOURCES / name))
                 for name in ('proofnet-sharp-valid.jsonl', 'proofnet-sharp-test.jsonl', 'audit.jsonl',
                              'verified-index.jsonl')},
        runs={split: dict(dir=str(run), verify_glob='verify/%s/*.jsonl' % split)
              for split, run in RUNS.items()},
        counts=dict(sorted(counts.items())),
        rows=rows)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['build', 'check', 'self-test'])
    p.add_argument('--out', type=Path)
    p.add_argument('--labels', type=Path)
    a = p.parse_args()
    if a.phase == 'self-test':
        t = audit_table()
        assert len(t) == 366 and sum(v['false'] for v in t.values()) == 61, len(t)
        assert sum(v['nl_wrong'] for v in t.values()) == 1
        assert sum(v['conflict'] for v in t.values()) == 1
        print('labels self-test passed')
        return
    fresh = build()
    if a.phase == 'build':
        a.out.write_text(json.dumps(fresh, indent=1, sort_keys=True) + '\n')
        print(json.dumps(fresh['counts'], indent=1, sort_keys=True))
        print('wrote', a.out, os.path.getsize(a.out), 'bytes')
        return
    old = json.loads(a.labels.read_text())
    if old != fresh:
        for k in sorted(set(old) | set(fresh)):
            if old.get(k) != fresh.get(k):
                print('MISMATCH:', k)
        raise SystemExit('labels.json is stale; rerun build')
    print('labels.json OK: %d rows' % len(fresh['rows']))


if __name__ == '__main__':
    main()
