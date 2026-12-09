#!/usr/bin/env python3
"""369: how deep must a failure be before the statement, not the proof, is the better next check?

A proving loop that has spent k checks on one statement can spend its next 8 checks on the
original statement (resample) or on its negation (the 323 disproof search). 362 compares the
two at k = 16 on 60 audited-false and 60 audited-true-hard statements, but the audited false
share it uses (60/308 = 19.5%) is imported from the union of the false and hard-true banks, a
case-control sample by construction (critic finding 2). This record measures the same
decision as a function of the depth of failure k on the audited ProofNet# bank itself, from
samples that already exist:

- original-statement samples: 16 per statement, Goedel-ProVer-V2-8B, the frozen protocol
  (T=1.0, top-p 0.95, seed sha256(name/sample)[:8]); the 60 audited-false rows from 197's
  false bank and the 305 audited-true rows from the merged 038/145 ProofNet# runs;
- negation samples: 323's cued-false arm, 16 per false statement; the equal-budget arm is the
  first 8 in the frozen sample-index order.

At depth k the survivors are the statements with no verified sample among indices 0..k-1. Four
rates are measured on the survivors:

    p_k      false share of the survivors                 (prevalence the loop meets)
    q_t(k)   P(a true survivor passes in samples k..k+7)  (resample, true class)
    a_f(k)   P(a false survivor passes in samples k..k+7) (resample, false class; label errors)
    b_f(k)   P(a false survivor is disproved in negation samples 0..7)

At an equal budget of 8 further checks the negation arm's expected verified results are
p_k * b_f(k); the resample arm's are p_k * a_f(k) + (1 - p_k) * q_t(k), and a true statement
cannot be disproved (Lean soundness), so no b_t estimate is needed. The decision margin is

    D_k = p_k * (b_f(k) - a_f(k)) - (1 - p_k) * q_t(k),

positive when the negation search is the better use of the next 8 checks. k = 0..8 are direct
(k+8 <= 16); k = 9..15 use the remaining 16-k draws with the iid model q8 = 1 - (1 - r)^8 and are
secondary; k = 16 is the fresh 362/368 read and is cited, not computed here.

Commands:
  check-data --out F                     join the sources and hash them; writes no estimate
  freeze --out F                         hash this module, the plan, the labels and the sources
  analyse --freeze F --out O             the one declared read; refuses without the freeze
  --self-test                            synthetic checks with hand-computed answers

CPU only; no GPU, Lean, generation, API or model call.
"""
import argparse
import datetime
import hashlib
import json
import math
import random
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABELS = ROOT / 'experiments/197-misformalisation/labels.json'
PLAN = ROOT / 'experiments/369-failure-depth/PLAN.md'
FREEZE = ROOT / 'experiments/369-failure-depth/freeze.json'
OUT = ROOT / 'experiments/369-failure-depth/analysis.json'

FALSE_RUN = Path('data/197-misformalisation/bank-20261124b')
TRUE_RUNS = {
    'valid': Path('data/038-proofnet-valid-20261114'),
    'test': Path('data/145-proofnet-test'),
}
NEG_RUN = Path('work/leansignal-323/cued-false')

SAMPLES = 16     # original-statement samples saved per statement
NEG_SAMPLES = 8  # equal-budget negation arm
FRESH = 8        # further checks spent by either action
K_DIRECT = 8     # k+FRESH <= SAMPLES for direct windows
KNOWN_LABEL_ERROR = 'proofnet_Ireland_Rosen_exercise_2_21'
BOOT = 2000
SEED = 369
AMENDMENT = (
    'reporting amendment 2026-11-26 (after the first frozen read at commit 9e418ef): the first '
    'run wrote the primary curve; this version adds the pre-declared split and label-error '
    'secondaries, the per-depth bootstrap sign share, and the extrapolated bootstrap over every '
    'replicate. A post-verification reporting fix records wall and CPU seconds separately instead '
    'of a wall timer stored under cpu_seconds. The primary estimands, data, seed and shared '
    'statements are unchanged; the direct block is checked identical against the first read.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------- sources
def split_dirs(run, split):
    return Path(run) / 'verify' / split


def source_paths():
    """Every verify directory the read touches, per class and split."""
    return {
        'false': {s: split_dirs(FALSE_RUN, s) for s in ('valid', 'test')},
        'true': {s: split_dirs(TRUE_RUNS[s], s) for s in ('valid', 'test')},
        'negation': {s: split_dirs(NEG_RUN, s) for s in ('valid', 'test')},
    }


def manifest(dirs):
    files = []
    for split, d in sorted(dirs.items()):
        for p in sorted(Path(d).glob('*.jsonl')):
            files.append({'split': split, 'name': p.stem, 'sha': sha_file(p)})
    return files


def manifest_digest(files):
    return sha_text(json.dumps(files, sort_keys=True))


def build_sources():
    """The frozen manifests and the joined population; rejects any incomplete join."""
    labels = json.loads(LABELS.read_text())
    by_name = {r['name']: r for r in labels['rows']}
    paths = source_paths()
    mans = {k: manifest(v) for k, v in paths.items()}

    def passes(dirs):
        out = {}
        for p in sorted(Path(dirs).glob('*.jsonl')):
            samples = [None] * SAMPLES
            for line in p.read_text().splitlines():
                if not line.strip():
                    continue
                row = json.loads(line)
                i = int(row['sample'])
                if i >= SAMPLES or samples[i] is not None:
                    raise SystemExit(f'{p}: bad or duplicate sample {i}')
                samples[i] = bool(row.get('passed'))
            if any(s is None for s in samples):
                raise SystemExit(f'{p}: fewer than {SAMPLES} samples')
            out[p.stem] = samples
        return out

    false_passes, true_passes, neg_passes = {}, {}, {}
    for split, d in paths['false'].items():
        false_passes.update(passes(d))
    for split, d in paths['true'].items():
        true_passes.update(passes(d))
    for split, d in paths['negation'].items():
        neg_passes.update(passes(d))

    false_names, true_names = [], []
    for name, row in by_name.items():
        if row['false'] and not row['conflict']:
            false_names.append(name)
        elif row['in_bank'] and not row['false'] and row['q3'] == 'true':
            true_names.append(name)
    false_names.sort()
    true_names.sort()

    rows = []
    for name in false_names:
        if name not in false_passes:
            raise SystemExit(f'false statement {name} has no original samples')
        if name not in neg_passes:
            raise SystemExit(f'false statement {name} has no negation samples')
        rows.append(dict(name=name, false=True, split=by_name[name]['split'],
                         bits=false_passes[name], neg=neg_passes[name][:NEG_SAMPLES],
                         label_error=(name == KNOWN_LABEL_ERROR)))
    for name in true_names:
        if name not in true_passes:
            raise SystemExit(f'true statement {name} has no original samples')
        rows.append(dict(name=name, false=False, split=by_name[name]['split'],
                         bits=true_passes[name], neg=None, label_error=False))
    if len(false_names) != 60 or len(true_names) != 305:
        raise SystemExit(f'population mismatch: {len(false_names)} false, {len(true_names)} true')
    if len(neg_passes) != 60:
        raise SystemExit(f'negation arm has {len(neg_passes)} statements, expected 60')
    return dict(labels=labels, rows=rows, manifests=mans, paths={
        k: {s: str(d) for s, d in v.items()} for k, v in paths.items()})


# ---------------------------------------------------------------- estimates
def any_in(bits, start, width):
    return any(bits[start:start + width])


def survive(bits, k):
    return not any(bits[:k])


def curve_direct(rows, k):
    """The four survivor rates and the margin at depth k, k+FRESH <= SAMPLES."""
    sf = [r for r in rows if r['false'] and survive(r['bits'], k)]
    st = [r for r in rows if not r['false'] and survive(r['bits'], k)]
    n = len(sf) + len(st)
    if not sf or not st or n == 0:
        return dict(k=k, n=n, n_false=len(sf), n_true=len(st), p=None,
                    q_true=None, a_false=None, b_false=None, neg_rate=None,
                    resample_rate=None, margin=None)
    p = len(sf) / n
    q_t = sum(1 for r in st if any_in(r['bits'], k, FRESH)) / len(st)
    a_f = sum(1 for r in sf if any_in(r['bits'], k, FRESH)) / len(sf)
    b_f = sum(1 for r in sf if any(r['neg'])) / len(sf)
    neg_rate = p * b_f
    resample_rate = p * a_f + (1.0 - p) * q_t
    return dict(k=k, n=n, n_false=len(sf), n_true=len(st), p=p, q_true=q_t, a_false=a_f,
                b_false=b_f, neg_rate=neg_rate, resample_rate=resample_rate,
                margin=neg_rate - resample_rate)


def curve_extrapolated(rows, k):
    """k = 9..15: the 8-check rate under the iid model from the 16-k draws that remain."""
    if not k < SAMPLES:
        raise ValueError('no draws remain for statement-level extrapolation')
    left = SAMPLES - k
    sf = [r for r in rows if r['false'] and survive(r['bits'], k)]
    st = [r for r in rows if not r['false'] and survive(r['bits'], k)]
    n = len(sf) + len(st)
    if not sf or not st:
        return dict(k=k, n=n, n_false=len(sf), n_true=len(st), p=None, q_true=None,
                    a_false=None, b_false=None, neg_rate=None, resample_rate=None,
                    margin=None)
    p = len(sf) / n

    def hit8(r):
        rate = sum(r['bits'][k:]) / left
        return 1.0 - (1.0 - rate) ** FRESH

    q_t = sum(hit8(r) for r in st) / len(st)
    a_f = sum(hit8(r) for r in sf) / len(sf)
    b_f = sum(1 for r in sf if any(r['neg'])) / len(sf)
    neg_rate = p * b_f
    resample_rate = p * a_f + (1.0 - p) * q_t
    return dict(k=k, n=n, n_false=len(sf), n_true=len(st), p=p, q_true=q_t, a_false=a_f,
                b_false=b_f, neg_rate=neg_rate, resample_rate=resample_rate,
                margin=neg_rate - resample_rate)


def switch(direct):
    for row in direct:
        if row['margin'] is not None and row['margin'] > 0.0:
            return row['k']
    return None


def bootstrap(rows, reps=BOOT, seed=SEED):
    """Theorem-level bootstrap within class; the curve is recomputed per replicate.

    The direct margins are collected at every depth. The extrapolated margins are also
    collected at every replicate; the extrapolated *switch* is only meaningful when the
    direct curve did not switch, so it is collected on that subset and reported as such.
    """
    rng = random.Random(seed)
    false = [r for r in rows if r['false']]
    true = [r for r in rows if not r['false']]
    keys = ['p', 'q_true', 'a_false', 'b_false', 'margin']
    direct = {k: {key: [] for key in keys} for k in range(K_DIRECT + 1)}
    ext = {k: {key: [] for key in keys} for k in range(K_DIRECT + 1, SAMPLES)}
    switches, switches_ext = [], []
    for _ in range(reps):
        sample = ([rng.choice(false) for _ in false] + [rng.choice(true) for _ in true])
        d = [curve_direct(sample, k) for k in range(K_DIRECT + 1)]
        for row in d:
            for key in keys:
                if row[key] is not None:
                    direct[row['k']][key].append(row[key])
        s = switch(d)
        switches.append(s)
        e = [curve_extrapolated(sample, k) for k in range(K_DIRECT + 1, SAMPLES)]
        for row in e:
            for key in keys:
                if row[key] is not None:
                    ext[row['k']][key].append(row[key])
        if s is None:
            switches_ext.append(switch(e))
    return direct, ext, switches, switches_ext


def quantiles(values, qs=(0.025, 0.5, 0.975)):
    if not values:
        return [None, None, None]
    v = sorted(values)
    out = []
    for q in qs:
        i = min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))
        out.append(v[i])
    return out


def ci(bs, k, key):
    return quantiles(bs[k][key])


def summarise(boot_direct, boot_ext, switches, switches_ext):
    out = {}
    for k in boot_direct:
        out[str(k)] = {key: ci(boot_direct, k, key)
                       for key in ('p', 'q_true', 'a_false', 'b_false', 'margin')}
        out[str(k)]['share_margin_positive'] = (
            sum(1 for v in boot_direct[k]['margin'] if v > 0.0) / len(boot_direct[k]['margin'])
            if boot_direct[k]['margin'] else None)
    ext = {}
    for k in boot_ext:
        ext[str(k)] = {key: ci(boot_ext, k, key)
                       for key in ('p', 'q_true', 'a_false', 'b_false', 'margin')}
        ext[str(k)]['share_margin_positive'] = (
            sum(1 for v in boot_ext[k]['margin'] if v > 0.0) / len(boot_ext[k]['margin'])
            if boot_ext[k]['margin'] else None)
    direct_share = (sum(1 for s in switches if s is not None) / len(switches)) if switches else None
    ext_vals = [s for s in switches_ext if s is not None]
    return dict(direct={k: v for k, v in out.items()},
                extrapolated={k: v for k, v in ext.items()},
                switch_share_by_8=direct_share,
                switch_extrapolated_median=quantiles(ext_vals, (0.5,))[0] if ext_vals else None,
                switch_extrapolated_share=len(ext_vals) / len(switches_ext) if switches_ext else None,
                switch_extrapolated_n=len(switches_ext))


# ---------------------------------------------------------------- read
def check_freeze(path):
    doc = json.loads(Path(path).read_text())
    pairs = [(doc['module']['path'], doc['module']['sha']),
             (doc['plan']['path'], doc['plan']['sha']),
             (doc['labels']['path'], doc['labels']['sha'])]
    for rel, want in pairs:
        got = sha_file(ROOT / rel)
        if got != want:
            raise SystemExit(f'freeze mismatch: {rel}')
    src = build_sources()
    for key, want in doc['sources'].items():
        got = manifest_digest(src['manifests'][key])
        if got != want['digest']:
            raise SystemExit(f'freeze mismatch: {key} sources changed')
        if len(src['manifests'][key]) != want['files']:
            raise SystemExit(f'freeze mismatch: {key} file count changed')
    return doc


def check_data(args):
    src = build_sources()
    doc = dict(
        created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        population=dict(false=sum(1 for r in src['rows'] if r['false']),
                        true=sum(1 for r in src['rows'] if not r['false']),
                        label_error=KNOWN_LABEL_ERROR),
        sources={k: dict(files=len(v), digest=manifest_digest(v))
                 for k, v in src['manifests'].items()},
        paths=src['paths'],
        samples_per_statement=SAMPLES, negation_samples=NEG_SAMPLES,
    )
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def freeze(args):
    src = build_sources()
    doc = dict(
        created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        module=dict(path='leansignal/analysis/depth_curve.py', sha=sha_file(__file__)),
        plan=dict(path='experiments/369-failure-depth/PLAN.md', sha=sha_file(PLAN)),
        labels=dict(path='experiments/197-misformalisation/labels.json', sha=sha_file(LABELS)),
        sources={k: dict(files=len(v), digest=manifest_digest(v))
                 for k, v in src['manifests'].items()},
        design=dict(samples=SAMPLES, negation_samples=NEG_SAMPLES, fresh=FRESH,
                    direct_through=K_DIRECT, bootstrap=BOOT, seed=SEED,
                    label_error=KNOWN_LABEL_ERROR),
        amendment=AMENDMENT,
    )
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def analyse(args):
    check_freeze(args.freeze)
    if Path(args.out).exists():
        raise SystemExit(f'{args.out} exists: this record takes one read')
    t0 = time.time()
    c0 = time.process_time()
    src = build_sources()
    rows = src['rows']
    direct = [curve_direct(rows, k) for k in range(K_DIRECT + 1)]
    ext = [curve_extrapolated(rows, k) for k in range(K_DIRECT + 1, SAMPLES)]
    boot_direct, boot_ext, switches, switches_ext = bootstrap(rows)
    boot = summarise(boot_direct, boot_ext, switches, switches_ext)
    k_star = switch(direct)
    k_star_ext = switch(ext) if k_star is None else None
    # pre-declared secondaries: split curves and the sensitivity without the label error
    splits = {}
    for split in ('valid', 'test'):
        sub = [r for r in rows if r['split'] == split]
        d = [curve_direct(sub, k) for k in range(K_DIRECT + 1)]
        bd, be, sw, swe = bootstrap(sub, seed=SEED + (1 if split == 'valid' else 2))
        splits[split] = dict(direct=d, switch_depth=switch(d),
                             bootstrap=summarise(bd, be, sw, swe))
    no_error = [r for r in rows if not r['label_error']]
    d_ne = [curve_direct(no_error, k) for k in range(K_DIRECT + 1)]
    bd, be, sw, swe = bootstrap(no_error, seed=SEED + 3)
    sensitivity = dict(excluded=KNOWN_LABEL_ERROR, direct=d_ne, switch_depth=switch(d_ne),
                       bootstrap=summarise(bd, be, sw, swe))
    out = dict(
        created=datetime.datetime.now().astimezone().isoformat(timespec='seconds'),
        population=dict(statements=len(rows),
                        false=sum(1 for r in rows if r['false']),
                        true=sum(1 for r in rows if not r['false'])),
        direct=direct,
        extrapolated=ext,
        switch_depth=k_star,
        switch_depth_rule='frozen plan: first depth whose point margin is positive',
        switch_depth_resolved=next((r['k'] for r in direct
                                    if boot['direct'][str(r['k'])]['share_margin_positive'] is not None
                                    and boot['direct'][str(r['k'])]['share_margin_positive'] >= 0.95), None),
        switch_depth_resolved_rule='reporting amendment: first depth with bootstrap sign share >= 0.95',
        switch_depth_extrapolated=k_star_ext,
        bootstrap=boot,
        secondaries=dict(splits=splits, sensitivity=sensitivity),
        design=dict(samples=SAMPLES, negation_samples=NEG_SAMPLES, fresh=FRESH,
                    direct_through=K_DIRECT, reps=BOOT, seed=SEED),
        sources=src['paths'],
        compute=dict(wall_seconds=round(time.time() - t0, 1),
                     cpu_seconds=round(time.process_time() - c0, 1)),
    )
    Path(args.out).write_text(json.dumps(out, indent=2) + '\n')
    print(f'wrote {args.out}')
    return 0


# ---------------------------------------------------------------- self-test
def self_test():
    # survivors and rates by hand: two false (one neg hit) + two true; at k=0 both true pass
    # inside 0..7 and both false never pass; at k=1 the true rows are gone (they passed at 0).
    rows = [
        dict(false=True, bits=[False] * SAMPLES, neg=[True] + [False] * 7),
        dict(false=True, bits=[False] * SAMPLES, neg=[False] * 8),
        dict(false=False, bits=[True] + [False] * 15, neg=None),
        dict(false=False, bits=[True] + [False] * 15, neg=None),
    ]
    r0 = curve_direct(rows, 0)
    assert (r0['n_false'], r0['n_true']) == (2, 2)
    assert r0['p'] == 0.5 and r0['q_true'] == 1.0 and r0['a_false'] == 0.0
    assert r0['b_false'] == 0.5 and abs(r0['margin'] - (0.25 - 0.5)) < 1e-12
    r1 = curve_direct(rows, 1)
    assert (r1['n_false'], r1['n_true']) == (2, 0) and r1['q_true'] is None
    r8 = curve_direct(rows, 8)
    assert (r8['n_false'], r8['n_true']) == (2, 0)
    # extrapolation: a true survivor with 4 passes in the 8 draws left has q8 = 1 - (1/2)^8
    bits = [False] * 8 + [True, True, True, True, False, False, False, False]
    ext = curve_extrapolated([dict(false=True, bits=[False] * 16, neg=[False] * 8),
                              dict(false=False, bits=bits, neg=None)], 8)
    assert abs(ext['q_true'] - (1.0 - 0.5 ** 8)) < 1e-12, ext
    # the switch finder and the bootstrap machinery run on the synthetic population
    assert switch([dict(k=0, margin=-0.1), dict(k=1, margin=0.0), dict(k=2, margin=0.1)]) == 2
    assert switch([dict(k=0, margin=-0.1)]) is None
    bd, be, sw, swe = bootstrap(rows, reps=20)
    assert len(bd) == K_DIRECT + 1 and len(sw) == 20
    # quantiles on a known list
    assert quantiles([0.0, 1.0, 2.0], (0.0, 0.5, 1.0)) == [0.0, 1.0, 2.0]
    print('depth_curve self-test: OK')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd')
    c = sub.add_parser('check-data')
    c.add_argument('--out', required=True)
    f = sub.add_parser('freeze')
    f.add_argument('--out', required=True)
    a = sub.add_parser('analyse')
    a.add_argument('--freeze', required=True)
    a.add_argument('--out', required=True)
    sub.add_parser('self-test')
    ap.add_argument('--self-test', action='store_true')
    args = ap.parse_args()
    if args.self_test or args.cmd == 'self-test':
        return self_test()
    if args.cmd == 'check-data':
        return check_data(args)
    if args.cmd == 'freeze':
        return freeze(args)
    if args.cmd == 'analyse':
        return analyse(args)
    raise SystemExit('unknown command')


if __name__ == '__main__':
    raise SystemExit(main())
