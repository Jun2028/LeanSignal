#!/usr/bin/env python3
"""398 read: hidden-state shift and attention at 386p later error sites.

State shift is `hs_shift` from :mod:`leansignal.analysis.failure_map` (the 386
definition): the L2 movement of the hidden state across a line, `||h(b_j) -
h(b_{j-1})||_2` at four quarter-depth layers, where `b_j` is the last token
before line `j`.  Attention is the 386b frozen method (:mod:`leansignal.features.failure_attention`)
: per line-query label, per layer and metric, failure-minus-plant values from
:func:`attempt_values`.  Both are read here on the later-site specs built by
`build_specs.py` (386p primary sites, first site `tactic-failed`; site
`k = 1` and later `tactic-failed` sites at `k = 2`/`3+`), each site compared
with its own attempt's reference lines (byte-identical first word, whole-line
length within 2 tokens, no Lean error at the line) and, where present, its
pseudo-control line (the latest reference in the site's ±2% position band
with its own references, else the nearest reference; see 386p `PLAN.md`).

Reference and pseudo lines are accepted lines, never error sites.  A site
with no reference contributes only to counts, never to a mean; the pseudo
difference covers the sites with a control but no reference.  Line 0 has no
previous boundary, so its shift is undefined and the site contributes only
to counts; a reference at line 0 is dropped from its mean.  Attention line
queries exist for every extracted role (the spec builder refuses a line with
no query frame), so no line-0 case arises there.

Intervals are 95% theorem-clustered bootstrap means (resample theorems, never
attempts; 2,000 replicates, seed 398) as frozen in `PLAN.md`.  State raw
differences are scale-dependent (Goedel-8B deepest-layer levels are ~3x
DeepSeek-7B), so the record reports per-bank and per-prover cells plus
absolute site and reference levels and the pooled site/reference ratio; the
overall cross-prover pooled raw mean is reported for completeness and flagged
as dominated by Goedel.  Attention masses are fractions and pool across
provers without a scale caveat.

Commands (from the repository root):
    python3 experiments/398-internals-cells/read.py self-test
    python3 experiments/398-internals-cells/read.py check \
        --state-data work/leansignal-398/state-data \
        --state-features work/leansignal-398/state-features \
        --attn-data work/leansignal-398/attn-data \
        --attn-features work/leansignal-398/attn-features \
        --freeze experiments/398-internals-cells/freeze.json
    python3 experiments/398-internals-cells/read.py read \
        --state-data work/leansignal-398/state-data \
        --state-features work/leansignal-398/state-features \
        --attn-data work/leansignal-398/attn-data \
        --attn-features work/leansignal-398/attn-features \
        --freeze experiments/398-internals-cells/freeze.json \
        --out experiments/398-internals-cells/analysis.json

CPU only.  No generation and no Lean call: every value reads an already-saved
feature file.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import numpy as np

from leansignal.analysis.failure_map import family_of, key
from leansignal.analysis.failure_map import required_positions, state_index
from leansignal.features import failure_attention as fa
from leansignal.harness.rollouts import read_jsonl, write_new

HERE = pathlib.Path(__file__).resolve().parent
FREEZE = HERE / 'freeze.json'
BOOT = 2000
SEED = 398
KCELLS = ('1', '2', '3+')
BANDS4 = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')
PROVERS = {'goedel': ('goedel-minif2f', 'goedel-minif2f-test'),
           'deepseek': ('deepseek-minif2f', 'deepseek-minif2f-test')}
DEFINITION = (
    '398: hidden-state shift and attention at 386p primary later-error sites '
    '(first site tactic-failed; sites k=1, 2, 3+), site minus its own attempt '
    'reference mean (and site minus pseudo line), per layer/metric with 95% '
    'theorem-clustered bootstrap intervals (2000 replicates, seed 398). '
    'Drop: extraction of the same sites is complete before this read.')
# Reuse 386b's frozen statements pairs digest input for the attention check.
POP = pathlib.Path('work/leansignal-386p/population.json')
POP_DIGEST = '7836e6234c8c3025'


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def sha_bytes(raw):
    return hashlib.sha256(raw).hexdigest()


def pairs_digest(spec, attn):
    if attn:
        return sha_bytes(json.dumps({'banks': spec['banks'], 'statements': spec['statements']},
                                      sort_keys=True).encode())
    return sha_bytes(json.dumps({'banks': spec['banks']},
                                 sort_keys=True).encode())


def check_freeze(freeze_path, state_data, attn_data):
    freeze = json.loads(pathlib.Path(freeze_path).read_text())
    if freeze['module'] != sha_file(fa.__file__):
        raise SystemExit('failure_attention module does not match %s' % freeze_path)
    if freeze['plan'] != sha_file(fa.PLAN):
        raise SystemExit('386b plan does not match the freeze')
    if freeze['record_plan'] != sha_file(HERE / 'PLAN.md'):
        raise SystemExit('398 PLAN.md does not match the freeze')
    # 398 freeze is `make_freeze` from build_specs.py: verify its own digest.
    body = {k: v for k, v in freeze.items() if k != 'freeze_sha256'}
    if freeze['freeze_sha256'] != sha_bytes(json.dumps(body, sort_keys=True).encode()):
        raise SystemExit('398 freeze digest does not reproduce')
    state_spec = json.loads((pathlib.Path(state_data) / 'pairs.json').read_text())
    attn_spec = json.loads((pathlib.Path(attn_data) / 'pairs.json').read_text())
    if state_spec.get('pairs_sha256') != freeze['state_pairs']:
        raise SystemExit('state pairs digest does not match the freeze')
    if attn_spec.get('pairs_sha256') != freeze['pairs']:
        raise SystemExit('attention pairs digest does not match the freeze')
    if pairs_digest(state_spec, attn=False) != freeze['state_pairs']:
        raise SystemExit('state pairs content does not match its frozen digest')
    if pairs_digest(attn_spec, attn=True) != freeze['pairs']:
        raise SystemExit('attention pairs content does not match its frozen digest')
    if not POP.exists():
        raise SystemExit('frozen 386p population %s is missing' % POP)
    if sha_file(POP)[:16] != POP_DIGEST:
        raise SystemExit('386p population digest mismatch')
    if int(POP.stat().st_size) == 0:
        raise SystemExit('386p population is empty')
    return freeze, state_spec, attn_spec


def check_completeness(state_data, state_features, attn_data, attn_features):
    state_spec = json.loads((pathlib.Path(state_data) / 'pairs.json').read_text())
    attn_spec = json.loads((pathlib.Path(attn_data) / 'pairs.json').read_text())
    need = required_positions(state_spec)
    have = state_index(state_features)
    missing = []
    for (bank, name, sample), pos in sorted(need.items()):
        row = have.get((bank, name, sample))
        if row is None:
            missing.append((bank, name, sample, 'no_row'))
            continue
        stored = set(int(x) for x in row.get('pos', []))
        if not pos.issubset(stored):
            missing.append((bank, name, sample, 'positions'))
    if missing:
        raise SystemExit('state extraction incomplete: %d sample/position gaps (first: %s)'
                         % (len(missing), missing[:3]))
    # Attention: every unique attempt in build_work must have an index row and
    # a readable NPZ.  State index rows duplicate across the died+paid jobs,
    # so uniqueness is by (bank, name, sample), not by row count.
    work = fa.build_work(attn_spec)
    want = set()
    for fam, rows in work.items():
        for bank, name, sample in rows:
            want.add((fam, bank, name, str(sample)))
    got = set()
    for fam in ('goedel', 'deepseek'):
        idx = pathlib.Path(attn_features) / fam / 'index.jsonl'
        for row in read_jsonl(idx):
            got.add((fam, row['bank'], row['name'], str(row['sample'])))
    absent = sorted(want - got)
    if absent:
        raise SystemExit('attention extraction incomplete: %d missing index rows (first: %s)'
                         % (len(absent), absent[:3]))
    absent_files = []
    for fam, bank, name, sample in sorted(want):
        if not (pathlib.Path(attn_features) / fam / ('%s.%s.%s.npz' % (bank, name, sample))).exists():
            absent_files.append((fam, bank, name, sample))
    if absent_files:
        raise SystemExit('attention feature files missing: %d (first: %s)'
                         % (len(absent_files), absent_files[:3]))
    # Bounds must match the frozen line grid for every state attempt.
    mismatched = []
    for (bank, name, sample) in sorted(need):
        fam = family_of(bank)
        z = np.load(pathlib.Path(state_features) / fam / ('%s.%s.%s.npz' % (bank, name, sample)))
        if 'pos' not in z or 'bounds' not in z or 'h' not in z:
            mismatched.append((bank, name, sample, 'keys'))
            continue
        grid = state_spec['banks'][bank]['lines'][key(name, sample)]
        if [int(x) for x in z['bounds']] != [int(r[0]) for r in grid]:
            mismatched.append((bank, name, sample, 'bounds'))
    if mismatched:
        raise SystemExit('state bounds do not match the frozen grid: %d (first: %s)'
                         % (len(mismatched), mismatched[:3]))
    return dict(need_samples=len(need), need_positions=int(sum(len(v) for v in need.values())),
                missing_samples=0, attn_attempts=len(want), attn_index_rows=len(got),
                bounds_mismatches=0)


def shift_at(z, prompt_tokens, j):
    """`hs_shift` (386) at grid line `j`: ||h(b_j)-h(b_{j-1})|| per layer."""
    if j <= 0:
        return None
    bounds = z['bounds']
    if j >= len(bounds):
        return None
    index = {int(x): i + 1 for i, x in enumerate(z['pos'])}
    cur = index.get(int(prompt_tokens) + int(bounds[j]))
    prev = index.get(int(prompt_tokens) + int(bounds[j - 1]))
    if cur is None or prev is None:
        return None
    return np.linalg.norm(z['h'][cur].astype(np.float64) - z['h'][prev].astype(np.float64),
                          axis=1)


def cluster_boot(clusters, diffs, boot=BOOT, seed=SEED):
    """Mean and 95% theorem-clustered interval of `diffs` [n, ...].

    Theorems (clusters) are resampled, never attempts.  Returns
    (mean, lo, hi) with the shape of `diffs.mean(axis=0)`.
    """
    diffs = np.asarray(diffs, dtype=np.float64)
    if diffs.size == 0 or len(clusters) == 0:
        return None
    if len(clusters) != len(diffs):
        raise ValueError('clusters and diffs disagree')
    by = collections.defaultdict(list)
    for i, c in enumerate(clusters):
        by[c].append(i)
    keys = sorted(by)
    sums = np.stack([diffs[by[k]].sum(axis=0) for k in keys])
    counts = np.asarray([len(by[k]) for k in keys], float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(keys), size=(boot, len(keys)))
    denom = counts[pick].sum(axis=1)
    numer = sums[pick].sum(axis=1)
    shape = (boot,) + (1,) * (diffs.ndim - 1)
    reps = numer / denom.reshape(shape) if diffs.ndim > 1 else numer / denom
    lo, hi = np.percentile(reps, [2.5, 97.5], axis=0)
    return diffs.mean(axis=0), lo, hi


def cell_of(rows):
    """Rows: list of (clusters, diff) with diff shaped [d]; return the cell."""
    if not rows:
        return None
    clusters = [r[0] for r in rows]
    diffs = np.stack([r[1] for r in rows])
    mean, lo, hi = cluster_boot(clusters, diffs)
    return dict(n=len(rows), n_theorems=len(set(clusters)),
                mean=[float(x) for x in mean], lo=[float(x) for x in lo],
                hi=[float(x) for x in hi])


def phase_check(args):
    check_freeze(args.freeze, args.state_data, args.attn_data)
    got = check_completeness(args.state_data, args.state_features, args.attn_data, args.attn_features)
    print(json.dumps(dict(ok=True, **got), indent=1))


def read_state(state_spec, state_features):
    """Per-site site-minus-ref/pseudo state rows.

    Returns (ref_rows, pseudo_rows, counts).  `ref_rows` carries
    (cluster, kcell, bank, diff, site, refmean); clusters are (bank, theorem).
    `pseudo_rows` carries (cluster, kcell, bank, diff, site, pseudo).
    Counts cover every spec site, including those with no reference.
    """
    ref_rows, pseudo_rows = [], []
    counts = collections.Counter()
    for bank in BANDS4:
        spec_bank = state_spec['banks'][bank]
        fam = family_of(bank)
        by_attempt = collections.defaultdict(list)
        for f in spec_bank['failures']:
            by_attempt[(f['name'], str(f['sample']))].append(f)
        for (name, sample), fails in sorted(by_attempt.items()):
            path = pathlib.Path(state_features) / fam / ('%s.%s.%s.npz' % (bank, name, sample))
            z = np.load(path)
            kk = key(name, sample)
            grid = spec_bank['lines'][kk]
            prompt_tokens = int(spec_bank['sizes'][kk][0])
            need = set([f['line'] for f in fails] + [s['line'] for f in fails for s in f['sibs']])
            shifts = {j: shift_at(z, prompt_tokens, j) for j in need}
            for f in fails:
                counts[('sites', bank, f['kcell'])] += 1
                counts[('sites_all', f['kcell'])] += 1
                cluster = (bank, name)
                site = shifts[f['line']]
                refs = [s for s in f['sibs'] if s['role'] == 'ref']
                pseudo = [s for s in f['sibs'] if s['role'] == 'pseudo']
                if pseudo:
                    counts[('pseudo_sites', bank, f['kcell'])] += 1
                    counts[('pseudo_sites_all', f['kcell'])] += 1
                if site is None:
                    counts[('site_unshifted', bank, f['kcell'])] += 1
                    continue
                ref_vals = [shifts[s['line']] for s in refs if shifts[s['line']] is not None]
                if refs and not ref_vals:
                    counts[('refs_unshifted', bank, f['kcell'])] += 1
                if ref_vals:
                    refmean = np.mean(ref_vals, axis=0)
                    ref_rows.append((cluster, f['kcell'], bank, site - refmean, site, refmean))
                    counts[('ref_sites', bank, f['kcell'])] += 1
                    counts[('ref_sites_all', f['kcell'])] += 1
                if pseudo:
                    pval = shifts[pseudo[0]['line']]
                    if pval is not None:
                        pseudo_rows.append((cluster, f['kcell'], bank, site - pval, site, pval))
                        counts[('pseudo_cells', bank, f['kcell'])] += 1
                        counts[('pseudo_cells_all', f['kcell'])] += 1
    return ref_rows, pseudo_rows, dict(sorted(('|'.join(map(str, k)), v) for k, v in counts.items()))


def read_attention(attn_spec, attn_features, state_spec):
    """Per-site site-minus-ref/pseudo attention rows, labels '0' and 'dec'.

    The attention spec drops the ref/pseudo distinction (siblings only);
    the state spec kept it on the same site order, so index-wise alignment
    recovers which sibling is the pseudo line (refs first, pseudo last, as
    `build_specs.py` emits them).  Equality of name/sample/k and sib counts
    is asserted per bank before any value is read.
    """
    ref_rows, pseudo_rows = [], []
    counts = collections.Counter()
    cache = {}
    for bank in BANDS4:
        attn_pairs = attn_spec['banks'][bank]['pairs']
        fails = state_spec['banks'][bank]['failures']
        if len(attn_pairs) != len(fails):
            raise SystemExit('attn/state site counts differ in %s' % bank)
        fam = family_of(bank)
        for row, f in zip(attn_pairs, fails):
            if (row['name'], str(row['sample']), int(row['k'])) != (f['name'], str(f['sample']), int(f['k'])):
                raise SystemExit('attn/state rows misaligned at %s/%s/k=%s'
                                 % (bank, f['name'], f['k']))
            if len(row['sibs']) != len(f['sibs']):
                raise SystemExit('sib counts differ at %s/%s/k=%s' % (bank, f['name'], f['k']))
            refs_idx = [i for i, s in enumerate(f['sibs']) if s['role'] == 'ref']
            pseudo_idx = [i for i, s in enumerate(f['sibs']) if s['role'] == 'pseudo']
            # The pseudo line is emitted last in both specs; assert the same
            # role order so the index recovery above is the emitted order.
            if refs_idx + pseudo_idx != list(range(len(f['sibs']))):
                raise SystemExit('sib order is not refs-then-pseudo at %s/%s/k=%s'
                                 % (bank, f['name'], f['k']))
            def cached(name, sample):
                ck = (bank, name, str(sample))
                if ck not in cache:
                    cache[ck] = fa.load_features(attn_features, fam, bank, name, str(sample))
                    if len(cache) > 64:
                        cache.pop(next(iter(cache)))
                return cache[ck]
            site_vals = fa.attempt_values(cached(row['name'], str(row['sample'])), row['qlines'])
            sib_vals = [fa.attempt_values(cached(row['name'], str(s['sample'])), s['qlines'])
                        for s in row['sibs']]
            for label in ('0', 'dec'):
                if label not in site_vals:
                    continue
                cluster = (bank, row['name'])
                site = site_vals[label]
                ref_vals = [sib_vals[i][label] for i in refs_idx
                            if i < len(sib_vals) and label in sib_vals[i]]
                if len(ref_vals) == len(refs_idx) and refs_idx:
                    refmean = np.mean(ref_vals, axis=0)
                    ref_rows.append((cluster, label, row['kcell'], bank, site - refmean, site, refmean))
                    counts[('ref_sites', label, row['kcell'])] += 1
                    counts[('ref_sites_all', label)] += 1
                if len(pseudo_idx) == 1:
                    i = pseudo_idx[0]
                    if i < len(sib_vals) and label in sib_vals[i]:
                        pseudo_rows.append((cluster, label, row['kcell'], bank,
                                            site - sib_vals[i][label], site, sib_vals[i][label]))
                        counts[('pseudo_sites', label, row['kcell'])] += 1
                        counts[('pseudo_sites_all', label)] += 1
    return ref_rows, pseudo_rows, dict(sorted(('|'.join(map(str, k)), v) for k, v in counts.items()))


def _select(rows, prow):
    return [r for r in rows if prow(r)]


def _band_rows_state(rows, band, kcell):
    if band in BANDS4:
        return [r for r in rows if r[2] == band and (kcell == 'later' and r[1] in ('2', '3+') or r[1] == kcell)]
    if band in PROVERS:
        banks = set(PROVERS[band])
        return [r for r in rows if r[2] in banks and (kcell == 'later' and r[1] in ('2', '3+') or r[1] == kcell)]
    if band == 'all':
        return [r for r in rows if (kcell == 'later' and r[1] in ('2', '3+') or r[1] == kcell)]
    raise KeyError(band)


def _band_rows_attn(rows, band, kcell, label):
    if band in BANDS4:
        return [r for r in rows if r[3] == band and r[1] == label and (kcell == 'later' and r[2] in ('2', '3+') or r[2] == kcell)]
    if band in PROVERS:
        banks = set(PROVERS[band])
        return [r for r in rows if r[3] in banks and r[1] == label and (kcell == 'later' and r[2] in ('2', '3+') or r[2] == kcell)]
    if band == 'all':
        return [r for r in rows if r[1] == label and (kcell == 'later' and r[2] in ('2', '3+') or r[2] == kcell)]
    raise KeyError(band)


def state_cells(ref_rows, pseudo_rows):
    cells = {}
    bands = list(BANDS4) + ['goedel', 'deepseek', 'all']
    for band in bands:
        for kcell in ('1', '2', '3+', 'later'):
            sel = _band_rows_state(ref_rows, band, kcell)
            clusters = [r[0] for r in sel]
            diffs = np.stack([r[3] for r in sel]) if sel else None
            site_mean = np.mean([r[4] for r in sel], axis=0) if sel else None
            ref_mean = np.mean([r[5] for r in sel], axis=0) if sel else None
            cell = dict(n=len(sel), n_theorems=len(set(clusters)))
            if sel:
                mean, lo, hi = cluster_boot(clusters, diffs)
                cell.update(diff_mean=[float(x) for x in mean], diff_lo=[float(x) for x in lo],
                            diff_hi=[float(x) for x in hi],
                            site_mean=[float(x) for x in site_mean],
                            ref_mean=[float(x) for x in ref_mean],
                            cmpct_pct=float((site_mean[-1] - ref_mean[-1]) / ref_mean[-1])
                            if ref_mean[-1] else None)
                # Bootstrap the pooled site/reference ratio (deepest layer) by
                # resampling theorems with their site and reference levels, so
                # the percent cell does not divide a clustered difference by an
                # unclustered denominator.
                by = collections.defaultdict(list)
                for i, c in enumerate(clusters):
                    by[c].append(i)
                keys = sorted(by)
                ss = np.array([sum(sel[i][4][-1] for i in by[k]) for k in keys], float)
                rr = np.array([sum(sel[i][5][-1] for i in by[k]) for k in keys], float)
                cc = np.array([len(by[k]) for k in keys], float)
                rng = np.random.default_rng(SEED)
                pick = rng.integers(0, len(keys), size=(BOOT, len(keys)))
                ratio = ss[pick].sum(axis=1) / rr[pick].sum(axis=1)
                cell['site_over_ref'] = float(site_mean[-1] / ref_mean[-1])
                cell['site_over_ref_lo'] = float(np.percentile(ratio, 2.5))
                cell['site_over_ref_hi'] = float(np.percentile(ratio, 97.5))
            cells['%s|%s' % (band, kcell)] = cell
    pseudo = {}
    for band in bands:
        for kcell in ('1', '2', '3+', 'later'):
            sel = _band_rows_state(pseudo_rows, band, kcell)
            cell = dict(n=len(sel), n_theorems=len({r[0] for r in sel}))
            if sel:
                clusters = [r[0] for r in sel]
                diffs = np.stack([r[3] for r in sel])
                mean, lo, hi = cluster_boot(clusters, diffs)
                cell.update(diff_mean=[float(x) for x in mean], diff_lo=[float(x) for x in lo],
                            diff_hi=[float(x) for x in hi])
            pseudo['%s|%s' % (band, kcell)] = cell
    return dict(ref=cells, pseudo=pseudo, layers=[9, 18, 27, 36], deepseek_layers=[8, 15, 23, 30])


def attn_cells(ref_rows, pseudo_rows):
    cells, pseudo = {}, {}
    bands = list(BANDS4) + ['goedel', 'deepseek', 'all']
    for band in bands:
        for label in ('0', 'dec'):
            for kcell in ('1', '2', '3+', 'later'):
                sel = _band_rows_attn(ref_rows, band, kcell, label)
                clusters = [r[0] for r in sel]
                cell = dict(n=len(sel), n_theorems=len(set(clusters)))
                if sel:
                    diffs = np.stack([r[4] for r in sel])  # [n, L, M]
                    mean, lo, hi = cluster_boot(clusters, diffs)
                    # Deepest-layer summary for every metric, plus the
                    # prompt_pre column for every layer (PLAN secondaries).
                    cell['deepest'] = dict(
                        mean={m: float(mean[-1][j]) for j, m in enumerate(fa.METRICS)},
                        lo={m: float(lo[-1][j]) for j, m in enumerate(fa.METRICS)},
                        hi={m: float(hi[-1][j]) for j, m in enumerate(fa.METRICS)},
                        site_mean={m: float(np.mean([r[5][-1][j] for r in sel]))
                                   for j, m in enumerate(fa.METRICS)},
                        ref_mean={m: float(np.mean([r[6][-1][j] for r in sel]))
                                  for j, m in enumerate(fa.METRICS)})
                    cell['prompt_pre_by_layer'] = [
                        dict(layer_mean=float(mean[layer][0]), layer_lo=float(lo[layer][0]),
                             layer_hi=float(hi[layer][0]))
                        for layer in range(diffs.shape[1])]
                cells['%s|%s|%s' % (band, label, kcell)] = cell
                psel = _band_rows_attn(pseudo_rows, band, kcell, label)
                pcell = dict(n=len(psel), n_theorems=len({r[0] for r in psel}))
                if psel:
                    pcl = [r[0] for r in psel]
                    pdiffs = np.stack([r[4] for r in psel])
                    mean, lo, hi = cluster_boot(pcl, pdiffs)
                    pcell['deepest'] = dict(
                        mean={m: float(mean[-1][j]) for j, m in enumerate(fa.METRICS)},
                        lo={m: float(lo[-1][j]) for j, m in enumerate(fa.METRICS)},
                        hi={m: float(hi[-1][j]) for j, m in enumerate(fa.METRICS)})
                    pcell['prompt_pre_by_layer'] = [
                        dict(layer_mean=float(mean[layer][0]), layer_lo=float(lo[layer][0]),
                             layer_hi=float(hi[layer][0]))
                        for layer in range(pdiffs.shape[1])]
                pseudo['%s|%s|%s' % (band, label, kcell)] = pcell
    return dict(ref=cells, pseudo=pseudo, metrics=list(fa.METRICS),
                query_labels=['0', 'dec'], layers_by_prover={'goedel': [8, 17, 26, 35],
                                                              'deepseek': [7, 14, 22, 29]})


def phase_read(args):
    freeze, state_spec, attn_spec = check_freeze(args.freeze, args.state_data, args.attn_data)
    completeness = check_completeness(args.state_data, args.state_features, args.attn_data,
                                      args.attn_features)
    s_ref, s_pseudo, s_counts = read_state(state_spec, args.state_features)
    a_ref, a_pseudo, a_counts = read_attention(attn_spec, args.attn_features, state_spec)
    doc = dict(definition=DEFINITION, freeze_sha256=freeze['freeze_sha256'],
               pairs_sha256=freeze['pairs'], state_pairs_sha256=freeze['state_pairs'],
               population_sha256=str(sha_file(POP))[:16],
               counts=dict(state=s_counts, attention=a_counts),
               completeness=completeness,
               state=state_cells(s_ref, s_pseudo),
               attention=attn_cells(a_ref, a_pseudo),
               boot=BOOT, seed=SEED,
               extractor_shas=dict(
                   module=sha_file(fa.__file__),
                   state_extractor=sha_file(pathlib.Path(fa.__file__).parent / 'failure_state_shift.py'),
                   analysis_map=sha_file(pathlib.Path(fa.__file__).parent.parent / 'analysis' / 'failure_map.py'),
                   read=sha_file(pathlib.Path(__file__))))
    write_new(pathlib.Path(args.out), doc)
    print('wrote %s (%d bytes)' % (args.out, pathlib.Path(args.out).stat().st_size))
    # Headline save for the README: deepest-layer primary cells only.
    s = doc['state']['ref']
    a = doc['attention']['ref']
    for band in ('goedel', 'deepseek', 'all'):
        for kcell in ('1', '2', '3+', 'later'):
            c = s.get('%s|%s' % (band, kcell), {})
            if c.get('n'):
                print('STATE %s k=%s n=%d th=%d diffL4=%.4f (%.4f,%.4f) ratio=%.4f (%.4f,%.4f)'
                      % (band, kcell, c['n'], c['n_theorems'], c['diff_mean'][-1],
                         c['diff_lo'][-1], c['diff_hi'][-1], c['site_over_ref'],
                         c['site_over_ref_lo'], c['site_over_ref_hi']))
    for band in ('goedel', 'deepseek', 'all'):
        for label in ('0', 'dec'):
            for kcell in ('1', '2', '3+', 'later'):
                c = a.get('%s|%s|%s' % (band, label, kcell), {})
                if c.get('n'):
                    d = c['deepest']
                    print('ATTN %s %s k=%s n=%d th=%d prompt_pre=%.5f (%.5f,%.5f) own_far=%.5f entropy=%.4f'
                          % (band, label, kcell, c['n'], c['n_theorems'], d['mean']['prompt_pre'],
                             d['lo']['prompt_pre'], d['hi']['prompt_pre'],
                             d['mean']['own_far'], d['mean']['entropy']))


def self_test(args=None):
    # Cluster bootstrap: a single theorem cluster keeps its mean.
    mean, lo, hi = cluster_boot(['a', 'a', 'a'], np.array([[1.0], [3.0], [5.0]]), boot=200)
    assert np.allclose(mean, [3.0]) and np.allclose(lo, [3.0]) and np.allclose(hi, [3.0]), (mean, lo, hi)
    # Two clusters: the bootstrap respects the cluster mean (3.0).
    mean, lo, hi = cluster_boot(['a', 'a', 'b'], np.array([[1.0], [3.0], [5.0]]), boot=2000)
    assert abs(float(mean[0]) - 3.0) < 1e-9 and float(lo[0]) <= 3.0 <= float(hi[0]), (mean, lo, hi)
    # Vector-valued diffs (as attention layers x metrics rows are).
    mean, lo, hi = cluster_boot(['a', 'b'], np.array([[[1.0, 2.0]], [[3.0, 4.0]]]), boot=500)
    assert mean.shape == (1, 2), mean.shape
    # shift_at: shift across two orthogonal moves is the Euclidean norm.
    z = dict(pos=np.array([10, 11, 12]), bounds=np.array([0, 1, 2]),
             h=np.array([[[0.0], [0.0]], [[3.0], [4.0]], [[6.0], [8.0]]], dtype=np.float32))
    # h row 0 is the first generated token; pos rows follow it (see join-state).
    # pos 10 -> row 1, pos 11 -> row 2: per-layer |diff| is [3, 4].
    assert np.allclose(shift_at(z, 10, 1), [3.0, 4.0]), shift_at(z, 10, 1)
    assert shift_at(z, 10, 0) is None
    # 1-D diffs (the state deepest-layer slice path) carry the same shape rule.
    m1, lo1, hi1 = cluster_boot(['a', 'b'], np.array([2.0, 4.0]), boot=200)
    assert m1.shape == () or np.isscalar(m1) or m1.shape == (2,), m1.shape
    # Cell counts: an empty selection is refused, never zero-filled.
    assert cell_of([]) is None
    assert cell_of([('a', np.array([1.0]))])['n'] == 1
    print('read.py self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='phase', required=True)
    q = sub.add_parser('check')
    q.add_argument('--state-data', type=pathlib.Path, required=True)
    q.add_argument('--state-features', type=pathlib.Path, required=True)
    q.add_argument('--attn-data', type=pathlib.Path, required=True)
    q.add_argument('--attn-features', type=pathlib.Path, required=True)
    q.add_argument('--freeze', type=pathlib.Path, default=FREEZE)
    q.set_defaults(fn=phase_check)
    q = sub.add_parser('read')
    q.add_argument('--state-data', type=pathlib.Path, required=True)
    q.add_argument('--state-features', type=pathlib.Path, required=True)
    q.add_argument('--attn-data', type=pathlib.Path, required=True)
    q.add_argument('--attn-features', type=pathlib.Path, required=True)
    q.add_argument('--freeze', type=pathlib.Path, default=FREEZE)
    q.add_argument('--out', type=pathlib.Path, default=HERE / 'analysis.json')
    q.set_defaults(fn=phase_read)
    sub.add_parser('self-test').set_defaults(fn=self_test)
    args = p.parse_args()
    args.fn(args)


if __name__ == '__main__':
    main()
