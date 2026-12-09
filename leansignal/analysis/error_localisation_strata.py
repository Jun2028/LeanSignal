#!/usr/bin/env python3
"""360: where does 359's trace live? Stratifying the per-token localisation gap.

359 found, on the sealed miniF2F-test banks, that the model's per-token
log-probability at Lean's first-error line sits at the 57th percentile of its
local uncertainty band against the 50th for the same theorem's passing attempts
planted at the same position (pooled gap +0.070, 95% 0.045-0.093): a TRACE,
below the frozen 0.10 bar for a usable locator. This module asks whether that
trace concentrates in a declared stratum - a Lean error class, the error's
relative position in the proof, or the proof's length - on development (valid)
banks, and confirms at most one dev-selected stratum on the sealed banks.

Selection (dev only, before any sealed verdict is joined to a per-token
feature): the marginal stratum with the largest development log-probability
gap, requiring n >= 200 failures and point gap >= 0.10, becomes the single
sealed primary; if no stratum qualifies, there is no sealed read and the line
closes on the development evidence. The sealed primary uses 359's exact
quantity (near-band percentile of the 16-token window mean log-probability,
sibling plant at the same relative position, theorem-clustered bootstrap,
bar 0.10). All other strata on the sealed banks are descriptive only.

Commands:
  pilot --banks B1[,B2]          development read: yield + gaps per stratum (selection)
  freeze --banks B1[,B2] --primary S --out F
  analyse --banks B1[,B2] --freeze F --out O   the one sealed read of the primary stratum
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean or model call.
"""
import argparse
import collections
import json
import re
from pathlib import Path

import numpy as np

from leansignal.analysis import error_localisation as E
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.harness.rollouts import full_code, read_jsonl

PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '360-error-localisation-strata' / 'PLAN.md'
# The first-error rule and 359's read are inputs this record inherits; a freeze that
# omits them silently re-reads the same data when either is corrected (379).
DEP = Path(__file__).resolve().parents[1] / 'analysis' / 'error_localisation.py'
SOURCE_359 = Path(__file__).resolve().parents[2] / 'experiments' / '359-error-localisation' / 'analysis.json'
DEFINITION = ('359 near-band percentile (16-token window mean log-probability, +-10% band) at the '
              'first-error line, failed minus sibling-plant at the same relative position, '
              'theorem-clustered bootstrap; primary restricted to the dev-selected stratum.')
CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'parse', 'other')
MIN_N = 200
GAP_BAR = 0.10
# Proof-length tertile thresholds (tokens), frozen from the dev pilot pooled
# distribution; see experiments/360-error-localisation-strata/dev_log.md.
LEN_T1 = 3153
LEN_T2 = 5334


def err_class(messages):
    """Lean error class from the first `error:` line's message text."""
    m = E.ERR.search(messages or '')
    if not m:
        return 'other'
    txt = messages[m.end():].split('\n')[0].lower()
    if 'unknown identifier' in txt or 'unknown constant' in txt:
        return 'unknown-name'
    if 'type mismatch' in txt or 'function expected' in txt or 'invalid' in txt:
        return 'type-mismatch'
    if 'unsolved goals' in txt:
        return 'unsolved-goals'
    if 'unexpected token' in txt or 'unexpected end' in txt:
        return 'parse'
    if 'failed' in txt or 'could not prove' in txt or 'not a tactic' in txt:
        return 'tactic-failed'
    return 'other'


def rel_bin(rel):
    return 'early' if rel < 1 / 3 else ('mid' if rel < 2 / 3 else 'late')


def len_bin(n):
    if LEN_T1 is None or LEN_T2 is None:
        raise SystemExit('length thresholds are not frozen yet (dev pilot pending)')
    return 'short' if n <= LEN_T1 else ('mid' if n <= LEN_T2 else 'long')


def stratum_of(row, kind):
    if kind == 'cls':
        return row['cls']
    if kind == 'relbin':
        return rel_bin(row['rel'])
    if kind == 'lenbin':
        return len_bin(row['n'])
    raise SystemExit('unknown stratum kind %r' % kind)


def collect_strata(bank_name):
    """359's collect() plus a per-row error class and proof token count."""
    cfg = E.BANKS[bank_name]
    run = Path(cfg['run'])
    split = cfg['split']
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict, gens = {}, {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            gens[(p.stem, str(g['sample']))] = g
    family = 'deepseek' if bank_name.startswith('deepseek') else 'goedel'
    tb = token_bytes(TOKENIZERS[family])
    passed = collections.defaultdict(list)
    outcomes = {}
    for (name, s), g in gens.items():
        v = verdict.get((name, s))
        if v is None:
            raise SystemExit('no verifier row for %s/%s' % (name, s))
        if g['finish_reason'] != 'stop':
            continue
        code, _ = full_code(names[name]['lean4_code'], g['text'])
        if code is None or v.get('code_sha256') != E.sha_text(code):
            continue
        outcomes[(name, s)] = (g, code, v)
        if v.get('passed'):
            passed[name].append(s)
    table, y = collections.defaultdict(list), collections.Counter()
    for (name, s), (g, code, v) in outcomes.items():
        if v.get('passed'):
            continue
        y['failed'] += 1
        eline = E.first_error_line(code, v.get('messages') or '')
        if eline is None:
            y['no_error_line'] += 1
            continue
        span = E.error_tokens(g, code, eline, tb)
        if span is None:
            y['no_alignment'] += 1
            continue
        try:
            arrs = E.load_arrays(cfg['features'], name, s)
        except FileNotFoundError:
            y['no_features'] += 1
            continue
        if len(arrs['logprob']) != len(g['token_ids']):
            y['length_mismatch'] += 1
            continue
        rel = ((span[0] + span[1]) // 2) / len(arrs['logprob'])
        fp = {f: E.near_percentile(arrs[f], rel, E.LOSSY[f]) for f in E.FAMS}
        if any(x is None for x in fp.values()):
            y['no_percentile'] += 1
            continue
        sibs = []
        for s2 in passed.get(name, []):
            try:
                a2 = E.load_arrays(cfg['features'], name, s2)
            except FileNotFoundError:
                continue
            sp = {f: E.near_percentile(a2[f], rel, E.LOSSY[f]) for f in E.FAMS}
            if all(x is not None for x in sp.values()):
                sibs.append(sp)
            if len(sibs) >= E.SIBS:
                break
        if not sibs:
            y['no_sibling'] += 1
            continue
        table[name].append(dict(rel=rel, cls=err_class(v.get('messages') or ''),
                                n=len(arrs['logprob']), fail=fp, sibs=sibs))
        y['ok'] += 1
    return dict(table), dict(y)


def strata_tables(table, kind):
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for n, rows in table.items():
        for r in rows:
            by[stratum_of(r, kind)][n].append(r)
    return {k: dict(v) for k, v in by.items()}


def gap_of(subtable, fam='logprob'):
    g = E.gap_bootstrap(subtable, fam)
    if g is None:
        return None
    g['n_failed'] = int(sum(len(v) for v in subtable.values()))
    g['theorems'] = len(subtable)
    return g


def pool_primary(per_bank):
    """Pool the primary rows by (bank, theorem): the two sealed banks share theorem names."""
    pooled = {}
    for bank_name, sub in per_bank:
        for n, rows in sub.items():
            pooled['%s/%s' % (bank_name, n)] = rows
    return pooled


def pilot(args):
    pooled = collections.defaultdict(lambda: collections.defaultdict(list))
    lens = []
    for bank_name in args.banks.split(','):
        tab, y = collect_strata(bank_name)
        print(bank_name, dict(y), flush=True)
        for n, rows in tab.items():
            for r in rows:
                pooled['cls'][r['cls']].append((n, r))
                pooled['relbin'][rel_bin(r['rel'])].append((n, r))
                pooled['lenbin'][r['n']].append((n, r))
                lens.append(r['n'])
    lens = sorted(lens)
    t1, t2 = (lens[len(lens) // 3], lens[2 * len(lens) // 3])
    print('length tertiles (dev pooled): %d %d n=%d' % (t1, t2, len(lens)), flush=True)
    fns = {'cls': lambda r: r['cls'],
           'relbin': lambda r: rel_bin(r['rel']),
           'lenbin': lambda r: 'short' if r['n'] <= t1 else ('mid' if r['n'] <= t2 else 'long')}
    for kind, fn in fns.items():
        groups = collections.defaultdict(list)
        for n, r in [(n, r) for rows in pooled['lenbin'].values() for (n, r) in rows]:
            groups[fn(r)].append((n, r))
        out = {}
        for stratum, rows in groups.items():
            sub = collections.defaultdict(list)
            for n, r in rows:
                sub[n].append(r)
            out[stratum] = gap_of(dict(sub))
        print(kind, json.dumps(out, indent=1, sort_keys=True), flush=True)


def freeze(args):
    if not args.primary:
        raise SystemExit('a sealed read requires --primary (the dev-selected stratum)')
    banks = args.banks.split(',')
    doc = dict(module='leansignal/analysis/error_localisation_strata.py',
               module_sha=E.sha_file(Path(__file__)),
               plan='experiments/360-error-localisation-strata/PLAN.md',
               plan_sha=E.sha_file(PLAN),
               dep='leansignal/analysis/error_localisation.py',
               dep_sha=E.sha_file(DEP),
               source_359='experiments/359-error-localisation/analysis.json',
               source_359_sha=E.sha_file(SOURCE_359),
               split=E.BANKS[banks[0]]['split'], banks={b: E.inputs_digest(b) for b in banks},
               primary=args.primary, min_n=MIN_N, gap_bar=GAP_BAR,
               rule=dict(window=2 * E.W, stride=E.STRIDE, band=E.BAND, sibs=E.SIBS,
                         boot=E.BOOT, seed=E.SEED))
    Path(args.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print(json.dumps(doc, indent=1, sort_keys=True))


def analyse(args):
    freeze_doc = json.loads(Path(args.freeze).read_text())
    if freeze_doc['module_sha'] != E.sha_file(Path(__file__)):
        raise SystemExit('module does not match the freeze')
    if freeze_doc['plan_sha'] != E.sha_file(PLAN):
        raise SystemExit('plan does not match the freeze')
    if freeze_doc.get('dep_sha') != E.sha_file(DEP):
        raise SystemExit('the shared first-error rule does not match the freeze; re-freeze')
    if freeze_doc.get('source_359_sha') != E.sha_file(SOURCE_359):
        raise SystemExit('359 read does not match the freeze; re-freeze against the corrected read')
    kind, _, stratum = freeze_doc['primary'].partition(':')
    if kind not in ('cls', 'relbin', 'lenbin') or not stratum:
        raise SystemExit('bad primary %r' % freeze_doc['primary'])
    out = {'definition': DEFINITION, 'split': freeze_doc['split'], 'primary': freeze_doc['primary'],
           'banks': {}, 'descriptive': {}}
    per_bank = []
    for bank_name in args.banks.split(','):
        if freeze_doc['banks'].get(bank_name) != E.inputs_digest(bank_name):
            raise SystemExit('inputs do not match the freeze for %s' % bank_name)
        tab, y = collect_strata(bank_name)
        desc = {}
        for k in ('cls', 'relbin', 'lenbin'):
            for sname, sub in strata_tables(tab, k).items():
                desc['%s:%s' % (k, sname)] = gap_of(sub)
        out['descriptive'][bank_name] = desc
        sub = strata_tables(tab, kind).get(stratum, {})
        g = gap_of(sub)
        out['banks'][bank_name] = dict(yield_stats=dict(y), primary_gap=g)
        per_bank.append((bank_name, sub))
    g = gap_of(pool_primary(per_bank))
    out['pooled_primary'] = g
    if g and g['point'] >= GAP_BAR and g['lo'] > 0:
        out['verdict'] = 'CONFIRMED-LOCALISES'
    elif g and g['lo'] > 0:
        out['verdict'] = 'TRACE'
    else:
        out['verdict'] = 'NO-LOCALISATION'
    Path(args.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out, indent=1, sort_keys=True))


def self_test(args=None):
    assert err_class('Candidate.lean:3:1: error: unknown identifier \'h6\'') == 'unknown-name'
    assert err_class('Candidate.lean:3:1: error: unknown constant \'Nat.foo\'') == 'unknown-name'
    assert err_class('Candidate.lean:3:1: error: application type mismatch') == 'type-mismatch'
    assert err_class('Candidate.lean:3:1: error: function expected at f') == 'type-mismatch'
    assert err_class('Candidate.lean:3:1: error: invalid projection, structure expected') == 'type-mismatch'
    assert err_class('Candidate.lean:3:1: error: unsolved goals\ncase x') == 'unsolved-goals'
    assert err_class('Candidate.lean:3:1: error: unexpected token \']\'; expected \'}\'') == 'parse'
    assert err_class('Candidate.lean:3:1: error: linarith failed to find a contradiction') == 'tactic-failed'
    assert err_class('Candidate.lean:3:1: error: omega could not prove the goal') == 'tactic-failed'
    assert err_class('Candidate.lean:3:1: error: some novel message here') == 'other'
    assert rel_bin(0.1) == 'early' and rel_bin(0.5) == 'mid' and rel_bin(0.9) == 'late'
    # the two sealed banks share theorem names: a name-only pool silently merges them
    pooled = pool_primary([('a', {'t': ['a']}), ('b', {'t': ['b']})])
    assert sorted(pooled) == ['a/t', 'b/t'] and pooled['a/t'] == ['a']


def main():
    ap = argparse.ArgumentParser(prog='error_localisation_strata', description=__doc__)
    sub = ap.add_subparsers(dest='phase', required=True)
    p = sub.add_parser('pilot'); p.add_argument('--banks', required=True); p.set_defaults(f=pilot)
    p = sub.add_parser('freeze'); p.add_argument('--banks', required=True)
    p.add_argument('--primary', required=True); p.add_argument('--out', required=True)
    p.set_defaults(f=freeze)
    p = sub.add_parser('analyse'); p.add_argument('--banks', required=True)
    p.add_argument('--freeze', required=True); p.add_argument('--out', required=True)
    p.set_defaults(f=analyse)
    sub.add_parser('self-test').set_defaults(f=self_test)
    args = ap.parse_args()
    args.f(args)


if __name__ == '__main__':
    main()
