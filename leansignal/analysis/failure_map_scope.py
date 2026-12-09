#!/usr/bin/env python3
"""386f: what the map covers — the failures inside and outside its population.

386's map pairs each failing attempt with up to two *plants* (passing attempts of the same
theorem at the same relative proof position) and needs Lean's first error line to be alignable
to the saved tokens. This module re-derives that population from the same four saved banks,
gives every failed attempt exactly one status, and cross-tabulates the status by the
earliest-source-position error class (360's six classes). It is descriptive: no threshold, no
decision rule, no verdict, and no token signal is read.

The population must reproduce the frozen 386 pair map exactly — its 1,819 included failures
and every per-bank exclusion counter in its `yield_` block — or the read aborts.

Commands:
  run    --pairs P --out DIR       the one read; writes scope.csv and scope.json
  check  --pairs P --record DIR    re-run and compare the two files byte for byte
  self-test
"""
import argparse
import collections
import csv
import json
import tempfile
from pathlib import Path

from leansignal.analysis.error_localisation import ERR, sha_text, theorem_header_end
from leansignal.analysis.failure_class_gap import class_of, error_headers
from leansignal.analysis.failure_map import (BANKS, BAND, PROVER, SIBS, align, family_of,
                                             line_records, load_len, pairs_digest)
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.harness.rollouts import full_code, read_jsonl

CAPPED = 3990              # the map's refusal bound for the verifier's 4,000-character message tail
CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'parse', 'other')
# every (status, detail) a failed attempt can get, in report order
STATUS_ORDER = [
    ('included', ''),
    ('no_error_line', 'messages_capped'),
    ('no_error_line', 'statement_error'),
    ('no_error_line', 'no_error_header'),
    ('no_error_line', 'other_no_line'),
    ('no_raw_line', 'no_line_grid'),
    ('no_raw_line', 'no_error_line_in_grid'),
    ('edge', 'target_at_edge'),
    ('edge', 'empty_line_span'),
    ('no_arrays', ''),
    ('no_plant', 'theorem_never_passed'),
    ('no_plant', 'no_plant_in_band'),
]
STATUS_RANK = {k: i for i, k in enumerate(STATUS_ORDER)}
CSV_COLUMNS = ['bank', 'prover', 'split', 'status', 'detail', 'cls', 'class_source',
               'n_attempts', 'n_theorems']
DEFINITION = (
    'Every failed attempt of the four frozen 386 banks (the 144 loaded attempts the verifier '
    'did not pass) gets one population status: included in the map, or the first condition that '
    'kept it out (no usable first error line, no raw-block line, an edge span, no token array, '
    'or no matched passing plant). The status is cross-tabulated with the earliest-source-position '
    'error class (360 vocabulary) and with the class source (earliest, tail, none); theorem '
    'counts are unique theorem names. No signal value is read and no threshold or verdict is '
    'declared.')
REASON_STATUS = {
    'no_line_grid': ('no_raw_line', 'no_line_grid'),
    'no_error_line_in_grid': ('no_raw_line', 'no_error_line_in_grid'),
    'target_at_edge': ('edge', 'target_at_edge'),
    'empty_line_span': ('edge', 'empty_line_span'),
    'failure_no_arrays': ('no_arrays', ''),
}


def class_with_source(messages):
    """(class, class_source) from the saved Lean message.

    `earliest` when the message is complete and carries a header; `tail` when the message is at
    the verifier's cap, so the earliest header in it is not the first error; `none` otherwise."""
    msgs = messages or ''
    if not error_headers(msgs):
        return 'other', 'none'
    return class_of(msgs), ('tail' if len(msgs) >= CAPPED else 'earliest')


def no_line_detail(code, messages):
    """Why `first_error_line` refused: the detail of a `no_error_line` status.

    Mirrors that function's refusals in the same order (capped tail, no header, error at or
    before the theorem's `:= by`), so the status names the condition that actually fired."""
    msgs = messages or ''
    if len(msgs) >= CAPPED:
        return 'messages_capped'
    errs = [tuple(map(int, m)) for m in ERR.findall(msgs)]
    if not errs:
        return 'no_error_header'
    eline, ecol = min(errs)
    end = theorem_header_end(code)
    if end is None:
        return 'other_no_line'
    lines = code.split('\n')
    first_body = code.count('\n', 0, end) + 1
    col0 = end - (code.rfind('\n', 0, end) + 1)
    if not (1 <= eline <= len(lines)):
        return 'other_no_line'
    if eline < first_body or (eline == first_body and ecol <= col0):
        return 'statement_error'
    return 'other_no_line'


def sibs_for(cfg, name, rel, gens, passed, tb):
    """The plants `bank_pairs` would find: the same theorem's first two usable passing attempts
    whose non-empty line boundary lies within BAND of `rel`."""
    out = []
    for s2 in sorted(passed.get(name, []), key=int):
        g2 = gens.get((name, s2))
        if g2 is None or g2['finish_reason'] != 'stop':
            continue
        if load_len(cfg['features'], name, s2) != len(g2['token_ids']):
            continue
        grid2 = line_records(g2, tb)
        if not grid2:
            continue
        n2 = len(g2['token_ids'])
        j = min(range(len(grid2)), key=lambda k: abs(grid2[k][1] / n2 - rel))
        if abs(grid2[j][1] / n2 - rel) > BAND:
            continue
        out.append(s2)
        if len(out) >= SIBS:
            break
    return out


def scan_bank(bank):
    """(rows, dropped) for one bank. Every failed attempt gets exactly one status."""
    cfg = BANKS[bank]
    run, split = Path(cfg['run']), cfg['split']
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict, gens = {}, {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            gens[(p.stem, str(g['sample']))] = g
    tb = token_bytes(TOKENIZERS[family_of(bank)])
    passed, outcomes = collections.defaultdict(list), {}
    dropped = collections.Counter()
    for (name, s), g in gens.items():
        v = verdict.get((name, s))
        if v is None:
            raise SystemExit('no verifier row for %s/%s' % (name, s))
        if g['finish_reason'] != 'stop':
            dropped['not_stop'] += 1
            continue
        code, _ = full_code(names[name]['lean4_code'], g['text'])
        if code is None or v.get('code_sha256') != sha_text(code):
            dropped['no_code_or_hash'] += 1
            continue
        outcomes[(name, s)] = (g, code, v)
        if v.get('passed'):
            passed[name].append(s)
    rows = []
    for (name, s), (g, code, v) in sorted(outcomes.items()):
        if v.get('passed'):
            continue
        msgs = v.get('messages') or ''
        cls, csrc = class_with_source(msgs)
        got, reason = align(dict(g, _messages=msgs), code, tb)
        if got is None:
            if reason == 'no_error_line':
                status, detail = 'no_error_line', no_line_detail(code, msgs)
            elif reason in REASON_STATUS:
                status, detail = REASON_STATUS[reason]
            else:
                raise SystemExit('unknown align reason %r' % (reason,))
        elif load_len(cfg['features'], name, s) != len(g['token_ids']):
            status, detail = 'no_arrays', ''
        elif not sibs_for(cfg, name, got['rel'], gens, passed, tb):
            status = 'no_plant'
            detail = 'theorem_never_passed' if not passed.get(name) else 'no_plant_in_band'
        else:
            status, detail = 'included', ''
        rows.append(dict(name=name, sample=str(s), cls=cls, class_source=csrc,
                         status=status, detail=detail,
                         theorem_passed=bool(passed.get(name))))
    return rows, dropped


def cells_of(bank, rows):
    """Counted (status, detail, class, class_source) cells for one bank."""
    n_theorems = collections.defaultdict(set)
    n = collections.Counter()
    for r in rows:
        k = (r['status'], r['detail'], r['cls'], r['class_source'])
        n[k] += 1
        n_theorems[k].add(r['name'])
    return [dict(bank=bank, status=k[0], detail=k[1], cls=k[2], class_source=k[3],
                 n_attempts=v, n_theorems=len(n_theorems[k])) for k, v in n.items()]


def mix(rows, pred):
    """Class counts over the attempts matching `pred` whose class source is `earliest`."""
    out = collections.Counter()
    for r in rows:
        if pred(r) and r['class_source'] == 'earliest':
            out[r['cls']] += 1
    return dict(sorted(out.items()))


def population(pairs_path):
    spec = json.loads(Path(pairs_path).read_text())
    if pairs_digest(spec) != spec.get('pairs_sha256'):
        raise SystemExit('pairs.json content does not match its own canonical digest')
    return spec


def run(args):
    spec = population(args.pairs)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    all_cells, banks, pooled_rows = [], {}, []
    guard = dict(pairs_sha256=spec['pairs_sha256'])
    for bank in BANKS:
        rows, dropped = scan_bank(bank)
        pooled_rows.extend(dict(r, bank=bank) for r in rows)
        y = spec['banks'][bank]['yield_']
        got = collections.Counter(('%s:%s' % (r['status'], r['detail'])) for r in rows)
        frozen = {
            'included:': y.get('ok', 0),
            'no_error_line:': y.get('no_error_line', 0),
            'no_raw_line:no_line_grid': y.get('no_line_grid', 0),
            'no_raw_line:no_error_line_in_grid': y.get('no_error_line_in_grid', 0),
            'edge:target_at_edge': y.get('target_at_edge', 0),
            'edge:empty_line_span': y.get('empty_line_span', 0),
            'no_arrays:': y.get('failure_no_arrays', 0),
            'no_plant:': y.get('no_sibling', 0),
        }
        mine = {
            'included:': got.get('included:', 0),
            'no_error_line:': sum(v for k, v in got.items() if k.startswith('no_error_line:')),
            'no_raw_line:no_line_grid': got.get('no_raw_line:no_line_grid', 0),
            'no_raw_line:no_error_line_in_grid': got.get('no_raw_line:no_error_line_in_grid', 0),
            'edge:target_at_edge': got.get('edge:target_at_edge', 0),
            'edge:empty_line_span': got.get('edge:empty_line_span', 0),
            'no_arrays:': got.get('no_arrays:', 0),
            'no_plant:': got.get('no_plant:theorem_never_passed', 0) +
                         got.get('no_plant:no_plant_in_band', 0),
        }
        if mine != frozen:
            raise SystemExit('%s: status counts %r do not match the frozen yield %r'
                             % (bank, mine, frozen))
        keys = {'%s#%s' % (r['name'], r['sample']) for r in rows if r['status'] == 'included'}
        want_keys = {'%s#%s' % (r['name'], r['sample'])
                     for r in spec['banks'][bank]['failures']}
        if keys != want_keys:
            raise SystemExit('%s: included set differs from the frozen pair map' % bank)
        if sum(got.values()) != y['failed']:
            raise SystemExit('%s: statuses sum to %d, not the frozen %d'
                             % (bank, sum(got.values()), y['failed']))
        all_cells.extend(cells_of(bank, rows))
        th = collections.defaultdict(lambda: dict(included=0, passed=False))
        for r in rows:
            th[r['name']]['passed'] |= r['theorem_passed']
            th[r['name']]['included'] += int(r['status'] == 'included')
        banks[bank] = dict(
            prover=PROVER[family_of(bank)],
            split=spec['banks'][bank]['split'],
            failed=y['failed'],
            statuses={k: v for k, v in sorted(got.items())},
            dropped=dict(dropped),
            theorems_with_failures=len(th),
            theorems_never_passed=sum(1 for v in th.values() if not v['passed']),
            theorems_included=sum(1 for v in th.values() if v['included']),
            class_mix=dict(
                included=mix(rows, lambda r: r['status'] == 'included'),
                never_passed_theorem=mix(rows, lambda r: not r['theorem_passed']),
                all_earliest=mix(rows, lambda r: True)))
        print('%s: %d failed, %d included, %d no_plant (never passed %d, band %d), %d no line'
              % (bank, y['failed'], y.get('ok', 0),
                 got.get('no_plant:theorem_never_passed', 0) +
                 got.get('no_plant:no_plant_in_band', 0),
                 got.get('no_plant:theorem_never_passed', 0),
                 got.get('no_plant:no_plant_in_band', 0),
                 sum(v for k, v in got.items() if k.startswith('no_error_line:'))),
              flush=True)
    guard.update(yield_counters_match=True, included_keys_match=True,
                 status_sums_match=True)
    order = {b: i for i, b in enumerate(BANKS)}
    all_cells.sort(key=lambda c: (order[c['bank']], STATUS_RANK[(c['status'], c['detail'])],
                                  CLASSES.index(c['cls']), c['class_source']))
    with (out / 'scope.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS, lineterminator='\n')
        w.writeheader()
        for c in all_cells:
            w.writerow(dict(c, prover=banks[c['bank']]['prover'], split=banks[c['bank']]['split']))
    doc = dict(definition=DEFINITION, population=dict(
        failed=sum(b['failed'] for b in banks.values()),
        dropped=dict(sum((collections.Counter(b['dropped']) for b in banks.values()),
                         collections.Counter()))),
        banks=banks,
        pooled=dict(
            failed=len(pooled_rows),
            included=sum(1 for r in pooled_rows if r['status'] == 'included'),
            class_mix=dict(
                included=mix(pooled_rows, lambda r: r['status'] == 'included'),
                never_passed_theorem=mix(pooled_rows, lambda r: not r['theorem_passed']),
                all_earliest=mix(pooled_rows, lambda r: True))),
        guards=guard)
    thp = collections.defaultdict(lambda: dict(passed=False, included=0))
    for r in pooled_rows:
        k = (r['bank'], r['name'])
        thp[k]['passed'] |= r['theorem_passed']
        thp[k]['included'] += int(r['status'] == 'included')
    doc['pooled']['theorems_with_failures'] = len(thp)
    doc['pooled']['theorems_never_passed'] = sum(1 for v in thp.values() if not v['passed'])
    doc['pooled']['theorems_included'] = sum(1 for v in thp.values() if v['included'])
    (out / 'scope.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print('wrote', out / 'scope.csv', out / 'scope.json')
    return doc


def check(args):
    rec = Path(args.record)
    with tempfile.TemporaryDirectory() as tmp:
        run(argparse.Namespace(pairs=args.pairs, out=tmp))
        for name in ('scope.csv', 'scope.json'):
            if (Path(tmp) / name).read_bytes() != (rec / name).read_bytes():
                raise SystemExit('%s does not reproduce' % name)
    print('check: both files reproduce byte for byte')


def self_test():
    assert len(STATUS_ORDER) == len(set(STATUS_ORDER))
    assert ('included', '') in STATUS_ORDER
    assert set(CLASSES) == {'tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name',
                            'parse', 'other'}
    # the class source separates the cap from a complete message, and a missing header
    assert class_with_source('') == ('other', 'none')
    assert class_with_source('warning: unused variable') == ('other', 'none')
    tail = 'Candidate.lean:9:1: error: unknown identifier \'foo\'' + ' x' * 2000
    assert len(tail) >= CAPPED and class_with_source(tail) == ('unknown-name', 'tail')
    assert class_with_source('Candidate.lean:3:1: error: unsolved goals\ncase x') == \
        ('unsolved-goals', 'earliest')
    # the earliest source position wins over the print order
    swapped = ('Candidate.lean:9:1: error: type mismatch\nCandidate.lean:2:1: error: unsolved goals')
    assert class_with_source(swapped) == ('unsolved-goals', 'earliest')
    # no_line_detail names the refusal that fired
    code = 'theorem t (n : Nat) : n = n := by\n  rfl'
    assert no_line_detail(code, 'Candidate.lean:1:30: error: unsolved goals') == 'statement_error'
    assert no_line_detail(code, 'Candidate.lean:2:3: error: linarith failed') == 'other_no_line'
    assert no_line_detail(code, 'no header here') == 'no_error_header'
    assert no_line_detail(code, 'Candidate.lean:2:3: error: x' + ' y' * 2000) == 'messages_capped'
    print('failure_map_scope self-test passed')


def main():
    p = argparse.ArgumentParser(prog='failure_map_scope', description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='phase', required=True)
    q = sub.add_parser('run')
    q.add_argument('--pairs', type=Path, required=True)
    q.add_argument('--out', type=Path, required=True)
    q.set_defaults(fn=run)
    q = sub.add_parser('check')
    q.add_argument('--pairs', type=Path, required=True)
    q.add_argument('--record', type=Path, required=True)
    q.set_defaults(fn=check)
    sub.add_parser('self-test').set_defaults(fn=lambda a: self_test())
    args = p.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
