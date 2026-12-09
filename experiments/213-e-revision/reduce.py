#!/usr/bin/env python3
"""Descriptive class sensitivity for E (213), run once on the frozen work folder.

The frozen classifier in `leansignal.studies.e_revision` matches Lean's unquoted forms; Lean also
writes `tactic 'simp' failed`, `simp made no progress`, `tactic 'rewrite' failed`, `aesop failed`,
which it leaves in `other`. The frozen split puts `other` in `semantic`. This script reports, for
the record only:

  - the frozen class counts and the E4/G4 pass rate per class (from the verify rows),
  - every `other` first message with its count,
  - a **post-hoc** regrouping that moves tactic-shaped `other` messages to shallow, and the E4/G4
    pass rate under both splits.

It is descriptive and changes no frozen number. Usage:
  python3 experiments/213-e-revision/reduce.py work/e/work > class-sensitivity.json
"""
import collections
import json
import re
import sys
from pathlib import Path

SHALLOW = {'tactic_failure', 'unknown_identifier', 'parse_error', 'no_goals'}
TACTICAL = re.compile(r"^tactic '[^']+' failed|made no progress|failed: could not find|"
                      r"^(?:simp_all|simp|rewrite|aesop|omega|linarith|ring|norm_num|nlinarith)\b")


def rows(path):
    return [json.loads(line) for line in open(path)] if Path(path).exists() else []


def first_message(diag):
    m = re.search(r'(?m)^Candidate\.lean:\d+:\d+: error: (.*)', diag)
    return m.group(1) if m else ''


def main(work):
    work = Path(work)
    out = {}
    for bank in ('goedel-minif2f', 'goedel-proofnet'):
        diag = rows(work / ('diag-%s.jsonl' % bank))
        ver = rows(work / ('verify-%s.jsonl' % bank))
        have = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
        for r in ver:
            if r['arm'] in ('E4', 'G4'):
                c = have[(r['theorem'], r['sample'])][r['arm']]
                c[0] += 1
                c[1] += 1 if r.get('passed') else 0
        frozen = collections.Counter(r['diagnostic_class'] for r in diag)
        other = collections.Counter(first_message(r['diagnostic']) for r in diag
                                    if r['diagnostic_class'] == 'other')
        tactical_other = sum(n for m, n in other.items() if TACTICAL.search(m))
        table = {}
        for key in ('frozen', 'posthoc'):
            table[key] = {}
            for sp in ('shallow', 'semantic'):
                per = {arm: [0, 0] for arm in ('E4', 'G4')}
                for r in diag:
                    msg = first_message(r['diagnostic'])
                    post = 'shallow' if (r['diagnostic_class'] in SHALLOW or TACTICAL.search(msg)) else 'semantic'
                    froz = 'shallow' if r['diagnostic_class'] in SHALLOW else 'semantic'
                    if (post if key == 'posthoc' else froz) != sp:
                        continue
                    for arm in ('E4', 'G4'):
                        n, p = have[(r['theorem'], r['sample'])][arm]
                        per[arm][0] += n
                        per[arm][1] += p
                per_arm = {arm: dict(blocks=per[arm][0], passed=per[arm][1],
                                     pass_rate=(per[arm][1] / per[arm][0] if per[arm][0] else None))
                           for arm in ('E4', 'G4')}
                table[key][sp] = dict(
                    blocks=sum(per[a][0] for a in per), passed=sum(per[a][1] for a in per),
                    pass_rate=(sum(per[a][1] for a in per) / sum(per[a][0] for a in per)
                               if sum(per[a][0] for a in per) else None),
                    **per_arm,
                    E4_minus_G4_pp=(100.0 * (per_arm['E4']['pass_rate'] - per_arm['G4']['pass_rate'])
                                    if per_arm['E4']['pass_rate'] is not None and
                                    per_arm['G4']['pass_rate'] is not None else None))
        out[bank] = dict(frozen_class_counts=dict(frozen),
                         other_first_messages=other.most_common(),
                         other_total=sum(other.values()), tactical_other=tactical_other,
                         split=table)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'work/e/work')
