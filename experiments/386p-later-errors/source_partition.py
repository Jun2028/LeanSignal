#!/usr/bin/env python3
"""386p sensitivity: the same read under the other reading of the plan's site wording.

The record's sites are the print-order first-fit (a header joins the first site holding a header
within 2 code lines). The plan's "maximal cluster ... within 2 of each other" also permits a
source-connected partition (connected components over the sorted source lines); this script
rebuilds the population with it, runs the module's own read, and prints the cells and labels. It
writes no record file.

Command: python3 experiments/386p-later-errors/source_partition.py   (CPU only)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import failure_later_errors as M  # noqa: E402


def error_sites_source(code, messages):
    """Sites as source-connected components of the body headers' code lines."""
    end = M.theorem_header_end(code)
    if end is None:
        return None, 'no_header'
    lines = code.split('\n')
    first_body = code.count('\n', 0, end) + 1
    col0 = end - (code.rfind('\n', 0, end) + 1)
    heads = [(int(a), int(b), c) for a, b, c in M.ERR.findall(messages)]
    if not heads:
        return None, 'no_error'
    if heads[0][0] > len(lines) or not M.in_body(heads[0][0], heads[0][1], first_body, col0):
        return None, 'first_outside_body'
    body = [h for h in heads
            if 1 <= h[0] <= len(lines) and M.in_body(h[0], h[1], first_body, col0)]
    comps = []
    for line in sorted({h[0] for h in body}):
        if comps and line - comps[-1][-1] <= M.SITE_GAP - 1:
            comps[-1].append(line)
        else:
            comps.append([line])
    order = {h: i for i, h in enumerate(body)}
    out = []
    for comp in comps:
        first = min((h for h in body if h[0] in comp), key=lambda h: order[h])
        out.append(dict(line=first[0], lines=list(comp),
                        n_headers=sum(1 for h in body if h[0] in comp), msg=first[2],
                        cls=M.class_of_text(first[2])))
    out.sort(key=lambda s: min(order[h] for h in body if h[0] in s['lines']))
    return out, None


def main():
    M.error_sites = error_sites_source
    attempts, yields = M.build()
    population = dict(definition=M.DEFINITION, pos_band=M.POS_BAND, len_tol=M.LEN_TOL,
                      site_gap=M.SITE_GAP, class_convention=M.CONVENTION,
                      primary_class=M.PRIMARY, banks=list(M.BANKS), seed=M.SEED, boot=M.BOOT,
                      counts=M.counts_of(attempts, yields), yields=yields, attempts=attempts)
    doc = M.read_doc(population, attempts)
    fmt = lambda x: 'None' if x is None else '%+.3f [%+.3f, %+.3f] n=%d' % (
        x['mean'], x['lo'], x['hi'], x['n'])
    print('attempts %d sites %d later %d' % (
        len(attempts), sum(len(a['sites']) for a in attempts),
        sum(len(a['sites']) - 1 for a in attempts)))
    for k in ('first_word', 'later_word', 'later_pseudo_word', 'control_word', 'first_line',
              'later_line', 'control_line'):
        print('%-18s %s' % (k, fmt(doc['tests'][k])))
    print('paired word        %s' % fmt(doc['tests']['paired_word']['difference']))
    print('paired line        %s' % fmt(doc['tests']['paired_line']['difference']))
    print('labels', doc['outcome']['label'], '|', doc['outcome_line']['label'])


if __name__ == '__main__':
    main()
