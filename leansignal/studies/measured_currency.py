#!/usr/bin/env python3
"""Price F1's frozen re-formalisation replay in measured per-request generator seconds.

238 (G2) tried to price the replay from a homogeneous timing grid and failed its frozen fit gate:
the grid is not the workload (Goedel ran 2.2x faster per output token than the real bank jobs) and
the linear form misses R^2 >= 0.99. This module removes the cost model by timing **real mixed
batches** from the three *development* banks and reading each request's own vLLM `RequestMetrics`:

  service_s   finished_time - first_scheduled_time   (the primary: the GPU work the request waited
                                                     through, excluding time spent queued)
  queue_s     first_scheduled_time - arrival_time
  prefill_s   first_token_time - first_scheduled_time
  decode_s    finished_time - first_token_time
  forward_s   model_forward_time (reported beside service_s when vLLM populates it)

No test bank's prompts are ever timed; the replay prices F1's frozen test rows post hoc with a
price fitted on development requests and reports how far outside the measured input range those
candidates fall.

Phases:
  run      (GPU) real mixed batches of bank-attempt and U-block prompts for one or two models,
                 appending one row per finished request (per-request metrics, token counts, arm)
  analyse  (CPU) fit the frozen price form per model, then replay F1's draws in measured seconds,
                 with the token replay as the join check; writes analysis.json once
  self-test

The price form is frozen in PLAN.md/freeze.json before the GPU run: per model,

  service_s = a*generated + b*prefilled + d*generated*(prefilled + generated/2)/1e6

without intercept (a per-batch intercept belongs to the batch, not to a candidate). `d` is the
attention-work interaction 238's secondary fit identified; it is primary here because the real
workload has it. If a, b or d comes out non-positive the record falls back to the declared
secondary price, per-arm measured mean service seconds, and says so.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.studies import reformalise as r1
from leansignal.studies import reformalise_f1 as f1
from leansignal.studies import gpu_currency as gc

R1_WORK = Path('work/r1/work')
F1 = ROOT / 'experiments' / '176-f1-replication'
SPLIT = 'valid'
# reformalise_f1 rebinds r1.BANKS/r1.SPLIT to the *test* banks at import, so the development
# banks are named here explicitly and read from r1.ROOT (the shared scratch base).
DEV_BANKS = {
    'goedel-minif2f': dict(run=Path(r1.ROOT) / '002-rollouts-v2-20261114'),
    'goedel-proofnet': dict(run=Path(r1.ROOT) / '038-proofnet-valid-20261114'),
    'deepseek-minif2f': dict(run=Path(r1.ROOT) / '054-second-prover-valid-20261114'),
}
MODELS = {
    'goedel': dict(path='models/Goedel-LM__Goedel-Prover-V2-8B',
                   banks=['goedel-minif2f', 'goedel-proofnet'], batch=18),
    'deepseek': dict(path='models/'
                          'DeepSeek-Prover-V2-7B',
                     banks=['deepseek-minif2f'], batch=7),
}
MODEL_OF = {bank: 'goedel' for bank in f1.GOEDEL}
MODEL_OF['deepseek-minif2f-test'] = 'deepseek'
N_THEOREMS = 6       # per bank: 1 fresh + M_U U-block requests each
M_U = 4              # the U arm's blocks per in-scope attempt
BUDGET = 16
CHARGE = 0.3
REPS = 200
BOOT = r1.BOOT
LABELS = (('goedel', list(f1.GOEDEL)), ('sealed', [gc.SEALED]),
          ('minif2f', ['goedel-minif2f-test']), ('deepseek', ['deepseek-minif2f-test']))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manifest(base, paths):
    rows = sorted('%s %s\n' % (Path(p).relative_to(base), sha(p)) for p in paths)
    return dict(files=len(rows), sha256=hashlib.sha256(''.join(rows).encode()).hexdigest())


def seed(*parts):
    return r1.seed_of('measured-currency', *parts)


def bank_theorems(bank):
    run = DEV_BANKS[bank]['run']
    return run, {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}


# ---------------------------------------------------------------- workload selection

def selection():
    """Deterministic request plan: per dev bank, N_THEOREMS theorems (seeded order) each with one
    fresh attempt and M_U U blocks from its first in-scope attempt. No bank text is read here."""
    plan = collections.OrderedDict()
    for mkey, cfg in MODELS.items():
        rows = []
        for bank in cfg['banks']:
            by = collections.defaultdict(list)
            for (name, s), b in r1.load_boundaries(R1_WORK, bank).items():
                by[name].append((s, b))
            names = sorted(by, key=lambda n: seed('select', bank, n))[:N_THEOREMS]
            for name in names:
                s = sorted(by[name])[0][0]
                rows.append(dict(bank=bank, theorem=name, sample=s, k=-1, arm='fresh'))
                for k in range(M_U):
                    rows.append(dict(bank=bank, theorem=name, sample=s, k=k, arm='u'))
        plan[mkey] = rows
    return plan


def batches(rows, batch):
    """Seeded shuffle then full batches only; a partial tail is dropped so every timed request is
    in a full max_num_seqs batch (the real workload's shape)."""
    order = np.random.default_rng(seed('batch')).permutation(len(rows))
    rows = [rows[i] for i in order]
    full = len(rows) // batch * batch
    return [rows[i:i + batch] for i in range(0, full, batch)], rows[full:]


# ---------------------------------------------------------------- GPU phase

def metrics_row(o):
    m = getattr(o, 'metrics', None)
    out = dict(metrics_present=m is not None)
    for key in ('arrival_time', 'first_scheduled_time', 'first_token_time', 'finished_time',
                'model_forward_time'):
        out[key] = None if m is None else getattr(m, key, None)
    return out


def request_plan(plan, mkey):
    """[(batch index, [request dicts])] and the dropped tail, deterministic from the freeze."""
    return batches(plan[mkey], MODELS[mkey]['batch'])


def run(args):
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine

    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    models = []
    for item in args.model or []:
        key, sep, path = item.partition('=')
        if not sep or key not in MODELS or not path:
            raise SystemExit('--model must be <key>=<path> with key in %s' % sorted(MODELS))
        models.append((key, path))
    if not models:
        raise SystemExit('run needs at least one --model key=path')
    plan = selection()
    for mkey, model_path in models:
        cfg = MODELS[mkey]
        banks = cfg['banks']
        protos = {b: json.loads((DEV_BANKS[b]['run'] / 'protocol.json').read_text())['generation']
                  for b in banks}
        max_len = {p['max_model_len'] for p in protos.values()}
        if len(max_len) != 1 or not all(p['temperature'] == 1.0 and p['top_p'] == 0.95
                                        for p in protos.values()):
            raise SystemExit('bank protocols disagree: %s' % protos)
        max_len = max_len.pop()
        batch_size = cfg['batch']
        todo, dropped = request_plan(plan, mkey)
        out = work / ('timing-%s.jsonl' % mkey)
        done = set()
        if out.exists():
            done = {json.loads(line)['batch'] for line in out.read_text().splitlines()}
        todo = [(i, b) for i, b in enumerate(todo) if i not in done]
        meta = dict(model_key=mkey, model=str(model_path), batch=batch_size, max_model_len=max_len,
                    protocol={b: protos[b] for b in banks}, plan_sha256=plan_hash(plan[mkey]),
                    batches=len(plan[mkey]) // batch_size, dropped_tail=len(dropped),
                    selection=dict(n_theorems=N_THEOREMS, m_u=M_U, banks=banks),
                    prefix_caching=False, gpu=None, pending_batches=len(todo))
        (work / ('timing-%s-meta.json' % mkey)).write_text(json.dumps(meta) + '\n')
        if not todo:
            print('%s complete: nothing pending' % mkey, flush=True)
            continue
        engine = generation_engine(model_path, max_len, batch_size)
        meta['gpu'] = torch.cuda.get_device_name(0)
        (work / ('timing-%s-meta.json' % mkey)).write_text(json.dumps(meta) + '\n')
        tok = engine.get_tokenizer()
        core = engine.llm_engine
        theorems = {b: bank_theorems(b)[1] for b in banks}
        prompt_cache, ids_cache, bnd_cache = {}, {}, {}

        def bnds(bank):
            if bank not in bnd_cache:
                bnd_cache[bank] = r1.load_boundaries(R1_WORK, bank)
            return bnd_cache[bank]

        def bank_ids(bank, name, s):
            key = (bank, name, s)
            if key not in ids_cache:
                for g in r1.read_jsonl(DEV_BANKS[bank]['run'] / 'gen' / SPLIT / (name + '.jsonl')):
                    if g['sample'] == s:
                        ids_cache[key] = g
                        break
                else:
                    raise SystemExit('missing bank gen row %s/%s/%d' % (bank, name, s))
            return ids_cache[key]

        def prompt_ids(bank, name):
            if (bank, name) not in prompt_cache:
                prompt_cache[(bank, name)] = tok.apply_chat_template(
                    [{'role': 'user', 'content': theorems[bank][name]['prompt']}], tokenize=True,
                    add_generation_prompt=True)
            return prompt_cache[(bank, name)]

        def ids_of(r):
            pids = prompt_ids(r['bank'], r['theorem'])
            if r['arm'] == 'fresh':
                return list(pids)
            b = bnds(r['bank'])[(r['theorem'], r['sample'])]
            if len(pids) != b['prompt_tokens']:
                raise SystemExit('prompt token count differs from the boundary: %s' % (r,))
            g = bank_ids(r['bank'], r['theorem'], r['sample'])
            return list(pids) + list(g['token_ids'][:b['prefix_tokens']])

        started, written = time.monotonic(), len(done) * batch_size
        with out.open('a') as f:
            for bi, batch_rows in todo:
                if args.max_seconds and time.monotonic() - started > args.max_seconds:
                    print('stopping before walltime; rerun to resume', flush=True)
                    break
                meta_at = {}
                for r in batch_rows:
                    ids = ids_of(r)
                    rid = '%s|%s|%d|%d' % (r['bank'], r['theorem'], r['sample'], r['k'])
                    mx = max_len - len(ids)
                    meta_at[rid] = dict(r, input_tokens=len(ids), max_tokens=mx,
                                        submitted=time.perf_counter())
                    core.add_request(rid, {'prompt_token_ids': ids},
                                     SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                                    seed=seed('gen', rid)))
                checked = False
                while core.has_unfinished_requests():
                    for o in core.step():
                        if not o.finished:
                            continue
                        if not checked:
                            checked = True
                            if getattr(o, 'metrics', None) is None:
                                raise SystemExit('vLLM did not populate RequestMetrics; the '
                                                 'declared primary cannot be measured, stopping')
                            m0 = o.metrics
                            if any(getattr(m0, k, None) is None for k in
                                   ('arrival_time', 'first_scheduled_time', 'finished_time')):
                                raise SystemExit('RequestMetrics fields are None (%s); stopping'
                                                 % m0)
                        info = meta_at.pop(o.request_id)
                        c = o.outputs[0]
                        row = dict(model_key=mkey, batch=bi, request_id=o.request_id,
                                   bank=info['bank'], theorem=info['theorem'], sample=info['sample'],
                                   k=info['k'], arm=info['arm'], input_tokens=info['input_tokens'],
                                   output_tokens=len(c.token_ids), finish_reason=c.finish_reason,
                                   wall_s=time.perf_counter() - info['submitted'])
                        row.update(metrics_row(o))
                        f.write(json.dumps(row) + '\n')
                f.flush()
                written += len(batch_rows)
                print('batch %d/%d done, %d rows' % (bi + 1, len(plan[mkey]) // batch_size, written),
                      flush=True)
        del engine
        time.sleep(1)
        torch.cuda.empty_cache()


def preflight(mkeys):
    """Read every non-tokenizer input the GPU run needs: protocols, bank.json names and the
    selected gen rows. CPU only; prints the request and batch counts."""
    plan = selection()
    for mkey in mkeys:
        cfg = MODELS[mkey]
        banks = cfg['banks']
        protos = {b: json.loads((DEV_BANKS[b]['run'] / 'protocol.json').read_text())['generation']
                  for b in banks}
        th = {b: bank_theorems(b)[1] for b in banks}
        full, tail = batches(plan[mkey], cfg['batch'])
        for r in plan[mkey]:
            if r['theorem'] not in th[r['bank']]:
                raise SystemExit('theorem %s is not in %s/bank.json' % (r['theorem'], r['bank']))
            if r['arm'] == 'u':
                b = r1.load_boundaries(R1_WORK, r['bank'])[(r['theorem'], r['sample'])]
                if b['prompt_tokens'] <= 0 or b['prefix_tokens'] <= 0:
                    raise SystemExit('empty boundary for %s' % (r,))
                if not any(g['sample'] == r['sample'] for g in
                           r1.read_jsonl(DEV_BANKS[r['bank']]['run'] / 'gen' / SPLIT
                                         / (r['theorem'] + '.jsonl'))):
                    raise SystemExit('missing gen row for %s' % (r,))
        print('%s: %d requests, %d full batches of %d, %d dropped, protocols %s'
              % (mkey, len(plan[mkey]), len(full), cfg['batch'], len(tail),
                 {b: (p['max_model_len'], p['temperature'], p['top_p']) for b, p in protos.items()}),
              flush=True)


def plan_hash(rows):
    return hashlib.sha256('\n'.join('%s|%s|%d|%d' % (r['bank'], r['theorem'], r['sample'], r['k'])
                                    for r in rows).encode()).hexdigest()


# ---------------------------------------------------------------- price

def design(rows):
    g = np.array([r['output_tokens'] for r in rows], float)
    p = np.array([r['input_tokens'] for r in rows], float)
    return np.stack([g, p, g * (p + g / 2) / 1e6], 1)


def service(row):
    if row.get('finished_time') is None or row.get('first_scheduled_time') is None:
        raise SystemExit('request metrics missing on %s' % row.get('request_id'))
    return float(row['finished_time']) - float(row['first_scheduled_time'])


def fit(rows):
    """Fit the frozen price form; return coefficients, diagnostics and the declared fallback flag."""
    x, y = design(rows), np.array([service(r) for r in rows], float)
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    pred = x @ coef
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    model = dict(n=len(rows), a=float(coef[0]), b=float(coef[1]), d=float(coef[2]),
                 r2=1 - ss_res / ss_tot if ss_tot else None,
                 median_abs_residual_s=float(np.median(np.abs(y - pred))),
                 max_abs_residual_s=float(np.max(np.abs(y - pred))),
                 generated_range=[float(x[:, 0].min()), float(x[:, 0].max())],
                 prefilled_range=[float(x[:, 1].min()), float(x[:, 1].max())])
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r['arm']].append(service(r))
    model['arm_means'] = {a: dict(n=len(v), mean_s=float(np.mean(v)), median_s=float(np.median(v)))
                          for a, v in sorted(groups.items())}
    model['tokens_per_service_s'] = float(x[:, 0].sum() / y.sum()) if y.sum() > 0 else None
    model['fallback'] = not (model['a'] > 0 and model['b'] > 0 and model['d'] > 0)
    model['price'] = 'arm_mean' if model['fallback'] else 'form'
    if model['fallback']:
        model['fallback_reason'] = 'a, b or d is non-positive: the declared secondary price is used'
    return model


def candidate_seconds(model, arm, generated, prefilled):
    if model['price'] == 'arm_mean':
        return float(model['arm_means'][arm]['mean_s'])
    return (model['a'] * generated + model['b'] * prefilled
            + model['d'] * generated * (prefilled + generated / 2) / 1e6)


# ---------------------------------------------------------------- replay

def walk(items, model, budget):
    """(solved, measured seconds spent) up to the first success or the first item over budget."""
    total = spent = 0.0
    for g, p, ok, chk, inp in items:
        c = candidate_seconds(model, 'fresh' if p == 0 else 'u', g, inp)
        total += c
        if total > budget * (1 + 1e-9):
            return 0, spent
        spent += c
        if ok:
            return 1, spent
    return 0, spent


def walk_tokens(items, budget, charge):
    total = 0.0
    for g, p, ok, chk, inp in items:
        total += g + charge * p
        if total > budget * (1 + 1e-9):
            return 0
        if ok:
            return 1
    return 0


def coverage(data, model):
    """How many distinct replay candidates fall inside the measured (generated, prefilled) ranges."""
    gen_rng, pre_rng = model['generated_range'], model['prefilled_range']
    out = collections.Counter()
    for name, t in data.items():
        for s in range(r1.SAMPLES):
            out['fresh|total'] += 1
            inside = gen_rng[0] <= t['c'][s] <= gen_rng[1] and pre_rng[0] <= t['prompt'] <= pre_rng[1]
            out['fresh|inside'] += int(inside)
        for s, rows in t['blocks'].items():
            for g, p, ok, chk, inp in rows:
                out['u|total'] += 1
                inside = gen_rng[0] <= g <= gen_rng[1] and pre_rng[0] <= inp <= pre_rng[1]
                out['u|inside'] += int(inside)
    return dict(out)


def replay_bank(bank, model, reps):
    data, _ = gc.theorem_data(bank)
    per, spent = {}, collections.defaultdict(lambda: collections.defaultdict(float))
    cover = coverage(data, model)
    for name, t in sorted(data.items()):
        rng = np.random.default_rng(r1.seed_of('f1-replay', bank, name))
        unit_s = float(np.mean([candidate_seconds(model, 'fresh', c, t['prompt']) for c in t['c']]))
        unit_tok = float(np.mean(t['c']))
        acc = collections.defaultdict(float)
        for _ in range(reps):
            for pol, items in gc.sequences(t, rng).items():
                solved, sec = walk(items, model, BUDGET * unit_s)
                acc['%s|measured' % pol] += solved
                spent['%s|measured' % pol]['seconds'] += sec
                acc['%s|tokens0' % pol] += walk_tokens(items, BUDGET * unit_tok, 0.0)
                acc['%s|tokens3' % pol] += walk_tokens(items, BUDGET * unit_tok, CHARGE)
        per[name] = {k: v / reps for k, v in acc.items()}
    spend = {k: {m: v / (reps * len(per)) for m, v in d.items()} for k, d in spent.items()}
    return per, spend, cover


def analyse(args):
    work = Path(args.work)
    rows = [json.loads(line) for p in sorted(work.glob('timing-*.jsonl'))
            for line in p.read_text().splitlines()]
    if not rows:
        raise SystemExit('no timing rows in %s' % work)
    sel, metas = selection(), {}
    expected = 0
    for p in sorted(work.glob('timing-*-meta.json')):
        meta = json.loads(p.read_text())
        metas[meta['model_key']] = meta
        if meta['plan_sha256'] != plan_hash(sel[meta['model_key']]):
            raise SystemExit('timing plan differs from the frozen request plan: %s' % meta['model_key'])
        expected += (len(sel[meta['model_key']]) // MODELS[meta['model_key']]['batch']) \
            * MODELS[meta['model_key']]['batch']
    if expected and len(rows) != expected:
        raise SystemExit('timing rows %d, the frozen plan expects %d (a killed or resumed batch?)'
                         % (len(rows), expected))
    fits = {mkey: fit([r for r in rows if r['model_key'] == mkey])
            for mkey in sorted({r['model_key'] for r in rows})}
    per_bank, spend, cover = {}, {}, collections.Counter()
    for bank in f1.BANKS:
        per_bank[bank], spend[bank], cov = replay_bank(bank, fits[MODEL_OF[bank]], args.replicates)
        for k, v in cov.items():
            cover['%s|%s' % (bank, k)] += v
    published = json.load(open(F1 / 'analysis.json'))['totals']
    joins = {}
    for bank in f1.BANKS:
        for pol in ('fresh', 'R', 'U'):
            for charge, col in ((0.0, 0), (CHARGE, 3)):
                key = '%s|%s|%d|%g' % (bank, pol, BUDGET, charge)
                ours = sum(t['%s|tokens%d' % (pol, col)] for t in per_bank[bank].values())
                joins[key] = dict(published=published[key], recomputed=ours, delta=ours - published[key])
    worst = max(abs(j['delta']) for j in joins.values())
    if worst > 1e-6:
        raise SystemExit('token join failed on F1: worst delta %.6g' % worst)
    contrasts = {}
    for pa, pb in (('U', 'fresh'), ('R', 'fresh'), ('U', 'R')):
        for label, banks in LABELS:
            contrasts['%s-%s|%s' % (pa, pb, label)] = r1.bootstrap(
                per_bank, '%s|measured' % pa, '%s|measured' % pb, banks,
                seed=seed('boot', label, pa, pb))
    result = dict(
        analysis='measured-currency', post_hoc=True, replicates=args.replicates, budget=BUDGET,
        charge=CHARGE, banks=list(f1.BANKS), models=fits,
        question="What is F1's U - Fresh in measured per-request generator seconds?",
        definitions=dict(
            service='finished_time - first_scheduled_time per request (the GPU work the request '
                    'waited through; queueing is reported, not charged)',
            price='service_s = a*generated + b*prefilled + d*generated*(prefilled+generated/2)/1e6, '
                  'fitted per model without intercept; secondary (if a,b,d not all > 0): per-arm '
                  'mean service seconds',
            budget='16 * the theorem mean fresh-candidate measured seconds',
            replay='F1 sequences, seed_of("f1-replay", bank, theorem), 200 orderings, as in 176/224'),
        contrasts=contrasts, spend=spend, coverage=dict(cover),
        joins=dict(worst_abs_delta_pp=worst, rows=joins),
        reading='descriptive; F1\'s frozen verdict stands, no paper number changes',
        compute=dict(gpu_seconds=None, wall_seconds=None, note='see the record Compute section'),
    )
    Path(args.out).write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    for k, v in contrasts.items():
        print('%-24s %+7.3f (%+7.3f, %+7.3f)  n=%d' % (k, v['point_pp'], v['lo_pp'], v['hi_pp'],
                                                        v['theorems']))
    print('join worst |delta| = %.2g' % worst)
    for mkey, m in fits.items():
        print('%s: a=%.6g b=%.6g d=%.6g r2=%.4f price=%s' % (mkey, m['a'], m['b'], m['d'], m['r2'],
                                                            m['price']))
    return result


def self_test():
    rng = np.random.default_rng(3)
    rows = []
    for arm in ('fresh', 'u'):
        for _ in range(40):
            g, p = float(rng.integers(20, 2000)), float(rng.integers(200, 8000))
            s = 0.001 * g + 0.0001 * p + 0.5 * g * (p + g / 2) / 1e6
            rows.append(dict(arm=arm, output_tokens=g, input_tokens=p, arrival_time=10.0,
                             first_scheduled_time=10.2, finished_time=10.2 + s))
    m = fit(rows)
    assert 0.0009 < m['a'] < 0.0011 and 0.00009 < m['b'] < 0.00011 and 0.45 < m['d'] < 0.55
    assert m['r2'] > 0.999 and not m['fallback'] and m['price'] == 'form'
    assert abs(candidate_seconds(m, 'u', 100.0, 1000.0) - (0.1 + 0.1 + 0.5 * 100 * 1050 / 1e6)) < 1e-9
    bad = [dict(r, finished_time=r['first_scheduled_time']) for r in rows]
    fb = fit(bad)
    assert fb['fallback'] and fb['price'] == 'arm_mean'
    assert fb['arm_means']['fresh']['mean_s'] == 0.0
    # walk: a first-item success costs one item; a budget below it solves nothing
    items = [(100, 0, True, 1, 100), (100, 0, False, 1, 100)]
    solved, spent = walk(items, m, 1e-6)
    assert solved == 0 and spent == 0
    solved, spent = walk(items, m, 1e6)
    assert solved == 1 and spent > 0
    assert walk_tokens(items, 150, 0.3) == 1 and walk_tokens(items, 90, 0.3) == 0
    # batch plan: even a synthetic request list splits into full batches plus a dropped tail,
    # deterministically, and the plan digest is stable and order-sensitive
    fake = [dict(bank='b', theorem='t%d' % i, sample=0, k=i % 5, arm='fresh' if i % 5 == 0 else 'u')
            for i in range(40)]
    for batch in (18, 7):
        full, tail = batches(fake, batch)
        assert len(full) == len(fake) // batch and len(tail) == len(fake) % batch
        assert all(len(b) == batch for b in full)
        assert sum(len(b) for b in full) + len(tail) == len(fake)
        assert plan_hash(fake) == plan_hash(list(fake))
        assert plan_hash(fake) != plan_hash(fake[:-1])
    print('measured-currency self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('phase', choices=('run', 'analyse', 'plan', 'self-test'))
    ap.add_argument('--work')
    ap.add_argument('--out')
    ap.add_argument('--model', action='append', help='<key>=<path>; repeat for several models')
    ap.add_argument('--replicates', type=int, default=REPS)
    ap.add_argument('--max-seconds', type=float, default=0.0)
    a = ap.parse_args()
    if a.phase == 'self-test':
        return self_test()
    if a.phase == 'run':
        if not a.work:
            ap.error('run needs --work')
        return run(a)
    if a.phase == 'plan':
        mkeys = [x.partition('=')[0] for x in (a.model or [])] or list(MODELS)
        for k in mkeys:
            if k not in MODELS:
                ap.error('unknown model key %s' % k)
        return preflight(mkeys)
    if not (a.work and a.out):
        ap.error('analyse needs --work and --out')
    return analyse(a)


if __name__ == '__main__':
    sys.exit(main())
