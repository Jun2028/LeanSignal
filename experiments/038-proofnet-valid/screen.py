#!/usr/bin/env python3
"""Text-only corruption screen of one run's generated valid samples (no Lean verdicts are read).

Uses the loop and garbage definitions of experiments/005-valid-bank/bank_report.py unchanged and
adds truncation, exact duplicate outputs within a theorem, and theorems whose every sample is
degenerate (the corruption signature of the first bank). Prints JSON; valid by default (--split test
reads only generated text, never a verdict).
"""
import argparse
import json
from pathlib import Path
import sys
from collections import Counter

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'experiments/005-valid-bank'))
from rollouts import gen_samples  # noqa: E402
from bank_report import degeneracy, quantiles  # noqa: E402


def screen(run, min_samples, split='valid'):
    theorems = []
    for path in sorted((run / 'gen' / split).glob('*.jsonl')):
        gens = gen_samples(path)
        if len(gens) < min_samples:
            continue
        rows = []
        for g in gens:
            loop, onset = degeneracy(g)
            trunc = g['finish_reason'] != 'stop'
            rows.append(dict(tokens=g['output_tokens'], truncated=trunc, loop=loop, garbage=onset is not None,
                             onset=onset, degenerate=trunc or loop or onset is not None))
        dup = sum(c - 1 for c in Counter(g['text'] for g in gens).values())
        theorems.append(dict(name=path.stem, rows=rows, duplicates=dup))
    samples = [r for t in theorems for r in t['rows']]
    n = max(1, len(samples))
    return dict(
        run=str(run), theorems=len(theorems), samples=len(samples), min_samples_per_theorem=min_samples,
        truncated=sum(r['truncated'] for r in samples), loop=sum(r['loop'] for r in samples),
        garbage=sum(r['garbage'] for r in samples), degenerate=sum(r['degenerate'] for r in samples),
        degenerate_share=round(sum(r['degenerate'] for r in samples) / n, 4),
        duplicate_outputs=sum(t['duplicates'] for t in theorems),
        all_degenerate_theorems=[t['name'] for t in theorems if all(r['degenerate'] for r in t['rows'])],
        output_tokens=quantiles([r['tokens'] for r in samples]),
        output_tokens_total=sum(r['tokens'] for r in samples),
        garbage_onset_tokens=quantiles([r['onset'] for r in samples if r['onset'] is not None]),
        definition='005 bank_report: loop < 100 distinct ids in the last 2,000; garbage a 600-char window '
                   '>= 75% digits, parens, = or spaces; degenerate = truncated, loop or garbage')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--min-samples', type=int, default=16, help='only theorems with at least this many samples')
    p.add_argument('--split', choices=['valid', 'test'], default='valid')
    a = p.parse_args()
    print(json.dumps(screen(a.run, a.min_samples, a.split), indent=1))
