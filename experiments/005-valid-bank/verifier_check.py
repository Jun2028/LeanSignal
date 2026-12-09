#!/usr/bin/env python3
"""Check the study 002 verifier on hand-written proofs with known verdicts.

Each case is a fake model output for a real miniF2F-valid statement; it goes
through the same statement replacement (full_code) and Lean check (check_one)
as the rollouts. Prints one JSON line per case and exits non-zero on a mismatch.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
import rollouts  # noqa: E402

CASES = [  # (theorem, statement written by the "model", proof body, expected passed)
    ('mathd_algebra_182', None, 'ring', True),
    ('mathd_numbertheory_200', None, 'norm_num', True),
    ('mathd_algebra_455', None, 'linarith', True),
    ('amc12a_2021_p7', None, 'nlinarith [sq_nonneg (x * y), sq_nonneg x, sq_nonneg y, '
     'mul_nonneg (sq_nonneg x) (sq_nonneg y)]', True),
    ('mathd_numbertheory_200', None, 'sorry', False),            # sorryAx is rejected
    ('mathd_numbertheory_200', None, 'native_decide', False),    # Lean.ofReduceBool is rejected
    ('amc12a_2015_p10', None, 'linarith', False),                # wrong tactic
    ('mathd_algebra_455', '(x : ℝ) : x = x', 'rfl', False),       # weakened statement is replaced
]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--project', type=Path, required=True)
    p.add_argument('--lean', type=Path, required=True)
    a = p.parse_args()
    theorems = {t['name']: t for t in json.loads((a.run / 'bank.json').read_text())['theorems']}
    lean_path = ':'.join(str(x) for x in sorted(a.project.glob('.lake/packages/*/.lake/build/lib')))
    bad = 0
    for name, stmt, body, expected in CASES:
        code = theorems[name]['lean4_code']
        if stmt is None:
            stmt = code.split('theorem ' + name, 1)[1].split(':= by')[0].strip()
        output = 'Plan.\n```lean4\nimport Mathlib\n\ntheorem %s %s := by\n  %s\n```\n' % (name, stmt, body)
        full, reason = rollouts.full_code(code, output)
        res = rollouts.check_one((full, name, str(a.lean), lean_path, 300)) if full else dict(passed=False, kind=reason)
        ok = bool(res['passed']) == expected
        bad += not ok
        print(json.dumps(dict(theorem=name, proof=body, expected=expected, passed=res['passed'], kind=res['kind'], returncode=res.get('returncode'),
                              wall_seconds=round(res.get('wall_seconds', 0), 1), match=ok)), flush=True)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
