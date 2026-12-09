#!/usr/bin/env python3
"""386: a descriptive map of the token-level signals around Lean's failure.

This is the CPU half of the 2026-11-26 direction (item 1). It aligns the
attempts saved for 359/365 on the line Lean rejects: the failing attempt's first error line and,
for the same theorem's passing attempts, a plant at the same relative position. Every token-level
signal already saved (`logprob`, `entropy`, `top20_mean_logprob`, `mass_above`) is read at the 20
tokens before the line, on the line, and the 20 tokens after it, and the hidden-state shift from
the new one-pass prefill is joined at line indices -2..+2. It declares no threshold, no decision
rule, no usability judgement and no AUROC; it writes one tidy per-attempt table and a compact
summary by prover/bank.

The population, alignment, signals and figure are frozen in
`experiments/386-failure-map/PLAN.md`. Commands:

  pairs      --data D                         (CPU) population and line geometry only
  freeze     --data D --out F                 (CPU) hashes plan, modules, inputs and pairs.json
  map-tokens --data D --run R --record C --freeze F   the one read of the saved token arrays
  join-state --data D --run R --record C --freeze F --state S   join the hidden-state pass
  self-test

The token arrays are `prefill-v1` outputs (see leansignal/features/prefill_features.py). The
hidden-state arrays come from leansignal/features/failure_state_shift.py. Requires Python 3.9+
and numpy; CPU only, no GPU, Lean or model call.
"""
import argparse
import collections
import csv
import difflib
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from leansignal.analysis.error_localisation import (BANKS, first_error_line, error_tokens,
                                                    raw_block, sha_text)
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.harness.rollouts import full_code, read_jsonl, write_new

BAND = 0.02                 # relative-position half band for the sibling plant
SIBS = 2                    # passing plants per failure
BEFORE = 20                 # tokens immediately before the target line
AFTER = 20                  # tokens immediately after the target line
LINE_MIN, LINE_MAX = -2, 2  # line indices around the target line
BOOT = 2000
SEED = 386
FAMS = ('logprob', 'entropy', 'top20_mean_logprob', 'mass_above')
LAYERS = {'goedel': (9, 18, 27, 36), 'deepseek': (8, 15, 23, 30)}
PROVER = {'goedel': 'Goedel-ProVer-V2-8B', 'deepseek': 'DeepSeek-ProVer-V2-7B'}
HERE = Path(__file__).resolve().parents[2]
PLAN = HERE / 'experiments' / '386-failure-map' / 'PLAN.md'
RECORD = HERE / 'experiments' / '386-failure-map'
DEFINITION = (
    'A descriptive alignment of the saved per-token signals to the line Lean rejects. For a failed '
    'attempt the target line is its first Lean error line; for a passing sibling it is the line '
    'whose boundary is nearest the failure\'s relative position target/n within +/-2%. The record '
    'reads the 20 tokens before the line, the line tokens, the 20 tokens after it, and the hidden '
    'state at line boundaries -2..+2; it reports means and 95% theorem-clustered intervals per '
    'role, and declares no threshold, decision rule or verdict.')
TOKEN_COLUMNS = ['bank', 'prover', 'split', 'theorem', 'sample', 'role', 'pair_sample',
                 'target_line', 'target_token', 'position_kind', 'region', 'offset', 'line_index',
                 'token_index', 'n_tokens', 'line_tokens', 'rel', 'pair_rel'] + list(FAMS)
STATE_COLUMNS = ['hs_shift_l%d' % i for i in range(1, 5)] + \
                ['hs_from_first_l%d' % i for i in range(1, 5)]
FIGURE_COLUMNS = ['signal', 'bank', 'prover', 'split', 'role', 'axis', 'position',
                  'n_attempts', 'n_theorems', 'mean', 'lo', 'hi']


def family_of(bank):
    return 'deepseek' if bank.startswith('deepseek') else 'goedel'


def key(name, sample):
    return '%s#%s' % (name, str(sample))


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def line_records(g, tb):
    """[(raw_line, boundary, start, end, text)] for each non-empty raw-block line after line 0.

    The boundary is the last token before the line, start/end are the half-open token span of
    the line's own bytes (a token that straddles the line end is included, the newline token
    before the line is the boundary rather than part of the line), and raw_line is the line's
    index in the raw fenced block (line 0 is the theorem statement and is not a target).
    """
    rb = raw_block(g['text'])
    if rb is None:
        return None
    start, raw = rb
    pieces = [tb.get(t) for t in g['token_ids']]
    if any(p is None for p in pieces) or len(pieces) != int(g['output_tokens']):
        return None
    ends = np.cumsum([len(p) for p in pieces])
    n = len(pieces)
    lines = raw.split('\n')
    out, off = [], 0
    for i, line in enumerate(lines):
        if i:
            c0 = start + off
            b0 = len(g['text'][:c0].encode())
            b1 = b0 + len(line.encode())
            if line.strip():
                st = int(np.searchsorted(ends, b0, side='right'))
                en = int(np.searchsorted(ends, b1 - 1, side='right')) + 1 if b1 > b0 else st
                st, en = max(0, min(st, n)), max(0, min(en, n))
                if st < en:
                    out.append((i, st - 1, st, en, line))
        off += len(line) + 1
    return out


def norm(text):
    return ' '.join(text.split())


def error_raw_line(g, code, eline):
    """Raw-block line index of the restored code's error line, or None.

    This is the line matching of 359's `error_tokens`; only the line index is reused, because
    that function's span convention includes the preceding newline token. The span itself is
    recomputed from the line's bytes in `line_records`.
    """
    rb = raw_block(g['text'])
    if rb is None:
        return None
    _, raw = rb
    code_lines = code.split('\n')
    if eline - 1 >= len(code_lines):
        return None
    raw_lines = raw.split('\n')
    cl = [norm(x) for x in code_lines]
    rl = [norm(x) for x in raw_lines]
    amap = {}
    for a, b, k in difflib.SequenceMatcher(a=cl, b=rl, autojunk=False).get_matching_blocks():
        for j in range(k):
            amap[a + j] = b + j
    return amap.get(eline - 1)


def align(g, code, tb):
    """The failure's (target token, line rank, line span) or (None, reason)."""
    eline = first_error_line(code, g.get('_messages') or '')
    if eline is None:
        return None, 'no_error_line'
    grid = line_records(g, tb)
    if grid is None:
        return None, 'no_line_grid'
    ri = error_raw_line(g, code, eline)
    index = [k for k, rec in enumerate(grid) if rec[0] == ri]
    if not index:
        return None, 'no_error_line_in_grid'
    line = index[0]
    _raw_line, target, start, end, _text = grid[line]
    n = len(g['token_ids'])
    if target < 0 or target >= n:
        return None, 'target_at_edge'
    if not (0 <= start < end <= n):
        return None, 'empty_line_span'
    return dict(target=target, line=line, rel=target / n, grid=grid), None


def load_len(features, name, sample):
    """Length of the saved logprob array, or None when the file is absent."""
    path = Path(features) / ('%s.%s.npz' % (name, sample))
    if not path.exists():
        return None
    return int(np.load(path)['logprob'].shape[0])


def bank_pairs(bank, arrays_ok):
    """Matched failures and plants for one bank; no signal value is read."""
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
    rows, y = [], collections.Counter()
    sizes, lines = {}, {}
    for (name, s), (g, code, v) in sorted(outcomes.items()):
        if v.get('passed'):
            continue
        y['failed'] += 1
        g = dict(g, _messages=v.get('messages') or '')
        got, reason = align(g, code, tb)
        if got is None:
            y[reason] += 1
            continue
        n = len(g['token_ids'])
        if arrays_ok(name, s) != n:
            y['failure_no_arrays'] += 1
            continue
        rel = got['rel']
        sibs = []
        for s2 in sorted(passed.get(name, []), key=int):
            g2 = gens.get((name, s2))
            if g2 is None or g2['finish_reason'] != 'stop':
                continue
            if arrays_ok(name, s2) != len(g2['token_ids']):
                continue
            grid2 = line_records(g2, tb)
            if not grid2:
                continue
            n2 = len(g2['token_ids'])
            j = min(range(len(grid2)), key=lambda k: abs(grid2[k][1] / n2 - rel))
            b2 = grid2[j][1]
            if abs(b2 / n2 - rel) > BAND:
                continue
            sibs.append(dict(sample=str(s2), n=n2, target=b2, line=j,
                             rel=b2 / n2, prompt_tokens=int(g2['prompt_tokens'])))
            if len(sibs) >= SIBS:
                break
        if not sibs:
            y['no_sibling'] += 1
            continue
        row = dict(name=name, sample=str(s), n=n, prompt_tokens=int(g['prompt_tokens']),
                   target=got['target'], line=got['line'], rel=rel,
                   span=[got['grid'][got['line']][2], got['grid'][got['line']][3]],
                   sibs=sibs)
        rows.append(row)
        y['ok'] += 1
        for name2, sample2, grid2, n2, ptok2 in (
                [(name, str(s), got['grid'], n, int(g['prompt_tokens']))] +
                [(name, x['sample'], line_records(gens[(name, x['sample'])], tb), x['n'],
                  x['prompt_tokens']) for x in sibs]):
            k2 = key(name2, sample2)
            if k2 not in lines:
                lines[k2] = [[int(b), int(st), int(en)] for _, b, st, en, _ in grid2]
            if k2 not in sizes:
                sizes[k2] = [int(ptok2), int(n2)]
    y['unique_samples'] = len(lines)
    return rows, dict(y), lines, sizes


def pairs_digest(spec):
    """Canonical sha256 over the pair map's content: failures, line grids and sizes only.

    The digest must be recomputed from the loaded content, never trusted from the stored
    `pairs_sha256` field: a field copied from a stale digest lets tampered pairs pass a
    freeze (verifier report)."""
    payload = {b: {'failures': v['failures'], 'lines': v['lines'], 'sizes': v['sizes']}
               for b, v in spec['banks'].items()}
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def pairs(args):
    data = Path(args.data)
    data.mkdir(parents=True, exist_ok=True)
    out = dict(definition=DEFINITION, band=BAND, sibs=SIBS, banks={})
    for bank in args.banks.split(','):
        cfg = BANKS[bank]

        def arrays_ok(name, sample, cfg=cfg):
            return load_len(cfg['features'], name, sample)

        rows, y, lines, sizes = bank_pairs(bank, arrays_ok)
        out['banks'][bank] = dict(split=cfg['split'], failures=rows, lines=lines, sizes=sizes,
                                  yield_=y)
        print('%s: %d matched failures, %d plants, %d unique attempts; %s' % (
            bank, len(rows), sum(len(r['sibs']) for r in rows), len(lines), y), flush=True)
    digest = pairs_digest(out)
    out['pairs_sha256'] = digest
    (data / 'pairs.json').write_text(json.dumps(out, sort_keys=True) + '\n')
    print('pairs', digest, (data / 'pairs.json').stat().st_size, 'bytes')


def bank_inputs(bank):
    cfg = BANKS[bank]
    run, split = Path(cfg['run']), cfg['split']
    files = sorted((run / 'gen' / split).glob('*.jsonl')) + \
        sorted((run / 'verify' / split).glob('*.jsonl')) + [run / 'bank.json']
    return files


def bank_keys(spec):
    """{bank: {name#sample}} for every failure and plant the map reads."""
    out = {}
    for bank, v in spec['banks'].items():
        keys = set()
        for f in v['failures']:
            keys.add(key(f['name'], f['sample']))
            for s in f['sibs']:
                keys.add(key(f['name'], s['sample']))
        out[bank] = keys
    return out


def feature_path(bank, k):
    name, sample = k.rsplit('#', 1)
    return Path(BANKS[bank]['features']) / ('%s.%s.npz' % (name, sample))


def freeze(args):
    spec = json.loads((Path(args.data) / 'pairs.json').read_text())
    keys = bank_keys(spec)
    banks, feats = {}, []
    for bank in spec['banks']:
        h, n = hashlib.sha256(), 0
        for p in bank_inputs(bank):
            h.update(p.name.encode() + b':' + sha_file(p).encode() + b'\n')
            n += 1
        banks[bank] = dict(files=n, digest=h.hexdigest())
        for k in sorted(keys[bank]):
            p = feature_path(bank, k)
            if not p.exists():
                raise SystemExit('missing feature file %s' % p)
            feats.append((bank, k, sha_file(p)))
    h = hashlib.sha256()
    for bank, k, digest in feats:
        h.update(('%s|%s:' % (bank, k)).encode() + digest.encode() + b'\n')
    doc = dict(
        plan='experiments/386-failure-map/PLAN.md', plan_sha=sha_file(PLAN),
        analysis_module='leansignal/analysis/failure_map.py',
        analysis_module_sha=sha_file(Path(__file__)),
        extractor_module='leansignal/features/failure_state_shift.py',
        extractor_module_sha=sha_file(HERE / 'leansignal/features/failure_state_shift.py'),
        pairs_sha256=spec['pairs_sha256'],
        banks=banks, features=dict(files=len(feats), digest=h.hexdigest()),
        inputs_sha256=hashlib.sha256(json.dumps(
            dict(banks=banks, features=h.hexdigest()), sort_keys=True).encode()).hexdigest(),
        rule=dict(band=BAND, sibs=SIBS, before=BEFORE, after=AFTER,
                  line_min=LINE_MIN, line_max=LINE_MAX, boot=BOOT, seed=SEED,
                  layers={k: list(v) for k, v in LAYERS.items()}),
        feature_keys=[[b, k] for b, k, _ in feats])
    write_new(Path(args.out), doc)
    print(json.dumps(dict(freeze=str(args.out), pairs=doc['pairs_sha256'][:12],
                          features=doc['features']['files'],
                          inputs=doc['inputs_sha256'][:12]), indent=1))


def check_freeze(args, need_state=False):
    freeze_doc = json.loads(Path(args.freeze).read_text())
    if freeze_doc['analysis_module_sha'] != sha_file(Path(__file__)):
        raise SystemExit('analysis module does not match the freeze')
    if freeze_doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('plan does not match the freeze')
    if need_state and freeze_doc['extractor_module_sha'] != sha_file(
            HERE / 'leansignal/features/failure_state_shift.py'):
        raise SystemExit('extractor module does not match the freeze')
    spec = json.loads((Path(args.data) / 'pairs.json').read_text())
    if freeze_doc['pairs_sha256'] != spec['pairs_sha256']:
        raise SystemExit('pairs digest field does not match the freeze')
    if pairs_digest(spec) != spec['pairs_sha256']:
        raise SystemExit('pairs content does not match its own frozen digest')
    for bank in spec['banks']:
        h = hashlib.sha256()
        for p in bank_inputs(bank):
            h.update(p.name.encode() + b':' + sha_file(p).encode() + b'\n')
        if h.hexdigest() != freeze_doc['banks'][bank]['digest']:
            raise SystemExit('inputs for %s do not match the freeze' % bank)
    h = hashlib.sha256()
    for bank, k in freeze_doc['feature_keys']:
        path = feature_path(bank, k)
        if not path.exists():
            raise SystemExit('frozen feature file is missing: %s %s' % (bank, k))
        h.update(('%s|%s:' % (bank, k)).encode() + sha_file(path).encode() + b'\n')
    if h.hexdigest() != freeze_doc['features']['digest']:
        raise SystemExit('feature arrays do not match the freeze')
    rule = freeze_doc['rule']
    if (rule['band'], rule['sibs'], rule['before'], rule['after'], rule['line_min'],
            rule['line_max'], rule['boot'], rule['seed']) != (
            BAND, SIBS, BEFORE, AFTER, LINE_MIN, LINE_MAX, BOOT, SEED):
        raise SystemExit('module rule differs from the frozen rule')
    return spec, freeze_doc


# --- aggregation -------------------------------------------------------------------------

def cell_add(cell, theorem, value):
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return
    cell.setdefault(theorem, []).append(float(value))


def cell_stats(cell, rng):
    """mean and 95% theorem-clustered interval; theorems resampled, never attempts."""
    thms = sorted(cell)
    if not thms:
        return None
    sums = np.array([sum(cell[t]) for t in thms], float)
    counts = np.array([len(cell[t]) for t in thms], float)
    total = counts.sum()
    mean = sums.sum() / total
    k = len(thms)
    if k < 2:
        lo = hi = mean
    else:
        idx = rng.integers(0, k, size=(BOOT, k))
        den = counts[idx].sum(1)
        num = sums[idx].sum(1)
        ok = den > 0
        reps = num[ok] / den[ok]
        lo, hi = (float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))) \
            if reps.size else (mean, mean)
    return dict(n_attempts=int(total), n_theorems=k, mean=float(mean),
                lo=float(lo), hi=float(hi))


def add_token_cells(agg, bank, role, theorem, values, line_vals):
    for fam in FAMS:
        for axis, pos, v in values[fam]:
            cell_add(agg[(bank, role, fam, axis, pos)], theorem, v)
        cell_add(agg[(bank, role, fam, 'token', 0)], theorem, line_vals[fam])


# --- token map ---------------------------------------------------------------------------

def read_arrays(features, name, sample):
    z = np.load(Path(features) / ('%s.%s.npz' % (name, sample)))
    return {f: np.asarray(z[f], dtype=np.float64) for f in FAMS}


def role_rows(bank, role, name, sample, pair_sample, line, rel, pair_rel, n, prompt_tokens,
              grid, arrays):
    """Yield (dict) rows for one attempt in one role and accumulate cell values."""
    b, start, end = grid[line]
    line_len = max(0, end - start)
    for fam in FAMS:
        if len(arrays[fam]) != n:
            raise SystemExit('%s/%s token array length %d != %d' % (
                name, sample, len(arrays[fam]), n))
    vals = {f: [] for f in FAMS}
    rows = []
    base = dict(bank=bank, prover=PROVER[family_of(bank)], split=BANKS[bank]['split'],
                theorem=name, sample=sample, role=role, pair_sample=pair_sample,
                target_line=line, target_token=b, n_tokens=n, rel='%.6f' % rel,
                pair_rel='%.6f' % pair_rel)
    for i in range(max(0, start - BEFORE), start):
        off = i - start
        row = dict(base, position_kind='token', region='before', offset=off, line_index='',
                   token_index=i, line_tokens=line_len)
        for fam in FAMS:
            v = float(arrays[fam][i]) if i < len(arrays[fam]) else None
            row[fam] = '' if v is None or math.isnan(v) else '%.6f' % v
            if v is not None and not math.isnan(v):
                vals[fam].append(('token', off, v))
        rows.append(row)
    for i in range(start, min(end, n)):
        off = i - start
        row = dict(base, position_kind='token', region='line', offset=off, line_index='',
                   token_index=i, line_tokens=line_len)
        for fam in FAMS:
            v = float(arrays[fam][i]) if i < len(arrays[fam]) else None
            row[fam] = '' if v is None or math.isnan(v) else '%.6f' % v
        rows.append(row)
    for i in range(end, min(n, end + AFTER)):
        off = i - end + 1
        row = dict(base, position_kind='token', region='after', offset=off, line_index='',
                   token_index=i, line_tokens=line_len)
        for fam in FAMS:
            v = float(arrays[fam][i]) if i < len(arrays[fam]) else None
            row[fam] = '' if v is None or math.isnan(v) else '%.6f' % v
            if v is not None and not math.isnan(v):
                vals[fam].append(('token', off, v))
        rows.append(row)
    # the line's signal is one value per attempt: the mean over its tokens
    line_means = {}
    for fam in FAMS:
        xs = [float(arrays[fam][i]) for i in range(start, min(end, n))
              if i < len(arrays[fam]) and not math.isnan(arrays[fam][i])]
        line_means[fam] = float(np.mean(xs)) if xs else None
    # line-boundary rows carry the token signal at the boundary and (after the join) the state
    for k in range(LINE_MIN, LINE_MAX + 1):
        j = line + k
        if j < 0 or j >= len(grid):
            continue
        bj = grid[j][0]
        row = dict(base, position_kind='line', region='line_boundary', offset='', line_index=k,
                   token_index=bj, line_tokens=grid[j][2] - grid[j][1])
        for fam in FAMS:
            v = float(arrays[fam][bj]) if bj < len(arrays[fam]) else None
            row[fam] = '' if v is None or math.isnan(v) else '%.6f' % v
        rows.append(row)
    return rows, vals, line_means


def map_tokens(args):
    spec, fz = check_freeze(args)
    run, record = Path(args.run), Path(args.record)
    run.mkdir(parents=True, exist_ok=True)
    record.mkdir(parents=True, exist_ok=True)
    # group every role by the attempt it reads
    roles = collections.defaultdict(list)
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            roles[(bank, f['name'], f['sample'])].append(
                dict(role='failure', pair_sample=f['sample'], line=f['line'], rel=f['rel'],
                     pair_rel=f['rel']))
            for s in f['sibs']:
                roles[(bank, f['name'], s['sample'])].append(
                    dict(role='sibling', pair_sample=f['sample'], line=s['line'], rel=s['rel'],
                         pair_rel=f['rel']))
    agg = collections.defaultdict(dict)
    table_path = run / 'token-table.csv'
    n_rows = 0
    with open(table_path, 'w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=TOKEN_COLUMNS)
        writer.writeheader()
        for (bank, name, sample) in sorted(roles):
            v = spec['banks'][bank]
            k = key(name, sample)
            if k not in v['lines']:
                raise SystemExit('pairs has no line grid for ' + k)
            grid = [tuple(x) for x in v['lines'][k]]
            prompt_tokens, n = v['sizes'][k]
            arrays = read_arrays(BANKS[bank]['features'], name, sample)
            for item in roles[(bank, name, sample)]:
                rows, vals, line_means = role_rows(
                    bank, item['role'], name, sample, item['pair_sample'], item['line'],
                    item['rel'], item['pair_rel'], n, prompt_tokens, grid, arrays)
                writer.writerows(rows)
                n_rows += len(rows)
                add_token_cells(agg, bank, item['role'], name, vals, line_means)
    rng = np.random.default_rng(SEED)
    cells = []
    for (bank, role, fam, axis, pos) in sorted(agg):
        st = cell_stats(agg[(bank, role, fam, axis, pos)], rng)
        if st is None:
            continue
        cells.append(dict(signal=fam, bank=bank, prover=PROVER[family_of(bank)],
                          split=BANKS[bank]['split'], role=role, axis=axis, position=pos, **st))
    fig_path = record / 'figure-data.csv'
    with open(fig_path, 'w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=FIGURE_COLUMNS)
        writer.writeheader()
        writer.writerows(sorted(cells, key=lambda r: (r['signal'], r['bank'], r['role'],
                                                      r['axis'], r['position'])))
    summary = summary_of(cells)
    population = {}
    for bank, v in spec['banks'].items():
        population[bank] = dict(prover=PROVER[family_of(bank)], split=v['split'],
                                failures=len(v['failures']),
                                plants=sum(len(f['sibs']) for f in v['failures']),
                                theorems=len({f['name'] for f in v['failures']}),
                                unique_attempts=len(v['lines']), yield_=v['yield_'])
    meta = dict(token_table=str(table_path), rows=n_rows, bytes=table_path.stat().st_size,
                sha256=sha_file(table_path), pairs_sha256=spec['pairs_sha256'],
                analysis_module_sha=fz['analysis_module_sha'], plan_sha=fz['plan_sha'],
                inputs_sha256=fz['inputs_sha256'])
    (run / 'token-table-meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    doc = dict(definition=DEFINITION, rule=fz['rule'], population=population,
               summary=summary, state=dict(status='not_run'), provenance=meta)
    (record / 'map.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print(json.dumps(dict(rows=n_rows, cells=len(cells), table=str(table_path),
                          table_mb=round(meta['bytes'] / 1e6, 1)), indent=1))


def summary_of(cells):
    """before/at/after means per bank/role/signal from the aggregate cells."""
    by = collections.defaultdict(list)
    for c in cells:
        by[(c['bank'], c['role'], c['signal'])].append(c)
    out = {}
    for (bank, role, signal), cs in by.items():
        axis = cs[0]['axis']
        def mean_at(pred):
            xs = [c['mean'] for c in cs if pred(c['position'])]
            return float(np.mean(xs)) if xs else None
        if axis == 'token':
            before = mean_at(lambda p: p < 0)
            at = mean_at(lambda p: p == 0)
            after = mean_at(lambda p: p > 0)
        else:
            before = mean_at(lambda p: p < 0)
            at = mean_at(lambda p: p == 0)
            after = mean_at(lambda p: p > 0)
        ref = [c for c in cs if c['position'] == 0]
        out.setdefault(bank, {}).setdefault(role, {})[signal] = dict(
            before_mean=before, at_mean=at, after_mean=after,
            n_attempts=ref[0]['n_attempts'] if ref else None,
            n_theorems=ref[0]['n_theorems'] if ref else None)
    return out


# --- state join --------------------------------------------------------------------------

def state_index(features):
    have = {}
    for fam in ('goedel', 'deepseek'):
        p = Path(features) / fam / 'index.jsonl'
        for r in read_jsonl(p):
            have[(r['bank'], r['name'], str(r['sample']))] = r
    return have


def required_positions(spec):
    """Absolute sequence positions each sample must have stored, by (bank, name, sample)."""
    need = collections.defaultdict(set)
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            for name, sample, line in ([(f['name'], f['sample'], f['line'])] +
                                       [(f['name'], s['sample'], s['line']) for s in f['sibs']]):
                k = key(name, sample)
                grid = v['lines'][k]
                prompt_tokens = v['sizes'][k][0]
                need[(bank, name, str(sample))].update(
                    prompt_tokens + grid[j][0]
                    for j in range(max(0, line - 3), min(len(grid), line + 3)))
    return need


def check_state(spec, features):
    need = required_positions(spec)
    have = state_index(features)
    missing = []
    for (bank, name, sample), pos in need.items():
        r = have.get((bank, name, sample))
        if r is None:
            missing.append((bank, name, sample, 'no_row'))
            continue
        stored = set(int(x) for x in r.get('pos', []))
        if not pos.issubset(stored):
            missing.append((bank, name, sample, 'positions'))
    return need, have, missing


def load_state(features, bank, name, sample):
    fam = family_of(bank)
    path = Path(features) / fam / ('%s.%s.%s.npz' % (bank, name, sample))
    z = np.load(path)
    if 'pos' not in z or 'bounds' not in z:
        raise SystemExit('state file %s has no per-position storage' % path)
    return z


def join_state(args):
    spec, fz = check_freeze(args, need_state=True)
    run, record, features = Path(args.run), Path(args.record), Path(args.state)
    need, have, missing = check_state(spec, features)
    if missing:
        raise SystemExit('state extraction is incomplete: %d sample/position gaps (first: %s)' % (
            len(missing), missing[:3]))
    token_path = run / 'token-table.csv'
    meta = json.loads((run / 'token-table-meta.json').read_text())
    if sha_file(token_path) != meta['sha256']:
        raise SystemExit('token table does not match its own meta record')
    if meta['pairs_sha256'] != spec['pairs_sha256'] or \
            meta['analysis_module_sha'] != fz['analysis_module_sha']:
        raise SystemExit('token table was not written by this freeze')
    # stream the token table, add the state columns, accumulate state cells
    out_path = run / 'table.csv'
    state_agg = collections.defaultdict(dict)
    cache_key, cache = None, None
    n_rows = 0
    with open(token_path, newline='') as src, open(out_path, 'w', newline='') as dst:
        reader = csv.DictReader(src)
        writer = csv.DictWriter(dst, fieldnames=TOKEN_COLUMNS + STATE_COLUMNS)
        writer.writeheader()
        for row in reader:
            bank = row['bank']
            name, sample = row['theorem'], row['sample']
            ck = (bank, name, sample)
            if ck != cache_key:
                spec_bank = spec['banks'][bank]
                grid_b = [x[0] for x in spec_bank['lines'][key(name, sample)]]
                prompt_tokens = int(spec_bank['sizes'][key(name, sample)][0])
                cache = load_state(features, bank, name, sample)
                if [int(x) for x in cache['bounds']] != grid_b:
                    raise SystemExit('state grid does not match the frozen pairs for %s' % (ck,))
                cache_key = ck
            n_rows += 1
            if row['position_kind'] == 'line':
                line = int(row['target_line'])
                k = int(row['line_index'])
                j = line + k
                if not (0 <= j < len(cache['bounds'])):
                    raise SystemExit('line index %d outside the stored grid for %s' % (j, ck))
                # h row 0 is the first generated token; rows 1.. follow pos, which is stored
                # in absolute sequence positions while the grid is output-relative.
                index = {int(x): i + 1 for i, x in enumerate(cache['pos'])}
                first = np.asarray(cache['h'][0], dtype=np.float32)
                hi = index[prompt_tokens + int(cache['bounds'][j])]
                hcur = np.asarray(cache['h'][hi], dtype=np.float32)
                vals = {}
                if j - 1 >= 0:
                    hp = np.asarray(cache['h'][index[prompt_tokens + int(cache['bounds'][j - 1])]],
                                    dtype=np.float32)
                    vals['hs_shift'] = np.linalg.norm(hcur - hp, axis=1)
                vals['hs_from_first'] = np.linalg.norm(hcur - first, axis=1)
                for m, key_name in (('hs_shift', 'hs_shift'), ('hs_from_first', 'hs_from_first')):
                    if m not in vals:
                        continue
                    for li in range(4):
                        col = '%s_l%d' % (key_name, li + 1)
                        row[col] = '%.6f' % float(vals[m][li])
                        cell_add(state_agg[(bank, row['role'], col, 'line', k)],
                                 name, float(vals[m][li]))
                for col in STATE_COLUMNS:
                    row.setdefault(col, '')
            else:
                for col in STATE_COLUMNS:
                    row[col] = ''
            writer.writerow(row)
    # merge the token figure rows with the state rows
    fig_rows = []
    with open(record / 'figure-data.csv', newline='') as fh:
        for row in csv.DictReader(fh):
            fig_rows.append(row)
    rng = np.random.default_rng(SEED)
    for (bank, role, signal, axis, pos) in sorted(state_agg):
        st = cell_stats(state_agg[(bank, role, signal, axis, pos)], rng)
        if st is None:
            continue
        fig_rows.append(dict(signal=signal, bank=bank, prover=PROVER[family_of(bank)],
                             split=BANKS[bank]['split'], role=role, axis=axis,
                             position=pos, **{k: st[k] for k in
                                              ('n_attempts', 'n_theorems', 'mean', 'lo', 'hi')}))
    with open(record / 'figure-data.csv', 'w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=FIGURE_COLUMNS)
        writer.writeheader()
        writer.writerows(sorted(fig_rows, key=lambda r: (
            r['signal'], r['bank'], r['role'], r['axis'], int(r['position']))))
    doc = json.loads((record / 'map.json').read_text())
    state_cells = [r for r in fig_rows if r['signal'].startswith('hs_')]
    doc['state'] = dict(status='joined',
                        coverage=dict(samples=len(need), gaps=len(missing),
                                      positions=sum(len(v) for v in need.values())),
                        summary=summary_of([dict(signal=r['signal'], bank=r['bank'],
                                                 role=r['role'], axis=r['axis'],
                                                 position=int(r['position']),
                                                 mean=float(r['mean']),
                                                 n_attempts=int(r['n_attempts']),
                                                 n_theorems=int(r['n_theorems']))
                                            for r in state_cells]))
    doc['provenance'].update(dict(table=str(out_path), table_rows=n_rows,
                                  table_bytes=out_path.stat().st_size,
                                  table_sha256=sha_file(out_path),
                                  state_index_sha256=hashlib.sha256(json.dumps(
                                      {str(k): v.get('pos') for k, v in sorted(have.items())},
                                      sort_keys=True).encode()).hexdigest()))
    (record / 'map.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print(json.dumps(dict(rows=n_rows, state_cells=len(state_cells),
                          table_mb=round(doc['provenance']['table_bytes'] / 1e6, 1)), indent=1))


# --- self-test ---------------------------------------------------------------------------

def self_test(args=None):
    # a tiny byte-tokenizer: one token per character, so every offset is exact
    text = '```lean4\ntheorem t : 1 = 1 := by\n  rfl\n  omega\n```'
    ids, tb = [], {}
    for i, ch in enumerate(text):
        ids.append(i)
        tb[i] = ch.encode()
    g = dict(text=text, token_ids=ids, output_tokens=len(ids), _messages='')
    grid = line_records(g, tb)
    assert grid and all(b < st < en for _, b, st, en, _ in grid), grid
    assert len({b for _, b, _, _, _ in grid}) == len(grid)
    # the line's own bytes are exactly the token span
    spans = [text[st:en] for _, _, st, en, _ in grid]
    assert any('rfl' in s for s in spans), spans
    # before/line/after offsets for a middle line are contiguous and disjoint
    _, b, st, en, _ = grid[1]
    before = list(range(max(0, st - BEFORE), st))
    after = list(range(en, min(len(ids), en + AFTER)))
    assert before and after and before[-1] == st - 1 and after[0] == en
    assert all(i - st < 0 for i in before) and all(i - en + 1 > 0 for i in after)
    # aggregation: a theorem's repeated attempts are resampled as one cluster
    cell = {'a': [1.0, 3.0], 'b': [5.0]}
    st = cell_stats(cell, np.random.default_rng(0))
    assert st['n_attempts'] == 3 and st['n_theorems'] == 2 and abs(st['mean'] - 3.0) < 1e-9
    # summary before/at/after ignores the axis position 0 convention
    cells = [dict(bank='b', role='failure', signal='logprob', axis='token', position=p,
                  mean=float(p), n_attempts=1, n_theorems=1) for p in (-2, -1, 0, 1, 2)]
    s = summary_of(cells)['b']['failure']['logprob']
    assert s['before_mean'] == -1.5 and s['at_mean'] == 0.0 and s['after_mean'] == 1.5, s
    # the pair-map digest binds content, not the stored field: a tampered pairs.json with
    # the old digest field must not reproduce the frozen digest
    one = dict(banks={'b': dict(failures=[dict(line=1)], lines={}, sizes={})})
    two = dict(banks={'b': dict(failures=[dict(line=2)], lines={}, sizes={})})
    assert pairs_digest(one) != pairs_digest(two)
    assert pairs_digest(one) == pairs_digest(dict(one, pairs_sha256='0' * 64))
    # the top-k margin proxy is declared, not measured
    assert 'top20_mean_logprob' in FAMS and 'top1_logprob' not in FAMS
    print('failure_map self-test passed')


def main():
    p = argparse.ArgumentParser(prog='failure_map', description=__doc__,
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
    q = sub.add_parser('map-tokens')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--run', type=Path, required=True)
    q.add_argument('--record', type=Path, required=True)
    q.add_argument('--freeze', type=Path, required=True)
    q.set_defaults(fn=map_tokens)
    q = sub.add_parser('join-state')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--run', type=Path, required=True)
    q.add_argument('--record', type=Path, required=True)
    q.add_argument('--freeze', type=Path, required=True)
    q.add_argument('--state', type=Path, required=True)
    q.set_defaults(fn=join_state)
    sub.add_parser('self-test').set_defaults(fn=self_test)
    a = p.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
