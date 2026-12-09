import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

BANKS = [
    ("miniF2F", "test", "002-rollouts-v2-20261114"),
    ("miniF2F", "valid", "002-rollouts-v2-20261114"),
    ("ProofNet#", "valid", "038-proofnet-valid-20261114"),
    ("ProofNet#", "test", "145-proofnet-test"),
]


def rows(folder: Path):
    for path in sorted(folder.glob("*.jsonl")):
        theorem = path.stem
        for line in path.open():
            line = line.strip()
            if line:
                yield theorem, json.loads(line)


def pctl(values, q):
    ordered = sorted(values)
    if not ordered:
        return None
    return ordered[min(len(ordered) - 1, max(0, int(q * len(ordered))))]


def audit(root: Path, family: str, split: str, saver: str):
    base = root / saver
    lengths = []
    per = defaultdict(lambda: {"n": 0, "pass": 0})
    for _, row in rows(base / "gen" / split):
        if isinstance(row.get("output_tokens"), (int, float)):
            lengths.append(row["output_tokens"])
    for theorem, row in rows(base / "verify" / split):
        per[theorem]["n"] += 1
        if row.get("passed") is True or row.get("kind") == "verified":
            per[theorem]["pass"] += 1
    theorems = len(per)
    solved = sum(1 for v in per.values() if v["pass"] > 0)
    mixed = sum(1 for v in per.values() if 0 < v["pass"] < v["n"])
    return {
        "family": family,
        "split": split,
        "bank": saver,
        "theorems": theorems,
        "attempt_lengths_n": len(lengths),
        "median_output_tokens": round(statistics.median(lengths)) if lengths else None,
        "mean_output_tokens": round(statistics.mean(lengths)) if lengths else None,
        "p10_output_tokens": pctl(lengths, 0.10),
        "p90_output_tokens": pctl(lengths, 0.90),
        "verify_rows": sum(v["n"] for v in per.values()),
        "verify_passes": sum(v["pass"] for v in per.values()),
        "solved": solved,
        "mixed": mixed,
        "pass_at_16": round(solved / theorems, 3) if theorems else None,
    }


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(
        "data")
    out = [audit(root, *bank) for bank in BANKS]
    dest = Path(__file__).with_name("difficulty.json")
    dest.write_text(json.dumps({"banks": out}, indent=1) + "\n")
    for bank in out:
        print(f"{bank['family']:10s} {bank['split']:5s} thm={bank['theorems']} "
              f"med={bank['median_output_tokens']} mean={bank['mean_output_tokens']} "
              f"solved={bank['solved']}/{bank['theorems']} pass@16={bank['pass_at_16']}")
    print(f"wrote {dest}")


if __name__ == "__main__":
    main()
