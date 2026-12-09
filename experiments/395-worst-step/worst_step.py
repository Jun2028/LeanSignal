#!/usr/bin/env python3
"""395: oracle-free worst-step aggregates and internal-plus-pool selection.

Whole-attempt worst-line log-probability (min/p10 of per-line means over the
full saved per-token arrays and the rebuilt line grid), the end-state hidden
norm, proof length, body confidence and 5-gram pool agreement (`text5`) are
ranked within theorem on miniF2F valid (fit) and sealed test (one frozen read);
a rank-percentile combination is fitted on valid only (end-norm sign plus a
5-feature simplex search over m=1 solved counts) and evaluated once on sealed.
Hidden-state/attention window extrema, whose saved windows are placed by Lean's
error line, are reported separately as window-conditional diagnostics and never
enter the score. A sidecar computes the token-surprise vs hidden-state-shift
partial correlations controlling for line and prefix length on the frozen 386
pairs (the 389 gap).

Commands (from the repository root):
  self-test
  fit --out freeze.json
  evaluate --freeze freeze.json --out analysis.json

CPU only; reads saved generations, verdicts and feature arrays. No GPU, Lean,
generation or model call.
"""
import argparse
import collections
import csv
import hashlib
import itertools
import json
import pathlib
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from leansignal.analysis.body_confidence import BANKS, body_span, sha_file
from leansignal.analysis.failure_class_gap import class_of_printed
from leansignal.analysis.failure_map import line_records, pairs_digest
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.analysis.lemma_extract import theorem_header_end
from leansignal.harness.rollouts import full_code, read_jsonl

HERE = pathlib.Path(__file__).resolve().parent
PLAN = HERE / 'PLAN.md'
VALID = ('goedel-minif2f', 'deepseek-minif2f')
SEALED = ('goedel-minif2f-test', 'deepseek-minif2f-test')
PROOFNET = ('goedel-proofnet', 'proofnet-test')
ALL_BANKS = VALID + SEALED + PROOFNET
BOOT, SEED = 2000, 395
FEATS = ('text5', 'length', 'confidence_body', 'worst_min', 'worst_p10', 'end_norm')
PAIRS = pathlib.Path('work/leansignal-386/data-printed/pairs.json')
TABLE = pathlib.Path('work/leansignal-386-printed/table.csv')
MAP_DIGEST = '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18'
ATTN = pathlib.Path('work/leansignal-386b-attention/features-printed')


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def shingles(code):
    end = theorem_header_end(code)
    w = (code[end:] if end is not None else code).split()
    return {tuple(w[i:i + 5]) for i in range(max(0, len(w) - 4))}


def line_means(lp, grid):
    """Per-line mean log-probability over the rebuilt line grid."""
    out = []
    for rec in grid or []:
        out.append(float(np.mean(lp[rec[2]:rec[3]])))
    return out


def attempt_rows(bank):
    """Loaded attempts with all oracle-free features (body_confidence loader)."""
    run_s, feat_s, split, fam = BANKS[bank]
    run, feat = pathlib.Path(run_s), pathlib.Path(feat_s)
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict = {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    tb = token_bytes(TOKENIZERS[fam])
    rows, skip = collections.defaultdict(list), collections.Counter()
    for gen_path in sorted((run / 'gen' / split).glob('*.jsonl')):
        name = gen_path.stem
        if theorems[name]['split'] != split:
            raise SystemExit('refusing a non-%s theorem: %s' % (split, name))
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            if g['finish_reason'] != 'stop':
                skip['not_stop'] += 1
                continue
            v = verdict.get((name, s))
            if v is None:
                skip['no_verdict'] += 1
                continue
            code, _ = full_code(theorems[name]['lean4_code'], g['text'])
            if code is None:
                skip['no_code'] += 1
                continue
            if v.get('code_sha256') and v['code_sha256'] != sha_text(code):
                skip['hash'] += 1
                continue
            fp = feat / ('%s.%s.npz' % (name, s))
            if not fp.exists():
                skip['no_feat'] += 1
                continue
            z = np.load(fp)
            lp = np.asarray(z['logprob'], dtype=float)
            ids = list(g['token_ids'])
            if len(lp) != int(g['output_tokens']) or len(lp) != len(ids):
                skip['mismatch'] += 1
                continue
            span = body_span(g['text'], ids, tb)
            if span is None:
                skip['no_align'] += 1
                continue
            t0, t1 = span
            if t1 - t0 < 20:
                skip['short_body'] += 1
                continue
            grid = line_records(g, tb)
            if grid is None:
                skip['no_grid'] += 1
                continue
            means = line_means(lp, grid)
            pos = [str(x) for x in z['positions']]
            hid = np.asarray(z['hidden'], dtype=np.float64)
            end_norm = float(np.linalg.norm(hid[pos.index('end'), -1]))
            rows[name].append(dict(
                sample=s, passed=v.get('passed') is True, code=code,
                body_tokens=float(t1 - t0),
                confidence_body=float(np.mean(lp[t0:t1])),
                worst_min=float(np.min(means)) if means else float(np.mean(lp[t0:t1])),
                worst_p10=float(np.percentile(means, 10)) if means else float(np.mean(lp[t0:t1])),
                n_lines=len(means), end_norm=end_norm))
    table = {}
    for name, rs in rows.items():
        if not (0 < sum(r['passed'] for r in rs) < len(rs)):
            continue
        sets = [shingles(r['code']) for r in rs]
        for i, r in enumerate(rs):
            peers = [sets[j] for j in range(len(rs)) if j != i]
            r['text5'] = (sum(len(sets[i] & q) / len(sets[i] | q) if sets[i] | q else 0.0
                              for q in peers) / len(peers)) if peers else 0.0
            for k in FEATS:
                r.setdefault(k, None)
        table[name] = [dict(r) for r in rs]
    return table, dict(skip)


def oriented(rows, end_sign):
    """{theorem: [attempt dicts with oriented scores]} (higher = more pass-like)."""
    out = {}
    for name, rs in rows.items():
        out[name] = [dict(r, s_text5=r['text5'], s_length=-r['body_tokens'],
                          s_confidence_body=r['confidence_body'], s_worst_min=r['worst_min'],
                          s_worst_p10=r['worst_p10'], s_end=end_sign * r['end_norm'])
                     for r in rs]
    return out


def pair_counts(table, key):
    """Within-theorem pass/fail concordance counts (C, P) per theorem."""
    out = {}
    for name, rs in table.items():
        pos = [r[key] for r in rs if r['passed']]
        neg = [r[key] for r in rs if not r['passed']]
        c = sum((1.0 if a > b else 0.5 if a == b else 0.0) for a in pos for b in neg)
        out[name] = (c, float(len(pos) * len(neg)))
    return out


def _weights(n, rng, boot):
    return rng.multinomial(n, np.full(n, 1.0 / n), size=boot).astype(float)


def _interval(reps):
    return [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))]


def auroc(table, key, boot=BOOT, seed=SEED):
    t = pair_counts(table, key)
    names = sorted(t)
    c = np.array([t[n][0] for n in names])
    p = np.array([t[n][1] for n in names])
    rng = np.random.default_rng(seed)
    w = _weights(len(names), rng, boot)
    reps = ((w @ c) / (w @ p)).tolist()
    return dict(point=float(c.sum() / p.sum()), ci95=_interval(reps),
                pairs=int(p.sum()), theorems=len(names))


def policy_solved(table, key):
    """m=1 keep-max (first max in loaded order); returns (solved, expected)."""
    solved, expected = 0.0, 0.0
    for name, rs in table.items():
        best = max(range(len(rs)), key=lambda i: rs[i][key])
        solved += 1.0 if rs[best]['passed'] else 0.0
        expected += sum(r['passed'] for r in rs) / len(rs)
    return solved, expected


def policy_gain(table, key, boot=BOOT, seed=SEED):
    names = sorted(table)
    diffs = []
    for n in names:
        rs = table[n]
        best = max(range(len(rs)), key=lambda i: rs[i][key])
        diffs.append((1.0 if rs[best]['passed'] else 0.0) - sum(r['passed'] for r in rs) / len(rs))
    diffs = np.array(diffs)
    rng = np.random.default_rng(seed)
    w = _weights(len(names), rng, boot)
    reps = (w @ diffs) / len(names)
    solved, expected = policy_solved(table, key)
    return dict(point=float(diffs.mean()), ci95=_interval(reps),
                solved=solved, expected=round(expected, 3), theorems=len(names))


def paired_gain(table, key, base, boot=BOOT, seed=SEED):
    """Per-theorem m=1 certified difference (key minus base)."""
    names = sorted(table)
    diffs = []
    for n in names:
        rs = table[n]
        ka = max(range(len(rs)), key=lambda i: rs[i][key])
        kb = max(range(len(rs)), key=lambda i: rs[i][base])
        diffs.append((1.0 if rs[ka]['passed'] else 0.0) - (1.0 if rs[kb]['passed'] else 0.0))
    diffs = np.array(diffs)
    rng = np.random.default_rng(seed)
    w = _weights(len(names), rng, boot)
    reps = (w @ diffs) / len(names)
    return dict(point=float(diffs.mean()), ci95=_interval(reps), theorems=len(names))


def rank_pct(rs, key):
    """Within-theorem rank percentile (label-free; ties share a rank)."""
    vals = [r[key] for r in rs]
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks, i = [0.0] * len(vals), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        mid = (i + j) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = mid
        i = j + 1
    n = len(vals)
    return [r / (n - 1) if n > 1 else 0.5 for r in ranks]


def combined_table(table, weights):
    """Attach the rank-percentile combination as score `s_comb` per attempt."""
    keys = ['s_text5', 's_length', 's_confidence_body', 's_worst_p10', 's_end']
    out = {}
    for name, rs in table.items():
        comp = [rank_pct(rs, k) for k in keys]
        nr = [dict(r) for r in rs]
        for i, r in enumerate(nr):
            r['s_comb'] = sum(w * comp[j][i] for j, w in enumerate(weights))
        out[name] = nr
    return out


def simplex(step=0.25):
    units = int(round(1.0 / step))
    out = []
    for counts in itertools.product(range(units + 1), repeat=5):
        if sum(counts) == units:
            out.append(tuple(c / units for c in counts))
    return out


def fit_combined(tables):
    """Validity fit: end-norm sign and simplex weights maximising solved count."""
    raw = {}
    for bank, table in tables.items():
        raw[bank] = {n: [dict(r, s_end=r['end_norm']) for r in rs] for n, rs in table.items()}
    pooled = {}
    for table in raw.values():
        pooled.update(table)
    a = auroc(pooled, 's_end', boot=BOOT, seed=SEED)
    sign = 1.0 if a['point'] >= 0.5 else -1.0
    ot = {b: oriented(t, sign) for b, t in tables.items()}
    best = None
    for w in simplex():
        ct = {b: combined_table(t, w) for b, t in ot.items()}
        solved = sum(policy_solved(ct[b], 's_comb')[0] for b in ct)
        rank = (solved, -sum(1 for x in w if x > 0), w[0])
        if best is None or rank > best[0]:
            best = (rank, w)
    solved_valid = {}
    for b, t in ot.items():
        solved_valid[b] = policy_solved(combined_table(t, best[1]), 's_comb')
    return dict(end_sign=sign, end_valid_auroc=a, weights=list(best[1]),
                solved_valid=solved_valid)


def bank_block(table, freeze, seed_off=0):
    ot = oriented(table, freeze['end_sign'])
    singles = {}
    for k, s in (('text5', 's_text5'), ('length', 's_length'),
                 ('confidence_body', 's_confidence_body'), ('worst_min', 's_worst_min'),
                 ('worst_p10', 's_worst_p10'), ('end_norm', 's_end')):
        singles[k] = dict(auroc=auroc(ot, s, seed=SEED + seed_off),
                          policy=policy_gain(ot, s, seed=SEED + seed_off))
    ct = combined_table(ot, tuple(freeze['weights']))
    combined = dict(auroc=auroc(ct, 's_comb', seed=SEED + seed_off),
                    policy=policy_gain(ct, 's_comb', seed=SEED + seed_off),
                    gain_over_text5=paired_gain(ct, 's_comb', 's_text5', seed=SEED + seed_off))
    verdict = 'CONFIRMED' if combined['gain_over_text5']['ci95'][0] > 0 else 'NOT CONFIRMED'
    return dict(mixed=len(table), attempts=sum(len(r) for r in table.values()),
                singles=singles, combined=combined, verdict=None)


def load_pairs():
    spec = json.loads(PAIRS.read_text())
    if spec.get('pairs_sha256') != MAP_DIGEST or pairs_digest(spec) != MAP_DIGEST:
        raise SystemExit('pairs digest is not the corrected 386 map')
    return spec


def load_classes(spec):
    out = {}
    from leansignal.analysis.error_localisation import BANKS as FM_BANKS
    for bank, v in spec['banks'].items():
        cfg = FM_BANKS[bank]
        run = pathlib.Path(cfg['run'])
        msgs = {}
        for p in sorted((run / 'verify' / cfg['split']).glob('*.jsonl')):
            for r in read_jsonl(p):
                msgs[(p.stem, str(r['sample']))] = r.get('messages') or ''
        for f in v['failures']:
            out[(bank, f['name'], str(f['sample']))] = class_of_printed(
                msgs.get((f['name'], str(f['sample'])), ''))
    return out


def load_map_cells():
    """Line means, boundary shifts and failure covariates from the joined table."""
    acc, shifts, cov = collections.defaultdict(list), collections.defaultdict(dict), {}
    with TABLE.open() as fh:
        for row in csv.DictReader(fh):
            if row['region'] == 'line':
                key = (row['bank'], row['theorem'], row['sample'], row['pair_sample'],
                       row['role'], row['target_line'])
                acc[key].append(float(row['logprob']))
                if row['role'] == 'failure':
                    cov[key] = (int(row['line_tokens']), int(row['target_token']) + 1)
            elif row['region'] == 'line_boundary' and row['hs_shift_l4']:
                key = (row['bank'], row['theorem'], row['sample'], row['pair_sample'],
                       row['role'], row['target_line'])
                shifts[key][int(row['line_index'])] = float(row['hs_shift_l4'])
    means = {k: sum(v) / len(v) for k, v in acc.items()}
    return means, shifts, cov


def spike(shifts):
    if not all(k in shifts for k in (-2, -1, 0, 1)):
        return None
    return float(np.log(shifts[1]) - np.mean([np.log(shifts[0]), np.log(shifts[-1]),
                                              np.log(shifts[-2])]))


def pair_rows(spec, classes, means, shifts, cov):
    rows = []
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            fs = str(f['sample'])
            kf = (bank, f['name'], fs, fs, 'failure', str(f['line']))
            if kf not in means:
                continue
            for sib in f['sibs']:
                ps = str(sib['sample'])
                ks = (bank, f['name'], ps, fs, 'sibling', str(sib['line']))
                if ks not in means:
                    continue
                sf, ss = spike(shifts.get(kf, {})), spike(shifts.get(ks, {}))
                rows.append(dict(bank=bank, theorem=f['name'], cls=classes.get((bank, f['name'], fs), 'other'),
                                 delta=means[kf] - means[ks],
                                 D=None if sf is None or ss is None else sf - ss,
                                 line_tokens=cov.get(kf, (None, None))[0],
                                 prefix_tokens=cov.get(kf, (None, None))[1]))
    return rows


def _residual(y, x):
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    return y - x @ coef


def partial_corr(sel):
    d = np.array([r['delta'] for r in sel], dtype=float)
    dd = np.array([r['D'] for r in sel], dtype=float)
    x = np.column_stack([np.ones(len(sel)),
                         np.array([r['line_tokens'] for r in sel], dtype=float),
                         np.array([r['prefix_tokens'] for r in sel], dtype=float)])
    rd, rdd = _residual(d, x), _residual(dd, x)
    return float(np.corrcoef(rd, rdd)[0, 1])


def partial_block(rows, cls):
    out = {}
    for bank in sorted({r['bank'] for r in rows}):
        sel = [r for r in rows if r['bank'] == bank and (cls is None or r['cls'] == cls)
               and r['D'] is not None and r['line_tokens'] is not None]
        if len(sel) < 5:
            continue
        d = np.array([r['delta'] for r in sel], dtype=float)
        dd = np.array([r['D'] for r in sel], dtype=float)
        raw = float(np.corrcoef(d, dd)[0, 1])
        pc = partial_corr(sel)
        theorems = sorted({r['theorem'] for r in sel})
        idx = collections.defaultdict(list)
        for i, r in enumerate(sel):
            idx[r['theorem']].append(i)
        rng = np.random.default_rng(SEED)
        reps = []
        for _ in range(BOOT):
            pick = rng.choice(len(theorems), len(theorems), replace=True)
            ii = [i for j in pick for i in idx[theorems[j]]]
            sub = [sel[i] for i in ii]
            try:
                reps.append(partial_corr(sub))
            except Exception:
                reps.append(0.0)
        out[bank] = dict(n=len(sel), raw_r=raw, partial_r=pc, partial_ci95=_interval(reps))
    return out


def window_diagnostics(spec, means, shifts):
    """Max shift / preamble mass inside the saved windows (non-deployable)."""
    # role maxima from full shift dicts (max over the window boundaries)
    hs_max = collections.defaultdict(dict)
    for (bank, th, s, ps, role, line), sh in shifts.items():
        if sh:
            k = (bank, th, s, role)
            hs_max[k][role] = max(hs_max.get(k, {}).get(role, -1.0), max(sh.values()))
    # attention maxima per unique attempt
    attn = {}
    for fam in ('goedel', 'deepseek'):
        for p in sorted((ATTN / fam).glob('*.npz')):
            z = np.load(p)
            mass = np.asarray(z['mass'], dtype=np.float64)
            attn[(fam, p.name)] = float(mass[:, -1].mean(axis=1)[:, 0].max())
    out = {}
    for bank, v in spec['banks'].items():
        fam = 'deepseek' if bank.startswith('deepseek') else 'goedel'
        fvals, svals = [], []
        for f in v['failures']:
            th, fs = f['name'], str(f['sample'])
            fvals.append(hs_max.get((bank, th, fs, 'failure'), {}).get('failure'))
            for sib in f['sibs']:
                svals.append(hs_max.get((bank, th, str(sib['sample']), 'sibling'), {}).get('sibling'))
        out[bank] = dict(n_fail_hs=sum(x is not None for x in fvals),
                         n_sib_hs=sum(x is not None for x in svals))
        a = np.array([x for x in fvals if x is not None], dtype=float)
        b = np.array([x for x in svals if x is not None], dtype=float)
        if len(a) and len(b):
            c = sum((1.0 if x > y else 0.5 if x == y else 0.0) for x in a for y in b)
            out[bank]['hs_window_auroc'] = float(c / (len(a) * len(b)))
            out[bank]['hs_window_median_fail'] = float(np.median(a))
            out[bank]['hs_window_median_sib'] = float(np.median(b))
        af, asp = [], []
        for f in v['failures']:
            af.append(attn.get((fam, '%s.%s.%s.npz' % (bank, f['name'], f['sample']))))
            for sib in f['sibs']:
                asp.append(attn.get((fam, '%s.%s.%s.npz' % (bank, f['name'], sib['sample']))))
        a2 = np.array([x for x in af if x is not None], dtype=float)
        b2 = np.array([x for x in asp if x is not None], dtype=float)
        if len(a2) and len(b2):
            c = sum((1.0 if x > y else 0.5 if x == y else 0.0) for x in a2 for y in b2)
            out[bank]['attn_window_auroc'] = float(c / (len(a2) * len(b2)))
            out[bank]['attn_window_median_fail'] = float(np.median(a2))
            out[bank]['attn_window_median_sib'] = float(np.median(b2))
    return out


def run_digest(bank):
    run_s, _, split, _ = BANKS[bank]
    run = pathlib.Path(run_s)
    files = [run / 'bank.json'] + sorted((run / 'verify' / split).glob('*.jsonl')) \
        + sorted((run / 'gen' / split).glob('*.jsonl'))
    h = hashlib.sha256()
    for p in files:
        h.update(p.name.encode() + b'\0' + sha_file(p).encode())
    return dict(files=len(files), digest=h.hexdigest())


def cmd_fit(out):
    tables, skips = {}, {}
    for b in VALID:
        tables[b], skips[b] = attempt_rows(b)
        print('%s: %d mixed theorems, %d attempts' % (b, len(tables[b]),
              sum(len(r) for r in tables[b].values())), flush=True)
    fit = fit_combined(tables)
    doc = dict(module='experiments/395-worst-step/worst_step.py', module_sha=sha_file(__file__),
               plan='experiments/395-worst-step/PLAN.md', plan_sha=sha_file(PLAN),
               feature_order=['text5', 'length', 'confidence_body', 'worst_p10', 'end_norm'],
               weights=fit['weights'], end_sign=fit['end_sign'],
               end_valid_auroc=fit['end_valid_auroc'],
               counts={b: dict(mixed=len(tables[b]),
                               attempts=sum(len(r) for r in tables[b].values()),
                               skip=skips[b], run_digest=run_digest(b)) for b in VALID},
               solved_valid=fit['solved_valid'])
    pathlib.Path(out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps({k: doc[k] for k in ('weights', 'end_sign', 'end_valid_auroc', 'solved_valid')}, indent=2))
    return 0


def cmd_evaluate(freeze_path, out):
    doc = json.loads(pathlib.Path(freeze_path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    freeze = dict(weights=tuple(doc['weights']), end_sign=doc['end_sign'])
    tables = {}
    for b in ALL_BANKS:
        tables[b], _ = attempt_rows(b)
        print('%s: %d mixed theorems' % (b, len(tables[b])), flush=True)
    # loader stop-checks (sealed reproduced before any sealed number is trusted)
    if len(tables['goedel-minif2f-test']) != 121 or len(tables['deepseek-minif2f-test']) != 94:
        raise SystemExit('stop: sealed mixed counts moved')
    for b, ref in (('goedel-minif2f-test', 0.623), ('deepseek-minif2f-test', 0.669)):
        a = auroc(oriented(tables[b], freeze['end_sign']), 's_text5', boot=50, seed=1)
        if abs(a['point'] - ref) > 0.01:
            raise SystemExit('stop: sealed text5 AUROC moved on %s (%s vs %s)' % (b, a['point'], ref))
    blocks = {}
    for i, b in enumerate(ALL_BANKS):
        blk = bank_block(tables[b], freeze, seed_off=i * 10)
        if b in SEALED:
            blk['verdict'] = 'CONFIRMED' if blk['combined']['gain_over_text5']['ci95'][0] > 0 else 'NOT CONFIRMED'
        blocks[b] = blk
    spec = load_pairs()
    classes = load_classes(spec)
    means, shifts, cov = load_map_cells()
    rows = pair_rows(spec, classes, means, shifts, cov)
    partial = dict(tactic_failed=partial_block(rows, 'tactic-failed'),
                   all_class=partial_block(rows, None))
    cases = json.loads((HERE.parent / '389-rejection-cases' / 'cases.json').read_text())
    for bank, cell in cases['distribution_refused'].items():
        ref = cell['overlap']['corr'] if cell.get('overlap') else None
        got = partial['tactic_failed'].get(bank, {}).get('raw_r')
        if ref is not None and got is not None and abs(ref - got) > 0.02:
            raise SystemExit('stop: sidecar raw r moved on %s (%s vs %s)' % (bank, got, ref))
    result = dict(definition='worst_min/worst_p10 = min/p10 over rebuilt-line-grid per-line '
                             'mean logprob; end_norm = deepest-layer end-state L2 norm; '
                             'combined = rank-percentile weighted mean, weights and end sign '
                             'fitted on miniF2F valid (freeze.json), evaluated once on sealed '
                             'test; window extrema are placed by Lean error line and excluded.',
                  fit=dict(weights=doc['weights'], end_sign=doc['end_sign'],
                           end_valid_auroc=doc['end_valid_auroc'], solved_valid=doc['solved_valid']),
                  banks=blocks,
                  window_diagnostics=window_diagnostics(spec, means, shifts),
                  partial=partial)
    pathlib.Path(out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({b: blocks[b].get('verdict', 'descriptive') for b in blocks}, indent=2))
    return 0


def self_test():
    # line means over a synthetic grid
    lp = np.array([-1.0, -3.0, -0.5, -0.5, -2.0])
    grid = [(1, 0, 0, 2, 'a'), (2, 2, 2, 4, 'b'), (3, 4, 4, 5, 'c')]
    m = line_means(lp, grid)
    assert abs(m[0] - -2.0) < 1e-12 and abs(m[1] - -0.5) < 1e-12 and abs(m[2] - -2.0) < 1e-12
    assert len(simplex()) == 70 and sum(simplex()[0]) == 1.0
    # auroc / policy on a known table
    t = {'t1': [dict(passed=True, s_x=0.9), dict(passed=False, s_x=0.1)],
         't2': [dict(passed=True, s_x=0.1), dict(passed=False, s_x=0.9)]}
    a = auroc(t, 's_x', boot=20, seed=1)
    assert a['point'] == 0.5 and a['pairs'] == 2
    g = policy_gain(t, 's_x', boot=20, seed=1)
    assert g['solved'] == 1.0 and g['expected'] == 1.0
    # partial correlation removes a linear confounder
    rng = np.random.default_rng(0)
    c = rng.normal(size=200)
    d = c + rng.normal(size=200) * 0.1
    dd = 2 * c + rng.normal(size=200) * 0.1
    sel = [dict(delta=float(d[i]), D=float(dd[i]), line_tokens=float(c[i]),
                prefix_tokens=float(rng.normal())) for i in range(200)]
    assert abs(partial_corr(sel)) < 0.25, partial_corr(sel)
    # rank percentiles: ties share a rank, range is [0,1]
    r = rank_pct([dict(s_x=v) for v in (0.0, 1.0, 1.0, 2.0)], 's_x')
    assert r == [0.0, 0.5, 0.5, 1.0]
    print('worst_step self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('self-test')
    q = sub.add_parser('fit'); q.add_argument('--out', required=True)
    q = sub.add_parser('evaluate'); q.add_argument('--freeze', required=True); q.add_argument('--out', required=True)
    args = p.parse_args()
    if args.cmd == 'self-test':
        self_test()
        return 0
    if args.cmd == 'fit':
        return cmd_fit(args.out)
    return cmd_evaluate(args.freeze, args.out)


if __name__ == '__main__':
    sys.exit(main())
