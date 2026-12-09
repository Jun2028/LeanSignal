#!/usr/bin/env python3
"""375: did the external audit's row labels move between versions, and do our numbers move with them?

The ProofNet# mis-formalisation study (197, 323) pins the external audit at
`marcusm117/ProofNet-Verified@1604143`, the Lean 4.28 snapshot: 61 provability-false rows, of
which 60 are the clean primary (one conflict row excluded) and 57 carry the audit's own Lean
negation proof. The audit's current `main` also publishes a per-statement taxonomy for the same
367 statements. This script joins the two label sets by name and reports every row whose
provability label or defect class moved, then re-reads the counts our records and the submission
packet quote under the current taxonomy as well as the pinned one.

No new sample, no model, no Lean: two downloaded label files, the repository's pinned label table
and 323's frozen read. Inputs and their sha256 are in [freeze.json](freeze.json); `analyse`
refuses if any moved. The pinned sources are outside Git:

    taxonomy  https://github.com/marcusm117/ProofNet-Verified/blob/57c4e00/error_taxonomy/proofnet%23/results.jsonl
    index     https://github.com/marcusm117/ProofNet-Verified/blob/57c4e00/data/archive/proofnet-verified-4.28.jsonl

The index file is used only to map the taxonomy's `proofnet-<n>` stems to theorem names; its
`formal_stmt` is the audit's corrected ground truth, not the original statement the project's
banks hold, and is not read as a statement.

Commands:
  analyse --out F     the one descriptive read; writes #[analysis.json]
  --self-test         synthetic checks of the flip rule and the exact interval
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/375-audit-relabel'
LABELS = REPO / 'experiments/197-misformalisation/labels.json'
FREEZE = RECORD / 'freeze.json'
WORK = Path('work/audit-relabel')
TAXONOMY = WORK / 'error_taxonomy_results.jsonl'
INDEX = WORK / 'pnv428.jsonl'

# the population rules of 323's frozen population_labels.json

# the population rules of 323's frozen population_labels.json, rebuilt here from labels.json
N_PRIMARY = 60
N_HARD_TRUE = 248
N_TRUE_SOLVED = 57
N_GUARD = 60
N_GUARD_CLEAN = 51
GUARD_SALT = 'negation-guard/'


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def binom_cdf(k, n, p):
    if p <= 0:
        return 1.0
    if p >= 1:
        return 0.0 if k < n else 1.0
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def clopper_pearson(k, n, alpha=0.05):
    """Exact two-sided interval by bisection on the binomial CDF (the 323 estimator)."""
    if n == 0:
        return 0.0, 1.0
    lo = 0.0 if k == 0 else _bisect(lambda p: 1 - binom_cdf(k - 1, n, p), alpha / 2, True)
    hi = 1.0 if k == n else _bisect(lambda p: binom_cdf(k, n, p), alpha / 2, False)
    return lo, hi


def _bisect(f, target, increasing, lo=0.0, hi=1.0, steps=200):
    for _ in range(steps):
        mid = (lo + hi) / 2
        move_right = f(mid) < target if increasing else f(mid) > target
        if move_right:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def pct(x):
    return None if x is None else round(100.0 * x, 2)


def interval(k, n):
    lo, hi = clopper_pearson(k, n)
    return dict(hits=k, n=n, rate=pct(k / n), low95=pct(lo), high95=pct(hi))


def load_labels():
    data = json.loads(LABELS.read_text())
    rows = {r['name'].replace('proofnet_', ''): r for r in data['rows']}
    return data, rows


def populations(rows):
    """The 323/369 populations, rebuilt from the label table and checked against their records."""
    primary = [n for n, r in rows.items() if r['false'] and not r['conflict']]
    hard_true = [n for n, r in rows.items()
                 if r['in_bank'] and not r['false'] and r['q3'] == 'true' and r['unsolved16']]
    true_solved = [n for n, r in rows.items()
                   if r['in_bank'] and not r['false'] and r['q3'] == 'true' and not r['unsolved16']]
    guard = []
    for split in ('valid', 'test'):
        cand = sorted((n for n in hard_true if rows[n]['split'] == split),
                      key=lambda n: hashlib.sha256((GUARD_SALT + 'proofnet_' + n).encode()).hexdigest())
        guard.extend(cand[:30])
    assert len(primary) == N_PRIMARY, (len(primary), N_PRIMARY)
    assert len(hard_true) == N_HARD_TRUE, (len(hard_true), N_HARD_TRUE)
    assert len(true_solved) == N_TRUE_SOLVED, (len(true_solved), N_TRUE_SOLVED)
    assert len(guard) == N_GUARD, (len(guard), N_GUARD)
    clean = [n for n in guard if rows[n]['q4'] == 'none']
    assert len(clean) == N_GUARD_CLEAN, (len(clean), N_GUARD_CLEAN)
    return dict(primary=primary, hard_true=hard_true, true_solved=true_solved,
                guard=guard, guard_clean=clean)


def join_labels(rows):
    """Map the current taxonomy's `proofnet-<n>` stems to theorem names and join by name."""
    index = {r['index']: r['name'] for r in read_jsonl(INDEX)}
    tax = {}
    for t in read_jsonl(TAXONOMY):
        stem = t['stem']
        n = int(stem.split('-')[1])
        name = index[n]
        if name in tax:
            raise SystemExit(f'duplicate taxonomy row for {name}')
        tax[name] = t
    assert len(tax) == 367, len(tax)
    missing = sorted(set(tax) - set(rows))
    assert not missing, f'taxonomy rows without a label-table row: {missing}'
    later_false = {n for n, t in tax.items() if t['q3_provability'] == 'false'}
    assert len(later_false) == 63, len(later_false)
    return tax, later_false


def flips(rows, tax, later_false):
    """Every co-audited row whose provability label differs between the two versions."""
    out = []
    for name, r in rows.items():
        if name not in tax or r['q3'] not in ('true', 'false'):
            continue
        pinned = r['q3'] == 'false'
        current = name in later_false
        if pinned == current:
            continue
        out.append(dict(
            name='proofnet_' + name, split=r['split'], pinned_q3=r['q3'],
            current_q3=tax[name]['q3_provability'],
            pinned_q4=r['q4'], current_q4=tax[name]['q4_error_type'],
            current_reasoning=tax[name]['reasoning']))
    return sorted(out, key=lambda d: d['name'])


def read_freeze():
    doc = json.loads(FREEZE.read_text())
    resolved = {}
    for key, entry in doc['sources'].items():
        path = Path(entry['path']) if entry['path'].startswith('/') else REPO / entry['path']
        got = sha_file(path)
        if got != entry['sha']:
            raise SystemExit(f'{path}: sha256 {got} != frozen {entry["sha"]}')
        resolved[key] = path
    module = REPO / doc['module']['path']
    if sha_file(module) != doc['module']['sha']:
        raise SystemExit(f'{module}: module hash moved; re-freeze before reading')
    return resolved


def analyse(out_path):
    src = read_freeze()
    if src['taxonomy'] != TAXONOMY or src['index'] != INDEX:
        raise SystemExit('freeze resolves the external files elsewhere than the read path')
    _, rows = load_labels()
    pops = populations(rows)
    tax, later_false = join_labels(rows)
    moved = flips(rows, tax, later_false)
    coaudited = sum(1 for n, r in rows.items() if n in tax and r['q3'] in ('true', 'false'))
    hits = {n.replace('proofnet_', '') for n in json.loads(src['hits'].read_text())['false_rows']}
    assert len(hits) == 10 and hits <= set(pops['primary']), hits

    primary_later_false = [n for n in pops['primary'] if n in later_false]
    primary_later_true = sorted(set(pops['primary']) - set(primary_later_false))
    hard_true_later_false = [n for n in pops['hard_true'] if n in later_false]
    hard_true_later_false_rows = [dict(name='proofnet_' + n, split=rows[n]['split'],
                                       pinned_q4=rows[n]['q4'], current_q4=tax[n]['q4_error_type'])
                                  for n in hard_true_later_false]
    guard_later_false = [n for n in pops['guard'] if n in later_false]
    clean_later_false = [n for n in pops['guard_clean'] if n in later_false]
    assert hits <= set(primary_later_false), sorted(hits - set(primary_later_false))

    stream = pops['primary'] + pops['hard_true']
    curve = stream + pops['true_solved']
    stream_pinned = len(pops['primary'])
    stream_later = len(primary_later_false) + len(hard_true_later_false)
    curve_pinned = len(pops['primary'])
    curve_later = stream_later
    # the four current-false hard-true rows have no negation arm; the measured-arm curve leaves
    # them out rather than imputing a refutation rate they were never asked for.
    curve_measured = len(curve) - len(hard_true_later_false)

    q4_changes = [dict(name='proofnet_' + n, pinned=rows[n]['q4'], current=tax[n]['q4_error_type'])
                  for n in sorted(hits) if rows[n]['q4'] != tax[n]['q4_error_type']]

    doc = dict(
        record='375-audit-relabel',
        scope='label-version sensitivity of the 197/323/paper counts; descriptive, no new sample',
        sources=dict(
            pinned_label_table=dict(path='experiments/197-misformalisation/labels.json', sha=sha_file(LABELS),
                                    audit_commit='marcusm117/ProofNet-Verified@1604143 (Lean 4.28 snapshot)'),
            current_taxonomy=dict(path=str(TAXONOMY), sha=sha_file(TAXONOMY),
                                  repository='marcusm117/ProofNet-Verified', commit='57c4e00534b242138713909050dcaf2162e34c4b',
                                  file='error_taxonomy/proofnet#/results.jsonl'),
            name_index=dict(path=str(INDEX), sha=sha_file(INDEX), file='data/archive/proofnet-verified-4.28.jsonl')),
        populations=dict(primary=len(pops['primary']), hard_true=len(pops['hard_true']),
                         true_solved=len(pops['true_solved']), guard=len(pops['guard']),
                         guard_clean=len(pops['guard_clean']),
                         failure_stream=len(stream), curve=len(curve)),
        label_flips=dict(
            n=len(moved), of=coaudited,
            to_false=[m for m in moved if m['current_q3'] == 'false'],
            to_true=[m for m in moved if m['current_q3'] == 'true']),
        primary=dict(
            n=len(pops['primary']), later_false=len(primary_later_false),
            later_true=primary_later_true,
            recall_pinned=interval(len(hits), len(pops['primary'])),
            recall_later=interval(len(hits), len(primary_later_false)),
            recall_later_all_known_false=interval(len(hits), len(primary_later_false) + len(hard_true_later_false))),
        guard=dict(
            n=len(pops['guard']), later_false=guard_later_false,
            pinned_true=interval(0, len(pops['guard'])),
            later_true=interval(0, len(pops['guard']) - len(guard_later_false)),
            clean_n=len(pops['guard_clean']), clean_later_false=clean_later_false,
            later_false_note='Munkres_exercise_13_6 was in the 8-check control arm with no verified '
                             'disproof (record 323); the other three current-false rows were never asked',
            clean_pinned=interval(0, len(pops['guard_clean'])),
            clean_later_true=interval(0, len(pops['guard_clean']) - len(clean_later_false))),
        failure_stream=dict(
            n=len(stream),
            false_pinned=stream_pinned, false_later=stream_later,
            share_pinned=interval(stream_pinned, len(stream)),
            share_later=interval(stream_later, len(stream))),
        hard_true=dict(
            n=len(pops['hard_true']), later_false=len(hard_true_later_false),
            later_false_rows=hard_true_later_false_rows,
            valid_false_split=sum(1 for n in hard_true_later_false if rows[n]['split'] == 'valid'),
            test_false_split=sum(1 for n in hard_true_later_false if rows[n]['split'] == 'test')),
        class_shift=dict(
            note='the 197 valid/test classes under the current labels',
            false_false=[sum(1 for n in pops['primary'] if rows[n]['split'] == 'valid' and n in later_false),
                         sum(1 for n in pops['primary'] if rows[n]['split'] == 'test' and n in later_false)],
            false_true=[sum(1 for n in pops['hard_true'] if rows[n]['split'] == 'valid' and n not in later_false),
                        sum(1 for n in pops['hard_true'] if rows[n]['split'] == 'test' and n not in later_false)],
            pinned_false=[sum(1 for n in pops['primary'] if rows[n]['split'] == 'valid'),
                          sum(1 for n in pops['primary'] if rows[n]['split'] == 'test')],
            pinned_true=[sum(1 for n in pops['hard_true'] if rows[n]['split'] == 'valid'),
                         sum(1 for n in pops['hard_true'] if rows[n]['split'] == 'test')]),
        curve_population=dict(
            n_all=len(curve), false_pinned=curve_pinned, false_later=curve_later,
            p0_pinned=interval(curve_pinned, len(curve)),
            p0_later=interval(curve_later, len(curve)),
            n_measured=curve_measured, false_later_measured=len(primary_later_false),
            p0_later_measured=interval(len(primary_later_false), curve_measured),
            note='the four current-false hard-true rows have no 16-check negation arm (one was '
                 'asked 8 times in the control arm); the measured-arm curve leaves them out, the '
                 'all-label count includes them as false'),
        certificate=dict(
            hits=len(hits), all_current_false=all(n in later_false for n in hits),
            statements=sorted('proofnet_' + n for n in hits), q4_changes=q4_changes),
        what_this_does_not_show=[
            'no new sample: one current-false hard-true row was asked 8 negation checks in the '
            'control arm and not refuted; the other three were never asked (record 323)',
            'the current taxonomy is a later audit by the same project, not an independent one; '
            'its per-row Lean proofs are cited but not re-verified here',
            'the depth curve (369) is not re-estimated: b_f for the four new false rows is unmeasured'])

    Path(out_path).write_text(json.dumps(doc, indent=1) + '\n')
    return doc


def self_test():
    # flip rule: a row present in both versions and labelled differently is one flip; a row whose
    # pinned q3 is missing is not; a row missing from the current taxonomy is not.
    rows = {'a': dict(q3='true', split='valid', q4='none'), 'b': dict(q3='false', split='test', q4='none'),
            'c': dict(q3=None, split='valid', q4=None)}
    tax = {'a': dict(q3_provability='false', q4_error_type='missing_premise', reasoning='x'),
           'b': dict(q3_provability='true', q4_error_type='none', reasoning='x'),
           'c': dict(q3_provability='false', q4_error_type='none', reasoning='x')}
    later = {'a', 'c'}
    out = flips(rows, tax, later)
    assert [m['name'] for m in out] == ['proofnet_a', 'proofnet_b'], out
    # exact interval reproduces 323's 10/60 read (8.29-28.52) and the empty 0/60 upper bound
    a = interval(10, 60)
    assert abs(a['rate'] - 16.67) < 0.01 and abs(a['low95'] - 8.29) < 0.02 and abs(a['high95'] - 28.52) < 0.02, a
    b = interval(0, 60)
    assert b['low95'] == 0.0 and abs(b['high95'] - 5.96) < 0.02, b
    print('self-test OK')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('command', nargs='?', default='analyse', choices=('analyse', 'self-test'))
    ap.add_argument('--out', default=str(RECORD / 'analysis.json'))
    ap.add_argument('--self-test', action='store_true')
    args = ap.parse_args()
    if args.self_test or args.command == 'self-test':
        self_test()
        return
    doc = analyse(args.out)
    print(json.dumps({k: doc[k] for k in ('label_flips', 'primary', 'guard', 'failure_stream')}, indent=1))


if __name__ == '__main__':
    main()
