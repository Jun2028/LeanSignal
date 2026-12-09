#!/usr/bin/env python3
"""359: can the model's per-token parameters mark where Lean's first error is?

A development pilot (two provers, valid splits, un-frozen) tested whether the model's own
per-token probabilities mark the locus of Lean's first error in a failed proof: for each
failed attempt with a parseable first-error line, the error line was aligned to its tokens
and the mean log-probability in a window there was ranked among windows in the same +-10%
relative-position band of the same attempt, and against the same relative band of the same
theorem's passing attempts (the sibling plant). The band percentile for failed errors
averaged 0.54/0.51 (Goedel/DeepSeek) against 0.50 for the plants, while the globally most
uncertain window sat ~50-60% of the proof away from the error; entropy and the other
per-token families were likewise weak. No family localised the failure. This module runs
the same read **once** on the sealed miniF2F-test banks, after a freeze hashed this module,
the plan and every test file it reads.

Population (pre-declared): the 144 loaded attempts (finish_reason stop, restorable code,
sha256 equal to the verifier row's code_sha256). A failed attempt enters the primary only
if it has a first-error line in the proof body with un-truncated saved messages, its raw
code block, token alignment, and a sibling passing attempt. Yield is reported; failures of
these conditions are excluded, never imputed.

Primary: near-band percentile of mean log-probability (16-token window, stride 4,
windows in the +-10% relative band only) at the first-error line, failed versus the same
theorem's passing attempt planted at the same relative position. The gap is bootstrapped
over theorems (4,000 replicates). CONFIRMED-LOCALISES iff, pooled over the two sealed
banks, the gap is >= 0.10 with the 95% lower bound > 0. A gap whose interval excludes 0
but is < 0.10 is a TRACE. Otherwise NO-LOCALISATION. The four per-token families
(logprob, entropy, top20_mean_logprob, mass_above), the global-band percentile and the
argmin-window distance are secondaries.

Commands:
  pilot --banks B1[,B2]          plumbing on development banks: yield only, no outcome read
  freeze --banks B1[,B2] --out F hashes of this module, the plan and the sealed inputs
  analyse --banks B1[,B2] --freeze F --out O   the one sealed read; refuses without a matching freeze
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean or model call.
"""
import argparse
import collections
import difflib
import hashlib
import json
import re
from pathlib import Path

import numpy as np

from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.analysis.lemma_extract import theorem_header_end
from leansignal.harness.rollouts import full_code, read_jsonl

W = 8                       # half window: 16-token mean over [c-W, c+W)
STRIDE = 4
BAND = 0.10                 # relative-position half bandwidth for the control band
SIBS = 2                    # passing siblings planted per failed attempt
BOOT = 4000
SEED = 359
GAP_BAR = 0.10
FAMS = ('logprob', 'entropy', 'top20_mean_logprob', 'mass_above')
LOSSY = {'logprob': 'lower', 'top20_mean_logprob': 'lower', 'entropy': 'higher', 'mass_above': 'higher'}
ERR = re.compile(r'Candidate\.lean:(\d+):(\d+): error')
FENCE = [re.compile(r'```lean4\n(.*?)\n```', re.DOTALL), re.compile(r'```lean4\n(.*?)```', re.DOTALL),
         re.compile(r'```lean\n(.*?)```', re.DOTALL)]
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '359-error-localisation' / 'PLAN.md'
DEFINITION = ('near-band percentile of a window-mean per-token family at the first-error line: '
              'share of band windows (16-token mean, stride 4, windows whose centre lies within '
              '+-10% of the proof length around the error centre) that are more confident than '
              'the error window, so a higher percentile means the error window is more uncertain; '
              'logprob (lower = more uncertain), entropy and mass_above (higher = more uncertain) '
              'read this way; top20_mean_logprob reads the opposite under the flatter-head '
              'convention and is not a named result; the sibling plant is the same quantity at the '
              'same relative position of the theorem\'s passing attempts; '
              'gap = failed mean minus plant mean.')

ROOT = 'data'
BANKS = {
    'goedel-minif2f-test': dict(run=ROOT + '/002-rollouts-v2-20261114',
                                features=ROOT + '/002-features-v2-20261114/bank/test', split='test'),
    'deepseek-minif2f-test': dict(run=ROOT + '/054-second-prover-test-20261114',
                                  features=ROOT + '/054-features-20261114/test/bank/test', split='test'),
    'goedel-minif2f': dict(run=ROOT + '/002-rollouts-v2-20261114',
                           features=ROOT + '/002-features-v2-20261114/bank/valid', split='valid'),
    'deepseek-minif2f': dict(run=ROOT + '/054-second-prover-valid-20261114',
                             features=ROOT + '/054-features-20261114/valid/bank/valid', split='valid'),
}


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def norm(s):
    return ' '.join(s.split())


def raw_block(text):
    for rx in FENCE:
        ms = list(rx.finditer(text))
        if ms:
            m = ms[-1]
            return m.start(1), m.group(1)
    return None


def first_error_line(code, messages):
    """(error line, 1-based in the restored code) of the first Lean error, or None.

    "First" is the first header Lean *printed*: Lean raises and prints errors in
    processing order, and a nested declaration whose body fails prints the specific error
    inside the body first and the `unsolved goals` summary pinned at the declaration's
    `:= by` afterwards (the summary is emitted when the block closes). Source position is
    therefore not causal for a nested declaration: taking the smallest (line, column)
    reads the summary as the first error. Measured on Lean 4.36.0 with
    `have h : (1:Nat) = 2 := by norm_num; trivial`, which prints the unknown-tactic error
    at 3:5 before the unsolved-goals summary at 2:28; and with a summary-first body
    (`have ... := by skip` followed by a type error), which prints the summary first.

    Codes start at line 1 of the candidate file (the heartbeat rewrite is in-place), so the
    candidate line is the code line. Rows whose saved messages are at the 4,000-character
    cap are refused: the first error may be cut off. Errors in the statement/header (the
    model did not generate them) are refused."""
    if len(messages) >= 3990:
        return None
    errs = [tuple(map(int, m)) for m in ERR.findall(messages)]
    if not errs:
        return None
    eline, ecol = errs[0]  # first printed = first raised (see docstring)
    end = theorem_header_end(code)
    lines = code.split('\n')
    if end is None or eline > len(lines) or eline < 1:
        return None
    first_body = code.count('\n', 0, end) + 1      # the line carrying `:= by`
    col0 = end - (code.rfind('\n', 0, end) + 1)     # column just after `by` on that line
    if eline < first_body or (eline == first_body and ecol <= col0):
        return None
    return eline


def error_tokens(g, code, eline, tb):
    """Token span [t0, t1) of the error line within the generated token ids, or None."""
    rb = raw_block(g['text'])
    if rb is None:
        return None
    start, raw = rb
    pieces = [tb.get(t) for t in g['token_ids']]
    if any(p is None for p in pieces) or len(pieces) != int(g['output_tokens']):
        return None
    ends = np.cumsum([len(p) for p in pieces])
    code_lines = code.split('\n')
    if eline - 1 >= len(code_lines):
        return None
    cl = [norm(x) for x in code_lines]
    rl = [norm(x) for x in raw.split('\n')]
    sm = difflib.SequenceMatcher(a=cl, b=rl, autojunk=False)
    amap = {}
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            amap[a + k] = b + k
    ri = amap.get(eline - 1)
    if ri is None or not rl[ri]:
        return None
    raw_lines = raw.split('\n')
    off = sum(len(x) + 1 for x in raw_lines[:ri])
    c0 = start + off
    c1 = start + off + len(raw_lines[ri])
    b0 = len(g['text'][:c0].encode())
    b1 = len(g['text'][:c1].encode())
    t0 = int(np.searchsorted(ends, b0, side='left'))
    t1 = int(np.searchsorted(ends, b1 - 1, side='right'))
    return max(1, t0), max(t0 + 1, min(t1, len(pieces)))


def window_means(arr):
    n = len(arr)
    centers = np.arange(W, n - W, STRIDE)
    cs = np.concatenate([[0], np.cumsum(arr)])
    return centers, (cs[centers + W] - cs[centers - W]) / (2 * W)


def near_percentile(arr, rel, direction):
    """Percentile of the window at relative position rel among the +-10% band windows.

    direction 'lower' means lower values are more uncertain (log-probability families)."""
    centers, w = window_means(arr)
    if len(centers) < 5:
        return None
    near = np.abs(centers / len(arr) - rel) <= BAND
    if not (3 <= near.sum() < len(centers)):
        return None
    idx = int(np.argmin(np.abs(centers - rel * len(arr))))
    e = w[idx]
    wn = w[near]
    return float((wn > e).mean()) if direction == 'lower' else float((wn < e).mean())


def load_arrays(features, name, sample):
    z = np.load(Path(features) / ('%s.%s.npz' % (name, sample)))
    return {f: np.asarray(z[f], dtype=float) for f in FAMS}


def collect(bank_name):
    """Per-failure rows: {theorem: [dict(rel, fail={fam: pct}, sibs=[{fam: pct}, ...])]} plus yield."""
    cfg = BANKS[bank_name]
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
        if code is None or v.get('code_sha256') != sha_text(code):
            continue
        outcomes[(name, s)] = (g, code, v)
        if v.get('passed'):
            passed[name].append(s)
    table, y = collections.defaultdict(list), collections.Counter()
    for (name, s), (g, code, v) in outcomes.items():
        if v.get('passed'):
            continue
        y['failed'] += 1
        eline = first_error_line(code, v.get('messages') or '')
        if eline is None:
            y['no_error_line'] += 1
            continue
        span = error_tokens(g, code, eline, tb)
        if span is None:
            y['no_alignment'] += 1
            continue
        try:
            arrs = load_arrays(cfg['features'], name, s)
        except FileNotFoundError:
            y['no_features'] += 1
            continue
        if len(arrs['logprob']) != len(g['token_ids']):
            y['length_mismatch'] += 1
            continue
        rel = ((span[0] + span[1]) // 2) / len(arrs['logprob'])
        fp = {f: near_percentile(arrs[f], rel, LOSSY[f]) for f in FAMS}
        if any(x is None for x in fp.values()):
            y['no_percentile'] += 1
            continue
        sibs = []
        for s2 in passed.get(name, []):
            try:
                a2 = load_arrays(cfg['features'], name, s2)
            except FileNotFoundError:
                continue
            sp = {f: near_percentile(a2[f], rel, LOSSY[f]) for f in FAMS}
            if all(x is not None for x in sp.values()):
                sibs.append(sp)
            if len(sibs) >= SIBS:
                break
        if not sibs:
            y['no_sibling'] += 1
            continue
        # secondaries: global percentile and argmin distance for logprob
        centers, w = window_means(arrs['logprob'])
        ce = rel * len(arrs['logprob'])
        idx = int(np.argmin(np.abs(centers - ce)))
        amin = centers[int(np.argmin(w))]
        table[name].append(dict(rel=rel, fail=fp, sibs=sibs,
                                global_pct=float((w > w[idx]).mean()),
                                argmin_dist=abs(int(amin) - ce) / len(arrs['logprob']),
                                argmin_close=bool(abs(int(amin) - ce) / len(arrs['logprob']) <= BAND)))
        y['ok'] += 1
    return dict(table), dict(y)


def gap_bootstrap(table, fam='logprob', boot=BOOT, seed=SEED):
    """Theorem-clustered bootstrap of mean(failed percentile) - mean(sibling percentile)."""
    names = sorted(table)
    if not names:
        return None
    fg = np.array([[r['fail'][fam]] for n in names for r in table[n]])
    sg = np.array([[x[fam]] for n in names for r in table[n] for x in r['sibs']])
    fi = np.array([[1.0]])
    thm_f = {n: np.array([r['fail'][fam] for r in table[n]]) for n in names}
    thm_s = {n: np.array([x[fam] for n in names for r in table[n] for x in r['sibs']]) for n in names}
    rng = np.random.default_rng(seed)
    reps = []
    for _ in range(boot):
        pick = rng.choice(names, size=len(names), replace=True)
        f = np.concatenate([thm_f[n] for n in pick])
        s = np.concatenate([thm_s[n] for n in pick])
        reps.append(f.mean() - s.mean())
    reps = np.array(reps)
    return dict(point=float(fg.mean() - sg.mean()), lo=float(np.percentile(reps, 2.5)),
                hi=float(np.percentile(reps, 97.5)), n_failed=int(fg.size), n_sib=int(sg.size),
                fail_mean=float(fg.mean()), sib_mean=float(sg.mean()))


def inputs_digest(bank_name):
    cfg = BANKS[bank_name]
    run = Path(cfg['run'])
    split = cfg['split']
    files = sorted((run / 'gen' / split).glob('*.jsonl')) + sorted((run / 'verify' / split).glob('*.jsonl'))
    if not files:
        raise SystemExit('no input files for %s' % bank_name)
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode() + ':' .encode() + sha_file(p).encode() + b'\n')
    return dict(files=len(files), digest=h.hexdigest())


def analyse(args):
    freeze = json.loads(Path(args.freeze).read_text())
    if freeze['module_sha'] != sha_file(Path(__file__)):
        raise SystemExit('module does not match the freeze')
    if freeze['plan_sha'] != sha_file(PLAN):
        raise SystemExit('plan does not match the freeze')
    out = {'definition': DEFINITION, 'split': freeze['split'], 'banks': {}}
    pooled = []
    for bank_name in args.banks.split(','):
        if freeze['banks'].get(bank_name) != inputs_digest(bank_name):
            raise SystemExit('inputs do not match the freeze for %s' % bank_name)
        table, y = collect(bank_name)
        per = {f: gap_bootstrap(table, f) for f in FAMS}
        allrows = [r for rows in table.values() for r in rows]
        pooled.append((bank_name, per, table))
        out['banks'][bank_name] = dict(
            yield_stats=dict(y), theorems=len(table), failures=len(allrows),
            global_pct_mean=float(np.mean([r['global_pct'] for r in allrows])) if allrows else None,
            argmin_dist_mean=float(np.mean([r['argmin_dist'] for r in allrows])) if allrows else None,
            argmin_close_share=float(np.mean([r['argmin_close'] for r in allrows])) if allrows else None,
            gaps=per)
    # pooled primary over both banks' tables, per-family gaps recomputed on the union
    names = [b for b, _, _ in pooled]
    per_pool = {}
    for f in FAMS:
        tab = {}
        for bank_name, _, table in pooled:
            for n, rows in table.items():
                tab[bank_name + '/' + n] = rows
        per_pool[f] = gap_bootstrap(tab, f)
    out['pooled'] = per_pool
    g = per_pool['logprob']
    if g and g['point'] >= GAP_BAR and g['lo'] > 0:
        out['verdict'] = 'CONFIRMED-LOCALISES'
    elif g and g['lo'] > 0:
        out['verdict'] = 'TRACE'
    else:
        out['verdict'] = 'NO-LOCALISATION'
    Path(args.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out, indent=1, sort_keys=True))


def freeze(args):
    banks = args.banks.split(',')
    doc = dict(module='leansignal/analysis/error_localisation.py', module_sha=sha_file(Path(__file__)),
               plan='experiments/359-error-localisation/PLAN.md', plan_sha=sha_file(PLAN),
               split=BANKS[banks[0]]['split'], banks={b: inputs_digest(b) for b in banks},
               rule=dict(gap_bar=GAP_BAR, window=2 * W, stride=STRIDE, band=BAND, sibs=SIBS,
                         boot=BOOT, seed=SEED))
    Path(args.out).write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print(json.dumps(doc, indent=1, sort_keys=True))


def pilot(args):
    for bank_name in args.banks.split(','):
        _, y = collect(bank_name)
        print(bank_name, dict(y))


def self_test(args=None):
    # percentile at the centre of a deep dip is ~1; at a peak is ~0 (lower-direction family)
    dip = np.zeros(200); dip[95:105] = -5.0
    assert near_percentile(dip, 0.5, 'lower') > 0.9
    peak = np.zeros(200); peak[95:105] = 5.0
    assert near_percentile(peak, 0.5, 'lower') < 0.1
    assert near_percentile(dip, 0.5, 'higher') < 0.1
    assert 0.3 < near_percentile(np.arange(200, dtype=float), 0.5, 'lower') < 0.7
    assert near_percentile(np.ones(10), 0.5, 'lower') is None
    # the definition's stated direction, pinned per family: a window that is the most uncertain
    # in its band reads above 0.9, the most confident below 0.1 (see DEFINITION)
    for fam, direction in LOSSY.items():
        uncertain = np.zeros(200)
        confident = np.zeros(200)
        if direction == 'lower':
            uncertain[95:105] = -5.0
            confident[95:105] = 5.0
        else:
            uncertain[95:105] = 5.0
            confident[95:105] = -5.0
        assert near_percentile(uncertain, 0.5, direction) > 0.9, fam
        assert near_percentile(confident, 0.5, direction) < 0.1, fam
    assert 'more confident than the error window' in DEFINITION
    assert 'more uncertain than the error window' not in DEFINITION
    # first-error refusal: truncated messages and header errors
    code = 'theorem t : 1 = 1 := by\n  rfl\n'
    assert first_error_line(code, 'x' * 3990 + 'Candidate.lean:2:1: error: e') is None
    assert first_error_line(code, '/tmp/Candidate.lean:1:1: error: e') is None
    assert first_error_line(code, '/tmp/Candidate.lean:2:1: error: e') == 2
    # print order is causal: a nested body's specific error precedes the declaration's summary
    nested = ('theorem t : True := by\n  have h : (1 : Nat) = 2 := by\n    norm_num\n'
              '  trivial\n')
    msg = ('Candidate.lean:3:5: error: unknown tactic\n'
           'Candidate.lean:2:28: error: unsolved goals\n'
           'Candidate.lean:1:20: error: unsolved goals\n')
    assert first_error_line(nested, msg) == 3
    # a summary printed first is the first raised: the later error is downstream
    body = 'theorem t : True := by\n  have h : (1 : Nat) = 1 := by\n    skip\n  exact (1 : Nat)\n'
    msg2 = ('Candidate.lean:2:28: error: unsolved goals\n'
            'Candidate.lean:4:2: error: Type mismatch\n')
    assert first_error_line(body, msg2) == 2
    assert raw_block('```lean4\ntheorem t : 1 = 1 := by\n  rfl\n```')[1].startswith('theorem')


def main():
    ap = argparse.ArgumentParser(prog='error_localisation', description=__doc__)
    sub = ap.add_subparsers(dest='phase', required=True)
    p = sub.add_parser('pilot'); p.add_argument('--banks', required=True); p.set_defaults(f=pilot)
    p = sub.add_parser('freeze'); p.add_argument('--banks', required=True); p.add_argument('--out', required=True)
    p.set_defaults(f=freeze)
    p = sub.add_parser('analyse'); p.add_argument('--banks', required=True); p.add_argument('--freeze', required=True)
    p.add_argument('--out', required=True); p.set_defaults(f=analyse)
    sub.add_parser('self-test').set_defaults(f=self_test)
    args = ap.parse_args()
    args.f(args)


if __name__ == '__main__':
    main()
