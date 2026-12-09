#!/usr/bin/env python3
"""P320: does the final-block retry's charge curve hold on new theorem clusters?

320's decision memo: F1's frozen primary (16 fresh-sample equivalents, prefix charge 0.3) cannot be
made conclusive on the read 400 Goedel theorems — 71% of its variance is between-theorem
heterogeneity, and even with zero U-block noise the pooled lower bound is -0.004 pp. The only route
is new theorem clusters. MathOlympiadBench test (180 sealed, never-generated theorems, 009) is the
only still-sealed population in the repository.

This module freezes the 4-equivalent / charge-0.1 test before any sample exists:

  fresh   `harness/rollouts` generates four whole proofs per theorem from the bank's own prompt
          (Goedel-ProVer-V2-8B, the 002/009 protocol unchanged) and verifies them under the 016
          policy. No verdict is read before `analyse`.
  U       166's outcome-blind recipe: branch each in-scope fresh attempt at its own
          reasoning -> final-Lean-block boundary and ask for the final block again, no error
          feedback, four blocks per attempt. This is the same U arm as 166/176.
  replay  166/176's at 4 fresh-sample equivalents: Fresh draws the four attempts in a seeded
          order; U draws the same attempts and, after each failed one, the four blocks of a next
          in-scope attempt in a seeded permutation. Prefix charge lam in {0, 0.1, 0.3}; the
          primary is 4 equivalents, lam = 0.1.

Phases: prepare (CPU) · freeze (CPU) · pilot (CPU; reads the valid run) · fresh (GPU) ·
fresh-verify (Lean) · sample (CPU) · boundary (CPU in the study container: tokenizer) ·
generate (GPU) · verify (Lean) · analyse (CPU, once, opens the sealed verdicts) ·
check-freeze (CPU) · self-test.

A null bounds the charge curve's generality at the realised MDE; it does not close the retry
question. The primary rule and the arm are frozen in experiments/320-mobench-retest/freeze.json
before any sample.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import time

from leansignal.studies import reformalise as r1
from leansignal.studies.reformalise import (prefix_of, scope, seed_of, sha, token_boundary, write_line)
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import use_project

RECORD = Path(__file__).resolve().parents[2] / 'experiments' / '320-mobench-retest'
BANK = 'mobench-test'
SPLIT = 'test'
FAMILY = 'mobench'
SAMPLES = 4            # fresh whole proofs per theorem
M = 4                  # final-block redraws per in-scope attempt
M_MIN = 2              # the shrink floor (166's; never m < 2)
BUDGETS = (4,)
CHARGES = (0.0, 0.1, 0.3)
PRIMARY = (4, 0.1)
REPLICATES = 200
BOOT = 2000
# The frozen 009 bank and its pinned source (hashed before any use).
SOURCE_BANK = Path('data/009-hard-bank/'
                   'bank-20261113/bank.json')
SOURCE_PROTOCOL = SOURCE_BANK.parent / 'protocol.json'
SOURCE_BANK_SHA256 = '9354f3528da3bf73c4dfb9804648d41aa1a6af38cdf7933be3c432c6c0316885'
# Prospective MDE80 at n = 180 if the paired variance matches F1's 4/0.1 Goedel pooled cell
# (+1.90 pp, 95% +1.13 to +2.73): SE = 0.80 / 1.96 = 0.408 at n = 400, so 0.408 * sqrt(400/180)
# at n = 180, MDE80 = 2.802 * SE = 1.70 pp. Reported, never used to move the +1.0 pp bar.
MDE80_PROSPECTIVE_PP = 1.70
# Headroom-pilot gate, frozen before the pilot exists. It can stop the test; it can never move the
# primary, the charges, the bar or the population.
PILOT_PASS1 = (0.01, 0.15)
PILOT_TRUNC = 0.10
PILOT_IN_SCOPE = 0.60
PILOT_MEDIAN_TOKENS = 20000
RULE = (
    'REPLICATED-DEPLOYED iff the U - Fresh point at 4 equivalents, charge 0.1 is >= +1.0 pp and the '
    '95% theorem-clustered lower bound is > 0. PARTIAL if point > 0 and lower bound > 0 but point < '
    '+1.0 pp, or point >= +1.0 pp and lower bound <= 0. UNRESOLVED if 0 < point < +1.0 pp and '
    'lower bound <= 0 (the F1 16/0.3 case). NO if point <= 0. One primary contrast; every other '
    'charge/budget is a named secondary and cannot headline. A null is INCONCLUSIVE at the '
    'realised MDE, never "the retry does not work". The positive branch replicates the retry AS '
    'DEPLOYED, not the prefix-content channel: Fresh writes whole proofs and U rewrites final '
    'blocks, so on this bank the arms truncate at different rates by construction, and the record '
    'reports the per-arm format rates beside the verdict.')


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def population_digest(rows):
    """sha256 over sorted '<name> <sha256(lean4_code)>' lines; the population's identity."""
    payload = ''.join('%s %s\n' % (t['name'], sha(t['lean4_code'])) for t in
                      sorted(rows, key=lambda t: t['name']))
    return sha(payload)


def read_bank(run):
    return {t['name']: t for t in json.loads((Path(run) / 'bank.json').read_text())['theorems']}


def gen_rows(path):
    """{sample: row}; a torn last line is ignored by read_jsonl."""
    return {r['sample']: r for r in read_jsonl(path)}


def load_all(work, run):
    """The analysis input: fresh (tokens, pass) and U blocks per theorem.

    A theorem is complete when every in-scope attempt has all M blocks generated and verified
    (m = M); if not, m = M_MIN when that floor is met; otherwise the theorem is dropped from every
    arm and reported, never silently shrunk."""
    work, run = Path(work), Path(run)
    th = read_bank(run)
    smp = collections.defaultdict(dict)
    for r in read_jsonl(work / 'sample.jsonl'):
        smp[r['theorem']][r['sample']] = r
    bnds = {(r['theorem'], r['sample']): r for r in read_jsonl(work / ('boundary-%s.jsonl' % BANK))}
    gens = {(r['theorem'], r['sample'], r['k']): r for r in read_jsonl(work / ('gen-%s.jsonl' % BANK))}
    ver = {(r['theorem'], r['sample'], r['k']): r for r in read_jsonl(work / ('verify-%s.jsonl' % BANK))}
    dropped, per_theorem, m_values = collections.Counter(), {}, collections.Counter()
    for name in sorted(th):
        gens_f = gen_rows(run / 'gen' / SPLIT / (name + '.jsonl'))
        vers = {r['sample']: r for r in read_jsonl(run / 'verify' / SPLIT / (name + '.jsonl'))}
        if len(gens_f) != SAMPLES or any(s not in vers for s in gens_f):
            dropped['fresh_incomplete'] += 1
            continue
        in_scope = [s for s in range(SAMPLES) if smp[name][s]['in_scope']]
        if any((name, s) not in bnds for s in in_scope):
            dropped['boundary_incomplete'] += 1
            continue
        m = None
        for cand in (M, M_MIN):
            if all((name, s, k) in gens and (name, s, k) in ver for s in in_scope for k in range(cand)):
                m = cand
                break
        if m is None:
            dropped['u_incomplete'] += 1
            continue
        c = [gens_f[s]['output_tokens'] for s in range(SAMPLES)]
        y = [vers[s]['passed'] is True for s in range(SAMPLES)]
        blocks, sims, u_kind = {}, {}, {}
        for s in in_scope:
            b = bnds[(name, s)]
            blocks[s] = [(gens[(name, s, k)]['output_tokens'], b['prefix_tokens'],
                          ver[(name, s, k)]['passed'] is True) for k in range(m)]
            _, last = r1.last_block(gens_f[s]['text'])
            original = last.group(1) if last else ''
            for k in range(m):
                sims[(s, k)] = r1.similarity(original, gens[(name, s, k)]['text'])
                u_kind[(s, k)] = ver[(name, s, k)].get('kind')
        per_theorem[name] = dict(c=c, y=y, blocks=blocks, m=m, sims=sims, u_kind=u_kind,
                                 fresh_kind={s: vers[s].get('kind') for s in range(SAMPLES)})
        m_values[m] += 1
    return th, smp, per_theorem, m_values, dropped


def replay(c, y, blocks, rng):
    """Item sequences (generated, prefix, passed) of Fresh and U for one ordering.

    Fresh draws the four attempts in the seeded order. U draws the same attempts; after each failed
    in-scope attempt it appends the M blocks of the next attempt in a seeded permutation of the
    in-scope attempts (the 166 recipe, no outcome in the draw)."""
    order = [int(s) for s in rng.permutation(SAMPLES)]
    kperm = {s: [int(k) for k in rng.permutation(len(v))] for s, v in sorted(blocks.items())}
    pool = sorted(blocks)
    sigma = [pool[int(i)] for i in rng.permutation(len(pool))] if pool else []
    fresh, u_items = [], []
    slot = 0
    for s in order:
        it = (c[s], 0, y[s])
        fresh.append(it)
        u_items.append(it)
        if not y[s] and s in blocks:
            q = sigma[slot]
            slot += 1
            u_items.extend(blocks[q][k] for k in kperm[q])
    return fresh, u_items


def solved_within(items, budget, charge):
    """1 if a verified item is reached with cumulative cost within budget, stopping at the first
    item that would exceed it (generated + charge * prefix tokens)."""
    total = 0.0
    for g, p, ok in items:
        total += g + charge * p
        if total > budget * (1 + 1e-9):
            return 0
        if ok:
            return 1
    return 0


def theorem_scores(name, c, y, blocks, replicates=REPLICATES):
    """Mean over seeded orderings of solved (0/1) per policy, budget and charge."""
    import numpy as np
    rng = np.random.default_rng(seed_of('p320-replay', BANK, name))
    unit = sum(c) / len(c)
    acc = collections.defaultdict(float)
    for _ in range(replicates):
        fresh, u_items = replay(c, y, blocks, rng)
        for pol, items in (('fresh', fresh), ('U', u_items)):
            for b in BUDGETS:
                for lam in CHARGES:
                    acc['%s|%d|%g' % (pol, b, lam)] += solved_within(items, b * unit, lam)
    return {k: v / replicates for k, v in acc.items()}


def bootstrap(diffs, reps=BOOT, seed=None):
    """Point and 95% percentile interval (pp) of the mean paired difference."""
    import numpy as np
    d = np.array(diffs, dtype=float)
    rng = np.random.default_rng(seed if seed is not None else seed_of('p320-boot', BANK))
    point = float(d.mean())
    draws = rng.choice(d, size=(reps, len(d)), replace=True).mean(axis=1)
    return point, float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def verdict(point, lo):
    if point >= 1.0 and lo > 0:
        return 'REPLICATED-DEPLOYED'
    if point > 0 and lo > 0:
        return 'PARTIAL'
    if point >= 1.0:
        return 'PARTIAL'
    if point > 0:
        return 'UNRESOLVED'
    return 'NO'


def mde80(diffs):
    """Realised MDE80 in pp: 2.802 * SD(d_t) / sqrt(n), the project's theorem-level rule."""
    import numpy as np
    d = np.array(diffs, dtype=float)
    return float(2.802 * d.std(ddof=1) / np.sqrt(len(d)))


def prepare(args):
    run, rec = Path(args.run), Path(args.record)
    split = args.split
    expected = {SPLIT: 180, 'valid': 171}
    src = Path(args.bank)
    if not src.is_file():
        raise SystemExit('missing 009 bank: ' + str(src))
    if sha_bytes(src.read_bytes()) != SOURCE_BANK_SHA256:
        raise SystemExit('the 009 bank hash moved; refusing to prepare from a different population')
    if (run / 'bank.json').exists():
        raise SystemExit(str(run / 'bank.json') + ' exists; the run directory is not re-prepared')
    bank = json.loads(src.read_text())
    rows = [t for t in bank['theorems'] if t.get('family') == FAMILY and t['split'] == split]
    if len(rows) != expected[split]:
        raise SystemExit('expected %d MOBench/%s rows, got %d' % (expected[split], split, len(rows)))
    protocol = json.loads(Path(args.protocol).read_text())
    protocol.update(dict(study='P320: MathOlympiadBench retest of the final-block retry (%s)' % split,
                         frozen='2026-11-24, before any generation on this population',
                         bank='P320 population digest in experiments/320-mobench-retest/population.json'
                              if split == SPLIT else 'P320 headroom pilot: MOBench valid, one sample'))
    run.mkdir(parents=True, exist_ok=True)
    (run / 'bank.json').write_text(json.dumps(dict(sources=bank.get('sources'), split_rule=bank.get('split_rule'),
                                                   theorems=rows), indent=1) + '\n')
    (run / 'protocol.json').write_text(json.dumps(protocol, indent=1) + '\n')
    if split == SPLIT:
        pop = dict(bank_sha256=sha_bytes(src.read_bytes()), source=str(src), family=FAMILY, split=SPLIT,
                   split_rule=bank.get('split_rule'), theorems=len(rows), digest=population_digest(rows),
                   rows=[dict(name=t['name'], code_sha256=sha(t['lean4_code']))
                         for t in sorted(rows, key=lambda t: t['name'])])
        rec.mkdir(parents=True, exist_ok=True)
        (rec / 'population.json').write_text(json.dumps(pop, indent=1) + '\n')
    print(json.dumps(dict(theorems=len(rows), split=split, digest=population_digest(rows),
                          bank_sha256=sha_bytes(src.read_bytes())), indent=1))


def frozen_inputs(args):
    run, rec = Path(args.run), Path(args.record)
    return dict(module=Path(__file__).read_bytes(), plan=(rec / 'PLAN.md').read_bytes(),
                population=(rec / 'population.json').read_bytes(),
                bank=(run / 'bank.json').read_bytes(), protocol=(run / 'protocol.json').read_bytes())


def assert_frozen(args):
    """Refuse a phase whose code or inputs differ from the freeze: a re-freeze is only legal before
    any sample exists."""
    frozen = json.loads((Path(args.record) / 'freeze.json').read_text())
    bad = sorted(k for k, v in frozen_inputs(args).items() if frozen['sha256'].get(k) != sha_bytes(v))
    if bad:
        raise SystemExit('freeze mismatch in %s: re-freeze only before a sample exists' % ', '.join(bad))


def freeze(args):
    run, rec = Path(args.run), Path(args.record)
    gen = list((run / 'gen').glob('*/*.jsonl')) if (run / 'gen').exists() else []
    work = Path(args.work)
    made = list(work.glob('gen-*.jsonl')) if work.exists() else []
    if gen or made:
        raise SystemExit('refusing to freeze after a sample exists; the freeze precedes generation')
    files = frozen_inputs(args)
    files['source_bank'] = Path(args.bank).read_bytes()
    out = dict(frozen_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'), bank=BANK, samples=SAMPLES, m=M,
               m_min=M_MIN, budgets=BUDGETS, charges=CHARGES, primary=PRIMARY, replicates=REPLICATES,
               expected_fresh=SAMPLES * 180, expected_u_max=M * SAMPLES * 180,
               mde80_prospective_pp=MDE80_PROSPECTIVE_PP, rule=RULE,
               sha256={k: sha_bytes(v) for k, v in files.items()})
    (rec / 'freeze.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out['sha256'], indent=1))


def check_freeze(args):
    run, rec = Path(args.run), Path(args.record)
    frozen = json.loads((rec / 'freeze.json').read_text())
    files = frozen_inputs(args)
    files['source_bank'] = Path(args.bank).read_bytes()
    bad = [(k, frozen['sha256'].get(k), sha_bytes(v)) for k, v in files.items()
           if frozen['sha256'].get(k) != sha_bytes(v)]
    if bad:
        raise SystemExit('freeze mismatch: ' + json.dumps(bad, indent=1))
    if frozen.get('rule') != RULE or frozen.get('primary') != list(PRIMARY) or \
            frozen.get('budgets') != list(BUDGETS) or frozen.get('charges') != list(CHARGES):
        raise SystemExit('freeze mismatch: the rule, primary, budgets or charges moved')
    print('freeze ok: %d inputs match; rule and primary unchanged' % len(files))


def pilot(args):
    """Read the 171-sample valid pilot and apply the frozen gate; exit 1 if it fails."""
    import statistics
    run = Path(args.pilot_run)
    th = read_bank(run)
    rows = []
    for name in sorted(th):
        gens = gen_rows(run / 'gen' / 'valid' / (name + '.jsonl'))
        vers = {r['sample']: r for r in read_jsonl(run / 'verify' / 'valid' / (name + '.jsonl'))}
        for s, g in gens.items():
            ok, why, _ = scope(g)
            rows.append(dict(name=name, sample=s, stopped=g['finish_reason'] == 'stop', in_scope=ok,
                             reason=why, verified=s in vers, passed=vers.get(s, {}).get('passed') is True,
                             tokens=g['output_tokens']))
    n = len(rows)
    if n == 0:
        raise SystemExit('pilot run has no samples')
    out = dict(theorems=len(th), samples=n,
               pass1=sum(r['passed'] for r in rows) / n,
               stopped=sum(r['stopped'] for r in rows) / n,
               in_scope=sum(r['in_scope'] for r in rows) / n,
               median_tokens=statistics.median([r['tokens'] for r in rows]),
               unknown=sum(not r['verified'] for r in rows),
               reasons=collections.Counter(r['reason'] for r in rows if r['reason']))
    checks = dict(verified=out['unknown'] == 0,
                  pass1=PILOT_PASS1[0] <= out['pass1'] <= PILOT_PASS1[1],
                  truncation=1 - out['stopped'] < PILOT_TRUNC,
                  in_scope=out['in_scope'] >= PILOT_IN_SCOPE,
                  median_tokens=out['median_tokens'] < PILOT_MEDIAN_TOKENS)
    out['checks'] = checks
    out['verdict'] = 'GO' if all(checks.values()) else 'STOP'
    (Path(args.pilot_run) / 'pilot.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out, indent=1))
    if out['verdict'] != 'GO':
        raise SystemExit('pilot gate STOP: ' + ', '.join(k for k, v in checks.items() if not v))
    return out


def fresh(args):
    assert_frozen(args)
    from leansignal.harness import rollouts
    ns = argparse.Namespace(run=Path(args.run), split=SPLIT, family=FAMILY, shard=None, descending=False,
                            samples_start=0, samples_end=SAMPLES, model=args.model,
                            max_num_seqs=args.max_num_seqs, max_seconds=args.max_seconds, window=args.window)
    rollouts.generate(ns)


def fresh_verify(args):
    assert_frozen(args)
    from leansignal.harness import rollouts
    ns = argparse.Namespace(run=Path(args.run), split=SPLIT, project=args.project, workers=args.workers,
                            timeout=args.timeout, cpu_limit=args.cpu_limit, heartbeats=args.heartbeats,
                            silence=args.silence, lean=args.lean)
    rollouts.verify(ns)


def sample(args):
    assert_frozen(args)
    run, work = Path(args.run), Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    out = work / 'sample.jsonl'
    if out.exists():
        raise SystemExit('sample.jsonl exists; the sample is frozen')
    th = read_bank(run)
    c, rows, dropped = collections.Counter(), [], []
    for name in sorted(th):
        gens = gen_rows(run / 'gen' / SPLIT / (name + '.jsonl'))
        if len(gens) != SAMPLES:
            dropped.append(dict(name=name, reason='fresh_incomplete', samples=len(gens)))
            continue
        c['theorems'] += 1
        for s in range(SAMPLES):
            ok, why, b = scope(gens[s])
            c['attempts'] += 1
            c['in_scope' if ok else 'out_' + why] += 1
            rows.append(dict(bank=BANK, theorem=name, sample=s, in_scope=ok, reason=why, boundary_char=b))
    for r in rows:
        write_line(out, r)
    counts = dict(c, dropped=dropped)
    (work / 'sample-counts.json').write_text(json.dumps(counts, indent=1) + '\n')
    print(json.dumps(counts, indent=1))


def boundary(args):
    assert_frozen(args)
    from transformers import AutoTokenizer
    run, work = Path(args.run), Path(args.work)
    out = work / ('boundary-%s.jsonl' % BANK)
    if out.exists():
        raise SystemExit(str(out) + ' exists')
    th = read_bank(run)
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)

    def decode(ids):
        return tok.decode(ids, skip_special_tokens=True)
    sample = {(r['theorem'], r['sample']): r for r in read_jsonl(work / 'sample.jsonl')}
    want = collections.defaultdict(list)
    for (name, s), r in sample.items():
        if r['in_scope']:
            want[name].append(s)
    c = collections.Counter()
    for name in sorted(want):
        ids_p = tok.apply_chat_template([{'role': 'user', 'content': th[name]['prompt']}], tokenize=True,
                                        add_generation_prompt=True)
        gens = gen_rows(run / 'gen' / SPLIT / (name + '.jsonl'))
        for s in sorted(want[name]):
            g = gens[s]
            if len(ids_p) != g['prompt_tokens']:
                raise SystemExit('prompt tokens differ from the bank: %s/%d' % (name, s))
            j, p, exact = token_boundary(decode, g['token_ids'], g['text'],
                                         sample[(name, s)]['boundary_char'])
            row = dict(bank=BANK, theorem=name, sample=s, prompt_tokens=len(ids_p), prefix_tokens=j,
                       prefix_chars=len(p), exact=exact, output_tokens=g['output_tokens'])
            write_line(out, row)
            c['rows'] += 1
            c['exact'] += exact
    print(dict(c), flush=True)


def order(work):
    """U requests in the frozen order: k < M_MIN for every attempt first, then k >= M_MIN; inside a
    pass, theorems in a seeded label-independent order, attempts by sample index."""
    bnds = {(r['theorem'], r['sample']): r for r in read_jsonl(Path(work) / ('boundary-%s.jsonl' % BANK))}
    items = sorted(bnds.items(), key=lambda x: (seed_of('p320-order', BANK, x[0][0]), x[0][1]))
    passes = [range(0, M_MIN), range(M_MIN, M)]
    return [(name, s, k, b) for ks in passes for (name, s), b in items for k in ks]


def generate(args):
    assert_frozen(args)
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    run, work = Path(args.run), Path(args.work)
    th = read_bank(run)
    proto = json.loads((run / 'protocol.json').read_text())['generation']
    max_len = proto['max_model_len']
    done = {(r['theorem'], r['sample'], r['k']) for r in read_jsonl(work / ('gen-%s.jsonl' % BANK))}
    todo = [x for x in order(work) if (x[0], x[1], x[2]) not in done]
    print('pending %d blocks' % len(todo), flush=True)
    if not todo:
        return
    engine = generation_engine(args.model, max_len, args.max_num_seqs)
    tok = engine.get_tokenizer()
    core = engine.llm_engine
    started, deadline = time.monotonic(), time.monotonic() + args.max_seconds
    gens = {name: gen_rows(run / 'gen' / SPLIT / (name + '.jsonl')) for name in set(x[0] for x in todo)}
    meta, stats, prompt_cache = {}, collections.Counter(), {}
    pending_at_start = len(todo)

    def prompt_ids(name):
        if name not in prompt_cache:
            prompt_cache[name] = tok.apply_chat_template(
                [{'role': 'user', 'content': th[name]['prompt']}], tokenize=True, add_generation_prompt=True)
        return prompt_cache[name]

    def refill():
        while todo and len(meta) < args.window:
            name, s, k, b = todo.pop(0)
            pids = prompt_ids(name)
            assert len(pids) == b['prompt_tokens'] == gens[name][s]['prompt_tokens']
            ids = list(pids) + list(gens[name][s]['token_ids'][:b['prefix_tokens']])
            if len(ids) >= max_len:
                raise SystemExit('prompt exceeds the %d-token context: %s/%d (%d tokens)'
                                 % (max_len, name, s, len(ids)))
            mx = max_len - len(ids)
            rid = '%s|%d|%d' % (name, s, k)
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=proto['temperature'], top_p=proto['top_p'],
                                            max_tokens=mx, seed=seed_of('p320', BANK, name, s, k)))
            meta[rid] = (name, s, k, len(ids), b['prefix_tokens'], mx, time.time())
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            name, s, k, n_in, n_pre, mx, t0 = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(work / ('gen-%s.jsonl' % BANK), dict(
                bank=BANK, theorem=name, sample=s, k=k, input_tokens=n_in, prefix_tokens=n_pre,
                max_tokens=mx, output_tokens=len(c.token_ids), finish_reason=c.finish_reason,
                text=c.text, seed=seed_of('p320', BANK, name, s, k),
                wall_seconds_since_enqueue=time.time() - t0))
            stats['finished'] += 1
            stats['output_tokens'] += len(c.token_ids)
            stats['input_tokens'] += n_in
            if stats['finished'] % 200 == 0:
                print('done %d  in %d  out %d  %.0fs' % (stats['finished'], stats['input_tokens'],
                                                         stats['output_tokens'], time.monotonic() - started),
                      flush=True)
        if time.monotonic() > deadline:
            print('stopping before walltime; the rest resumes next job', flush=True)
            stats['stopped_early'] = 1
            break
        refill()
    rec = dict(stats, seconds=time.monotonic() - started, gpu=torch.cuda.get_device_name(0),
               job=os.environ.get('PBS_JOBID'), max_num_seqs=args.max_num_seqs, max_model_len=max_len,
               pending_at_start=pending_at_start, unfinished_at_stop=len(meta),
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-%d.json' % time.time_ns())).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def verify_pending(work, run):
    th = read_bank(run)
    bnds = {(r['theorem'], r['sample']): r for r in read_jsonl(Path(work) / ('boundary-%s.jsonl' % BANK))}
    vp = Path(work) / ('verify-%s.jsonl' % BANK)
    vdone = {(r['theorem'], r['sample'], r['k']) for r in read_jsonl(vp)} if vp.exists() else set()
    gens = {(r['theorem'], r['sample'], r['k']): r for r in read_jsonl(Path(work) / ('gen-%s.jsonl' % BANK))}
    fresh = {}
    out = []
    for key, row in gens.items():
        if key in vdone:
            continue
        name, s, k = key
        if name not in fresh:
            fresh[name] = gen_rows(run / 'gen' / SPLIT / (name + '.jsonl'))
        text = prefix_of(bnds[(name, s)], fresh[name][s]['text']) + row['text']
        if row['finish_reason'] != 'stop':
            code, why = None, 'truncated'
        else:
            code, why = full_code(th[name]['lean4_code'], text)
        out.append((key, code, why, th[name].get('theorem', name)))
    return out


def verify(args):
    assert_frozen(args)
    from concurrent.futures import ProcessPoolExecutor
    run, work = Path(args.run), Path(args.work)
    use_project(args.project)
    shared = {}
    for p in (run / 'verify' / SPLIT).glob('*.jsonl'):
        for r in read_jsonl(p):
            if r.get('code_sha256') and r['kind'] in ('verified', 'lean_error', 'cpu_limit', 'silence'):
                shared.setdefault(r['code_sha256'], dict(kind=r['kind'], passed=r['passed'], source='fresh'))
    for r in read_jsonl(work / ('verify-%s.jsonl' % BANK)):
        if r.get('code_sha256') and r['kind'] in ('verified', 'lean_error', 'cpu_limit', 'silence'):
            shared.setdefault(r['code_sha256'], dict(kind=r['kind'], passed=r['passed'], source='p320'))
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            jobs = verify_pending(work, run)
            if not jobs:
                if not args.follow or (work / 'verify-stop').exists():
                    break
                time.sleep(args.poll)
                continue
            fresh, waiting = [], collections.defaultdict(list)
            for key, code, why, thm in jobs:
                row = dict(theorem=key[0], sample=key[1], k=key[2])
                if code is None:
                    write_line(work / ('verify-%s.jsonl' % BANK), dict(row, kind=why, passed=False))
                    continue
                h = sha(code)
                if h in shared:
                    shared[h]['source'] = shared[h].get('source', 'p320')
                    write_line(work / ('verify-%s.jsonl' % BANK), dict(row, code_sha256=h, kind=shared[h]['kind'],
                                                                     passed=shared[h]['passed'], cached=shared[h]['source']))
                    continue
                if h not in waiting:
                    fresh.append((h, code, thm))
                waiting[h].append(row)
            print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs), time.monotonic() - t0), flush=True)
            for i, ((h, _, _), res) in enumerate(zip(fresh, pool.map(r1._compile, [(c, n) for _, c, n in fresh],
                                                                     chunksize=1)), 1):
                shared[h] = dict(kind=res['kind'], passed=res['passed'], source='p320')
                for row in waiting.pop(h):
                    write_line(work / ('verify-%s.jsonl' % BANK), dict(row, code_sha256=h, **res))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            if not args.follow:
                break


def analyse(args):
    assert_frozen(args)
    """Open the sealed bank once: the frozen primary, its interval, MDE and verdict."""
    run, work = Path(args.run), Path(args.work)
    th, smp, per_theorem, m_values, dropped = load_all(work, run)
    if not per_theorem:
        raise SystemExit('no complete theorem; nothing to analyse')
    scored = {name: theorem_scores(name, t['c'], t['y'], t['blocks']) for name, t in per_theorem.items()}
    cells = {}
    for pol in ('fresh', 'U'):
        for b in BUDGETS:
            for lam in CHARGES:
                key = '%s|%d|%g' % (pol, b, lam)
                cells[key] = sum(scored[name][key] for name in per_theorem) / len(per_theorem)
    contrasts = {}
    for lam in CHARGES:
        diffs = [100 * (scored[name]['U|%d|%g' % (PRIMARY[0], lam)] -
                        scored[name]['fresh|%d|%g' % (PRIMARY[0], lam)]) for name in sorted(per_theorem)]
        point, lo, hi = bootstrap(diffs)
        contrasts['%g' % lam] = dict(point_pp=point, lo_pp=lo, hi_pp=hi, mde80_pp=mde80(diffs),
                                     verdict=verdict(point, lo), n=len(diffs),
                                     fresh_rate=cells['fresh|%d|%g' % (PRIMARY[0], lam)],
                                     u_rate=cells['U|%d|%g' % (PRIMARY[0], lam)])
    u_blocks = [(name, s, k) for name in per_theorem for (s, k) in per_theorem[name]['sims']]
    passing = [(name, s, k) for (name, s, k) in u_blocks if per_theorem[name]['blocks'][s][k][2]]
    near = [per_theorem[name]['sims'][(s, k)] >= r1.NEAR_COPY for (name, s, k) in passing]
    kinds = collections.Counter(per_theorem[name]['u_kind'][(s, k)] for (name, s, k) in u_blocks)
    fresh_kinds = collections.Counter(k for n in per_theorem for k in per_theorem[n]['fresh_kind'].values())
    pop = json.loads((Path(args.record) / 'population.json').read_text())
    out = dict(bank=BANK, population=dict(bank_sha256=pop['bank_sha256'], digest=pop['digest'],
                                         theorems=len(th), analysed=len(per_theorem)),
               rule=RULE, primary=list(PRIMARY), samples=SAMPLES,
               m_values={str(k): v for k, v in sorted(m_values.items())}, dropped=dict(dropped),
               in_scope_attempts=sum(1 for r in read_jsonl(work / 'sample.jsonl') if r['in_scope']),
               fresh_pass4=sum(sum(per_theorem[n]['y']) / SAMPLES for n in per_theorem) / len(per_theorem),
               contrasts=contrasts, verdict=contrasts['%g' % PRIMARY[1]]['verdict'],
               redraw=dict(passing=len(passing), near_copy=sum(near), near_copy_share=(sum(near) / len(passing)) if passing else None,
                           kinds=dict(kinds)),
               fresh_kinds=dict(fresh_kinds),
               cells={k: v for k, v in cells.items()})
    (Path(args.record) / 'analysis.json').write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(dict(verdict=out['verdict'], primary=contrasts['%g' % PRIMARY[1]], m=m_values,
                          analysed=len(per_theorem), dropped=dict(dropped)), indent=1))


def synthetic_analysis(root, block_passes, fresh_passes=()):
    """Build a tiny frozen work/run tree and run `analyse` on it; returns the analysis dict.

    Used by the self-test to exercise the file-loading path end to end (no GPU, no Lean, no
    tokenizer): three theorems, four fresh samples each, four redraws per attempt."""
    root = Path(root)
    run, work, rec = root / 'run', root / 'work', root / 'record'
    for d in (run / 'gen' / SPLIT, run / 'verify' / SPLIT, work, rec):
        d.mkdir(parents=True, exist_ok=True)
    th = {}
    for i in range(3):
        name = 't%d' % i
        th[name] = dict(name=name, split=SPLIT, family=FAMILY, theorem=name,
                        lean4_code='theorem %s : True := by sorry' % name, prompt='p')
        with open(run / 'gen' / SPLIT / (name + '.jsonl'), 'w') as f:
            for s in range(SAMPLES):
                f.write(json.dumps(dict(sample=s, prompt_tokens=10, output_tokens=100,
                                        finish_reason='stop', text='x', token_ids=[])) + '\n')
        with open(run / 'verify' / SPLIT / (name + '.jsonl'), 'w') as f:
            for s in range(SAMPLES):
                f.write(json.dumps(dict(sample=s, passed=(i, s) in fresh_passes, kind='verified')) + '\n')
        for s in range(SAMPLES):
            write_line(work / 'sample.jsonl', dict(bank=BANK, theorem=name, sample=s, in_scope=True,
                                                   reason=None, boundary_char=1))
            write_line(work / ('boundary-%s.jsonl' % BANK), dict(bank=BANK, theorem=name, sample=s,
                                                                 prompt_tokens=10, prefix_tokens=100,
                                                                 prefix_chars=10, exact=True))
            for k in range(M):
                write_line(work / ('gen-%s.jsonl' % BANK), dict(theorem=name, sample=s, k=k,
                                                                output_tokens=50, finish_reason='stop', text='b'))
                write_line(work / ('verify-%s.jsonl' % BANK), dict(theorem=name, sample=s, k=k,
                                                                   passed=block_passes, kind='verified'))
    (run / 'bank.json').write_text(json.dumps(dict(theorems=list(th.values())), indent=1) + '\n')
    (run / 'protocol.json').write_text('{}')
    pop = dict(bank_sha256='x', digest='y', theorems=3)
    (rec / 'population.json').write_text(json.dumps(pop, indent=1) + '\n')
    (rec / 'PLAN.md').write_text('synthetic')
    files = dict(module=Path(__file__).read_bytes(), plan=(rec / 'PLAN.md').read_bytes(),
                 population=(rec / 'population.json').read_bytes(), bank=(run / 'bank.json').read_bytes(),
                 protocol=(run / 'protocol.json').read_bytes())
    (rec / 'freeze.json').write_text(json.dumps(dict(sha256={k: sha_bytes(v) for k, v in files.items()},
                                                    rule=RULE, primary=list(PRIMARY), budgets=list(BUDGETS),
                                                    charges=list(CHARGES)), indent=1) + '\n')
    analyse(argparse.Namespace(run=str(run), work=str(work), record=str(rec)))
    return json.loads((rec / 'analysis.json').read_text())


def self_test(args=None):
    """Synthetic checks of the replay accounting, the paired interval and the verdict rule."""
    import numpy as np
    # Solved-within: a passing item inside the budget counts; the first item over it stops the walk.
    assert solved_within([(10, 0, False), (10, 0, True)], 25, 0.0) == 1
    assert solved_within([(10, 0, False), (20, 0, True)], 25, 0.0) == 0
    assert solved_within([(10, 100, True)], 15, 0.1) == 0          # 10 + 0.1 * 100 = 20 > 15
    assert solved_within([(5, 100, True)], 15, 0.1) == 1           # 5 + 10 = 15 <= 15
    # Replay: U spends the failed attempt's tokens and then a redraw; Fresh does not.
    c, y, blocks = [100, 100, 100, 100], [False, False, False, False], {s: [(50, 10, True)] * 4 for s in range(4)}
    rng = np.random.default_rng(0)
    fresh, u_items = replay(c, y, blocks, rng)
    assert len(fresh) == 4 and len(u_items) > 4
    assert u_items[1][0] == 50 and u_items[1][1] == 10
    # At 4 equivalents (budget 400) the U arm can reach the redraw after one failed attempt.
    assert solved_within(u_items, 400, 0.0) == 1
    # Verdict rule: all four branches, including the UNRESOLVED gap 320's prose omitted.
    assert verdict(1.2, 0.1) == 'REPLICATED-DEPLOYED' and verdict(0.5, 0.1) == 'PARTIAL'
    assert verdict(0.5, -0.1) == 'UNRESOLVED' and verdict(1.2, -0.1) == 'PARTIAL'
    assert verdict(-0.2, -1.0) == 'NO'
    # Paired interval and MDE on a known shift.
    d = [10.0] * 40 + [0.0] * 40
    point, lo, hi = bootstrap(d, seed=7)
    assert abs(point - 5.0) < 1e-9 and lo < point < hi
    assert mde80(d) > 0
    # The population digest is order-independent and changes with the statement.
    a = [dict(name='a', lean4_code='x'), dict(name='b', lean4_code='y')]
    assert population_digest(a) == population_digest(list(reversed(a)))
    assert population_digest(a) != population_digest([dict(name='a', lean4_code='z'), a[1]])
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        out = synthetic_analysis(tmp, block_passes=True)
        assert out['verdict'] == 'REPLICATED-DEPLOYED' and out['contrasts']['0.1']['point_pp'] > 50, out
    with tempfile.TemporaryDirectory() as tmp:
        out = synthetic_analysis(tmp, block_passes=False)
        assert out['verdict'] == 'NO' and abs(out['contrasts']['0.1']['point_pp']) < 1e-9, out
    with tempfile.TemporaryDirectory() as tmp:
        out = synthetic_analysis(tmp, block_passes=True, fresh_passes={(0, 0)})
        assert out['verdict'] == 'PARTIAL' and 50 < out['contrasts']['0.1']['point_pp'] < 80, out  # n=3: LB lands at 0
        pop = Path(tmp) / 'record' / 'population.json'
        pop.write_text(pop.read_text() + ' ')
        try:
            assert_frozen(argparse.Namespace(run=str(Path(tmp) / 'run'), record=str(Path(tmp) / 'record')))
            raise AssertionError('the freeze guard did not fire on a tampered input')
        except SystemExit:
            pass
    # The pilot gate is the decision point for the GPU test and had never been executed before its
    # first real run: it raised KeyError('reason') on its first row. Cover both branches end to end.
    def synthetic_pilot(run, passed, stopped=(), one_block=()):
        run = Path(run)
        (run / 'gen' / 'valid').mkdir(parents=True)
        (run / 'verify' / 'valid').mkdir(parents=True)
        (run / 'bank.json').write_text(json.dumps(dict(theorems=[
            dict(name='t0', lean4_code='theorem t0 : True := by sorry')])))
        two = 'plan\n```lean4\nfirst\n```\nand\n```lean4\nsecond\n```'
        one = 'plan\n```lean4\nonly\n```'
        with (run / 'gen' / 'valid' / 't0.jsonl').open('w') as f:
            for s in range(40):
                f.write(json.dumps(dict(sample=s, output_tokens=1000, text=one if s in one_block else two,
                                        finish_reason='length' if s in stopped else 'stop')) + '\n')
        with (run / 'verify' / 'valid' / 't0.jsonl').open('w') as f:
            for s in range(40):
                f.write(json.dumps(dict(sample=s, kind='verified', passed=s in passed)) + '\n')
        return run

    with tempfile.TemporaryDirectory() as tmp:
        run = synthetic_pilot(Path(tmp) / 'run', passed={0, 1}, stopped={2}, one_block={3})
        out = pilot(argparse.Namespace(pilot_run=str(run)))
        assert out['verdict'] == 'GO' and out['samples'] == 40, out
        assert out['reasons'] == {'not_stopped': 1, 'fewer_than_two_blocks': 1}, out
        assert (run / 'pilot.json').is_file()
    with tempfile.TemporaryDirectory() as tmp:
        run = synthetic_pilot(Path(tmp) / 'run', passed=set(range(8)))
        try:
            pilot(argparse.Namespace(pilot_run=str(run)))
            raise AssertionError('the pilot gate did not stop a pass@1 above its range')
        except SystemExit:
            pass
    print('mobench_retest self-test passed')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=['prepare', 'freeze', 'check-freeze', 'fresh', 'fresh-verify', 'pilot',
                                     'sample', 'boundary', 'generate', 'verify', 'analyse', 'self-test'])
    p.add_argument('--run', default='work/p320/run')
    p.add_argument('--split', default=SPLIT, choices=[SPLIT, 'valid'])
    p.add_argument('--pilot-run', default='work/p320/pilot')
    p.add_argument('--work', default='work/p320/work')
    p.add_argument('--record', default=str(RECORD))
    p.add_argument('--bank', default=str(SOURCE_BANK))
    p.add_argument('--protocol', default=str(SOURCE_PROTOCOL))
    p.add_argument('--model', type=Path, default=Path('models/Goedel-LM__Goedel-Prover-V2-8B'))
    p.add_argument('--project', type=Path)
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--max-num-seqs', type=int, default=18)
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--poll', type=float, default=60)
    p.add_argument('--follow', action='store_true')
    p.add_argument('--timeout', type=float, default=3600)
    p.add_argument('--cpu-limit', type=int, default=300)
    p.add_argument('--heartbeats', type=int, default=400000)
    p.add_argument('--silence', type=float, default=300)
    p.add_argument('--lean', default=None)
    a = p.parse_args(argv)
    if a.lean is None:
        from leansignal.harness.lean import LEAN
        a.lean = str(LEAN)
    globals()[a.phase.replace('-', '_')](a)


if __name__ == '__main__':
    main()
