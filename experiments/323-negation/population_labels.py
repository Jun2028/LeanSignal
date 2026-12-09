#!/usr/bin/env python3
"""What kind of "false" are the 323 rows? The audit's own four questions, per population.

Reads only frozen inputs: the 197 label table (committed) and the two bank files the study's
`master_rows()` joins it to. The populations are rebuilt through `leansignal.studies.negation`
(`master_rows`, `guard_sample`), i.e. the same code that built the banks, so this table cannot
drift from the experiment. No sample, proof or outcome is read; the labels were known before any
generation.

The audit's q1 is the distinction this record needs: `true_and_unambiguous` means the *informal*
claim is true and the *formalisation* is wrong (a mis-formalisation), while `nl_wrong` means the
informal claim itself is wrong. q2 is the formalisation's faithfulness (`stronger`, `incomparable`,
`weaker`, `faithful`), q3 the audit's provability verdict, q4 its error-type taxonomy.

  build --out F   write the committed JSON
  check --out F   recompute and compare with F; exit 1 on any difference
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from leansignal.studies import negation  # noqa: E402

OUT = REPO / 'experiments/323-negation/population_labels.json'
LABELS = REPO / 'experiments/197-misformalisation/labels.json'
FREEZE = REPO / 'experiments/323-negation/freeze.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dist(rows, key):
    return dict(sorted(collections.Counter(r.get(key) for r in rows).items()))


def table(rows, labels):
    """q1/q2/q4 counts for one population of master rows."""
    return dict(
        n=len(rows),
        split=dist([labels[r['name']] for r in rows], 'split'),
        q1=dist([labels[r['name']] for r in rows], 'q1'),
        q2=dist([labels[r['name']] for r in rows], 'q2'),
        q4=dist([labels[r['name']] for r in rows], 'q4'),
        q4_none=sum(1 for r in rows if labels[r['name']].get('q4') == 'none'),
    )


def build():
    master, counts = negation.master_rows()
    guard = negation.guard_sample(master)
    labels = {r['name']: r for r in json.loads(LABELS.read_text())['rows']}
    freeze = json.loads(FREEZE.read_text())
    primary = [r for r in master if r['cls'] == 'false']
    true_hard = [r for r in master if r['cls'] == 'true_hard']
    audit = negation.audit_negation_status()
    return dict(
        source=str(LABELS.relative_to(REPO)),
        source_sha256=sha(LABELS),
        rule=('primary = cls false (audit q3=false; the one conflict row is not in the class), '
              'guard = 30 true-hard per split by sha256("negation-guard/"+name); both rebuilt '
              'through leansignal.studies.negation, the code that built the banks'),
        freeze=dict(module=freeze['module'], plan=freeze['plan']),
        classes=counts,
        primary=table(primary, labels),
        guard=table(guard, labels),
        true_hard=table(true_hard, labels),
        audit_negation=dict(
            proved=sum(1 for r in primary if audit.get(r['name']) == 'proved'),
            missing=sum(1 for r in primary if audit.get(r['name']) == 'missing'),
            note="the pinned audit's own Lean negation proofs for the primary rows",
        ),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cmd', choices=('build', 'check'))
    p.add_argument('--out', type=Path, default=OUT)
    a = p.parse_args()
    got = build()
    if a.cmd == 'build':
        a.out.write_text(json.dumps(got, indent=1, sort_keys=True) + '\n')
        print('wrote %s' % a.out)
        return
    want = json.loads(a.out.read_text())
    if got != want:
        for key in sorted(set(got) | set(want)):
            if got.get(key) != want.get(key):
                print('MISMATCH %s\n  want %s\n  got  %s' % (
                    key, json.dumps(want.get(key), sort_keys=True), json.dumps(got.get(key), sort_keys=True)))
        raise SystemExit(1)
    print('population labels: %d primary / %d guard / %d true-hard match %s' % (
        got['primary']['n'], got['guard']['n'], got['true_hard']['n'], a.out))


if __name__ == '__main__':
    main()
