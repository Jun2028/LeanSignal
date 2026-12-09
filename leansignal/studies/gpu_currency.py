#!/usr/bin/env python3
"""Price F1's frozen re-formalisation replay in measured generator seconds.

F1 (176) read U - Fresh in generated tokens, charging a reused prefix token at 0.3 of a generated
one: a convention. 224 re-priced the same replay in verifier calls and measured Lean CPU. This
module supplies the third currency, the generator's own seconds, measured by
`features/engine_timing`: `seconds = a*generated + b*prefilled + c` per full batch, fitted per
model. `b/a` is the measured prefix charge; `a` and `b` price every replay candidate (`c` is
per-batch overhead and is not charged to a candidate).

Phases:
  fit      (CPU) timing rows -> cost-model.json: a, b, c, R2, the measured charge b/a, its interval
  replay   (CPU) F1's frozen draws at equal measured GPU-seconds -> analysis.json
  self-test

The replay keeps F1's arms (Fresh, R, U), seeds, orderings and theorem-clustered paired bootstrap
and changes only what a candidate costs. It reproduces F1's token totals as the join check. Post
hoc and descriptive: F1 already opened the sealed bank, so nothing here is confirmatory.

Banks: the three F1 test banks. The sealed ProofNet# test bank is opened only inside `replay`, as
in F1 and 224. Inputs are read-only; the cost model is frozen before the replay is applied.
"""
import argparse
import collections
import json
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.studies import reformalise as r1
from leansignal.studies import reformalise_f1 as f1

F1 = ROOT / 'experiments' / '176-f1-replication'
WORK = Path('work/f1/work')
BLOCKS = Path('work/f1/blocks')
BANKS = tuple(f1.BANKS)
BATCH = {'goedel': 18, 'deepseek': 7}   # the timing protocol's batch, for the batch-overhead share
MODEL_OF = {bank: f1.BANKS[bank]['model'] for bank in BANKS}
SEALED = 'goedel-proofnet-test'
GOEDEL = ('goedel-proofnet-test', 'goedel-minif2f-test')
LABELS = (('goedel', list(GOEDEL)), ('sealed', [SEALED]),
          ('minif2f', ['goedel-minif2f-test']), ('deepseek', ['deepseek-minif2f-test']))
BUDGET = 16
CHARGES = (0.0, 0.3)
M = r1.M


def key(pol, mode, budget=BUDGET, charge=None):
    return '%s|%s|%d' % (pol, mode, budget) if charge is None else \
        '%s|%s|%d|%g' % (pol, mode, budget, charge)


def load_blocks(bank):
    """{theorem: {sample: [(generated, prefix, passed, finish, input_tokens)] * 4}} plus CPU means."""
    by, cpu = collections.defaultdict(dict), []
    for line in open(BLOCKS / ('blocks-%s.jsonl' % bank)):
        d = json.loads(line)
        by[d['theorem']].setdefault(d['sample'], []).append(d)
        if d.get('cpu') is not None:
            cpu.append(float(d['cpu']))
    out = {}
    for name, samples in by.items():
        out[name] = {}
        for s, rows in samples.items():
            rows.sort(key=lambda r: r['k'])
            if len(rows) != M:
                raise SystemExit('%s/%s has %d blocks, not %d' % (bank, name, len(rows), M))
            out[name][s] = [(r['output_tokens'], r['prefix_tokens'], r['passed'] is True,
                             r['finish_reason'] != 'truncated', r['input_tokens']) for r in rows]
    return out, (sum(cpu) / len(cpu) if cpu else None)


def load_cut_counts(bank):
    """{theorem: [cut blocks per sample in sorted sample order]} for the sealed cut arm. F1's
    draw stream advances over these even though this replay does not score the C arm."""
    if bank != f1.CUT_SOURCE:
        return {}
    path = BLOCKS / ('blocks-%s-cut.jsonl' % f1.CUT_SOURCE)
    if not path.exists():
        return {}
    by = collections.defaultdict(dict)
    for line in open(path):
        d = json.loads(line)
        by[d['theorem']][d['sample']] = by[d['theorem']].get(d['sample'], 0) + 1
    return {name: [n for _, n in sorted(samples.items())] for name, samples in by.items()}


def theorem_data(bank):
    """Per theorem: 16 fresh attempts and the U/R blocks, with token counts and prompt length."""
    gens = f1.bank_gens(bank)
    verd = f1.bank_verdicts(bank, unseal=True)
    blocks, block_cpu = load_blocks(bank)
    cut = load_cut_counts(bank)
    data = {}
    for name, att in sorted(gens.items()):
        prompts = {att[s]['prompt_tokens'] for s in range(r1.SAMPLES)}
        if len(prompts) != 1:
            raise SystemExit('%s/%s has %d distinct prompt_tokens in its gen rows'
                             % (bank, name, len(prompts)))
        c = [att[s]['output_tokens'] for s in range(r1.SAMPLES)]
        y = [verd[name][s]['passed'] is True for s in range(r1.SAMPLES)]
        chk = [verd[name][s].get('kind') != 'truncated' for s in range(r1.SAMPLES)]
        data[name] = dict(prompt=prompts.pop(), c=c, y=y, check=chk, blocks=blocks.get(name, {}),
                          cut=cut.get(name, []))
    return data, block_cpu


def sequences(t, rng):
    """F1's exact draw stream, unchanged, with each item's (generated, prefix, passed, checkable,
    input tokens). The U4 and C arms' draws are consumed but unused: they advance the RNG that the
    next ordering's first draws depend on. Fresh items carry the theorem prompt as input;
    block items carry prompt+prefix."""
    c, y, chk, blocks, prompt = t['c'], t['y'], t['check'], t['blocks'], t['prompt']
    order = list(rng.permutation(r1.NESTED)) + list(r1.NESTED + rng.permutation(r1.SAMPLES - r1.NESTED))
    kperm = {s: list(rng.permutation(len(v))) for s, v in sorted(blocks.items())}
    pool = sorted(blocks)
    sigma = [pool[i] for i in rng.permutation(len(pool))] if pool else []
    ins = sorted(blocks)[:f1.CUT_ATTEMPTS]
    if ins:
        rng.permutation(len(ins))          # F1's sigma4
    cut = t.get('cut') or []
    if cut:
        rng.permutation(len(cut))          # F1's sigmac over this theorem's cut samples
        for n in cut:
            rng.permutation(n)             # F1's kpermc
    pol = {k: [] for k in ('fresh', 'R', 'U')}
    slot = 0
    for s in order:
        it = (c[s], 0, y[s], chk[s], prompt)
        for v in pol.values():
            v.append(it)
        if not y[s] and s in blocks:
            pol['R'].extend(blocks[s][k] for k in kperm[s])
            q = sigma[slot]
            slot += 1
            pol['U'].extend(blocks[q][k] for k in kperm[q])
    return pol


def cost(item, mode, model=None, charge=0.0):
    g, p, ok, chk, inp = item
    if mode == 'tokens':
        return g + charge * p
    if mode == 'calls':
        return 1.0 if chk else 0.0
    return model['a'] * g + model['b'] * inp


def walk(items, budget, mode, model=None, charge=0.0):
    """(solved, seconds, tokens, checks) spent up to the first success or the first item over budget."""
    total = seconds = tokens = checks = 0.0
    for it in items:
        total += cost(it, mode, model, charge)
        if total > budget * (1 + 1e-9):
            return 0, seconds, tokens, checks
        seconds += cost(it, 'gpu', model)
        tokens += it[0]
        checks += 1.0 if it[3] else 0.0
        if it[2]:
            return 1, seconds, tokens, checks
    return 0, seconds, tokens, checks


def fit(rows):
    """Fit seconds = a*generated + b*prefilled + c per batch; return the model and its diagnostics."""
    x1 = np.array([[r['batch'] * r['output_tokens'], r['batch'] * r['prompt_tokens'], 1.0] for r in rows])
    y = np.array([r['seconds'] for r in rows], dtype=float)
    coef, *_ = np.linalg.lstsq(x1, y, rcond=None)
    pred = x1 @ coef
    ss_res, ss_tot = float(((y - pred) ** 2).sum()), float(((y - y.mean()) ** 2).sum())
    # Secondary: decode slows with context, so add generated * (prompt + generated/2) attention work.
    x2 = np.array([[r['batch'] * r['output_tokens'], r['batch'] * r['prompt_tokens'],
                    r['batch'] * r['output_tokens'] * (r['prompt_tokens'] + r['output_tokens'] / 2) / 1e6, 1.0]
                   for r in rows])
    coef2, *_ = np.linalg.lstsq(x2, y, rcond=None)
    pred2 = x2 @ coef2
    ss_res2 = float(((y - pred2) ** 2).sum())
    # Nonparametric interval for b/a: resample the timing rows with replacement.
    rng = np.random.default_rng(20261123)
    ratios = []
    for _ in range(2000):
        idx = rng.integers(0, len(rows), len(rows))
        cc, *_ = np.linalg.lstsq(x1[idx], y[idx], rcond=None)
        if cc[0] > 0:
            ratios.append(cc[1] / cc[0])
    cells = {}
    grouped = collections.defaultdict(list)
    for r in rows:
        grouped[(r['prompt_tokens'], r['output_tokens'])].append(r['seconds'])
    for (p, g), secs in sorted(grouped.items()):
        cells['%d|%d' % (p, g)] = dict(reps=len(secs), median_seconds=float(np.median(secs)),
                                       median_generated=float(np.median(
                                           [r.get('generated', r['batch'] * r['output_tokens']) for r in rows
                                            if (r['prompt_tokens'], r['output_tokens']) == (p, g)])))
    diagnostics = dict(rows=len(rows), r2=1 - ss_res / ss_tot if ss_tot else None,
                       median_abs_residual_seconds=float(np.median(np.abs(y - pred))),
                       max_abs_residual_seconds=float(np.max(np.abs(y - pred))),
                       interaction=dict(a=float(coef2[0]), b=float(coef2[1]), d=float(coef2[2]),
                                        c=float(coef2[3]), r2=1 - ss_res2 / ss_tot if ss_tot else None,
                                        charge=float(coef2[1] / coef2[0]) if coef2[0] else None),
                       cells=cells)
    out = dict(a=float(coef[0]), b=float(coef[1]), c=float(coef[2]),
               charge=float(coef[1] / coef[0]) if coef[0] > 0 else None,
               charge_lo=float(np.percentile(ratios, 2.5)), charge_hi=float(np.percentile(ratios, 97.5)),
               diagnostics=diagnostics)
    return out


def fit_phase(args):
    rows = [json.loads(line) for p in sorted(Path(args.work).glob('timing-*.jsonl'))
            for line in p.read_text().splitlines()]
    models = {}
    for model_key in sorted({r['model_key'] for r in rows}):
        models[model_key] = fit([r for r in rows if r['model_key'] == model_key])
    model = dict(fitted_unix=time.time(), models=models,
                 note='seconds = a*generated + b*prefilled + c per full batch of max_num_seqs; '
                      'c is per-batch overhead and is never charged to a replay candidate; '
                      'b/a is the measured prefix charge')
    Path(args.out).write_text(json.dumps(model, indent=1) + '\n')
    for mk, m in models.items():
        print('%s: a=%.6g s/gen b=%.6g s/prefill c=%.4gs charge=%.4f [%.4f, %.4f] r2=%.4f'
              % (mk, m['a'], m['b'], m['c'], m['charge'], m['charge_lo'], m['charge_hi'],
                 m['diagnostics']['r2']), flush=True)


def replay_phase(args):
    cost_model = json.load(open(args.cost))
    out_path = Path(args.out)
    if out_path.exists():
        raise SystemExit(str(out_path) + ' exists: the replay runs once')
    per_bank, spend, anchors, block_cpu = {}, {}, {}, {}
    for bank in BANKS:
        model = cost_model['models'][MODEL_OF[bank]]
        data, cpu = theorem_data(bank)
        block_cpu[bank] = cpu
        spent = collections.defaultdict(lambda: collections.defaultdict(float))
        for name, t in sorted(data.items()):
            rng = np.random.default_rng(r1.seed_of('f1-replay', bank, name))
            token_unit = sum(t['c']) / len(t['c'])
            gpu_unit = sum(model['a'] * c + model['b'] * t['prompt'] for c in t['c']) / len(t['c'])
            acc = collections.defaultdict(float)
            for _ in range(args.replicates):
                for pol, items in sequences(t, rng).items():
                    for mode, budget, charge in (('tokens', BUDGET * token_unit, 0.0),
                                                 ('tokens', BUDGET * token_unit, 0.3),
                                                 ('gpu', BUDGET * gpu_unit, None)):
                        solved, sec, gen, checks = walk(items, budget, mode, model, charge or 0.0)
                        k = key(pol, mode, BUDGET, charge)
                        acc[k] += solved
                        spent[k]['seconds'] += sec
                        spent[k]['tokens'] += gen
                        spent[k]['checks'] += checks
            per_bank.setdefault(bank, {})[name] = {k: v / args.replicates for k, v in acc.items()}
        spend[bank] = {k: {m: v / (args.replicates * len(data)) for m, v in d.items()}
                       for k, d in spent.items()}
        anchors[bank] = anchor(bank, model, MODEL_OF[bank], data)
    contrasts = {}
    for mode, charge in (('tokens', 0.0), ('tokens', 0.3), ('gpu', None)):
        for pa, pb in (('U', 'fresh'), ('R', 'fresh'), ('U', 'R')):
            for label, banks in LABELS:
                a, b = key(pa, mode, BUDGET, charge), key(pb, mode, BUDGET, charge)
                contrasts.setdefault('%s-%s|%s' % (pa, pb, mode), {})[label] = r1.bootstrap(
                    per_bank, a, b, banks, seed=r1.seed_of('gpu-currency-boot', label, mode, pa, pb))
    published = json.load(open(F1 / 'analysis.json'))['totals']
    reproduction = {}
    for bank in BANKS:
        for pol in ('fresh', 'R', 'U'):
            for charge in CHARGES:
                k = key(pol, 'tokens', BUDGET, charge)
                pub = published['%s|%s|%d|%g' % (bank, pol, BUDGET, charge)]
                got = sum(t[k] for t in per_bank[bank].values())
                reproduction['%s|%s|%g' % (bank, pol, charge)] = dict(
                    published=pub, recomputed=got, delta=got - pub)
    model_of_bank = {bank: MODEL_OF[bank] for bank in BANKS}
    out = dict(post_hoc=True, cost_model=args.cost, replicates=args.replicates,
               model_of_bank=model_of_bank, charge={mk: dict(charge=m['charge'], lo=m['charge_lo'],
                                                             hi=m['charge_hi'], a=m['a'], b=m['b'])
                                                     for mk, m in cost_model['models'].items()},
               contrasts=contrasts, spend=spend, anchors=anchors,
               reproduction=reproduction, block_cpu_seconds=block_cpu)
    out_path.write_text(json.dumps(out, indent=1) + '\n')
    for k, v in contrasts.items():
        if k.startswith(('U-fresh|gpu', 'U-fresh|tokens')):
            print(k, 'sealed', {m: round(x, 3) for m, x in v['sealed'].items() if m != 'theorems'})


def anchor(bank, model, model_key, data):
    """Predicted vs observed generator seconds per output token of the real generation runs.

    F1's own block jobs record input and output tokens, so they anchor both terms. The banks'
    fresh-attempt jobs predate the input-token field; their mean prompt is the mean
    `prompt_tokens` of this bank's boundary rows, flagged as estimated."""
    out = []
    bank_runs = [json.loads(p.read_text()) for p in sorted(Path(f1.BANKS[bank]['run']).glob('generate-test-*.json'))]
    block_runs = [json.loads(p.read_text()) for p in sorted(WORK.glob('generate-*.json'))]
    block_runs = [r for r in block_runs if r.get('model_key') == model_key]
    mean_prompt = sum(t['prompt'] for t in data.values()) / len(data)
    for rec, estimated in [(r, True) for r in bank_runs] + [(r, False) for r in block_runs]:
        if not rec.get('output_tokens') or not rec.get('finished'):
            continue
        mean_out = rec['output_tokens'] / rec['finished']
        mean_in = rec['input_tokens'] / rec['finished'] if rec.get('input_tokens') else mean_prompt
        pred = model['a'] * mean_out + model['b'] * mean_in + model['c'] / BATCH[model_key]
        out.append(dict(seconds=rec['seconds'], finished=rec['finished'], input_tokens_estimated=estimated,
                        observed_s_per_out_token=rec['seconds'] / rec['output_tokens'],
                        predicted_s_per_out_token=pred / mean_out,
                        mean_input_tokens=mean_in, mean_output_tokens=mean_out))
    return out


def self_test():
    rng = np.random.default_rng(5)
    rows = []
    a, b, c = 0.0018, 0.00004, 0.35
    for g in (8, 256, 2048):
        for p in (1024, 4096, 8192):
            for _ in range(3):
                rows.append(dict(model_key='m', prompt_tokens=p, output_tokens=g, batch=18,
                                 seconds=a * 18 * g + b * 18 * p + c + rng.normal(0, 0.02)))
    m = fit(rows)
    assert abs(m['a'] - a) / a < 0.1 and abs(m['b'] - b) / b < 0.2, m
    assert 0.015 < m['charge'] < 0.035
    assert m['diagnostics']['r2'] > 0.99
    # Draw order is F1's: the first three fields of every item equal f1.sequences' output.
    t = dict(prompt=100, c=[int(x) for x in rng.integers(50, 200, r1.SAMPLES)],
             y=[bool(x) for x in rng.random(r1.SAMPLES) < 0.3],
             check=[True] * r1.SAMPLES,
             blocks={s: [(int(rng.integers(10, 60)), 70, bool(rng.random() < 0.2), 'stop', 170)
                         for _ in range(4)] for s in range(4)})
    t = dict(t, cut=[2, 1])
    rng_mine, rng_f1 = np.random.default_rng(11), np.random.default_rng(11)
    mine = sequences(t, rng_mine)
    b3 = {s: [x[:3] for x in v] for s, v in t['blocks'].items()}
    theirs = f1.sequences(t['c'], t['y'], b3, b3, {0: [(1, 1, False)] * 2, 1: [(1, 1, False)]},
                          rng_f1)
    for pol in ('fresh', 'R', 'U'):
        assert [x[:3] for x in mine[pol]] == [x[:3] for x in theirs[pol]], pol
    # The streams must stay in step: F1's U4/C draws are consumed even though unused.
    assert list(rng_mine.permutation(9)) == list(rng_f1.permutation(9))
    # walk: a first-item success costs only that item; an over-budget item scores 0.
    item = (100, 0, True, True, 200)
    assert walk([item], 1e9, 'gpu', dict(a=0.001, b=0.0))[0] == 1
    assert walk([item], 0.0, 'gpu', dict(a=0.001, b=0.0))[0] == 0
    assert cost((10, 100, True, True, 300), 'tokens', charge=0.3) == 40
    assert abs(cost((10, 100, True, True, 300), 'gpu', dict(a=0.5, b=0.01)) - 8) < 1e-9
    print('gpu_currency self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=['fit', 'replay', 'self-test'])
    p.add_argument('--work', help='directory with the timing-*.jsonl rows')
    p.add_argument('--cost', help='cost-model.json from the fit phase')
    p.add_argument('--out')
    p.add_argument('--replicates', type=int, default=200)
    a = p.parse_args()
    if a.phase == 'self-test':
        return self_test()
    if a.phase == 'fit':
        if not (a.work and a.out):
            p.error('fit needs --work and --out')
        return fit_phase(a)
    if not (a.cost and a.out):
        p.error('replay needs --cost and --out')
    replay_phase(a)


if __name__ == '__main__':
    main()
