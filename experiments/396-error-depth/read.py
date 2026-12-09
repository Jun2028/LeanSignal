#!/usr/bin/env python3
"""396: do first-error marks predict mode, depth, cascade and 1-rewrite repairability?

CPU-only read of already-saved outputs (386 map, 361/386b state and attention arrays,
386p multi-site population, 319 reduced-cell outcomes). No GPU, generation, Lean or API
call. Commands (from the repository root):

  python3 experiments/396-error-depth/read.py self-test
  python3 experiments/396-error-depth/read.py analyse

`analyse` refuses to read signals until the population digests, the joined table's sha256
(pinned by the tracked 386 record) and the 319 outcome coverage are proven; any join shortfall
is reported as coverage, never imputed. Later-state coverage is enumerated from the saved table
rows and failure npz, never assumed. All intervals are 95% theorem-clustered bootstrap (2,000
replicates, seed 396); banks are never pooled. No threshold, cut, classifier or verdict is
searched.
"""
import argparse
import collections
import csv
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import error_localisation as EL  # noqa: E402
from leansignal.analysis import failure_class_gap as CG  # noqa: E402
from leansignal.harness.rollouts import read_jsonl  # noqa: E402

RECORD = ROOT / 'experiments' / '396-error-depth'
TABLE = Path('work/leansignal-386-printed/table.csv')  # joined map table (read here)
TOKEN_TABLE = Path('work/leansignal-386-printed/token-table.csv')  # map's token arrays
META = Path('work/leansignal-386-printed/token-table-meta.json')
MAP = Path('work/leansignal-386-printed/record/map.json')
FEAT386 = Path('work/leansignal-386-printed/features')  # map state arrays, b_{T-3}..b_{T+2}
PAIRS361 = Path('work/leansignal-361/data-printed/pairs.json')
PAIRS386B = Path('work/leansignal-386b-attention/data-printed/pairs.json')
FEAT361 = Path('work/leansignal-361/features-printed')
FEAT386B = Path('work/leansignal-386b-attention/features-printed')
POP319 = ROOT / 'experiments' / '319-rloop' / 'population.json'
WORK319 = Path('work/p319-reduced/work')
POP386P = Path('work/leansignal-386p/population.json')
MAP386_RECORD = ROOT / 'experiments' / '386-failure-map' / 'map.json'  # pins table_sha256

SEED = 396
BOOT = 2000
BANKS4 = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')
FIELDS = ('line_logprob', 'line_entropy', 'hs0', 'hs361', 'att_pre_dec', 'att_ent_dec')
DIGEST319 = 'cdfdd12be554123b9c43e8b976646cefe0068a9afc54730d63638a4b4b583aa8'
PAIRS_SHA = '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18'
DEFINITION = ('Descriptive inside-failure and repairability read. 4A: per-bank differences of '
              'first-error marks (token, state, attention) by printed-header class, Spearman '
              'of marks vs survival distance, and multi-error vs single-error differences. '
              '4B: by diagnostic class and by mark rank on 319 Own-arm rescue. Theorem-'
              'clustered 95% intervals; coverage proven, never imputed; no threshold or verdict.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for block in iter(lambda: fh.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def population_digest(rows):
    return hashlib.sha256(
        '\n'.join('%s/%s/%d' % (r['bank'], r['theorem'], r['sample']) for r in rows).encode()
    ).hexdigest()


def norm_sample(sample):
    return str(int(sample)) if str(sample).strip().lstrip('-').isdigit() else str(sample)


def key319(row):
    return (row['bank'], row['theorem'], norm_sample(row['sample']))


def key386(bank, theorem, sample):
    return (bank, theorem, norm_sample(sample))


def rankdata(a):
    a = np.asarray(a, dtype=float)
    order = np.argsort(a, kind='mergesort')
    ranks = np.empty(len(a), dtype=float)
    i = 0
    while i < len(a):
        j = i
        while j + 1 < len(a) and a[order[j + 1]] == a[order[i]]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1
        i = j + 1
    return ranks


def spearman(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) < 3 or np.std(x) == 0 or np.std(y) == 0:
        return float('nan')
    rx, ry = rankdata(x), rankdata(y)
    if np.std(rx) == 0 or np.std(ry) == 0:
        return float('nan')
    return float(np.corrcoef(rx, ry)[0, 1])


def auroc(scores, labels):
    s = np.asarray(scores, dtype=float)
    y = np.asarray(labels, dtype=int)
    pos = s[y == 1]
    neg = s[y == 0]
    if len(pos) == 0 or len(neg) == 0:
        return float('nan')
    wins = 0.0
    for p in pos:
        wins += float(np.sum(neg < p) + 0.5 * np.sum(neg == p))
    return float(wins / (len(pos) * len(neg)))


def wilson(x, n, z=1.959963984540054):
    if n == 0:
        return (float('nan'), float('nan'), float('nan'))
    p = x / n
    den = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (p, cen - half, cen + half)


def clustered_mean(by_thm, rng):
    thms = sorted(by_thm)
    sums = np.array([sum(by_thm[t]) for t in thms], dtype=float)
    counts = np.array([len(by_thm[t]) for t in thms], dtype=float)
    k = len(thms)
    if k == 0:
        return float('nan')
    if k < 2 or rng is None:
        return float(sums.sum() / counts.sum())
    idx = rng.integers(0, k, size=(BOOT, k))
    reps = sums[idx].sum(1) / counts[idx].sum(1)
    return reps


def mean_ci(pairs, seed=SEED):
    by = collections.defaultdict(list)
    for thm, val in pairs:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            continue
        by[thm].append(float(val))
    n = sum(len(v) for v in by.values())
    if n == 0:
        return dict(n=0, n_theorems=0, mean=float('nan'), lo=float('nan'), hi=float('nan'))
    vals = [v for vs in by.values() for v in vs]
    mean = float(np.mean(vals))
    if len(by) < 2:
        return dict(n=n, n_theorems=len(by), mean=mean, lo=mean, hi=mean)
    reps = clustered_mean(by, np.random.default_rng(seed))
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(n=n, n_theorems=len(by), mean=mean, lo=float(lo), hi=float(hi))


def diff_ci(pairs_a, pairs_b, seed=SEED):
    by_a = collections.defaultdict(list)
    by_b = collections.defaultdict(list)
    for thm, val in pairs_a:
        if val is not None and not (isinstance(val, float) and np.isnan(val)):
            by_a[thm].append(float(val))
    for thm, val in pairs_b:
        if val is not None and not (isinstance(val, float) and np.isnan(val)):
            by_b[thm].append(float(val))
    na = sum(len(v) for v in by_a.values())
    nb = sum(len(v) for v in by_b.values())
    if na == 0 or nb == 0:
        return dict(n_a=na, n_b=nb, diff=float('nan'), lo=float('nan'), hi=float('nan'))
    va = [v for vs in by_a.values() for v in vs]
    vb = [v for vs in by_b.values() for v in vs]
    diff = float(np.mean(va) - np.mean(vb))
    if len(by_a) < 2 and len(by_b) < 2:
        return dict(n_a=na, n_b=nb, diff=diff, lo=diff, hi=diff)
    rng = np.random.default_rng(seed)
    thms_a, thms_b = sorted(by_a), sorted(by_b)
    arms = []
    for by in (by_a, by_b):
        thms = sorted(by)
        sums = np.array([sum(by[t]) for t in thms], dtype=float)
        counts = np.array([len(by[t]) for t in thms], dtype=float)
        if len(thms) >= 2:
            idx = rng.integers(0, len(thms), size=(BOOT, len(thms)))
            arms.append(sums[idx].sum(1) / counts[idx].sum(1))
        else:
            arms.append(np.full(BOOT, float(np.mean([v for vs in by.values() for v in vs]))))
    reps = arms[0] - arms[1]
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(n_a=na, n_b=nb, diff=diff, lo=float(lo), hi=float(hi))


def spearman_ci(pairs, seed=SEED):
    rows = [(t, x, y) for t, x, y in pairs if x is not None and y is not None
            and not (isinstance(x, float) and np.isnan(x)) and not (isinstance(y, float) and np.isnan(y))]
    n = len(rows)
    if n < 3:
        return dict(n=n, rho=float('nan'), lo=float('nan'), hi=float('nan'))
    rho = spearman([r[1] for r in rows], [r[2] for r in rows])
    by = collections.defaultdict(list)
    for r in rows:
        by[r[0]].append(r)
    thms = sorted(by)
    if len(thms) < 2:
        return dict(n=n, rho=rho, lo=rho, hi=rho)
    rng = np.random.default_rng(seed)
    reps = []
    for _ in range(BOOT):
        picked = rng.choice(thms, size=len(thms), replace=True)
        xs, ys = [], []
        for t in picked:
            for _, x, y in by[t]:
                xs.append(x)
                ys.append(y)
        r = spearman(xs, ys)
        if r == r:
            reps.append(r)
    if not reps:
        return dict(n=n, rho=rho, lo=float('nan'), hi=float('nan'))
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(n=n, rho=float(rho), lo=float(lo), hi=float(hi))


def auroc_ci(pairs, seed=SEED):
    rows = [(t, s, int(l)) for t, s, l in pairs if s is not None
            and not (isinstance(s, float) and np.isnan(s))]
    n = len(rows)
    npos = sum(1 for r in rows if r[2] == 1)
    if n == 0 or npos == 0 or npos == n:
        return dict(n=n, n_pos=npos, auroc=float('nan'), lo=float('nan'), hi=float('nan'))
    val = auroc([r[1] for r in rows], [r[2] for r in rows])
    by = collections.defaultdict(list)
    for r in rows:
        by[r[0]].append(r)
    thms = sorted(by)
    if len(thms) < 2:
        return dict(n=n, n_pos=npos, auroc=float(val), lo=float(val), hi=float(val))
    rng = np.random.default_rng(seed)
    reps = []
    for _ in range(BOOT):
        picked = rng.choice(thms, size=len(thms), replace=True)
        ss, ll = [], []
        for t in picked:
            for _, s, l in by[t]:
                ss.append(s)
                ll.append(l)
        r = auroc(ss, ll)
        if r == r:
            reps.append(r)
    if not reps:
        return dict(n=n, n_pos=npos, auroc=float(val), lo=float('nan'), hi=float('nan'))
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(n=n, n_pos=npos, auroc=float(val), lo=float(lo), hi=float(hi))


def load_319_population(path=POP319):
    doc = json.loads(Path(path).read_text())
    rows = doc['population']
    if population_digest(rows) != DIGEST319:
        raise SystemExit('319 population digest mismatch: %s' % population_digest(rows)[:12])
    if doc.get('digest') != DIGEST319:
        raise SystemExit('319 population.json digest field mismatch')
    if len(rows) != 826:
        raise SystemExit('319 population size %d, expected 826' % len(rows))
    return rows


def load_319_outcomes(work=WORK319):
    own, proof = {}, {}
    for bank in ('goedel-minif2f', 'goedel-proofnet'):
        for line in open(Path(work) / ('verify-%s.jsonl' % bank)):
            d = json.loads(line)
            k = (bank, d['theorem'], norm_sample(d['sample']))
            if d['arm'] == 'Own':
                own[k] = bool(d['passed'])
            elif d['arm'] == 'Proof':
                proof[k] = bool(d['passed'])
    diag = {}
    for bank in ('goedel-minif2f', 'goedel-proofnet'):
        for line in open(Path(work) / ('diag-%s.jsonl' % bank)):
            d = json.loads(line)
            diag[(bank, d['theorem'], norm_sample(d['sample']))] = d['diagnostic_class']
    return own, proof, diag


def load_386_table(path=TABLE):
    """The joined map table's failure rows, one entry per attempt, and its row count.

    `bounds` keeps every `line_boundary` row by its boundary token, including rows whose shift
    is empty, so the later-state enumeration can count saved shifts without assuming they exist.
    """
    agg = {}
    n_rows = 0
    with open(path, newline='') as fh:
        for r in csv.DictReader(fh):
            n_rows += 1
            if r['role'] != 'failure':
                continue
            k = key386(r['bank'], r['theorem'], r['sample'])
            row = agg.setdefault(k, dict(line_lp=[], line_ent=[], rel=None, n_tokens=None,
                                         target_token=None, line_tokens=None, target_line=None,
                                         hs={}, bounds={}))
            if r['region'] == 'line':
                row['line_lp'].append(float(r['logprob']))
                row['line_ent'].append(float(r['entropy']))
                if row['line_tokens'] is None:
                    row['line_tokens'] = int(r['line_tokens'])
            elif r['region'] == 'line_boundary':
                try:
                    li = int(r['line_index'])
                    tok = int(r['token_index'])
                except (ValueError, TypeError):
                    continue
                hs = float(r['hs_shift_l4']) if r['hs_shift_l4'] else None
                hf = float(r['hs_from_first_l4']) if r['hs_from_first_l4'] else None
                if hs is not None:
                    row['hs'][li] = hs
                row['bounds'][tok] = dict(line_index=li, hs_shift_l4=hs, hs_from_first_l4=hf)
            if row['rel'] is None:
                row['rel'] = float(r['rel'])
                row['n_tokens'] = int(r['n_tokens'])
                row['target_token'] = int(r['target_token'])
                row['target_line'] = int(r['target_line'])
    out = {}
    for k, row in agg.items():
        if row['line_lp'] and row['rel'] is not None:
            out[k] = dict(line_logprob=float(np.mean(row['line_lp'])),
                          line_entropy=float(np.mean(row['line_ent'])),
                          rel=row['rel'], n_tokens=row['n_tokens'],
                          target_token=row['target_token'], line_tokens=row['line_tokens'],
                          target_line=row['target_line'], bounds=row['bounds'],
                          hs0=row['hs'].get(0), hs_m1=row['hs'].get(-1), hs_p1=row['hs'].get(1))
    return out, n_rows


def load_classes_386(fail_keys):
    msgs = {}
    for bank in BANKS4:
        cfg = EL.BANKS[bank]
        run, split = Path(cfg['run']), cfg['split']
        for p in sorted((run / 'verify' / split).glob('*.jsonl')):
            for r in read_jsonl(p):
                msgs[(bank, p.stem, norm_sample(r['sample']))] = r.get('messages') or ''
    out = {}
    for k in fail_keys:
        if k not in msgs:
            raise SystemExit('no verifier row for 386 failure %s' % (k,))
        out[k] = CG.class_of_printed(msgs[k])
    return out


def load_386p(path=POP386P):
    doc = json.loads(Path(path).read_text())
    by_key = {}
    n_later = 0
    for a in doc['attempts']:
        by_key[(a['bank'], a['name'], norm_sample(a['sample']))] = a
        n_later += max(0, len(a['sites']) - 1)
    return dict(attempts=doc['attempts'], by_key=by_key, counts=doc['counts'],
                n_sites=sum(len(a['sites']) for a in doc['attempts']), n_later=n_later)


def load_pairs361(path=PAIRS361):
    doc = json.loads(Path(path).read_text())
    targets = {}
    for bank, v in doc['banks'].items():
        for pair in v['pairs']:
            targets[(bank, pair['name'], norm_sample(pair['sample']))] = int(pair['target'])
    return targets


def load_pairs386b(path=PAIRS386B):
    doc = json.loads(Path(path).read_text())
    qlines = {}
    for bank, v in doc['banks'].items():
        for pair in v['pairs']:
            qlines[(bank, pair['name'], norm_sample(pair['sample']))] = pair['qlines']
    return qlines


def hs361_norm(bank, name, sample, target, base=FEAT361):
    fam = 'deepseek' if bank.startswith('deepseek') else 'goedel'
    fp = base / fam / ('%s.%s.%s.npz' % (bank, name, sample))
    if not fp.exists():
        return None
    try:
        z = np.load(fp)
        h = np.asarray(z['h'], dtype=np.float32)
        ts = [int(x) for x in z['targets']]
    except Exception:
        return None
    if target not in ts:
        return None
    idx = 1 + ts.index(target)
    if idx >= h.shape[0]:
        return None
    delta = h[idx, -1, :] - h[0, -1, :]
    return float(np.linalg.norm(delta))


def attention_marks(bank, name, sample, qlines, base=FEAT386B):
    fam = 'deepseek' if bank.startswith('deepseek') else 'goedel'
    fp = base / fam / ('%s.%s.%s.npz' % (bank, name, sample))
    if not fp.exists() or (bank, name, sample) not in qlines:
        return {}
    try:
        z = np.load(fp)
        frames = [int(x) for x in z['frames']]
        lines = [int(x) for x in z['lines']]
        mass = np.asarray(z['mass'], dtype=np.float32)
        ent = np.asarray(z['entropy'], dtype=np.float32)
    except Exception:
        return {}
    index = {(p, L): i for i, (p, L) in enumerate(zip(frames, lines))}
    out = {}
    deepest = mass.shape[1] - 1
    for label in ('dec', '0'):
        if label not in (qlines.get((bank, name, sample)) or {}):
            continue
        d = qlines[(bank, name, sample)][label]
        idx = [index.get((p, d['line'])) for p in range(d['q'][0], d['q'][1])]
        if not idx or any(v is None for v in idx):
            continue
        m = mass[idx].mean(0).mean(1)[deepest] if False else mass[np.asarray(idx)][:, deepest, :, :].mean(0).mean(0)
        e = ent[np.asarray(idx)][:, deepest, :].mean(0).mean(0)
        out['att_pre_%s' % label] = float(m[0])
        out['att_ent_%s' % label] = float(e)
    return out


def rank_split(rows, key):
    """Lower and upper halves of `rows` in `key` order; ties keep the input order."""
    ordered = sorted(rows, key=key)
    half = len(ordered) // 2
    return ordered[:half], ordered[half:]


def npz_positions(path):
    """Output-relative boundary tokens stored in one 386 map state array, or None if absent."""
    if not Path(path).exists():
        return None
    try:
        z = np.load(path)
        prompt = int(z['prompt_tokens'])
        return [int(p) - prompt for p in z['pos']]
    except Exception as exc:
        raise SystemExit('cannot read map state array %s: %s' % (path, exc))


def npz_has_boundary(path, boundary):
    """True when the npz stores a hidden-state row for this output-relative boundary token."""
    try:
        z = np.load(path)
        pos = [int(p) - int(z['prompt_tokens']) for p in z['pos']]
        rows = int(z['h'].shape[0])
    except Exception as exc:
        raise SystemExit('cannot read map state array %s: %s' % (path, exc))
    return boundary in pos and pos.index(boundary) + 1 < rows


def later_state_coverage(table, p386, features=FEAT386):
    """Enumerate the 386p later sites whose boundary state is actually saved.

    A later site is site k>=2 in Lean's print order; Lean prints an enclosing `unsolved goals`
    summary after its tactic errors, so a later site can lie before the first error in the source.
    Its boundary is the token before its span start. The joined table saves shift rows for line
    indexes -2..+2 relative to the first error, and a failure npz saves the boundaries
    b_{T-3}..b_{T+2}. A later site is covered only when one of those saved positions is its own
    boundary. Attempts outside the 386 map have neither artifact, hence no coverage.
    """
    row_hits, state_hits = [], []
    attempts_with_npz = later_in_npz = 0
    for a in p386['attempts']:
        k = (a['bank'], a['name'], norm_sample(a['sample']))
        row = table.get(k)
        fp = features / ('deepseek' if k[0].startswith('deepseek') else 'goedel') / (
            '%s.%s.%s.npz' % k)
        pos = npz_positions(fp)
        saved = set(pos or ())
        if pos is not None:
            attempts_with_npz += 1
        for s in a['sites'][1:]:
            if pos is not None:
                later_in_npz += 1
            tok = int(s['span'][0]) - 1
            hit = dict(bank=k[0], theorem=k[1], sample=k[2], k=int(s['k']), grid=int(s['grid']),
                       offset=int(s['grid']) - row['target_line'] if row else None, token=tok)
            if row is not None:
                b = row['bounds'].get(tok)
                if b is not None and b['hs_shift_l4'] is not None \
                        and b['hs_from_first_l4'] is not None:
                    row_hits.append(dict(hit, line_index=b['line_index']))
            if pos is not None and tok in saved and npz_has_boundary(fp, tok):
                state_hits.append(hit)
    n_later = p386['n_later']

    def by(field, hits):
        return {str(v): n for v, n in
                sorted(collections.Counter(h[field] for h in hits).items())}

    def ordered(hits):
        return sorted(hits, key=lambda h: (h['bank'], h['theorem'], h['sample'], h['k']))

    return dict(
        later_sites=n_later,
        attempts_with_failure_npz=attempts_with_npz,
        later_sites_in_npz_attempts=later_in_npz,
        table_boundary_rows_for_later=len(row_hits),
        table_boundary_row_coverage=len(row_hits) / n_later,
        table_boundary_row_line_indexes=by('line_index', row_hits),
        table_boundary_rows=ordered(row_hits),
        saved_boundary_states_for_later=len(state_hits),
        saved_boundary_state_coverage=len(state_hits) / n_later,
        saved_boundary_state_grid_offsets=by('offset', state_hits),
        saved_boundary_states=ordered(state_hits),
        note='Enumerated from the saved artifacts, never assumed. The joined table saves the '
             'line_boundary shifts at line indexes -2..+2 and a failure npz the boundaries '
             'b_{T-3}..b_{T+2}, so a later site is covered only when its boundary token is one '
             'of those positions. The 8 table rows (all at grid T+2) are a subset of the 79 npz '
             'states: 71 more sit at grid T-3 and are mostly the enclosing unsolved-goals '
             'summaries Lean prints after its tactic errors (later in print order, earlier in '
             'the source). Only the 967 attempts that are also 386 map failures have either '
             'artifact. Both counts are too few for a later-line state comparison, so none is '
             'made; the later token dip is 386p (record), not re-measured here.')


def self_test():
    assert abs(spearman([1, 2, 3, 4], [1, 2, 3, 4]) - 1.0) < 1e-9
    assert abs(spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1.0) < 1e-9
    assert abs(auroc([0.1, 0.2, 0.9, 0.8], [0, 0, 1, 1]) - 1.0) < 1e-9
    assert abs(auroc([0.9, 0.8, 0.1, 0.2], [0, 0, 1, 1]) - 0.0) < 1e-9
    assert norm_sample(3) == '3' and norm_sample('003') == '3'
    p, lo, hi = wilson(1, 10)
    assert abs(p - 0.1) < 1e-9 and lo <= p <= hi and hi - lo > 0.05
    mc = mean_ci([('t1', 1.0), ('t1', 3.0), ('t2', 2.0)])
    assert abs(mc['mean'] - 2.0) < 1e-9 and mc['n'] == 3 and mc['lo'] <= mc['mean'] <= mc['hi']
    dc = diff_ci([('t1', 2.0)], [('t1', 1.0), ('t2', 1.2)])
    assert dc['diff'] > 0 and dc['n_a'] == 1
    assert CG.class_of_printed('Candidate.lean:1:1: error: unsolved goals') == 'unsolved-goals'
    assert population_digest([dict(bank='b', theorem='t', sample=0)]) == \
        hashlib.sha256(b'b/t/0').hexdigest()
    low, high = rank_split([3, 1, 4, 2], key=lambda x: x)
    assert low == [1, 2] and high == [3, 4]
    with tempfile.TemporaryDirectory() as tmp:
        fam = Path(tmp) / 'goedel'
        fam.mkdir()
        np.savez(fam / 'b.t.0.npz', h=np.zeros((4, 1, 1), dtype=np.float32),
                 pos=np.array([210, 300, 310]), prompt_tokens=np.array(100),
                 output_tokens=np.array(300))
        fx_table = {('b', 't', '0'): dict(
            target_line=5,
            bounds={200: dict(line_index=2, hs_shift_l4=1.0, hs_from_first_l4=2.0),
                    300: dict(line_index=3, hs_shift_l4=None, hs_from_first_l4=None)})}
        fx_386p = dict(attempts=[
            dict(bank='b', name='t', sample='0', sites=[
                dict(k=1, grid=5, span=[101, 105]),
                dict(k=2, grid=7, span=[201, 205]),
                dict(k=3, grid=9, span=[501, 505])]),
            dict(bank='b', name='u', sample='0', sites=[
                dict(k=1, grid=5, span=[101, 105]),
                dict(k=2, grid=7, span=[201, 205])])],
            n_sites=5, n_later=3)
        cov = later_state_coverage(fx_table, fx_386p, features=Path(tmp))
        assert cov['later_sites'] == 3 and cov['attempts_with_failure_npz'] == 1
        assert cov['table_boundary_rows_for_later'] == 1
        assert cov['saved_boundary_states_for_later'] == 1
        assert cov['saved_boundary_state_grid_offsets'] == {'2': 1}
        assert cov['table_boundary_rows'][0]['line_index'] == 2
    print('self-test ok')
    return 0


def analyse():
    import time
    t0 = time.monotonic()
    meta = json.loads(META.read_text())
    map386 = json.loads(MAP386_RECORD.read_text())
    table_sha = sha_file(TABLE)
    if table_sha != map386['provenance']['table_sha256']:
        raise SystemExit('joined map table %s sha256 %s != 386 map provenance %s' % (
            TABLE.name, table_sha[:12], map386['provenance']['table_sha256'][:12]))
    token_sha = sha_file(TOKEN_TABLE)
    if token_sha != meta['sha256']:
        raise SystemExit('token table %s sha256 %s != token-table-meta.json %s' % (
            TOKEN_TABLE.name, token_sha[:12], meta['sha256'][:12]))
    if meta.get('token_table') != str(TOKEN_TABLE):
        raise SystemExit('token-table-meta.json names %s, read %s' % (
            meta.get('token_table'), TOKEN_TABLE))
    mp = json.loads(MAP.read_text())
    if mp['provenance']['pairs_sha256'] != PAIRS_SHA:
        raise SystemExit('map pairs digest mismatch')
    rows319 = load_319_population()
    own, proof, diag = load_319_outcomes()
    for r in rows319:
        if key319(r) not in own:
            raise SystemExit('missing Own outcome for 319 attempt %s' % (key319(r),))
    table, n_table_rows = load_386_table()
    if n_table_rows != int(map386['provenance']['table_rows']):
        raise SystemExit('joined map table has %d rows, 386 map provenance %d' % (
            n_table_rows, int(map386['provenance']['table_rows'])))
    want = sum(v['failures'] for v in mp['population'].values())
    if len(table) != want:
        raise SystemExit('386 table failures %d, map expects %d' % (len(table), want))
    classes = load_classes_386(list(table))
    p386 = load_386p()
    t361 = load_pairs361()
    q386 = load_pairs386b()

    hs361, att = {}, {}
    for k in table:
        if k in t361:
            v = hs361_norm(k[0], k[1], k[2], t361[k])
            if v is not None:
                hs361[k] = v
    for k in table:
        if k in q386:
            m = attention_marks(k[0], k[1], k[2], q386)
            if m:
                att[k] = m

    def get_mark(k, field):
        if field == 'hs361':
            return hs361.get(k)
        if field.startswith('att_'):
            return att.get(k, {}).get(field)
        return table.get(k, {}).get(field)

    def mark_pairs(keys, field):
        return [(k[1], get_mark(k, field)) for k in keys if get_mark(k, field) is not None]

    def cell_report(a_keys, b_keys, fields):
        return {f: diff_ci(mark_pairs(a_keys, f), mark_pairs(b_keys, f)) for f in fields}

    A = dict(population=dict(failures=len(table), banks=list(BANKS4)), by_bank={})
    for bank in BANKS4:
        keys = [k for k in table if k[0] == bank]
        tac = [k for k in keys if classes[k] == 'tactic-failed']
        uns = [k for k in keys if classes[k] == 'unsolved-goals']
        multi = [k for k in keys if k in p386['by_key']]
        single = [k for k in keys if k not in p386['by_key']]
        casc = [k for k in multi if any(s['cascade'] != 'independent' for s in p386['by_key'][k]['sites'][1:])]
        indep = [k for k in multi if k not in set(casc)]
        def med(ds):
            vals = sorted(table[k]['n_tokens'] for k in ds)
            return vals[len(vals)//2] if vals else None
        def medrel(ds):
            vals = sorted(table[k]['rel'] for k in ds)
            return vals[len(vals)//2] if vals else None
        def sp(field):
            pairs = []
            for k in keys:
                v = get_mark(k, field)
                if v is not None:
                    pairs.append((k[1], table[k]['rel'], v))
            return spearman_ci(pairs)
        low_keys, high_keys = rank_split(keys, key=lambda k: (table[k]['rel'], k))
        depth_split = {}
        for f in FIELDS:
            low, high = mark_pairs(low_keys, f), mark_pairs(high_keys, f)
            depth_split[f] = dict(n_lower=len(low), n_upper=len(high),
                                  lower=mean_ci(low), upper=mean_ci(high),
                                  higher_minus_lower=diff_ci(high, low))
        A['by_bank'][bank] = dict(
            n=len(keys), n_tactic=len(tac), n_unsolved=len(uns),
            n_multi=len(multi), n_single=len(single),
            class_counts=dict(collections.Counter(classes[k] for k in keys)),
            mode=cell_report(tac, uns, FIELDS),
            depth={f: sp(f) for f in FIELDS},
            depth_median_split=dict(
                median_rel=float(np.median([table[k]['rel'] for k in keys])),
                lower_max=table[low_keys[-1]]['rel'] if low_keys else None,
                upper_min=table[high_keys[0]]['rel'] if high_keys else None,
                marks=depth_split),
            cascade=cell_report(multi, single, ('line_logprob', 'hs0')),
            cascade_split=cell_report(casc, indep, ('line_logprob', 'hs0')),
            n_cascade=len(casc), n_independent=len(indep),
            lengths=dict(med_n_tactic=med(tac), med_n_unsolved=med(uns),
                         med_rel_tactic=medrel(tac), med_rel_unsolved=medrel(uns),
                         med_n_multi=med(multi), med_n_single=med(single)),
        )
    later = dict(n_sites=p386['n_sites'], n_later=p386['n_later'])
    A['later_state_coverage'] = later_state_coverage(table, p386)
    A['later_token_dip_ref'] = dict(word=-0.079, line=-0.031,
                                    note='386p word/line later refused-step delta, cited.')

    B = dict(population=dict(attempts=826, mini=278, proofnet=548, digest=DIGEST319), by_bank={})
    joined = [r for r in rows319 if key319(r) in table]
    B['coverage'] = dict(joined=len(joined), total=826,
                         coverage=len(joined) / 826.0,
                         mini_joined=sum(1 for r in joined if r['bank'] == 'goedel-minif2f'),
                         proofnet_joined=sum(1 for r in joined if r['bank'] == 'goedel-proofnet'),
                         with_361=sum(1 for r in joined if key319(r) in hs361),
                         with_attention=sum(1 for r in joined if key319(r) in att))
    E2C = {'tactic_failure': 'tactic-failed', 'unsolved_goals': 'unsolved-goals',
           'unknown_identifier': 'unknown-name', 'parse_error': 'parse'}
    rows319s = [dict(bank=r['bank'], theorem=r['theorem'], sample=norm_sample(r['sample']),
                     own=own[key319(r)], proof=proof.get(key319(r)),
                     cls=E2C.get(diag.get(key319(r)), 'other'), raw=diag.get(key319(r))) for r in rows319]

    def class_cell(rows):
        p, lo, hi = wilson(sum(r['own'] for r in rows), len(rows))
        return dict(n=len(rows), pass_rate=p, lo=lo, hi=hi,
                    n_own_only=sum(1 for r in rows if r['own'] and r['proof'] is False))

    for bank in ('goedel-minif2f', 'goedel-proofnet'):
        br = [r for r in rows319s if r['bank'] == bank]
        B['by_bank'][bank] = dict(
            n=len(br), own_pass=sum(r['own'] for r in br),
            own_rate=wilson(sum(r['own'] for r in br), len(br)),
            by_class={cls: class_cell([r for r in br if r['cls'] == cls])
                      for cls in sorted({r['cls'] for r in br})})
    B['pooled'] = dict(
        n=len(rows319s), own_pass=sum(r['own'] for r in rows319s),
        own_rate=wilson(sum(r['own'] for r in rows319s), len(rows319s)),
        by_class={cls: class_cell([r for r in rows319s if r['cls'] == cls])
                  for cls in sorted({r['cls'] for r in rows319s})})

    def half_cell(rows):
        p, lo, hi = wilson(sum(r['own'] for r in rows), len(rows))
        return dict(n=len(rows), n_own=sum(r['own'] for r in rows), pass_rate=p, lo=lo, hi=hi)

    signal = {}
    for field in FIELDS:
        rows = [dict(r, mark=float(get_mark((r['bank'], r['theorem'], r['sample']), field)))
                for r in rows319s
                if get_mark((r['bank'], r['theorem'], r['sample']), field) is not None]
        cell = auroc_ci([(r['theorem'], r['mark'], int(r['own'])) for r in rows])
        cell['spearman'] = spearman_ci([(r['theorem'], r['mark'], int(r['own'])) for r in rows])
        low, high = rank_split(rows, key=lambda r: (r['mark'], r['bank'], r['theorem'], r['sample']))
        cell['median_split'] = dict(median=float(np.median([r['mark'] for r in rows])),
                                    lower=half_cell(low), upper=half_cell(high))
        signal[field] = cell
    B['signal'] = signal
    doc = dict(analysis='396-error-depth', date='2026-11-28', definition=DEFINITION,
               provenance=dict(table_sha256=table_sha, token_table_sha256=token_sha,
                               pairs_sha256=PAIRS_SHA, digest319=DIGEST319, seed=SEED, boot=BOOT,
                               plan_sha256=sha_file(RECORD / 'PLAN.md')),
               checks=dict(table_sha256_match=True, token_table_sha256_match=True,
                           table_rows=n_table_rows, map_pairs_sha256_match=True,
                           population_319_digest_match=True, plan_sha256_pinned=False),
               later=later, coverage_4B=B['coverage'],
               q4A=A, q4B=B,
               cpu_wall_seconds=round(time.monotonic() - t0, 1))
    (RECORD / 'analysis.json').write_text(json.dumps(doc, indent=1) + '\n')
    print('wrote %s (%.1fs)' % (RECORD / 'analysis.json', doc['cpu_wall_seconds']))
    return 0


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    sub.add_parser('self-test')
    sub.add_parser('analyse')
    a = p.parse_args()
    sys.exit(self_test() if a.cmd == 'self-test' else analyse())
