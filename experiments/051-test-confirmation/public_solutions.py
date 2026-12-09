#!/usr/bin/env python3
"""Build the list of miniF2F theorems with public full Lean solutions (051 amendment 2).

Rule, reconstructing miniCTX's count (arXiv 2408.03350v3, appendix: "at least 84 of the 244 problems
in miniF2F-test ... have full solutions on GitHub"):

  (a) the theorem's block in openai/miniF2F lean/src/<split>.lean contains no `sorry` (a full Lean 3
      proof in the benchmark's own repository), or
  (b) it is an IMO problem (bank name imo_YYYY_pN or imo_YYYY_pN_k) and a file for that year and
      problem in mathlib4 Archive/Imo (ImoYYYYQN.lean) or in Compfiles (ImoYYYYPN.lean) contains
      no `sorry` outside comments, at the pinned commits (the last before 2024-08-06, miniCTX v1).

Names are the run's bank names; the openai repository names four theorems differently (RENAMES).
Reads only names and public source files: no statement text, rollout, verdict or feature.

  python3 -I public_solutions.py --openai DIR/lean/src --imo DIR --bank bank.json --out public-solutions.json
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

OPENAI = ('openai/miniF2F', '4e433ff5cadff23f9911a2bb5bbab2d351ce5554')
MATHLIB = ('leanprover-community/mathlib4', '604cb3610ee4c147dd3ef1966d0505c57cabbf0c')
COMPFILES = ('dwrensha/compfiles', '2e30db8b3603c73aba5bf6b79cf76fd366e6202e')
# bank name -> openai/miniF2F name (same statement; the Lean 4 benchmark renamed them)
RENAMES = {'test': {'imosl_2007_algebra_p6': 'imo_2007_p6'},
           'valid': {'aime_1997_p11': 'aime_1997_p12', 'amc12a_2020_p21': 'amc12a_2020_p22',
                     'imo_2006_p3': 'imo_2006_p6'}}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def lean3_blocks(path):
    parts = re.split(r'(?m)^theorem\s+', Path(path).read_text())[1:]
    return {re.match(r'(\S+)', p).group(1): p for p in parts}


def no_sorry(path):
    text = re.sub(r'/-.*?-/', '', Path(path).read_text(), flags=re.S)
    return not any(re.search(r'\bsorry\b', line.split('--')[0]) for line in text.splitlines())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--openai', type=Path, required=True, help='openai/miniF2F lean/src at OPENAI')
    ap.add_argument('--imo', type=Path, required=True, help='holds mathlib4/ImoYYYYQN.lean and compfiles/ImoYYYYPN.lean')
    ap.add_argument('--bank', type=Path, required=True, help="the run's bank.json (names and splits only)")
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    bank = json.loads(a.bank.read_text())
    out = dict(rule=__doc__.split('\n\n')[1].strip(), renames=RENAMES,
               sources=dict(openai_miniF2F=dict(repo=OPENAI[0], commit=OPENAI[1], files={}),
                            mathlib4_archive_imo=dict(repo=MATHLIB[0], commit=MATHLIB[1], dir='Archive/Imo', files={}),
                            compfiles=dict(repo=COMPFILES[0], commit=COMPFILES[1], dir='Compfiles', files={}),
                            bank=dict(file=str(a.bank), sha256=sha(a.bank))),
               counts={})
    for split in ('test', 'valid'):
        names = sorted(t['name'] for t in bank['theorems'] if t['split'] == split)
        f = a.openai / (split + '.lean')
        out['sources']['openai_miniF2F']['files']['lean/src/%s.lean' % split] = sha(f)
        blocks = lean3_blocks(f)
        ren = RENAMES[split]
        if sorted(ren.get(n, n) for n in names) != sorted(blocks):
            raise SystemExit('%s: bank names do not map onto openai/miniF2F' % split)
        openai = sorted(n for n in names if 'sorry' not in blocks[ren.get(n, n)])
        imo = {}
        for n in names:
            m = re.fullmatch(r'imo_(\d{4})_p(\d+)(_\d+)?', n)
            if m is None or n in openai:
                continue
            for key, fname in (('mathlib4_archive_imo', 'mathlib4/Imo%sQ%s.lean'),
                               ('compfiles', 'compfiles/Imo%sP%s.lean')):
                p = a.imo / (fname % m.group(1, 2))
                if p.exists():
                    out['sources'][key]['files'][p.name] = dict(sha256=sha(p), complete=no_sorry(p))
                    if no_sorry(p):
                        imo.setdefault(n, []).append(key)
        out[split] = sorted(openai + list(imo))
        out['imo_' + split] = imo
        out['counts'][split] = dict(theorems=len(names), openai_full_proof=len(openai), imo_full_solution=len(imo),
                                    listed=len(out[split]))
    a.out.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out['counts']))


if __name__ == '__main__':
    main()
