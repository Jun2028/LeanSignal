#!/usr/bin/env python3
"""386 (AMENDMENT-2): rebuild the 386 pair map on the first Lean error in print order.

386 aligned every failed attempt on `first_error_line`, then the header with the smallest
source position. Source order is not causal: when a `have h : P := by` body fails, Lean prints
the specific error inside the body first and afterwards an `unsolved goals` summary pinned at
the `have`'s `by`, earlier in source and later in print (374). This module corrects the root
picker to the first header in print order, 374's original convention, and keeps every
population guard 386 had (capped messages, no header, a header at/before the theorem's
`:= by`, an out-of-range line).

The picker is therefore not restated here: `pairs` and `freeze` delegate to the frozen 386
module, so the table this writes is exactly what `failure_map map-tokens` reads, and `pairs`
is the corrected map. What this module adds is the stage-1 control the rule change needs:
`fidelity` compares the rebuilt map with the frozen 386 pairs and accounts for every row
either map loses or gains, and for every row whose aligned line moves, with the picker's own
refusal reason. Where the two rules choose the same header line the pair must be identical.

Commands:
  pairs --data D [--banks B1,B2]        rebuild the pair map in D/pairs.json (CPU)
  freeze --data D --out F               the 386 freeze document over these pairs (CPU)
  fidelity --data D --frozen P [--out J]  the control against the frozen 386 pairs (CPU)
  self-test

Requires Python 3.9+; CPU only, no GPU, Lean or model call.
"""
import argparse
import collections
import json
from pathlib import Path

from leansignal.analysis import failure_map as F
from leansignal.analysis.error_localisation import BANKS, first_error_line
from leansignal.analysis.failure_class_gap import class_of_text
from leansignal.analysis.lemma_extract import theorem_header_end
from leansignal.analysis.refutation_census import headers
from leansignal.harness.rollouts import full_code, read_jsonl

CAP = 3990                  # `first_error_line`'s saved-message cap
FREEZE = F.RECORD / 'freeze.json'
DEFINITION = (
    'A descriptive alignment of the saved per-token signals to the line Lean rejects, on the '
    'corrected rule: the target line is the line of the FIRST Lean error header in print order '
    "(374's causal convention), after 386's guards (un-capped saved messages, a header, a line "
    "after the theorem's `:= by`, a line inside the restored code). For a passing sibling the "
    'target line is the line-boundary plant nearest the failure\'s relative position within '
    '+/-2%. The pairs and the freeze are the frozen 386 module\'s own; this module only runs '
    'them and controls the rebuild against the withdrawn earliest-position map.')


def header_guard(code, eline, ecol):
    """`first_error_line`'s body guard for one header: the refusal reason, or None."""
    end = theorem_header_end(code)
    lines = code.split('\n')
    if end is None or eline > len(lines) or eline < 1:
        return 'error_line_out_of_range'
    first_body = code.count('\n', 0, end) + 1      # the line carrying `:= by`
    col0 = end - (code.rfind('\n', 0, end) + 1)     # column just after `by` on that line
    if eline < first_body or (eline == first_body and ecol <= col0):
        return 'statement_line'
    return None


def picked_header(code, messages, rule='printed'):
    """(header, None) for the header a rule takes, or (None, refusal reason).

    The pairs come from `first_error_line`; this names the reason a row left or joined the map,
    so it repeats that function's guards for the header it was handed rather than choosing one.
    `printed` is the corrected rule, `earliest` the withdrawn smallest-(line, column) rule.
    """
    messages = messages or ''
    if len(messages) >= CAP:
        return None, 'message_capped'
    found = headers(messages)
    if not found:
        return None, 'no_header'
    h = found[0] if rule == 'printed' else min(found, key=lambda x: x[:2])
    reason = header_guard(code, h[0], h[1])
    return (None, reason) if reason else (h, None)


def class_of_headers(found, rule):
    """The 386 class of a header set under one baseline rule.

    `map` is the map's own class rule (`failure_class_gap.class_of`): the smallest
    `(line, column, text)` header, so a position tie is broken by the message text.
    `printpos` is `min(key=(line, column))`, which leaves a tie in print order; it is the
    baseline the first version of this control shipped. `printed` is the first header in
    print order, i.e. the corrected alignment.
    """
    if not found:
        return 'other'
    if rule == 'map':
        h = min(found)
    elif rule == 'printpos':
        h = min(found, key=lambda x: x[:2])
    else:
        h = found[0]
    return class_of_text(h[2])


def change_kind(old_h, new_h):
    """How a row's aligned header moved: `line_move`, `column_only` or `text_tie`."""
    if old_h[0] != new_h[0]:
        return 'line_move'
    return 'column_only' if old_h[1] != new_h[1] else 'text_tie'


def pairs(args):
    """The corrected pair map: the frozen module's builder, which reads the corrected picker."""
    F.pairs(argparse.Namespace(data=args.data, banks=args.banks))


def freeze(args):
    """The 386 freeze document over these pairs (delegated, so the hashes are 386's own)."""
    F.freeze(argparse.Namespace(data=args.data, out=args.out))


def fidelity(args):
    """Stage-1 control: compare the rebuilt pair map with the frozen 386 map.

    For every old pair whose first-printed header line is also the earliest-position header
    line, the new pair must carry the same target token, line rank and relative position.
    Every pair either map loses or gains is listed with the reason the picker gives, and every
    row whose header moves is listed with both classes, so the rule change cannot hide a
    silently missing, moved or relabelled row.
    """
    data, frozen = Path(args.data), Path(args.frozen)
    new = json.loads((data / 'pairs.json').read_text())
    old = json.loads(frozen.read_text())
    for name, spec in (('new', new), ('frozen', old)):
        if F.pairs_digest(spec) != spec['pairs_sha256']:
            raise SystemExit('%s pairs content does not match its stored digest' % name)
    if FREEZE.exists():
        if json.loads(FREEZE.read_text())['pairs_sha256'] != old['pairs_sha256']:
            raise SystemExit('%s is not the pair map the 386 freeze pinned' % frozen)
    out = dict(frozen_pairs=str(frozen), frozen_pairs_sha256=old['pairs_sha256'],
               new_pairs_sha256=new['pairs_sha256'], banks={})
    total = collections.Counter()
    mismatched_all = []
    for bank in sorted(new['banks']):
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
        old_rows = {(f['name'], f['sample']): f for f in old['banks'][bank]['failures']}
        new_rows = {(f['name'], f['sample']): f for f in new['banks'][bank]['failures']}
        attempts = {}
        for (name, s), g in gens.items():
            v = verdict[(name, s)] if (name, s) in verdict else None
            if v is None:
                raise SystemExit('no verifier row for %s/%s' % (name, s))
            if g['finish_reason'] != 'stop' or v.get('passed'):
                continue
            code, _ = full_code(names[name]['lean4_code'], g['text'])
            if code is None or v.get('code_sha256') != F.sha_text(code):
                continue
            msg = v.get('messages') or ''
            attempts[(name, s)] = dict(g=g, code=code, messages=msg,
                                       n=len(g['token_ids']),
                                       printed=picked_header(code, msg, 'printed'),
                                       earliest=picked_header(code, msg, 'earliest'))
        agree = matched = 0
        mismatched, lost, gained = [], collections.Counter(), collections.Counter()
        lost_rows, gained_rows, moved_rows = [], [], []
        classes_old_map, classes_old_printpos = collections.Counter(), collections.Counter()
        classes_old_printed, classes_new = collections.Counter(), collections.Counter()
        transitions = collections.Counter()
        class_changes = collections.Counter()
        class_changes_printpos = collections.Counter()
        losing = 0
        for k, o in sorted(old_rows.items()):
            a = attempts[k]
            found = headers(a['messages'])
            old_map_cls = class_of_headers(found, 'map')
            old_pos_cls = class_of_headers(found, 'printpos')
            new_cls = class_of_headers(found, 'printed')
            classes_old_map[old_map_cls] += 1
            classes_old_printpos[old_pos_cls] += 1
            classes_old_printed[new_cls] += 1
            if old_map_cls == 'unsolved-goals' and new_cls != 'unsolved-goals':
                losing += 1
            if found and old_pos_cls != new_cls:
                class_changes_printpos[change_kind(min(found, key=lambda h: h[:2]), found[0])] += 1
            if found and old_map_cls != new_cls:
                kind = change_kind(min(found), found[0])
                class_changes[kind] += 1
                transitions[(old_map_cls, new_cls, kind)] += 1
            if found[0][0] != min(found, key=lambda h: h[:2])[0]:
                n = new_rows.get(k)
                moved_rows.append(dict(
                    bank=bank, name=k[0], sample=k[1], old_line=o['line'],
                    new_line=n['line'] if n is not None else None,
                    old_header=[min(found)[0], old_map_cls],
                    printed_header=[found[0][0], new_cls]))
                continue
            agree += 1
            n = new_rows.get(k)
            if n is None:
                mismatched.append(dict(bank=bank, name=k[0], sample=k[1],
                                       why='missing from the new map'))
                continue
            if (n['target'], n['line'], n['rel'], n['n']) == (
                    o['target'], o['line'], o['rel'], o['n']):
                matched += 1
            else:
                mismatched.append(dict(bank=bank, name=k[0], sample=k[1],
                                       old=[o['target'], o['line'], o['rel']],
                                       new=[n['target'], n['line'], n['rel']]))
        for k, o in sorted(old_rows.items()):
            if k in new_rows:
                continue
            a = attempts[k]
            h, reason = a['printed']
            if reason is None:
                reason = 'target_at_edge_or_empty_span'
            lost[reason] += 1
            lost_rows.append(dict(bank=bank, name=k[0], sample=k[1], reason=reason,
                                  old_line=o['line'], printed_line=h[0] if h else None))
        gained_header = collections.Counter()
        for k, n in sorted(new_rows.items()):
            if k in old_rows:
                continue
            a = attempts[k]
            h, reason = a['earliest']
            if reason is None:
                reason = 'old_row_dropped_by_grid_or_sibling'
            gained[reason] += 1
            row = dict(bank=bank, name=k[0], sample=k[1], reason=reason,
                       earliest_line=h[0] if h else None, new_line=n['line'])
            if reason == 'statement_line':
                # the withdrawn rule aligned on the smallest (line, column) header; its text is
                # why that rule put the row on the statement line (the printed header is not it)
                found = headers(a['messages'])
                refused = min(found, key=lambda x: x[:2]) if found else None
                text = refused[2] if refused else ''
                if 'timeout' in text and 'heartbeat' in text:
                    kind = 'deterministic_timeout'
                elif text.startswith('unsolved goals'):
                    kind = 'unsolved_goals_summary'
                elif 'maximum recursion depth' in text:
                    kind = 'max_recursion_depth'
                else:
                    kind = 'other_header'
                gained_header[kind] += 1
                row['printed_header_kind'] = kind
            gained_rows.append(row)
        for k in new_rows:
            found = headers(attempts[k]['messages'])
            classes_new[class_of_text(found[0][2]) if found else 'other'] += 1
        out['banks'][bank] = dict(
            old_rows=len(old_rows), new_rows=len(new_rows),
            old_plants=sum(len(f['sibs']) for f in old['banks'][bank]['failures']),
            new_plants=sum(len(f['sibs']) for f in new['banks'][bank]['failures']),
            agree_rows=agree, matched=matched, mismatched=mismatched,
            lost=dict(lost, rows=lost_rows), gained=dict(gained, rows=gained_rows),
            moved=dict(count=len(moved_rows), rows=moved_rows),
            classes_old_map=dict(classes_old_map),
            classes_old_printpos=dict(classes_old_printpos),
            classes_old_printed=dict(classes_old_printed),
            classes_new=dict(classes_new),
            class_changes=dict(class_changes),
            class_changes_total=sum(class_changes.values()),
            class_changes_printpos=dict(class_changes_printpos),
            class_changes_printpos_total=sum(class_changes_printpos.values()),
            gained_statement_header=dict(gained_header),
            transitions={'%s->%s/%s' % k: v for k, v in sorted(transitions.items())},
            unsolved_goal_rows_left=losing)
        total['old_rows'] += len(old_rows)
        total['new_rows'] += len(new_rows)
        total['old_plants'] += out['banks'][bank]['old_plants']
        total['new_plants'] += out['banks'][bank]['new_plants']
        total['agree'] += agree
        total['matched'] += matched
        total['mismatched'] += len(mismatched)
        total['lost'] += sum(lost.values())
        total['gained'] += sum(gained.values())
        total['moved'] += len(moved_rows)
        total['unsolved_goal_rows_left'] += losing
        mismatched_all += mismatched
        for c, n in classes_old_map.items():
            total['class_old_map_' + c] += n
        for c, n in classes_old_printpos.items():
            total['class_old_printpos_' + c] += n
        for c, n in classes_new.items():
            total['class_new_' + c] += n
        for c, n in classes_old_printed.items():
            total['class_old_printed_' + c] += n
        for k2, v in transitions.items():
            total['transition_%s->%s/%s' % k2] += v
        for kind, n in class_changes.items():
            total['class_change_' + kind] += n
        for kind, n in class_changes_printpos.items():
            total['class_change_printpos_' + kind] += n
        for kind, n in gained_header.items():
            total['gained_statement_' + kind] += n
    out['total'] = dict(total)
    if args.out:
        Path(args.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out['total'], indent=1, sort_keys=True))
    for bank, v in sorted(out['banks'].items()):
        print('%-22s rows %d -> %d, plants %d -> %d, same rule line %d, matched %d, '
              'moved %d, lost %d, gained %d' % (
                  bank, v['old_rows'], v['new_rows'], v['old_plants'], v['new_plants'],
                  v['agree_rows'], v['matched'], v['moved']['count'],
                  sum(x for k, x in v['lost'].items() if k != 'rows'),
                  sum(x for k, x in v['gained'].items() if k != 'rows')))
    if mismatched_all:
        raise SystemExit('%d pairs moved although both rules read the same header line: %r'
                         % (len(mismatched_all), mismatched_all[:3]))


def self_test(args=None):
    # a tiny byte tokenizer, so the line grid's spans are exact
    code = 'theorem t : 1 = 1 := by\n  have h : 2 = 2 := by\n    rfl\n  exact h\n'
    text = '```lean4\n' + code + '```'
    ids, tb = [], {}
    for i, ch in enumerate(text):
        ids.append(i)
        tb[i] = ch.encode()
    g = dict(text=text, token_ids=ids, output_tokens=len(ids))
    grid = F.line_records(g, tb)
    assert grid and [rec[0] for rec in grid] == [1, 2, 3], grid
    summary = 'Candidate.lean:2:30: error: unsolved goals\n'
    specific = 'Candidate.lean:3:5: error: type mismatch'
    # the corrected picker takes the specific error printed first over the earlier summary;
    # the withdrawn rule takes the summary
    assert first_error_line(code, specific + '\n' + summary) == 3
    assert first_error_line(code, summary + specific) == 2
    assert picked_header(code, specific + '\n' + summary, 'printed')[0][0] == 3
    assert picked_header(code, specific + '\n' + summary, 'earliest')[0][0] == 2
    assert class_of_text(picked_header(code, specific + '\n' + summary, 'printed')[0][2]) == \
        'type-mismatch'
    assert class_of_text(picked_header(code, specific + '\n' + summary, 'earliest')[0][2]) == \
        'unsolved-goals'
    # the map's own class rule breaks a position tie by message text, print order does not
    tied = [(2, 30, "unknown constant 'Nat.x'"), (2, 30, "tactic 'rewrite' failed")]
    assert class_of_headers(tied, 'map') == 'tactic-failed'
    assert class_of_headers(tied, 'printpos') == 'unknown-name'
    assert class_of_headers(tied, 'printed') == 'unknown-name'
    assert change_kind((2, 30, 'a'), (3, 5, 'b')) == 'line_move'
    assert change_kind((2, 30, 'a'), (2, 5, 'b')) == 'column_only'
    assert change_kind((2, 30, 'a'), (2, 30, 'b')) == 'text_tie'
    # the picker's guards are named, never silently fallen through
    assert picked_header(code, 'x' * 3990 + '\n' + specific)[0] is None
    assert picked_header(code, 'x' * 3990 + '\n' + specific)[1] == 'message_capped'
    assert picked_header(code, 'Candidate.lean:3:5: warning: unused')[1] == 'no_header'
    from leansignal.analysis.lemma_extract import theorem_header_end
    end = theorem_header_end(code)
    col0 = end - (code.rfind('\n', 0, end) + 1)
    assert picked_header(code, 'Candidate.lean:1:%d: error: unsolved goals' % col0)[1] == \
        'statement_line'
    assert picked_header(code, 'Candidate.lean:1:%d: error: unsolved goals' % (col0 + 1))[1] is \
        None
    # a pair-map digest binds content, not its stored field (the control reads both maps)
    one = dict(banks={'b': dict(failures=[dict(line=1)], lines={}, sizes={})})
    two = dict(banks={'b': dict(failures=[dict(line=2)], lines={}, sizes={})})
    assert F.pairs_digest(one) != F.pairs_digest(two)
    assert F.pairs_digest(one) == F.pairs_digest(dict(one, pairs_sha256='0' * 64))
    print('map_realign self-test passed')


def main():
    p = argparse.ArgumentParser(prog='map_realign', description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='phase', required=True)
    q = sub.add_parser('pairs')
    q.add_argument('--banks', default=','.join(BANKS))
    q.add_argument('--data', type=Path, required=True)
    q.set_defaults(fn=pairs)
    q = sub.add_parser('freeze')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--out', type=Path, required=True)
    q.set_defaults(fn=freeze)
    q = sub.add_parser('fidelity')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--frozen', type=Path, required=True)
    q.add_argument('--out', type=Path)
    q.set_defaults(fn=fidelity)
    sub.add_parser('self-test').set_defaults(fn=self_test)
    a = p.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
