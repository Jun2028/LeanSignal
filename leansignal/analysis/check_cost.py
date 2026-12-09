#!/usr/bin/env python3
"""377: the price side of retry-or-refute -- what one check costs in tokens and Lean CPU.

Record 369 compares eight further checks spent retrying a failed statement with eight spent
searching its negation. The two actions are different tasks, so their checks need not cost the
same. This module prices both on the *saved* draws 369 already reads -- no generation, no Lean
run, no model call -- and asks how much of the +1.9-per-100 margin at eight failures survives at
equal token cost and at equal Lean CPU cost.

Definitions and the reading rule are frozen in experiments/377-check-cost/PLAN.md before this
read. Population and pass bits are record 369's `depth_curve.build_sources()` output; prices come
from the saved generation rows (`output_tokens`, `prompt_tokens`) and verify rows (`cpu_seconds`)
of the same draws. The read must reproduce 369's direct table before reporting anything.

Commands:
  freeze         hash plan, module, 369's module and every source directory; write freeze.json
  check-freeze   re-hash against the live paths
  analyse        the frozen read; write analysis.json
  self-test      synthetic checks with hand-computed answers
"""
import argparse
import hashlib
import json
import math
import random
import resource
import time
from pathlib import Path

from leansignal.analysis import depth_curve as dc

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/377-check-cost'
PLAN = RECORD / 'PLAN.md'
FREEZE = RECORD / 'freeze.json'
OUT = RECORD / 'analysis.json'
DEPTH_MODULE = REPO / 'leansignal/analysis/depth_curve.py'

FALSE_RUN = dc.FALSE_RUN
TRUE_RUNS = dc.TRUE_RUNS
NEG_RUN = dc.NEG_RUN
GUARD_RUN = dc.NEG_RUN.parent / 'cued-true'

SAMPLES = 16
NEG_SAMPLES = 8
FRESH = 8
PRIMARY_K = 8
POINT_K = 5
BOOT = 2000
SEED = 377
A40_TOKENS_PER_SECOND = 81.5   # 323's saved A40 test-tail job: 2,129,650 tokens / 26,136 s
A40_SOURCE = ('323 cued-false test: 2,129,650 output tokens in 26,136 s = 81.5 tok/s at '
              '--max-num-seqs 4 (generate-test-1795618591874230510.json)')
LABEL_ERROR = dc.KNOWN_LABEL_ERROR


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------- sources
def source_dirs():
    """Every generation and verify directory the read touches, per cell."""
    return {
        'false': {s: {'gen': FALSE_RUN / 'gen' / s, 'verify': FALSE_RUN / 'verify' / s}
                  for s in ('valid', 'test')},
        'true': {s: {'gen': TRUE_RUNS[s] / 'gen' / s, 'verify': TRUE_RUNS[s] / 'verify' / s}
                 for s in ('valid', 'test')},
        'negation': {s: {'gen': NEG_RUN / 'gen' / s, 'verify': NEG_RUN / 'verify' / s}
                     for s in ('valid', 'test')},
        'guard': {s: {'gen': GUARD_RUN / 'gen' / s, 'verify': GUARD_RUN / 'verify' / s}
                  for s in ('valid', 'test')},
    }


def manifest(dirs):
    files = []
    for cell, splits in sorted(dirs.items()):
        for split, kinds in sorted(splits.items()):
            for kind, d in sorted(kinds.items()):
                for p in sorted(Path(d).glob('*.jsonl')):
                    files.append({'cell': cell, 'split': split, 'kind': kind, 'name': p.stem,
                                  'sha': sha_file(p)})
    return files


def manifest_digest(files):
    return sha_text(json.dumps(files, sort_keys=True))


def source_summary(files):
    """Counts and digests per (cell, kind), for the frozen manifest and the analysis."""
    out = {}
    for cell in sorted({f['cell'] for f in files}):
        for kind in ('gen', 'verify'):
            subset = [f for f in files if f['cell'] == cell and f['kind'] == kind]
            out['%s_%s' % (cell, kind)] = dict(
                files=len(subset), digest=manifest_digest(subset) if subset else None)
    return out


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def first_per_sample(rows):
    out = {}
    for row in rows:
        out.setdefault(int(row['sample']), row)
    return out


def load_run(base, splits=('valid', 'test')):
    """{name: {'gen': {sample: row}, 'verify': {sample: row}}} for one bank."""
    out = {}
    for split in splits:
        for kind in ('gen', 'verify'):
            d = Path(base) / kind / split
            if not d.exists():
                raise SystemExit('missing source directory %s' % d)
            for path in sorted(d.glob('*.jsonl')):
                bank = out.setdefault(path.stem, {'gen': {}, 'verify': {}})
                for sample, row in first_per_sample(read_rows(path)).items():
                    if sample in bank[kind]:
                        raise SystemExit('%s: duplicate %s sample %d' % (path.stem, kind, sample))
                    bank[kind][sample] = row
    return out


def load_prices():
    """The four price cells, keyed by statement name, aligned to the population."""
    return dict(false=load_run(FALSE_RUN),
                true={**load_run(TRUE_RUNS['valid'], ('valid',)),
                      **load_run(TRUE_RUNS['test'], ('test',))},
                negation=load_run(NEG_RUN), guard=load_run(GUARD_RUN))


def arrays(bank, name, samples):
    rec = bank.get(name)
    if rec is None:
        raise SystemExit('%s: no source rows' % name)
    tokens, prompts, cpus = [], [], []
    for s in samples:
        g = rec['gen'].get(s)
        if g is None or 'output_tokens' not in g:
            raise SystemExit('%s: generation sample %d missing' % (name, s))
        tokens.append(float(g['output_tokens']))
        prompts.append(float(g.get('prompt_tokens', 0)))
        v = rec['verify'].get(s)
        if v is None:
            raise SystemExit('%s: verify sample %d missing' % (name, s))
        cpu = v.get('cpu_seconds')
        cpus.append(float(cpu) if cpu is not None else 0.0)
    return dict(tokens=tokens, prompts=prompts, cpus=cpus)


def build_prices():
    """Join the population to its per-sample token, prompt and Lean-CPU prices."""
    src = dc.build_sources()
    banks = load_prices()
    rows = []
    for r in src['rows']:
        rows.append(dict(
            name=r['name'], false=r['false'], split=r['split'], label_error=r['label_error'],
            bits=r['bits'], neg=r['neg'],
            original=arrays(banks['false' if r['false'] else 'true'], r['name'],
                            range(SAMPLES)),
            negation=arrays(banks['negation'], r['name'], range(NEG_SAMPLES)) if r['false']
            else None))
    guards = []
    for name in sorted(banks['guard']):
        if len(banks['guard'][name]['gen']) != NEG_SAMPLES:
            raise SystemExit('guard %s: %d generation samples, expected %d'
                             % (name, len(banks['guard'][name]['gen']), NEG_SAMPLES))
        guards.append(dict(name=name, negation=arrays(banks['guard'], name, range(NEG_SAMPLES))))
    if len(guards) != 60:
        raise SystemExit('guard is %d statements, expected 60' % len(guards))
    counts = dict(population=len(rows), false=sum(r['false'] for r in rows),
                  true=sum(not r['false'] for r in rows), guard=len(guards),
                  draws_original=len(rows) * SAMPLES,
                  draws_negation=sum(r['false'] for r in rows) * NEG_SAMPLES +
                  len(guards) * NEG_SAMPLES)
    return dict(rows=rows, guards=guards, counts=counts, sources=src['manifests'],
                paths=src['paths'])


# ---------------------------------------------------------------- statistics
def mean(xs):
    return sum(xs) / len(xs) if xs else None


def rate(rows, key, start, width):
    """Fraction of rows with any pass in bits[start:start+width]."""
    if not rows:
        return None
    return sum(1 for r in rows if any(r[key][start:start + width])) / len(rows)


def interp_rate(rows, key, start, width):
    """Any-pass rate for a real width, linear between the integer-width values."""
    lo, hi = int(math.floor(width)), int(math.ceil(width))
    a = rate(rows, key, start, lo)
    if hi == lo:
        return a
    return a + (width - lo) * (rate(rows, key, start, hi) - a)


def survivors(rows, k):
    return [r for r in rows if not any(r['bits'][:k])]


def mean_price(records, cell, samples, key='tokens'):
    """Mean per-draw price over the given statements and samples (zero Lean seconds count)."""
    values = [rec[cell][key][s] for rec in records for s in samples]
    return mean(values)


def read_once(rows, guards, k):
    """All quantities for one depth; reproducible on resampled populations."""
    false = [r for r in rows if r['false']]
    true = [r for r in rows if not r['false']]
    fs, ts = survivors(false, k), survivors(true, k)
    if not fs or not ts:
        return None
    n = len(fs) + len(ts)
    p = len(fs) / n
    q_t = rate(ts, 'bits', k, FRESH)
    a_f = rate(fs, 'bits', k, FRESH)
    b_f = rate(fs, 'neg', 0, NEG_SAMPLES)
    margin = p * (b_f - a_f) - (1 - p) * q_t
    window = range(k, k + FRESH)
    neg_all = range(NEG_SAMPLES)

    def prices(key):
        t_rf = mean_price(fs, 'original', window, key)
        t_rt = mean_price(ts, 'original', window, key)
        t_nf = mean_price(false, 'negation', neg_all, key)
        t_nt = mean_price(guards, 'negation', neg_all, key)
        c_r = p * t_rf + (1 - p) * t_rt
        c_n = p * t_nf + (1 - p) * t_nt
        return dict(retry=c_r, refutation=c_n, rho=c_r / c_n if c_n else None,
                    retry_false=t_rf, retry_true=t_rt,
                    refutation_false=t_nf, refutation_true=t_nt)

    def matched(rho):
        """The equal-token margin: eight retry checks' budget buys 8*rho refutation checks."""
        m = max(0.0, min(float(NEG_SAMPLES), FRESH * rho))
        b_m = interp_rate(fs, 'neg', 0, m)
        return dict(m=m, capped=(FRESH * rho > NEG_SAMPLES), b_false_m=b_m,
                    margin=p * (b_m - a_f) - (1 - p) * q_t)

    def break_even():
        """m* where the equal-token margin hits zero, or None if no crossing in 0..8."""
        target = a_f + (1 - p) * q_t / p
        top = interp_rate(fs, 'neg', 0, float(NEG_SAMPLES))
        if target > top or target <= 0:
            return None
        lo, hi = 0.0, float(NEG_SAMPLES)
        for _ in range(80):
            mid = (lo + hi) / 2
            if interp_rate(fs, 'neg', 0, mid) < target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    tokens, lean = prices('tokens'), prices('cpus')
    m_star = break_even()
    for cell in (tokens, lean):
        cell_m = matched(cell['rho'])
        cell.update(m=cell_m['m'], capped=cell_m['capped'],
                    b_false_m=cell_m['b_false_m'], margin_cost=cell_m['margin'])
        if m_star:
            cell.update(break_even_m=m_star, price_tolerance=FRESH / m_star)
        else:
            cell.update(break_even_m=None, price_tolerance=None)

    def per_result(cost_r, cost_n):
        proofs, disproofs = (1 - p) * q_t, p * b_f
        if not proofs or not disproofs:
            return None
        per_proof = FRESH * cost_r / proofs
        per_disproof = FRESH * cost_n / disproofs
        return dict(tokens_per_proof=per_proof, tokens_per_disproof=per_disproof,
                    ratio=per_proof / per_disproof)

    return dict(k=k, n=n, n_false=len(fs), n_true=len(ts), p=p, q_true=q_t,
                a_false=a_f, b_false=b_f, margin=margin,
                neg_rate=p * b_f, resample_rate=(1 - p) * q_t,
                tokens=tokens, lean_cpu=lean,
                tokens_per_result=per_result(tokens['retry'], tokens['refutation']))


def curve(rows, guards):
    return [read_once(rows, guards, k) for k in range(0, 9)]


def bootstrap(rows, guards, reps=BOOT, seed=SEED):
    """Theorem-level replicates: resample false, true and guard statements independently."""
    false = [r for r in rows if r['false']]
    true = [r for r in rows if not r['false']]
    rng = random.Random(seed)
    out = {k: [] for k in (PRIMARY_K, POINT_K)}
    for _ in range(reps):
        f = [false[rng.randrange(len(false))] for _ in false]
        t = [true[rng.randrange(len(true))] for _ in true]
        g = [guards[rng.randrange(len(guards))] for _ in guards]
        for k in (PRIMARY_K, POINT_K):
            r = read_once(f + t, g, k)
            if r is not None:
                out[k].append(r)
    return out


def quantiles(values, qs=(0.025, 0.5, 0.975)):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    return [values[min(len(values) - 1, max(0, int(round(q * (len(values) - 1)))))]
            for q in qs]


def sign_share(runs, key):
    values = [r[key] for r in runs if r is not None and r[key] is not None]
    return (sum(1 for v in values if v > 0) / len(values)) if values else None


def summarise(runs):
    fields = {
        'p': lambda r: r['p'],
        'q_true': lambda r: r['q_true'],
        'a_false': lambda r: r['a_false'],
        'b_false': lambda r: r['b_false'],
        'margin': lambda r: r['margin'],
        'rho_tokens': lambda r: r['tokens']['rho'],
        'margin_cost_tokens': lambda r: r['tokens']['margin_cost'],
        'b_false_m_tokens': lambda r: r['tokens']['b_false_m'],
        'price_tolerance_tokens': lambda r: r['tokens']['price_tolerance'],
        'rho_lean_cpu': lambda r: r['lean_cpu']['rho'],
        'margin_cost_lean_cpu': lambda r: r['lean_cpu']['margin_cost'],
        'tokens_per_result_ratio': lambda r: (r['tokens_per_result'] or {}).get('ratio'),
    }
    return {name: quantiles([fn(r) for r in runs]) for name, fn in fields.items()}


def shares(runs):
    picks = {
        'margin': lambda r: r['margin'],
        'margin_cost_tokens': lambda r: r['tokens']['margin_cost'],
        'margin_cost_lean_cpu': lambda r: r['lean_cpu']['margin_cost'],
        'rho_tokens': lambda r: r['tokens']['rho'],
        'tokens_per_result_ratio': lambda r: (r['tokens_per_result'] or {}).get('ratio'),
    }
    out = {}
    for name, fn in picks.items():
        values = [fn(r) for r in runs if fn(r) is not None]
        out[name] = (sum(1 for v in values if v > 0) / len(values)) if values else None
    return out

# ---------------------------------------------------------------- reproduce 369
def check_369(rows, guards):
    """The frozen read must reproduce 369's direct table before reporting a price."""
    published = json.loads((REPO / 'experiments/369-failure-depth/analysis.json').read_text())
    mine = curve(rows, guards)
    problems = []
    for theirs, ours in zip(published['direct'], mine):
        for key in ('k', 'p', 'q_true', 'a_false', 'b_false', 'margin'):
            if abs(float(theirs[key]) - float(ours[key])) > 1e-9:
                problems.append('k=%d %s: 369=%r ours=%r'
                                % (int(theirs['k']), key, theirs[key], ours[key]))
    if len(published['direct']) != len(mine):
        problems.append('369 has %d direct rows, ours %d'
                        % (len(published['direct']), len(mine)))
    return dict(passed=not problems, mismatches=problems, rows=len(mine))


# ---------------------------------------------------------------- phases
def freeze(args):
    files = manifest(source_dirs())
    doc = dict(
        analysis='377-check-cost', created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        plan=dict(path=str(PLAN.relative_to(REPO)), sha=sha_file(PLAN)),
        module=dict(path='leansignal/analysis/check_cost.py',
                    sha=sha_file(REPO / 'leansignal/analysis/check_cost.py')),
        depth_module=dict(path='leansignal/analysis/depth_curve.py', sha=sha_file(DEPTH_MODULE)),
        sources=source_summary(files),
        source_files=len(files), source_digest=manifest_digest(files),
        design=dict(population=365, samples=SAMPLES, negation_samples=NEG_SAMPLES,
                    fresh=FRESH, primary_k=PRIMARY_K, reps=BOOT, seed=SEED))
    if not args.force and FREEZE.exists():
        raise SystemExit('freeze.json exists; use --force to re-issue')
    FREEZE.write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print('froze %d source files; module %s' % (len(files), doc['module']['sha'][:12]))


def check_freeze(args):
    doc = json.loads(FREEZE.read_text())
    files = manifest(source_dirs())
    problems = []
    if doc['plan']['sha'] != sha_file(PLAN):
        problems.append('plan hash changed')
    if doc['module']['sha'] != sha_file(REPO / 'leansignal/analysis/check_cost.py'):
        problems.append('module hash changed')
    if doc['depth_module']['sha'] != sha_file(DEPTH_MODULE):
        problems.append('depth_curve module hash changed')
    if doc['source_digest'] != manifest_digest(files):
        problems.append('source manifest changed')
    print('freeze: %d files, %d mismatched' % (len(files), len(problems)))
    for problem in problems:
        print(' - ' + problem)
    if problems:
        raise SystemExit(1)


def analyse(args):
    started, usage0 = time.time(), resource.getrusage(resource.RUSAGE_SELF)
    data = build_prices()
    rows, guards = data['rows'], data['guards']
    integrity = check_369(rows, guards)
    integrity['counts'] = data['counts']
    if not integrity['passed']:
        raise SystemExit('population drift against 369: %r' % integrity['mismatches'][:3])
    table = curve(rows, guards)
    primary = table[PRIMARY_K]
    boot = bootstrap(rows, guards)
    doc = dict(
        analysis='377-check-cost',
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        plan=dict(sha=sha_file(PLAN), path=str(PLAN.relative_to(REPO))),
        module=dict(sha=sha_file(REPO / 'leansignal/analysis/check_cost.py')),
        design=dict(population=len(rows), false=sum(r['false'] for r in rows),
                    samples=SAMPLES, negation_samples=NEG_SAMPLES, fresh=FRESH,
                    primary_k=PRIMARY_K, reps=BOOT, seed=SEED,
                    a40_tokens_per_second=A40_TOKENS_PER_SECOND, a40_source=A40_SOURCE),
        integrity=integrity,
        prices=dict(
            tokens_per_check=dict(retry_false=primary['tokens']['retry_false'],
                                  retry_true=primary['tokens']['retry_true'],
                                  refutation_false=primary['tokens']['refutation_false'],
                                  refutation_true=primary['tokens']['refutation_true']),
            prompt_tokens_per_check=dict(
                retry_false=mean_price([r for r in rows if r['false']], 'original',
                                       range(PRIMARY_K, PRIMARY_K + FRESH), 'prompts'),
                refutation_false=mean_price([r for r in rows if r['false']], 'negation',
                                            range(NEG_SAMPLES), 'prompts'),
                guard=mean_price(guards, 'negation', range(NEG_SAMPLES), 'prompts'))),
        primary=primary,
        secondary=dict(
            k5=table[POINT_K],
            curve=[dict(k=r['k'], n=r['n'], p=r['p'], q_true=r['q_true'],
                        a_false=r['a_false'], b_false=r['b_false'], margin=r['margin'],
                        rho_tokens=r['tokens']['rho'],
                        margin_cost_tokens=r['tokens']['margin_cost'],
                        price_tolerance_tokens=r['tokens']['price_tolerance'])
                   for r in table],
            a40_equivalent_gpu_minutes=dict(
                retry=primary['tokens']['retry'] / A40_TOKENS_PER_SECOND / 60.0,
                refutation=primary['tokens']['refutation'] / A40_TOKENS_PER_SECOND / 60.0),
            excluding_label_error=read_once([r for r in rows if not r['label_error']],
                                            guards, PRIMARY_K)),
        bootstrap=dict(reps=BOOT, seed=SEED,
                       quantiles={str(k): summarise(v) for k, v in boot.items()},
                       sign_share={str(k): shares(v) for k, v in boot.items()}),
        sources=data['sources'],
        compute=dict(
            wall_seconds=round(time.time() - started, 2),
            cpu_seconds=round((resource.getrusage(resource.RUSAGE_SELF).ru_utime +
                               resource.getrusage(resource.RUSAGE_SELF).ru_stime) -
                              (usage0.ru_utime + usage0.ru_stime), 2)))
    OUT.write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    t = primary['tokens']
    print('k=%d  p=%.4f  q_t=%.4f  a_f=%.4f  b_f=%.4f  D=%+.2f pp'
          % (PRIMARY_K, primary['p'], primary['q_true'], primary['a_false'],
             primary['b_false'], 100 * primary['margin']))
    print('price/check: retry %.0f tokens, refutation %.0f, ratio %.3f'
          % (t['retry'], t['refutation'], t['rho']))
    print('equal-token margin %+.2f pp (m=%.2f); break-even m=%.2f, tolerance %.2fx'
          % (100 * t['margin_cost'], t['m'], t['break_even_m'] or float('nan'),
             t['price_tolerance'] or float('nan')))
    print('wrote %s' % OUT)


# ---------------------------------------------------------------- self-test
def self_test():
    def rec(bits, neg, tokens, cpus, false=True, name='x'):
        n = len(bits)
        return dict(name=name, false=false, split='valid', label_error=False, bits=list(bits),
                    neg=list(neg),
                    original=dict(tokens=[float(t) for t in tokens], prompts=[1.0] * n,
                                  cpus=[float(c) for c in cpus]),
                    negation=dict(tokens=[float(t) for t in tokens[:len(neg)]],
                                  prompts=[1.0] * len(neg),
                                  cpus=[float(c) for c in cpus[:len(neg)]]))
    f1 = rec([False] * 16, [True] + [False] * 7, [100] * 16, [1] * 16, name='f1')
    f2 = rec([False] * 16, [False] * 8, [200] * 16, [3] * 16, name='f2')
    assert rate([f1], 'neg', 0, 8) == 1.0 and rate([f2], 'neg', 0, 8) == 0.0
    assert rate([f1], 'bits', 8, 8) == 0.0
    assert abs(interp_rate([f1, f2], 'neg', 0, 4.0) - 0.5) < 1e-12
    assert mean_price([f1, f2], 'original', range(2)) == 150.0
    assert mean_price([f1, f2], 'original', range(2), 'cpus') == 2.0
    assert survivors([f1, f2], 1) == [f1, f2]
    t = rec([False] * 16, [False] * 8, [50] * 16, [2] * 16, false=False, name='t')
    g = dict(name='g', negation=dict(tokens=[10.0] * 8, prompts=[1.0] * 8, cpus=[1.0] * 8))
    r = read_once([f1, f2, t], [g], 8)
    assert r['n_false'] == 2 and r['n_true'] == 1
    assert abs(r['p'] - 2 / 3) < 1e-12
    assert r['q_true'] == 0.0 and r['a_false'] == 0.0 and abs(r['b_false'] - 0.5) < 1e-12
    assert abs(r['margin'] - (2 / 3) * 0.5) < 1e-12
    # retry = p*150 + (1-p)*50; refutation = p*150 + (1-p)*10
    assert abs(r['tokens']['retry'] - (2 / 3 * 150 + 1 / 3 * 50)) < 1e-9
    assert abs(r['tokens']['refutation'] - (2 / 3 * 150 + 1 / 3 * 10)) < 1e-9
    rho = r['tokens']['retry'] / r['tokens']['refutation']
    assert abs(r['tokens']['rho'] - rho) < 1e-12
    assert r['tokens']['capped'] and abs(r['tokens']['m'] - 8) < 1e-12
    assert abs(r['tokens']['margin_cost'] - (2 / 3) * 0.5) < 1e-12
    assert r['tokens_per_result'] is None   # no retried proof: q_true = 0
    # a non-survivor at depth 1 leaves the survivor set
    f3 = rec([True] + [False] * 15, [False] * 8, [100] * 16, [1] * 16, name='f3')
    r1 = read_once([f1, f2, f3, t], [g], 1)
    assert r1['n_false'] == 2 and r1['k'] == 1
    print('self-test ok')


# ---------------------------------------------------------------- main
def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['freeze', 'check-freeze', 'analyse', 'self-test'])
    p.add_argument('--force', action='store_true')
    args = p.parse_args()
    if args.phase == 'self-test':
        self_test()
    else:
        globals()[args.phase.replace('-', '_')](args)


if __name__ == '__main__':
    main()
