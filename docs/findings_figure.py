#!/usr/bin/env python3
"""Draw docs/findings.png, the README figure, from records in this repository.

Three tests on Goedel-Prover-V2-8B, miniF2F test. Each takes pairs of real cases and counts how
often a number read inside the model tells them apart; a random order is right half the time.
Token probability of a line or proof is exp(mean log-probability) over its tokens.

1. Never-solved vs solved theorem, prompt-state score (hidden state at the end of the prompt):
   experiments/051-test-confirmation/test.json, between.prompt over 45 x 199 pairs.
2. The line Lean rejected vs the line at the same relative position of a passing attempt at the
   same theorem: experiments/389-rejection-cases/cases.json, distribution_refused.
3. A passing vs a failing attempt at the same theorem, over the Lean proof body:
   experiments/365-body-confidence/analysis.json, confidence_body.

Examples under the bars, one per row, written out in EXAMPLES:
- row 1: mathd_numbertheory_321 (the inverse of 160 modulo 1399), its predicted pass rate from 051's
  frozen prompt-state model and its passes, as on slide 3 of the deck;
- row 2: 389's worked case for this bank (the same theorem), chosen in 389 at the median of the
  pair distribution, read from cases.json;
- row 3: no example (a typical theorem only repeats the bar).

Usage: python3 docs/findings_figure.py   (needs matplotlib)
"""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
EXP = ROOT / 'experiments'
INK, MUTED, HIT, MISS, COIN = '#191919', '#5f5f5f', '#257de0', '#dfe3e8', '#191919'
EXAMPLES = (
    'e.g. inverse of 160 mod 1399: ranked 103rd hardest of 244, solved in 7 of 16 tries',
    'e.g. inverse of 160 mod 1399: rejected line 93% per token, passing proof 99%',
    '',
)


def tallies():
    between = json.loads((EXP / '051-test-confirmation/test.json').read_text())['between']
    pairs1 = between['never'] * between['solvable']
    refused = json.loads((EXP / '389-rejection-cases/cases.json').read_text())
    cell = refused['distribution_refused']['goedel-minif2f-test']
    body = json.loads((EXP / '365-body-confidence/analysis.json').read_text())
    body = body['per_bank']['goedel-minif2f-test']['keys']['confidence_body']
    case = refused['cases']['goedel-minif2f-test']
    assert case['theorem'] == 'mathd_numbertheory_321'
    assert (round(100 * math.exp(case['failure_mean'])), round(100 * math.exp(case['sibling_mean']))) == (93, 99)
    return [
        ('Which theorem will never be solved?', 'hidden state at end of prompt',
         round(between['prompt']['point'] * pairs1), pairs1, 'pairs'),
        ('Which line did Lean reject?', 'token probability of the line',
         round(cell['share_less_likely'] * cell['n_pairs']), cell['n_pairs'], 'pairs'),
        ('Which proof is right?', 'token probability of the proof',
         round(body['point'] * body['pairs']), body['pairs'], 'pairs'),
    ]


def main():
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'text.color': INK})
    fig = plt.figure(figsize=(10, 4.0), dpi=200)
    ax = fig.add_axes([0, 0, 1, 1]); ax.axis('off'); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    x0, x1 = 0.04, 0.96
    bar_h, w = 0.1, x1 - x0
    xc = x0 + w / 2
    for i, ((question, _, hit, n, unit), example) in enumerate(zip(tallies(), EXAMPLES)):
        top = 0.95 - 0.32 * i
        ax.text(x0, top, question, fontsize=14, weight='bold', va='top')
        yb = top - 0.07 - bar_h
        ax.add_patch(FancyBboxPatch((x0, yb), w, bar_h, boxstyle='square,pad=0', fc=MISS, ec='none'))
        ax.add_patch(FancyBboxPatch((x0, yb), w * hit / n, bar_h, boxstyle='square,pad=0', fc=HIT, ec='none'))
        ax.text(x0 + 0.012, yb + bar_h / 2, '{:.0f}% of pairs ranked right'.format(100 * hit / n),
                fontsize=12.5, color='white', weight='bold', va='center')
        ax.plot([xc, xc], [yb - 0.016, yb + bar_h + 0.016], color=COIN, lw=1.6, ls=(0, (3, 2)))
        if i == 2:
            ax.text(xc + 0.008, yb + bar_h + 0.02, 'random order: 50%', fontsize=11.5, ha='left', va='bottom')
        ax.text(x0, yb - 0.03, example, fontsize=11, color=MUTED, va='top')
    fig.savefig(ROOT / 'docs/findings.png', facecolor='white')


if __name__ == '__main__':
    main()
