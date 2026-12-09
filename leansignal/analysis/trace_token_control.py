#!/usr/bin/env python3
"""363: is 359's per-token trace a token-composition artifact?

359 measured the mark on the sealed miniF2F-test banks: the model's per-token
log-probability at Lean's first-error line sits at the 64th percentile of its
local uncertainty band against the 50th for the same theorem's passing attempts
planted at the same relative position (corrected read: pooled gap +0.132,
0.108-0.156 by this module's theorem-clustered bootstrap, above the frozen 0.10
bar; 359's committed analysis carries 0.111-0.152 under the frozen bootstrap,
which reuses one pooled sibling array and understates intervals). A refused line
need not be written in the same tokens as the sibling's line at the same
position: if its tokens are simply rarer in the model's distribution, a lower
window mean would appear without any error-local signal. This record is the
control.

Residual read: replace each chosen-token log-probability lp[i] with
lp[i] - mu[token_id[i]], where mu is that token's mean chosen-token
log-probability over the bank's loaded attempts (labels never enter mu), then
apply 359's exact quantity (near-band percentile of the 16-token window mean,
+-10% band, sibling plant at the same relative position, theorem-clustered
bootstrap). The raw read is recomputed here and checked against 359's frozen
analysis.json, so the control is provably on the same quantity. This is a
descriptive control on data 359 already read, not a new outcome: it cannot
raise or lower 359's verdict, only say whether the trace is composition.

Commands:
  analyse --banks B1[,B2] --out O   raw + residual gaps (CPU only)
  secondary --banks B1[,B2] --out O development banks only: the first-error line's first
                                   token among the attempt's same-token line starts
  self-test

Requires Python 3.9+ and numpy. CPU only; no GPU, Lean or model call.
"""
import argparse
import collections
import difflib
import json
import re
from pathlib import Path

import numpy as np

from leansignal.analysis import error_localisation as E
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.harness.rollouts import full_code, read_jsonl

ERR = re.compile(r'Candidate\.lean:(\d+):(\d+): error')
HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[1] / 'experiments' / '363-trace-token-control' / 'PLAN.md'
FROZEN_359 = HERE.parents[1] / 'experiments' / '359-error-localisation' / 'analysis.json'
MU_SIZE = 1 << 18
DEV_BANKS = ('goedel-minif2f', 'deepseek-minif2f')
BOOT = E.BOOT
SEED = E.SEED
DEFINITION = ('359 near-band percentile of the 16-token window mean of the chosen-token '
              'log-probability at the first-error line, failed minus sibling plant at the same '
              'relative position, theorem-clustered bootstrap; the residual read replaces each '
              'log-probability with itself minus its token\'s bank-level mean before the window mean.')


def token_means(bank_name):
    """token id -> mean chosen-token log-probability over the bank's loaded attempts."""
    cfg = E.BANKS[bank_name]
    run, split = Path(cfg['run']), cfg['split']
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict = {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    sums, cnts = np.zeros(MU_SIZE), np.zeros(MU_SIZE)
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            v = verdict.get((p.stem, str(g['sample'])))
            if v is None or g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(names[p.stem]['lean4_code'], g['text'])
            if code is None or v.get('code_sha256') != E.sha_text(code):
                continue
            try:
                lp = np.asarray(E.load_arrays(cfg['features'], p.stem, g['sample'])['logprob'], float)
            except FileNotFoundError:
                continue
            ids = np.asarray(g['token_ids'])
            if len(ids) != len(lp):
                continue
            if ids.max() >= MU_SIZE:
                raise SystemExit('token id %d exceeds the mu table' % ids.max())
            sums += np.bincount(ids, weights=lp, minlength=MU_SIZE)
            cnts += np.bincount(ids, minlength=MU_SIZE)
    mu = {t: float(sums[t] / cnts[t]) for t in range(MU_SIZE) if cnts[t] > 0}
    return mu, dict(tokens=int(cnts.sum()), types=len(mu))


def residual(arr, ids, mu):
    unknown = [int(i) for i in ids if int(i) not in mu]
    if unknown:
        raise SystemExit('token ids without a mean: %d' % len(unknown))
    return arr - np.array([mu[int(i)] for i in ids])


def collect(bank_name, mu):
    """Failures with raw and residual near-band percentiles plus sibling plants."""
    cfg = E.BANKS[bank_name]
    run, split = Path(cfg['run']), cfg['split']
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict, gens = {}, {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            gens[(p.stem, str(g['sample']))] = g
    tb = token_bytes(TOKENIZERS['deepseek' if bank_name.startswith('deepseek') else 'goedel'])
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
        ids = np.asarray(g['token_ids'])
        if len(arrs['logprob']) != len(ids):
            y['length_mismatch'] += 1
            continue
        lp = arrs['logprob']
        rel = ((span[0] + span[1]) // 2) / len(lp)
        raw_p = E.near_percentile(lp, rel, 'lower')
        res_p = E.near_percentile(residual(lp, ids, mu), rel, 'lower')
        if raw_p is None or res_p is None:
            y['no_percentile'] += 1
            continue
        sibs = []
        for s2 in passed.get(name, []):
            try:
                a2 = E.load_arrays(cfg['features'], name, s2)
            except FileNotFoundError:
                continue
            g2 = outcomes[(name, s2)][0]
            ids2 = np.asarray(g2['token_ids'])
            if len(a2['logprob']) != len(ids2):
                continue
            pr = E.near_percentile(a2['logprob'], rel, 'lower')
            ps = E.near_percentile(residual(a2['logprob'], ids2, mu), rel, 'lower')
            if pr is not None and ps is not None:
                sibs.append((pr, ps))
            if len(sibs) >= E.SIBS:
                break
        if not sibs:
            y['no_sibling'] += 1
            continue
        table[name].append(dict(raw=raw_p, res=res_p, sibs=sibs))
        y['ok'] += 1
    return dict(table), dict(y)


def gap(table, key, idx):
    names = sorted(table)
    if not names:
        return None
    tf = {n: np.array([r[key] for r in table[n]]) for n in names}
    ts = {n: np.array([x[idx] for r in table[n] for x in r['sibs']]) for n in names}
    rng = np.random.default_rng(SEED)
    reps = []
    for _ in range(BOOT):
        pick = rng.choice(names, size=len(names), replace=True)
        f = np.concatenate([tf[n] for n in pick])
        s = np.concatenate([ts[n] for n in pick])
        reps.append(f.mean() - s.mean())
    reps = np.array(reps)
    f = np.concatenate(list(tf.values()))
    s = np.concatenate(list(ts.values()))
    return dict(point=float(f.mean() - s.mean()), lo=float(np.percentile(reps, 2.5)),
                hi=float(np.percentile(reps, 97.5)), n_failed=int(f.size), n_sib=int(s.size),
                fail_mean=float(f.mean()), sib_mean=float(s.mean()))


def paired_delta(table):
    """Theorem-clustered bootstrap of (residual gap - raw gap), paired on the same rows."""
    per = {}
    for n, rows in table.items():
        raw = np.mean([r['raw'] for r in rows]) - np.mean([x[0] for r in rows for x in r['sibs']])
        res = np.mean([r['res'] for r in rows]) - np.mean([x[1] for r in rows for x in r['sibs']])
        per[n] = res - raw
    names = sorted(per)
    if not names:
        return None
    v = np.array([per[n] for n in names])
    rng = np.random.default_rng(SEED)
    reps = [np.mean(rng.choice(v, size=len(v), replace=True)) for _ in range(BOOT)]
    return dict(point=float(v.mean()), lo=float(np.percentile(reps, 2.5)),
                hi=float(np.percentile(reps, 97.5)), theorems=len(names))


def tactic_tokens(g, tb):
    """[(raw line index, token index)] first non-whitespace token of each non-empty raw line."""
    rb = E.raw_block(g['text'])
    if rb is None:
        return None
    start, raw = rb
    pieces = [tb.get(t) for t in g['token_ids']]
    if any(p is None for p in pieces) or len(pieces) != int(g['output_tokens']):
        return None
    ends = np.cumsum([len(p) for p in pieces])
    out, off = [], 0
    for i, ln in enumerate(raw.split('\n')):
        if ln.strip():
            b0 = len(g['text'][:start + off].encode())
            k = int(np.searchsorted(ends, b0, side='right'))
            while k < len(pieces) and not pieces[k].strip():
                k += 1
            if k < len(pieces):
                out.append((i, k))
        off += len(ln) + 1
    return out


def body_start_line(raw):
    for i, ln in enumerate(raw.split('\n')):
        if ln.rstrip().endswith('by'):
            return i
    return None


def code_line_map(code, raw):
    cl = [E.norm(x) for x in code.split('\n')]
    rl = [E.norm(x) for x in raw.split('\n')]
    amap = {}
    for a, b, m in difflib.SequenceMatcher(a=cl, b=rl, autojunk=False).get_matching_blocks():
        for k in range(m):
            amap[a + k] = b + k
    return amap


def first_error_raw_line(code, raw, messages):
    """0-based raw-block line of the first printed body error, or None (the corrected rule).

    The withdrawn earliest-position rule read the `unsolved goals` summary pinned at a
    nested declaration's `:= by` as the first error; the first printed header is the
    specific error inside the body (379)."""
    eline = E.first_error_line(code, messages)
    if eline is None:
        return None
    return code_line_map(code, raw).get(eline - 1)


def first_error_rows(bank_name, tb):
    """Per failed attempt: (theorem, first-error token, all body tactic tokens twice).

    Only development banks are read with this: it is a new statistic, and 359's sealed
    read is already spent."""
    cfg = E.BANKS[bank_name]
    run, split = Path(cfg['run']), cfg['split']
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict, gens = {}, {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            gens[(p.stem, str(g['sample']))] = g
    rows = []
    for (name, s), g in gens.items():
        v = verdict.get((name, s))
        if v is None or g['finish_reason'] != 'stop' or v.get('passed'):
            continue
        msgs = v.get('messages') or ''
        if len(msgs) >= 3990:
            continue
        code, _ = full_code(names[name]['lean4_code'], g['text'])
        if code is None or v.get('code_sha256') != E.sha_text(code):
            continue
        elines = {int(a) for a, _ in ERR.findall(msgs)}
        if not elines:
            continue
        tt = tactic_tokens(g, tb)
        rb = E.raw_block(g['text'])
        if not tt or rb is None:
            continue
        raw = rb[1]
        bl = body_start_line(raw)
        if bl is None:
            continue
        body = [(i, k) for (i, k) in tt if i > bl]
        if len(body) < 10:
            continue
        amap = code_line_map(code, raw)
        err_raw = {amap.get(ln - 1) for ln in elines if amap.get(ln - 1) is not None}
        if not err_raw:
            continue
        first = first_error_raw_line(code, raw, msgs)
        if first is None:
            continue
        try:
            lp = np.asarray(E.load_arrays(cfg['features'], name, s)['logprob'], float)
        except FileNotFoundError:
            continue
        if len(lp) != len(g['token_ids']):
            continue
        rows.append(dict(name=name, body=body, err_raw=err_raw, first=first,
                         token_ids=list(g['token_ids']), logprob=lp))
    return rows


def win_rates(rows):
    """Pair-weighted win rate of the first-error tactic token against same-token non-error
    line starts (matched) and all non-error line starts (unmatched)."""
    unmatched = matched = 0
    n_un = n_ma = 0
    per = []
    for r in rows:
        ids = r['token_ids']
        lp = r['logprob']
        body = [(i, k) for (i, k) in r['body'] if k < len(lp)]
        tgt = [(i, k) for (i, k) in body if i == r['first']]
        if not tgt:
            continue
        ti, tk = tgt[0]
        win_u = pair_u = win_m = pair_m = 0
        for (i, k) in body:
            if i in r['err_raw']:
                continue
            win = 1.0 if lp[tk] < lp[k] else 0.0
            pair_u += 1
            win_u += win
            if ids[k] == ids[tk]:
                pair_m += 1
                win_m += win
        unmatched += win_u
        n_un += pair_u
        matched += win_m
        n_ma += pair_m
        per.append((r['name'], win_u, pair_u, win_m, pair_m))
    return dict(unmatched=float(unmatched / n_un) if n_un else None, pairs_unmatched=n_un,
                matched=float(matched / n_ma) if n_ma else None, pairs_matched=n_ma,
                attempts=len(per), _per=per)


def boot_matched(per, boot=BOOT, seed=SEED):
    by = collections.defaultdict(lambda: [0, 0])
    for name, _wu, _pu, wm, pm in per:
        by[name][0] += wm
        by[name][1] += pm
    names = sorted(by)
    if not names:
        return None
    rng = np.random.default_rng(seed)
    reps = []
    for _ in range(boot):
        pick = rng.choice(names, size=len(names), replace=True)
        w = sum(by[n][0] for n in pick)
        p = sum(by[n][1] for n in pick)
        if p:
            reps.append(w / p)
    reps = np.array(reps)
    w = sum(by[n][0] for n in names)
    p = sum(by[n][1] for n in names)
    return dict(point=float(w / p), lo=float(np.percentile(reps, 2.5)),
                hi=float(np.percentile(reps, 97.5)), theorems=len(names))


def dev_banks(names):
    """The secondary is a new statistic; 359's sealed read is spent. Refuse sealed names in code."""
    bad = [b for b in names if b not in DEV_BANKS]
    if bad:
        raise SystemExit('secondary reads development banks only; refusing %s' % ', '.join(bad))
    return names


def secondary(args):
    out = {'definition': 'first-error line tactic token vs the attempt\'s non-error line starts; '
                         'matched on the same token id; win rate 0.5 is chance; development banks only',
           'banks': {}}
    for b in dev_banks(args.banks.split(',')):
        tb = token_bytes(TOKENIZERS['deepseek' if b.startswith('deepseek') else 'goedel'])
        rows = first_error_rows(b, tb)
        wr = win_rates(rows)
        per = wr.pop('_per')
        out['banks'][b] = dict(yield_=dict(attempts=len(rows)), unmatched=wr,
                               matched_boot=boot_matched(per))
    Path(args.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out, indent=1, sort_keys=True))


def analyse(args):
    frozen = json.loads(FROZEN_359.read_text())
    banks = args.banks.split(',')
    out = {'definition': DEFINITION, 'control': 'token-normalized residual, labels never used in mu',
           'plan': str(PLAN.relative_to(HERE.parents[1])), 'plan_sha': E.sha_file(PLAN) if PLAN.is_file() else None,
           'source_359': str(FROZEN_359.relative_to(HERE.parents[1])), 'banks': {}}
    pooled_tab = {}
    for b in banks:
        mu, info = token_means(b)
        table, y = collect(b, mu)
        raw, res = gap(table, 'raw', 0), gap(table, 'res', 1)
        want = frozen['banks'][b]['gaps']['logprob']['point']
        out['banks'][b] = dict(mu=info, yield_stats=dict(y), theorems=len(table), raw=raw, res=res,
                               delta=paired_delta(table),
                               reproduces_359=dict(frozen=want, recomputed=raw['point'],
                                                   ok=bool(abs(want - raw['point']) < 5e-4)))
        for n, rows in table.items():
            pooled_tab[b + '/' + n] = rows
    out['pooled'] = dict(raw=gap(pooled_tab, 'raw', 0), res=gap(pooled_tab, 'res', 1),
                         delta=paired_delta(pooled_tab))
    out['all_reproduce_359'] = all(v['reproduces_359']['ok'] for v in out['banks'].values())
    if not out['all_reproduce_359']:
        raise SystemExit('raw gaps do not reproduce 359; refusing to write the control read')
    Path(args.out).write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print(json.dumps(out, indent=1, sort_keys=True))


def self_test(args=None):
    mu = {1: -1.0, 2: -2.0, 3: -0.5}
    arr = np.array([-1.2, -2.1, -0.6, -1.8, -2.4, -0.4])
    ids = np.array([1, 2, 3, 1, 2, 3])
    assert np.allclose(residual(arr, ids, mu), [-0.2, -0.1, -0.1, -0.8, -0.4, 0.1])
    # a window that is low only because its token type is rare: the raw dip is gone after
    # subtracting that type's bank mean, while a genuine dip in a common token survives
    rng = np.random.default_rng(7)
    n = 600
    base = -1.0 + rng.normal(0, 0.2, n)
    rare = base.copy()
    rare[295:305] = -4.0
    ids2 = np.ones(n, dtype=int)
    ids2[295:305] = 2
    mu2 = {1: -1.0, 2: -4.0}
    assert E.near_percentile(rare, 0.5, 'lower') > 0.9
    res = residual(rare, ids2, mu2)
    assert abs(res[300] - np.median(res)) < 0.5
    genuine = base.copy()
    genuine[295:305] = -3.5
    assert E.near_percentile(residual(genuine, np.ones(n, dtype=int), {1: -1.0}), 0.5, 'lower') > 0.9
    # the theorem-clustered bootstrap must resample the sibling side too: identical failures
    # with theorem-varying sibling means must give a non-zero-width interval (a fixed-sibling
    # bootstrap collapses it to a point)
    tab = {'t%d' % i: [dict(raw=0.6, res=0.6, sibs=[(0.5 + 0.1 * i, 0.5 + 0.1 * i)])]
           for i in range(4)}
    g = gap(tab, 'raw', 0)
    assert abs(g['point'] + 0.05) < 1e-12
    assert g['hi'] - g['lo'] > 0.01
    # the secondary's first error is the first printed body header, not the smallest position
    code = ('theorem t : True := by\n  have h : (1 : Nat) = 2 := by\n'
            '    norm_num\n  trivial\n')
    msg = ('Candidate.lean:3:5: error: unknown tactic\n'
           'Candidate.lean:2:28: error: unsolved goals\n')
    assert first_error_raw_line(code, code, msg) == 2
    # the secondary reads development banks only, enforced rather than documented
    assert dev_banks(['goedel-minif2f']) == ['goedel-minif2f']
    try:
        dev_banks(['goedel-minif2f-test'])
    except SystemExit:
        pass
    else:
        raise AssertionError('a sealed bank name was accepted by secondary')


def main():
    ap = argparse.ArgumentParser(prog='trace_token_control', description=__doc__)
    sub = ap.add_subparsers(dest='phase', required=True)
    p = sub.add_parser('analyse'); p.add_argument('--banks', required=True)
    p.add_argument('--out', required=True); p.set_defaults(f=analyse)
    p = sub.add_parser('secondary'); p.add_argument('--banks', required=True)
    p.add_argument('--out', required=True); p.set_defaults(f=secondary)
    sub.add_parser('self-test').set_defaults(f=self_test)
    args = ap.parse_args()
    args.f(args)


if __name__ == '__main__':
    main()
