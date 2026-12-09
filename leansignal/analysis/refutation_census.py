#!/usr/bin/env python3
"""374: what does a failed refutation check fail on?

323 asked Goedel-ProVer-V2-8B for a proof of the negation of 60 audited-false ProofNet#
statements, 16 samples each, and Lean verified 43 disproofs over 10 statements. 372
measured how far into the candidate Lean accepted each failed draw: most break near the
start. This module reads *what* the first error is. The verifier saves Lean's message;
Lean prints the header of the error it raises first, so the `Candidate.lean:L:C:
error:` headers in message order separate failures whose first error is elaboration
(parsing, name resolution, type checking) from failures whose first error is a tactic on
a goal. The order is causal for the nested-summary pattern this population carries, not a
law for every Lean message (379); no frozen row here has the exceptional pattern.

Question (descriptive, exploratory, after the primary read): of the refutation checks
that fail with a known error, how many fail earliest before Lean judges a goal, and does
the same shape hold in the cue-free replicate and on the guard (the negation of 60
audited-true statements; 323's soundness reading uses the clean 51)?

The distinction matters for how the record's 10-of-60 is read. A check whose first
error is elaboration is not evidence that the search failed to find a counterexample —
but it is not proof the mathematics was right either: an instantiation of the wrong type
is a wrong instantiation. And a goal or tactic header later in the message does not
clear the draw: it is usually the cascade of the earlier elaboration failure. The census
therefore partitions by the first-printed header and reports goal headers separately.

Two cautions are structural, not padding. Lean's message is not in *source* order, and
source order is not causal: a nested declaration whose body fails prints the specific
error first and an `unsolved goals` summary pinned at the declaration's `:= by` after it,
so the summary's position can be earlier than the cause's (an earlier draft, and the
earliest-position rule, read the summary as the first error; 379 corrects that).
`headers()` keeps print order and `header_stats()` reports the source-order facts as
diagnostics. And when the first printed header is a parse failure, later headers are
parser-recovery artifacts, so the syntax-first carve-out in `classify()` keeps those
draws in `syntax`.

Draw statuses come from `refutation_reach.reach_of`, so the 4,000-character message cap
(`message_cut`), truncation at the generation cap, Lean silence and unassembled code are
the same categories 372 reported for the same rows; only `failed` draws are classified
here. No draw is re-verified, no model or Lean call is made, and no row is read as a
verdict on recall.

Commands:
  run --out F     classify both arms and the guard, write the census
  check F         re-derive the census and fail if the committed file moved
  --self-test     synthetic classifier checks
"""
import argparse
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis.refutation_reach import reach_of  # noqa: E402

WORK = Path('work/leansignal-323')
ARMS = dict(
    cued_false=WORK / 'cued-false',
    plain_false=WORK / 'plain-false',
    cued_true=WORK / 'cued-true',
)
N_STATEMENTS = 60
LABELS = ROOT / 'experiments' / '197-misformalisation' / 'labels.json'
STATUSES = ('verified', 'truncated', 'silence', 'message_cut', 'unassembled',
            'no_error_line', 'type', 'unknown', 'syntax', 'goals', 'timeout', 'other')
NOT_A_FAILURE = ('verified', 'truncated', 'silence', 'message_cut', 'unassembled', 'no_error_line')
POS = re.compile(r'Candidate\.lean:(\d+):(\d+): error: ([^\n]*)')

# The first error in print order decides the class: for the nested-summary pattern a
# nested body's specific error precedes the summary pinned at its declaration's `:= by`.
ELABORATION_CLASSES = ('type', 'unknown', 'syntax')

CLASSES = (
    ('syntax', r'unexpected token|expected .?\)|expected token|unexpected end|invalid syntax'
               r'|unexpected identifier'),
    ('unknown', r'unknown (identifier|constant|field|namespace|declaration)'
                r'|not found'),
    ('type', r'type mismatch|application type mismatch|failed to synthesize|has type'
             r'|does not have|function expected|invalid argument|invalid constructor'
             r'|invalid \{|type expected|ambiguous|overloaded|typeclass|universe'
             r'|binder type|let declaration|invalid field|invalid field notation'
             r'|failed to infer|already set|type class instance expected'
             r'|synthesize implicit|numerals are data|index is valid'
             r'|not a field of structure|fields missing|invalid projection'),
    ('goals', r'unsolved goals|no goals|tactic|omega|linarith|simp|aesop|norm_num'
              r'|decision procedure|revert|positivity'),
    ('timeout', r'timeout'),
)


def headers(message):
    """Error headers as (line, column, text) in the order Lean prints them."""
    return [(int(m.group(1)), int(m.group(2)), m.group(3)) for m in POS.finditer(message or '')]


def class_of(text):
    """Class of one error header's message text."""
    for name, pattern in CLASSES:
        if re.search(pattern, text):
            return name
    return 'other'


def classify(message):
    """Class of a `failed` draw from its first-printed error header.

    For the nested-summary pattern the first printed header is the error raised first;
    that is not a general law (a later parse-phase error can print before an earlier
    deferred summary) and no frozen row here has that pattern. A nested declaration whose
    body fails prints the specific error first and its `unsolved goals` summary (pinned at
    the declaration's `:= by`, earlier in source) after it; source order is not causal. A
    syntax-first message stays `syntax`: headers after a parse failure are parser-recovery
    artifacts.
    """
    found = headers(message)
    if not found:
        return 'other'
    return class_of(found[0][2])


def header_stats(message):
    """Multi-header facts about one `failed` draw's message, over its parsed headers."""
    found = headers(message)
    classes = [class_of(text) for _, _, text in found]
    first_at = (found[0][0], found[0][1]) if found else None
    return dict(
        multi_header=len(found) >= 2,
        goal_anywhere='goals' in classes,
        goal_earlier=bool(found) and any(
            classes[i] == 'goals' and (found[i][0], found[i][1]) < first_at
            for i in range(len(found))),
        unsolved_anywhere=any('unsolved goals' in text for _, _, text in found),
    )


def status_of(gen_row, ver_row, code):
    """(reach, status) for one draw; the reach and the first-printed error class."""
    reach, status = reach_of(gen_row, ver_row, code)
    if status == 'failed':
        status = classify(ver_row.get('messages') or '')
    return reach, status


def draw_status(gen_row, ver_row, code):
    return status_of(gen_row, ver_row, code)[1]


def load_arm(base):
    """Per-statement draw statuses, header diagnostics and per-draw rows for one frozen run."""
    bank = {t['name']: t for t in json.loads((base / 'bank.json').read_text())['theorems']}
    per = defaultdict(Counter)
    diag = defaultdict(Counter)
    rows = []
    for verify in sorted(glob.glob(str(base / 'verify' / '*' / '*.jsonl'))):
        name = os.path.basename(verify)[:-len('.jsonl')]
        split = os.path.basename(os.path.dirname(verify))
        gen_path = base / 'gen' / split / os.path.basename(verify)
        gen = {}
        if gen_path.exists():
            gen = {row['sample']: row
                   for row in (json.loads(line) for line in gen_path.read_text().splitlines() if line.strip())}
        code = bank[name]['lean4_code']
        for line in Path(verify).read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            reach, status = status_of(gen.get(row.get('sample')), row, code)
            per[name][status] += 1
            # reach is None when Lean returned no verdict on a candidate (truncated,
            # silence or a message the verifier cut); such a draw has no position.
            rows.append(dict(name=name, split=split, sample=row.get('sample'),
                             status=status, reach=reach))
            if status not in NOT_A_FAILURE:
                for key, hit in header_stats(row.get('messages') or '').items():
                    if hit:
                        diag[name][key] += 1
    return per, diag, rows


def summarise(per, diag):
    totals = Counter()
    for counter in per.values():
        totals.update(counter)
    draws = sum(totals.values())
    known = draws - sum(totals[s] for s in NOT_A_FAILURE)
    census = {s: totals[s] for s in STATUSES if s not in NOT_A_FAILURE}
    shares = {s: (census[s] / known if known else None) for s in census}
    totals_diag = Counter()
    for counter in diag.values():
        totals_diag.update(counter)
    header_diagnostics = {
        key: dict(count=totals_diag[key],
                  share=(totals_diag[key] / known if known else None))
        for key in ('multi_header', 'goal_anywhere', 'goal_earlier', 'unsolved_anywhere')
    }
    certified = sorted(n for n, c in per.items() if c['verified'])
    uncertified = sorted(n for n in per if n not in certified)
    split = {}
    for label, names in (('certified', certified), ('uncertified', uncertified)):
        counter = Counter()
        for name in names:
            counter.update(per[name])
        total = sum(counter.values())
        failures = total - sum(counter[s] for s in NOT_A_FAILURE)
        split[label] = dict(
            statements=len(names), draws=total, failing_checks=failures,
            goals_share=(counter['goals'] / failures if failures else None),
            elaboration_share=(sum(counter[c] for c in ELABORATION_CLASSES) / failures
                               if failures else None),
            truncated_share=(counter['truncated'] / total if total else None),
        )
    elaboration = census['type'] + census['unknown'] + census['syntax']
    return dict(
        draws=draws, statuses=dict(sorted(totals.items())), known_failing_checks=known,
        census=census, shares=shares, header_diagnostics=header_diagnostics,
        goal_checks=census['goals'],
        elaboration_checks=elaboration,
        elaboration_share=elaboration / known if known else None,
        goal_share=census['goals'] / known if known else None,
        certified_statements=len(certified), uncertified_statements=len(uncertified),
        certified_split=split,
    )


def guard_split(per):
    """The guard's clean rows (323's guard reading) against the audit-flagged ones.

    The guard bank is 60 audited-true statements; 323's soundness reading uses the 51 whose audit
    row is clean (`q4 == none`), and a verified negation on one of the other 9 is a new Lean label,
    not a soundness failure. The census reports the full 60 and this split, not a clean-only number.
    """
    labels = {row['name']: row for row in json.loads(LABELS.read_text())['rows']}
    clean = sorted(name for name in per if labels.get(name, {}).get('q4') == 'none')
    split = {}
    for label, names in (('clean', clean), ('flagged', sorted(n for n in per if n not in clean))):
        counter = Counter()
        for name in names:
            counter.update(per[name])
        draws = sum(counter.values())
        known = draws - sum(counter[s] for s in NOT_A_FAILURE)
        elaboration = sum(counter[c] for c in ELABORATION_CLASSES)
        split[label] = dict(statements=len(names), draws=draws, known_failing_checks=known,
                            elaboration_share=(elaboration / known if known else None),
                            goal_share=(counter['goals'] / known if known else None))
    return split


def build():
    doc = dict(analysis='374-refutation-census', issue=553, created=_now())
    for label, base in ARMS.items():
        per, diag, _rows = load_arm(base)
        if len(per) != N_STATEMENTS:
            raise SystemExit('%s: expected %d statements, found %d' % (label, N_STATEMENTS, len(per)))
        doc[label] = summarise(per, diag)
        if label == 'cued_true':
            doc[label]['clean_split'] = guard_split(per)
    return doc


def _now():
    import datetime
    return datetime.datetime.now().astimezone().strftime('%Y-%m-%dT%H:%M:%S%z')


def strip_time(doc):
    return {k: v for k, v in doc.items() if k != 'created'}


def run(args):
    doc = build()
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    primary = doc['cued_false']
    print('wrote %s' % args.out)
    print('primary: %d draws, %d known failures, %.3f elaboration, %.3f goals'
          % (primary['draws'], primary['known_failing_checks'],
             primary['elaboration_share'], primary['goal_share']))


def check(args):
    committed = json.loads(Path(args.path).read_text())
    fresh = build()
    if strip_time(committed) != strip_time(fresh):
        raise SystemExit('the census changed: %s' % args.path)
    print('ok: %s reproduces' % args.path)


def self_test():
    assert classify('Candidate.lean:3:7: error: unexpected token \'(\'; expected \')\'') == 'syntax'
    assert classify('Candidate.lean:3:7: error: unknown identifier \'foo\'') == 'unknown'
    assert classify('Candidate.lean:3:7: error: type mismatch\n  has type Nat') == 'type'
    assert classify('Candidate.lean:3:7: error: unsolved goals\n⊢ False') == 'goals'
    assert classify('Candidate.lean:3:7: error: (deterministic) timeout at `whnf`') == 'timeout'
    assert classify('') == 'other'
    # print order is causal: the specific error printed first wins even when the
    # declaration's summary is earlier in source; a summary printed first is the first raised
    assert classify('Candidate.lean:14:23: error: application type mismatch\n'
                    'Candidate.lean:12:21: error: unsolved goals') == 'type'
    assert classify('Candidate.lean:12:21: error: unsolved goals\n'
                    'Candidate.lean:14:23: error: application type mismatch') == 'goals'
    assert classify('Candidate.lean:5:1: error: application type mismatch\n'
                    'Candidate.lean:20:1: error: unsolved goals') == 'type'
    # a parse failure first printed stays syntax even when parser recovery reports a goal
    assert classify('Candidate.lean:8:1: error: unexpected token \'[\'\n'
                    'Candidate.lean:5:1: error: unsolved goals') == 'syntax'
    assert classify('Candidate.lean:3:7: error: no goals to be solved') == 'goals'
    assert classify('Candidate.lean:3:7: error: failed to infer let declaration type') == 'type'
    assert classify('Candidate.lean:3:7: error: invalid field notation, type is not of the form (C A)') == 'type'
    assert header_stats('Candidate.lean:14:23: error: application type mismatch\n'
                        'Candidate.lean:12:21: error: unsolved goals') == dict(
                            multi_header=True, goal_anywhere=True, goal_earlier=True,
                            unsolved_anywhere=True)
    # a truncated or capped draw is never classified as a failure class
    assert draw_status(None, {'kind': 'truncated'}, '') == 'truncated'
    assert draw_status(None, {'kind': 'silence'}, '') == 'silence'
    assert draw_status(None, {'kind': 'verified'}, '') == 'verified'
    code = 'theorem t : True := by\n  sorry'
    gen = {'finish_reason': 'stop', 'text': '```lean4\ntheorem t : True := by\n  trivial\n```'}
    capped = {'kind': 'lean_error', 'messages': 'x' * 4000}
    assert draw_status(gen, capped, code) == 'message_cut'
    print('self-test ok')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--self-test', action='store_true')
    sub = parser.add_subparsers(dest='phase')
    p_run = sub.add_parser('run')
    p_run.add_argument('--out', required=True)
    p_run.set_defaults(func=run)
    p_check = sub.add_parser('check')
    p_check.add_argument('path')
    p_check.set_defaults(func=check)
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif getattr(args, 'func', None):
        args.func(args)
    else:
        parser.error('choose run or check, or pass --self-test')


if __name__ == '__main__':
    main()
