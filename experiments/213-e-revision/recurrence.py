#!/usr/bin/env python3
"""E secondary (descriptive): after a failed revision, does the cited error come back?

Pre-registered on 213 (turn be2bca) before any revision was generated, and implemented here
without touching E's frozen primary (E4 - G4 pass rate) or its gates. The question it answers:
if E lands no detectable effect on the pass rate, did the model ignore the diagnostic, or did it
act on it and fail somewhere else? Every failed revision's Lean output is in the verify rows and
every original's error class is in `diag-<bank>.jsonl`, so the arms already carry the data.

Definitions (exactly the pre-registration in the 213 comment):
  unit              one verified revision row (arm, theorem, sample, k) with kind == lean_error
  own_class(row)    the pre-declared first-error class of the row's own original attempt
                    (`e_revision.error_class` on `diag-<bank>.jsonl`); empty captures are
                    uncomputable and reported, never imputed
  recurs(row)       the revision's first error has the same class as own_class(row)
  primary           E4 - G4 in P(recurs | failed revision), pooled Goedel banks,
                    theorem-clustered paired bootstrap (2,000 replicates, 95% percentile)
  secondaries       E4 - F4 and F4's own rate; the same pair on the normalised first-error
                    message; mean `error:` messages per failed revision, E4 vs G4
  no reading        descriptive only: report the point and both directions of the interval
                    (negative = the cited class is specifically suppressed; positive = priming)

Gates (before the primary is allowed to run):
  - revision generation complete (the verify ledger covers every generated block);
  - `recurs` computable for >= 95% of failed revisions in every arm (own capture non-empty);
  otherwise the run reports the shortfall and writes no primary.

usage: recurrence.py check --work DIR [--allow-partial]   # computability gate, no primary
       recurrence.py run   --work DIR --out FILE         # one run, refuses to overwrite
       recurrence.py self-test
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.studies import reformalise as r1
from leansignal.studies import e_revision as e
from leansignal.harness.rollouts import read_jsonl

HERE = Path(__file__).resolve().parent
WORK = Path('work/e/work')
BANKS = ('goedel-minif2f', 'goedel-proofnet')      # Goedel pooled = both
ARMS = ('F4', 'E4', 'G4')
PRIMARY = ('E4', 'G4')
BOOT = r1.BOOT
MIN_COMPUTABLE = 0.95
FAILED = 'lean_error'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def own_diagnostics(work):
    """{bank: {(theorem, sample): diag_row}} — the frozen captures E already produced."""
    return {bank: {(r['theorem'], r['sample']): r
                   for r in read_jsonl(Path(work) / ('diag-%s.jsonl' % bank))}
            for bank in BANKS}


def verify(work):
    """{bank: [revision verify rows for the three generated arms]}."""
    return {bank: [r for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))
                   if r.get('arm') in ARMS]
            for bank in BANKS}


def message_index(work):
    """code sha256 -> the compiler messages for that exact code.

    Cached verdict rows omit `messages` (the verifier served the verdict from its cache), so a
    failed revision can have no message text even though the identical code was compiled and its
    message stored. Recover by code hash from the E ledger and the banks' valid verifications:
    same code, same compiler, same message. Nothing is imputed; a code with no stored message stays
    uncomputable."""
    idx = {}
    for bank in BANKS:
        for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank)):
            if r.get('messages') and r.get('code_sha256'):
                idx.setdefault(r['code_sha256'], r['messages'])
    for bank in BANKS:
        for samples in r1.bank_rows(bank).values():
            for (_, v) in samples.values():
                if v.get('messages') and v.get('code_sha256'):
                    idx.setdefault(v['code_sha256'], v['messages'])
    return idx


def generated(work):
    """{bank: number of generated revision blocks} — the completeness denominator."""
    out = {}
    for bank in BANKS:
        out[bank] = sum(1 for r in read_jsonl(Path(work) / ('gen-%s.jsonl' % bank))
                        if r.get('arm') in ARMS)
    return out


def own_class(diag):
    """The pre-declared class of the attempt's own original diagnostic; None when it is empty."""
    if not diag or not (diag.get('diagnostic') or '').strip():
        return None
    return diag.get('diagnostic_class') or None


LINE = re.compile(r'(?m)^(?:/\S*/)?Candidate\.lean:\d+:\d+: ')


def stripped(message):
    """The verify rows keep the raw compile path; E's classifier expects it normalised."""
    return LINE.sub('', message or '')


def normalised(message):
    """The first error message, path/line/column and whitespace stripped."""
    return re.sub(r'\s+', ' ', e.first_message(stripped(message))).strip().lower()


def error_count(message):
    return len(re.findall(r'(?m)^(?:/\S*/)?Candidate\.lean:\d+:\d+: error: ', message or ''))


def rows(work):
    """Per-bank arm rows with recurs/normalised/error-count attached, plus the gate counters."""
    diags, ver = own_diagnostics(work), verify(work)
    messages = message_index(work)
    out = {bank: collections.defaultdict(list) for bank in BANKS}
    cov = collections.Counter()
    for bank in BANKS:
        for row in ver[bank]:
            arm = row['arm']
            cov['verified|%s' % arm] += 1
            if row.get('kind') != FAILED:
                cov['not_%s|%s|%s' % (FAILED, arm, row.get('kind'))] += 1
                continue
            cov['failed|%s' % arm] += 1
            diag = diags[bank].get((row['theorem'], row['sample']))
            cls = own_class(diag)
            if cls is None:
                cov['uncomputable|%s' % arm] += 1
                continue
            msg = row.get('messages')
            if not msg and row.get('code_sha256') in messages:
                msg = messages[row['code_sha256']]
                cov['recovered_message|%s' % arm] += 1
            if not msg:
                # A failed revision with no stored and no recoverable message cannot be classified;
                # classing it as `other` would silently bias the rate. Report, never impute.
                cov['uncomputable|%s' % arm] += 1
                continue
            new = e.error_class(stripped(msg))
            out[bank][arm].append(dict(
                theorem=row['theorem'], sample=row['sample'], k=row['k'],
                own_class=cls, new_class=new, recurs=new == cls,
                norm_recurs=normalised(msg) == normalised(diag.get('diagnostic')),
                errors=error_count(msg)))
            cov['computable|%s' % arm] += 1
    return out, dict(cov)


def gate(cov, gen):
    """Per-arm computability and completeness; the primary runs only if both pass."""
    arms = {}
    for arm in ARMS:
        failed, computable = cov.get('failed|%s' % arm, 0), cov.get('computable|%s' % arm, 0)
        arms[arm] = dict(failed=failed, computable=computable,
                         share=(computable / failed) if failed else None)
    verified = sum(cov.get('verified|%s' % arm, 0) for arm in ARMS)
    expected = sum(gen.values())
    complete = verified >= expected
    usable = all(a['share'] is not None and a['share'] >= MIN_COMPUTABLE for a in arms.values())
    return dict(arms=arms, minimum=MIN_COMPUTABLE, computable=usable,
                verified=verified, generated=expected, complete=complete,
                primary_allowed=bool(usable and complete))


def rates(rows_by_bank, field):
    """{bank: {theorem: {arm: mean(row[field])}}} over the computable failed revisions."""
    out = {}
    for bank in BANKS:
        per = collections.defaultdict(dict)
        for arm in ARMS:
            by = collections.defaultdict(list)
            for r in rows_by_bank[bank][arm]:
                by[r['theorem']].append(float(r[field]))
            for name, vals in by.items():
                per[name][arm] = float(np.mean(vals))
        out[bank] = dict(per)
    return out


def arm_level(rows_by_bank):
    """Pooled descriptive rates per bank and arm (row-weighted, with the row count)."""
    out = {}
    for bank in BANKS + ('goedel',):
        banks = BANKS if bank == 'goedel' else (bank,)
        out[bank] = {}
        for arm in ARMS:
            rs = [r for b in banks for r in rows_by_bank[b][arm]]
            out[bank][arm] = dict(
                failed=len(rs),
                recurs=float(np.mean([r['recurs'] for r in rs])) if rs else None,
                norm_recurs=float(np.mean([r['norm_recurs'] for r in rs])) if rs else None,
                mean_errors=float(np.mean([r['errors'] for r in rs])) if rs else None)
    return out


def paired(table, a, b, banks, seed):
    """Theorem-clustered paired bootstrap of the mean per-theorem difference (a - b)."""
    sub = {}
    for bank in banks:
        sub[bank] = {n: {a: t[a], b: t[b]} for n, t in table[bank].items() if a in t and b in t}
    if any(not v for v in sub.values()):
        return None
    out = r1.bootstrap(sub, a, b, banks, seed)
    out['theorems'] = sum(len(v) for v in sub.values())
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=('check', 'run', 'self-test'))
    ap.add_argument('--work', default=str(WORK))
    ap.add_argument('--out', default=str(HERE / 'recurrence.json'))
    ap.add_argument('--allow-partial', action='store_true',
                    help='compute the gate only; the primary still requires completeness')
    a = ap.parse_args()
    if a.phase == 'self-test':
        return self_test()
    work = Path(a.work)
    rows_by_bank, cov = rows(work)
    gen = generated(work)
    gate_report = gate(cov, gen)
    grade = dict(computability=gate_report, coverage=cov)
    if a.phase == 'check' or not gate_report['primary_allowed']:
        print(json.dumps(grade, indent=1, sort_keys=True))
        if a.phase == 'run':
            raise SystemExit('not run: generation incomplete or computability below %.0f%%'
                             % (100 * MIN_COMPUTABLE))
        return
    if Path(a.out).exists():
        raise SystemExit(a.out + ' exists: the secondary runs once')
    table = rates(rows_by_bank, 'recurs')
    norm = rates(rows_by_bank, 'norm_recurs')
    errs = rates(rows_by_bank, 'errors')
    primary = paired(table, 'E4', 'G4', BANKS, r1.seed_of('e-boot', 'recur-E4-G4', 'goedel'))
    secondaries = dict(
        E4_F4=paired(table, 'E4', 'F4', BANKS, r1.seed_of('e-boot', 'recur-E4-F4', 'goedel')),
        E4_G4_minif2f=paired(table, 'E4', 'G4', ('goedel-minif2f',),
                             r1.seed_of('e-boot', 'recur-E4-G4', 'minif2f')),
        E4_G4_proofnet=paired(table, 'E4', 'G4', ('goedel-proofnet',),
                              r1.seed_of('e-boot', 'recur-E4-G4', 'proofnet')),
        normalised_E4_G4=paired(norm, 'E4', 'G4', BANKS,
                                r1.seed_of('e-boot', 'recur-norm-E4-G4', 'goedel')),
        errors_E4_G4=paired(errs, 'E4', 'G4', BANKS,
                            r1.seed_of('e-boot', 'recur-errors-E4-G4', 'goedel')),
    )
    inputs = {bank: dict(verify=sha(work / ('verify-%s.jsonl' % bank)),
                         diag=sha(work / ('diag-%s.jsonl' % bank))) for bank in BANKS}
    out = dict(
        analysis='e-recurrence', date='2026-11-24', status='DONE',
        pre_registration='213 comment, turn be2bca, before any revision was generated',
        question='After a failed revision, does the cited error class recur less than a wrong '
                 'diagnostic control predicts?',
        definitions=dict(
            unit='verified revision row with kind == lean_error',
            own_class='pre-declared first-error class of the row\'s own original attempt '
                      '(e_revision.ERROR_CLASSES), None when its capture is empty',
            recurs='the revision\'s first error class equals own_class',
            primary='E4 - G4 in P(recurs | failed revision), pooled Goedel, theorem-clustered '
                    'paired bootstrap',
            reading='descriptive only; negative = the cited class is specifically suppressed, '
                    'positive = priming, no GO/KILL',
            not_computed='F4 - U4: U4 is 166\'s rows and carries no compile messages here',
        ),
        computability=gate_report, coverage=cov,
        rates=arm_level(rows_by_bank), primary=primary, secondaries=secondaries,
        inputs=inputs, script=sha(__file__),
    )
    Path(a.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(dict(primary=primary, computability=gate_report, rates=out['rates']),
                     indent=1, sort_keys=True))


def self_test():
    """Known-answer checks on the class/metric/gate logic, no data."""
    assert e.error_class('Candidate.lean:1:2: error: unsolved goals\nx') == 'unsolved_goals'
    assert e.error_class('Candidate.lean:1:2: error: linarith failed to find a contradiction') \
        == 'tactic_failure'
    assert e.error_class('no message') == 'other'
    assert normalised('/tmp/ls-x/Candidate.lean:3:4: error: unknown identifier') == \
        normalised('Candidate.lean:9:9: error:  unknown identifier')
    assert normalised('Candidate.lean:3:4: error: unsolved goals') != \
        normalised('Candidate.lean:3:4: error: type mismatch')
    assert error_count('a\n/tmp/ls-y/Candidate.lean:1:2: error: x\nCandidate.lean:3:4: error: y') == 2
    assert e.error_class(stripped('/tmp/ls-x/Candidate.lean:2:8: error: unsolved goals')) \
        == 'unsolved_goals'
    assert own_class({'diagnostic': '', 'diagnostic_class': 'cpu_limit'}) is None
    assert own_class({'diagnostic': 'Candidate.lean:1:2: error: x', 'diagnostic_class': 'other'}) \
        == 'other'
    # gate: a shortfall in one arm blocks the primary; completeness alone is not enough
    cov = {'failed|F4': 100, 'computable|F4': 96, 'failed|E4': 100, 'computable|E4': 94,
           'failed|G4': 100, 'computable|G4': 99,
           'verified|F4': 10, 'verified|E4': 10, 'verified|G4': 10}
    g = gate(cov, {'goedel-minif2f': 15, 'goedel-proofnet': 15})
    assert g['complete'] and not g['computable'] and not g['primary_allowed']
    g = gate(dict(cov, **{'computable|E4': 96}), {'goedel-minif2f': 15, 'goedel-proofnet': 15})
    assert g['computable'] and g['complete'] and g['primary_allowed']
    # paired: a uniformly higher E4 recurs rate gives a positive point
    table = {'goedel-minif2f': {'a': {'E4': 0.6, 'G4': 0.2}, 'b': {'E4': 0.7, 'G4': 0.3}},
             'goedel-proofnet': {'c': {'E4': 0.5, 'G4': 0.1}}}
    p = paired(table, 'E4', 'G4', BANKS, 7)
    assert abs(p['point_pp'] - 40.0) < 1e-9 and p['theorems'] == 3
    print('self-test: ok')


if __name__ == '__main__':
    main()
