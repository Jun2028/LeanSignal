#!/usr/bin/env python3
"""Plot the 386 failure map from `figure-data.csv`.

Page 1: the four saved token signals, rows = signal, columns = prover. x is the token position
relative to the failing / planted line: -20..-1 before it, 0 is the line mean (one value per
attempt, the mean over its line tokens), +1..+20 after it. Curves are failure/plant and
valid/sealed, each with its 95% theorem-clustered band.

Page 2: the hidden-state shift at line indices -2..+2, rows = layer, columns = prover.
Page 3: the secondary `hs_from_first`, same layout. Pages 2 and 3 appear once the one-pass
hidden-state extraction has been joined.

No threshold, usability bar or verdict is drawn; the dotted vertical line at 0 is the line.

Usage:
  python3 experiments/386-failure-map/plot_map.py [--record experiments/386-failure-map]
Requires matplotlib and numpy (the study container's Python has both).
"""
import argparse
import csv
from pathlib import Path

import numpy as np

TOKEN_SIGNALS = [
    ('logprob', 'log p(realised token)  [nats]'),
    ('entropy', 'entropy  [nats]'),
    ('top20_mean_logprob', 'top-20 mean log p [nats]\n(margin proxy; higher = flatter head)'),
    ('mass_above', 'prob. mass above realised token'),
]
STATE_ROWS = [('hs_shift_l%d' % i, 'layer %d' % i) for i in range(1, 5)]
FROM_FIRST_ROWS = [('hs_from_first_l%d' % i, 'layer %d' % i) for i in range(1, 5)]
PROVERS = [('Goedel-ProVer-V2-8B', ('goedel-minif2f', 'goedel-minif2f-test')),
           ('DeepSeek-ProVer-V2-7B', ('deepseek-minif2f', 'deepseek-minif2f-test'))]
STYLE = {
    ('failure', 'valid'): dict(color='#c0392b', linestyle='--', label='failure, valid'),
    ('failure', 'test'): dict(color='#c0392b', linestyle='-', label='failure, sealed'),
    ('sibling', 'valid'): dict(color='#2471a3', linestyle='--', label='plant, valid'),
    ('sibling', 'test'): dict(color='#2471a3', linestyle='-', label='plant, sealed'),
}


def read_rows(record):
    path = Path(record) / 'figure-data.csv'
    if not path.exists():
        raise SystemExit('no figure-data.csv in %s; run map-tokens first' % record)
    with open(path, newline='') as fh:
        return list(csv.DictReader(fh))


def series(rows, signal, banks, role, split):
    out = {}
    for r in rows:
        if (r['signal'] == signal and r['bank'] in banks and r['role'] == role and
                r['split'] == split):
            out[int(r['position'])] = (float(r['mean']), float(r['lo']), float(r['hi']))
    return out


def panel(ax, rows, signal, banks, xlabel):
    for (role, split), style in STYLE.items():
        ser = series(rows, signal, banks, role, split)
        if not ser:
            continue
        xs = sorted(ser)
        mean = np.array([ser[x][0] for x in xs])
        lo = np.array([ser[x][1] for x in xs])
        hi = np.array([ser[x][2] for x in xs])
        ax.plot(xs, mean, linewidth=1.4, **style)
        ax.fill_between(xs, lo, hi, color=style['color'], alpha=0.12, linewidth=0)
    ax.axvline(0, color='0.55', linewidth=0.8, linestyle=':')
    ax.set_xlabel(xlabel, fontsize=8)
    ax.tick_params(labelsize=7)
    ax.grid(alpha=0.2, linewidth=0.5)
    ax.margins(x=0.02)


def page(rows, signals, record, filename, xlabel, pdf):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(len(signals), len(PROVERS),
                             figsize=(11, 2.15 * len(signals) + 0.8), sharex=True, squeeze=False)
    for col, (prover_label, banks) in enumerate(PROVERS):
        for row, (signal, ylabel) in enumerate(signals):
            ax = axes[row][col]
            panel(ax, rows, signal, banks, xlabel)
            if row == 0:
                ax.set_title(prover_label, fontsize=10)
            if col == 0:
                ax.set_ylabel(ylabel, fontsize=8)
    handles, labels = axes[0][0].get_legend_handles_labels()
    if handles:
        fig.legend(handles, labels, loc='lower center', ncol=4, fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    out = Path(record) / filename
    fig.savefig(out, dpi=150)
    if pdf is not None:
        pdf.savefig(fig)
    plt.close(fig)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--record', type=Path, default=Path(__file__).resolve().parent)
    a = p.parse_args()
    rows = read_rows(a.record)
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib.backends.backend_pdf import PdfPages
    with PdfPages(Path(a.record) / 'figure.pdf') as pdf:
        print('token page ->', page(rows, TOKEN_SIGNALS, a.record, 'figure-token.png',
                                    'token position relative to the line\n(0 = line mean over its tokens)', pdf))
        if any(r['signal'].startswith('hs_shift_') for r in rows):
            print('hidden-state shift page ->', page(
                rows, STATE_ROWS, a.record, 'figure-state-shift.png',
                'line index k\n(the shift at k spans the tokens of line T+k-1)', pdf))
        if any(r['signal'].startswith('hs_from_first_') for r in rows):
            print('hidden-state from-first page ->', page(
                rows, FROM_FIRST_ROWS, a.record, 'figure-state-from-first.png',
                'line index k\n(the value at k is the state before line T+k)', pdf))


if __name__ == '__main__':
    main()
