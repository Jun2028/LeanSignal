#!/usr/bin/env python3
"""368: robustness of the after-16-failures decision to the two quantities the read leaves open.

Post-read arithmetic, no new sample. The primary read (368) compares eight further original
draws with eight negation checks on the 188 audited-true statements whose resample arm was run,
against 323's 8 of 60 audited-false statements, at the audited 19.5% false share. Two inputs are
not measured by that read:

  1. the resample rate of the other 60 audited-true-hard survivors (323's guard, the arm 362's
     postponed A generation would have measured); and
  2. the token price of a depth-16 retry on the false survivors (no fresh draws exist; 377
     measured the depth-8 false-retry price).

This script bounds (1) and prices (2), so the record can say which unmeasured inputs cannot move
the decision. The negation curve b_f(k) and the prices are read from the records that own them
(370's exchangeable curve over 323's 60 statements; 377's token prices); the one number not in
any record -- the mean output tokens of a depth-16 retry on a true survivor -- is pinned below
with the command that measures it from 368's saved rows.

    python3 experiments/368-resample-population/robustness.py [--check]

Stdlib only.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CURVE = ROOT / "experiments/370-refutation-allocation/analysis.json"
PRICES = ROOT / "experiments/377-check-cost/analysis.json"

# Measured, not recorded: mean output tokens over 368's 1,504 saved draws on the 188 statements
# (220 of 1,504 truncated at the 40,960 cap and still count as failed checks):
#   python3 - <<'PY'
#   import glob, json, statistics
#   rows = [json.loads(l) for f in glob.glob('work/leansignal-368/gen/*/*.jsonl')
#           for l in open(f)]
#   print(statistics.mean(int(r['output_tokens']) for r in rows))
#   PY
RETRY_TRUE_16 = 12820.8

# The audited 16-check failure stream (197): 60 false and 248 audited-true-hard statements.
FALSE, TRUE_TOTAL = 60, 248
MEASURED_TRUE, HITS = 188, 1     # 368's read; the 60-statement guard's resample rate is unmeasured.
CHECKS = 8
P = FALSE / (FALSE + TRUE_TOTAL)
Q8 = HITS / MEASURED_TRUE


def curve():
    """370's b_f(k): expected share of the 60 certified by k exchangeable negation checks."""
    primary = json.loads(CURVE.read_text())["primary"]["curve"]
    points = {int(k): v["statements"] for k, v in primary.items()}
    marginal = {int(k): v["marginal"] for k, v in primary.items()}

    def b(k):
        if k <= 0:
            return 0.0
        if k >= max(points):
            return points[max(points)]
        whole = int(k)
        return points[whole] + (k - whole) * marginal[whole + 1]

    return b


def prices():
    return json.loads(PRICES.read_text())["prices"]["tokens_per_check"]


def decision(b):
    """Equal-check and equal-token margins, per statement, at the audited share."""
    price = prices()
    margin_checks = P * b(CHECKS) - (1 - P) * Q8
    retry = P * price["retry_false"] + (1 - P) * RETRY_TRUE_16
    refute = P * price["refutation_false"] + (1 - P) * price["refutation_true"]
    rho = retry / refute
    # Six whole negation checks are affordable at the measured ratio (rho = 0.78); read b(6)
    # rather than interpolate below a whole check, so the cost margin is conservative.
    affordable = int(CHECKS * rho)
    margin_tokens = P * b(affordable) - (1 - P) * Q8
    return dict(retry=retry, refute=refute, rho=rho, affordable=affordable,
                margin_checks=margin_checks, margin_tokens=margin_tokens)


def guard_bound(b_f):
    """The guard's resample rate at which the decision margin is zero (other inputs fixed)."""
    q8_full = P * b_f / (1 - P)
    return (q8_full * TRUE_TOTAL - HITS) / (TRUE_TOTAL - MEASURED_TRUE)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)

    b = curve()
    cells = decision(b)
    checks, tokens = cells["margin_checks"], cells["margin_tokens"]
    guard_checks, guard_tokens = guard_bound(b(CHECKS)), guard_bound(b(cells["affordable"]))
    price = prices()

    # The unmeasured false-retry price only enters through the affordability of a negation
    # check; take the depth-8 measured price and two wide alternatives.
    row = {}
    for name, retry_false in (("depth-8 measured", price["retry_false"]),
                              ("10k", 10000.0), ("25k", 25000.0)):
        retry = P * retry_false + (1 - P) * RETRY_TRUE_16
        m = int(CHECKS * retry / cells["refute"])
        row[name] = P * b(m) - (1 - P) * Q8

    print("P = %.4f (60 false / 308); q8 = 1/%d = %.4f%%" % (P, MEASURED_TRUE, 100 * Q8))
    print("equal checks: margin %+.2f per 100 statements (b(8) = %.2f%%)"
          % (100 * checks, 100 * b(CHECKS)))
    print("equal tokens: %.1f retry tokens vs %.1f refutation tokens, rho = %.3f"
          % (cells["retry"], cells["refute"], cells["rho"]))
    print("              %d whole negation checks affordable, b(%d) = %.2f%%, margin %+.2f"
          % (cells["affordable"], cells["affordable"], 100 * b(cells["affordable"]),
             100 * tokens))
    print("guard break-even: resample rate %.1f%% (equal checks) / %.1f%% (equal tokens)"
          % (100 * guard_checks, 100 * guard_tokens))
    for name, margin in row.items():
        print("false-retry price %-15s margin %+.2f per 100" % (name, 100 * margin))

    if args.check:
        # The record's numbers; a moved input or constant must fail here (the record's claims
        # are the margins, the rho and the guard break-even, not just their signs).
        assert abs(checks - 0.0222872) < 5e-6, checks
        assert abs(tokens - 0.0194940) < 5e-6, tokens
        assert abs(cells["rho"] - 0.7756850) < 5e-6, cells["rho"]
        assert cells["affordable"] == 6, cells["affordable"]
        assert abs(guard_checks - 0.1197268) < 5e-6, guard_checks
        assert abs(guard_tokens - 0.1053884) < 5e-6, guard_tokens
        assert abs(row["depth-8 measured"] - 0.0194940) < 5e-6, row
        assert abs(row["10k"] - 0.0177270) < 5e-6, row
        assert abs(row["25k"] - 0.0209929) < 5e-6, row
        # The depth-8 comparison 377 published, reproduced from its committed analysis.
        published = json.loads(PRICES.read_text())["primary"]
        assert abs(published["margin"] - 0.01942) < 5e-5, published["margin"]
        assert abs(published["tokens"]["margin_cost"] - 0.01622) < 5e-5, published["tokens"]
        print("check: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
