#!/usr/bin/env python3
"""F2 (178): is re-formalisation's gain reasoning reuse, or just cheaper Lean candidates?

166 (R1) resampled only the final Lean block of an attempt, after its full reasoning (U). F2 adds
cheaper candidates on the same development banks and theorems, at equal generated tokens:

  <bank>-c50, <bank>-c25   the reasoning cut at the sentence end nearest 0.5 / 0.25 of its tokens,
                           Goedel's own final-block heading forced, 2 blocks from each of the first 4
                           in-scope attempts (the three banks of 166)
  deepseek-minif2f-noncot  DeepSeek-Prover-V2-7B's native non-CoT prompt (the bank's CoT prompt
                           without its plan instruction; the paper's appendix A.1), 64 draws per
                           theorem of 166's DeepSeek sample

Fresh, R and U come from the banks and 166's per-block rows (no regeneration); 166's work folder
and rows are read, never written. Phases: cut (CPU in the study container: tokenizer) · generate
(GPU) · verify (Lean) · analyse (CPU) · self-test.
"""
import argparse
import collections
import json
import os
from pathlib import Path
import time

from leansignal.studies import reformalise as r1
from leansignal.studies.reformalise import (NESTED, SAMPLES, BOOT, NEAR_COPY, sha, seed_of, write_line, last_block,
                                            cut_point, prefix_of, similarity, new_block, first_success_cost,
                                            bootstrap, load_boundaries)
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import use_project

R1_WORK = Path('work/r1/work')
R1_BLOCKS = Path('work/r1/blocks')
BANKS = list(r1.BANKS)                       # goedel-minif2f, goedel-proofnet, deepseek-minif2f
GOEDEL = r1.MODELS['goedel']['banks']
FRACTIONS = {'c50': 0.5, 'c25': 0.25}        # generation order inside a theorem: c50 first
CUT_ATTEMPTS = 4
CUT_M = 2
FORCED = '\n\n### Complete Lean 4 Proof\n\n```lean4\n'   # the heading before every prover's final block
NONCOT = 'deepseek-minif2f-noncot'
NONCOT_SOURCE = 'deepseek-minif2f'
DRAWS = 64
DRAW_PASS = 16
NONCOT_LEN = 8192
NONCOT_SEQS = 28
COT_SUFFIX = ('\n\nBefore producing the Lean 4 code to formally prove the given theorem, provide a detailed proof '
              'plan outlining the main proof steps and strategies.\nThe plan should highlight key ideas, '
              'intermediate lemmas, and proof structures that will guide the construction of the final formal '
              'proof.')
BUDGETS = (4, 16)
CHARGES = (0.0, 0.1, 0.3, 1.0)
PRIMARY = (16, 0.3)
REPLICATES = r1.REPLICATES
POLICIES = ('fresh', 'R', 'U', 'U4', 'c50', 'c25', 'N')


def cut_arms(bank):
    return ['%s-%s' % (bank, f) for f in FRACTIONS]


ARMS = [a for b in BANKS for a in cut_arms(b)] + [NONCOT]


def source(arm):
    return NONCOT_SOURCE if arm == NONCOT else arm.rsplit('-', 1)[0]


def fraction_of(arm):
    return FRACTIONS[arm.rsplit('-', 1)[1]]


def model_of(arm):
    return r1.BANKS[source(arm)]['model']


def bank_gens(bank, names=None):
    """{theorem: {sample: gen_row}} of a development bank's saved attempts (no verdicts)."""
    run, th = r1.bank_theorems(bank)
    out = {}
    for gp in sorted((run / 'gen' / r1.SPLIT).glob('*.jsonl')):
        if names is not None and gp.stem not in names:
            continue
        if th[gp.stem]['split'] != r1.SPLIT:
            raise SystemExit('refusing a non-development theorem: ' + gp.stem)
        gens = {}
        for g in read_jsonl(gp):
            gens.setdefault(g['sample'], g)
        out[gp.stem] = gens
    return out


def r1_sample(bank):
    """166's sample rows of a bank (theorems not always solved, attempts 0-7)."""
    return [r for r in read_jsonl(R1_WORK / 'sample.jsonl') if r['bank'] == bank]


def cut_attempts(bank):
    """{theorem: [sample]}: the first CUT_ATTEMPTS in-scope attempts with a 166 boundary."""
    out = collections.defaultdict(list)
    for (name, s) in sorted(load_boundaries(R1_WORK, bank)):
        out[name].append(s)
    return {n: ss[:CUT_ATTEMPTS] for n, ss in out.items()}


def r1_sample_theorems(bank):
    return {r['theorem'] for r in r1_sample(bank)}


def noncot_theorems():
    return sorted({r['theorem'] for r in r1_sample(NONCOT_SOURCE)})


def noncot_prompt(cot_prompt):
    if not cot_prompt.endswith(COT_SUFFIX):
        raise SystemExit('the bank prompt does not end with the CoT instruction')
    return cot_prompt[:-len(COT_SUFFIX)]


def cut(args):
    """Cut rows for one model's banks: per attempt and fraction, the token cut and the forced header."""
    from transformers import AutoTokenizer
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)

    def decode(x):
        return tok.decode(x, skip_special_tokens=True)
    forced_ids = tok.encode(FORCED, add_special_tokens=False)
    for bank in r1.MODELS[args.model_key]['banks']:
        outs = {a: work / ('boundary-%s.jsonl' % a) for a in cut_arms(bank)}
        if any(p.exists() for p in outs.values()):
            raise SystemExit('cut rows exist for ' + bank)
        bnds = load_boundaries(R1_WORK, bank)
        want = cut_attempts(bank)
        gens = bank_gens(bank, set(want))
        c = collections.Counter()
        for name in sorted(want):
            for s in want[name]:
                b, g = bnds[(name, s)], gens[name][s]
                for arm in cut_arms(bank):
                    c[arm + '|attempts'] += 1
                    cp = cut_point(decode, g['token_ids'], g['text'], b['prefix_tokens'], fraction_of(arm))
                    if cp is None:
                        c[arm + '|no_cut_point'] += 1
                        continue
                    j, p, ch = cp
                    exact = p == g['text'][:ch]
                    write_line(outs[arm], dict(bank=arm, theorem=name, sample=s, prompt_tokens=b['prompt_tokens'],
                                               prefix_tokens=j, cut_char=ch, full_prefix_tokens=b['prefix_tokens'],
                                               realised_fraction=j / b['prefix_tokens'], forced_ids=forced_ids,
                                               prefix_text=p + FORCED, exact=exact))
                    c[arm + '|rows'] += 1
                    c[arm + '|exact'] += exact
        print(bank, dict(c), flush=True)


def gen_done(work, arm):
    p = Path(work) / ('gen-%s.jsonl' % arm)
    done = {}
    for r in (read_jsonl(p) if p.exists() else []):
        done.setdefault((r['theorem'], r['sample'], r['k']), r)
    return done


def theorem_order(bank, name):
    return seed_of('f2-order', bank, name)


def queue(work, arm_kind, model_key):
    """Frozen generation order: (arm, theorem, sample, k, row). Non-CoT: draws 0-15 of every theorem,
    then 16-31, ...; cut: theorems of the model's banks in a seeded order, each theorem's attempts,
    c50 then c25, k = 0, 1."""
    out = []
    if arm_kind == 'noncot':
        names = sorted(noncot_theorems(), key=lambda n: (theorem_order(NONCOT, n), n))
        for start in range(0, DRAWS, DRAW_PASS):
            out += [(NONCOT, n, d, 0, None) for n in names for d in range(start, start + DRAW_PASS)]
        return out
    items = []
    for bank in r1.MODELS[model_key]['banks']:
        rows = {a: load_boundaries(work, a) for a in cut_arms(bank)}
        for name, ss in cut_attempts(bank).items():
            items.append((theorem_order(bank, name), bank, name, ss, rows))
    for _, bank, name, ss, rows in sorted(items):
        for s in ss:
            for arm in cut_arms(bank):
                if (name, s) in rows[arm]:
                    out += [(arm, name, s, k, rows[arm][(name, s)]) for k in range(CUT_M)]
    return out


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    kind, mk = args.arm, args.model_key
    if kind == 'noncot' and mk != 'deepseek':
        raise SystemExit('the non-CoT arm is DeepSeek only')
    banks = [NONCOT_SOURCE] if kind == 'noncot' else r1.MODELS[mk]['banks']
    protos = {b: json.loads((Path(r1.BANKS[b]['run']) / 'protocol.json').read_text())['generation'] for b in banks}
    max_len = {g['max_model_len'] for g in protos.values()}
    assert len(max_len) == 1 and all(g['temperature'] == 1.0 and g['top_p'] == 0.95 for g in protos.values())
    max_len = max_len.pop()
    max_num_seqs = r1.MODELS[mk]['max_num_seqs']
    if kind == 'noncot':
        max_len, max_num_seqs = NONCOT_LEN, NONCOT_SEQS
    todo = queue(work, kind, mk)
    arms = sorted({x[0] for x in todo})
    done = {a: gen_done(work, a) for a in arms}
    todo = [x for x in todo if (x[1], x[2], x[3]) not in done[x[0]]]
    if args.limit:
        todo = todo[:args.limit]
    print('pending %d' % len(todo), flush=True)
    if not todo:
        return
    gens = {} if kind == 'noncot' else {b: bank_gens(b, set(cut_attempts(b))) for b in banks}
    theorems = {b: r1.bank_theorems(b)[1] for b in banks}
    engine = generation_engine(args.model, max_len, max_num_seqs)
    tok = engine.get_tokenizer()
    core = engine.llm_engine
    started = time.monotonic()
    deadline = started + args.max_seconds
    meta, stats = {}, collections.Counter()
    prompt_cache = {}
    pending_at_start = len(todo)

    def prompt_ids(bank, name):
        if (bank, name) not in prompt_cache:
            text = theorems[bank][name]['prompt']
            if kind == 'noncot':
                text = noncot_prompt(text)
            prompt_cache[(bank, name)] = tok.apply_chat_template([{'role': 'user', 'content': text}],
                                                                 tokenize=True, add_generation_prompt=True)
        return prompt_cache[(bank, name)]

    def refill():
        while todo and len(meta) < args.window:
            arm, name, s, k, b = todo.pop(0)
            bank = source(arm)
            pids = prompt_ids(bank, name)
            if kind == 'noncot':
                ids, n_pre = list(pids), 0
            else:
                g = gens[bank][name][s]
                assert len(pids) == b['prompt_tokens'] == g['prompt_tokens']
                ids = list(pids) + list(g['token_ids'][:b['prefix_tokens']]) + list(b['forced_ids'])
                n_pre = b['prefix_tokens'] + len(b['forced_ids'])
            mx = max_len - len(ids)
            seed = seed_of('f2', arm, name, s, k)
            rid = '%s|%s|%d|%d' % (arm, name, s, k)
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx, seed=seed))
            meta[rid] = (arm, name, s, k, len(ids), n_pre, mx, seed, time.time())
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            arm, name, s, k, n_in, n_pre, mx, seed, t0 = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(work / ('gen-%s.jsonl' % arm), dict(
                bank=arm, theorem=name, sample=s, k=k, input_tokens=n_in, prefix_tokens=n_pre, max_tokens=mx,
                output_tokens=len(c.token_ids), finish_reason=c.finish_reason, text=c.text, seed=seed,
                wall_seconds_since_enqueue=time.time() - t0))
            stats['finished'] += 1
            stats['output_tokens'] += len(c.token_ids)
            stats['input_tokens'] += n_in
            stats['out|' + arm] += len(c.token_ids)
            stats['blocks|' + arm] += 1
            if stats['finished'] % 200 == 0:
                print('done %d  in %d  out %d  %.0fs' % (stats['finished'], stats['input_tokens'],
                      stats['output_tokens'], time.monotonic() - started), flush=True)
        if time.monotonic() > deadline:
            print('stopping before walltime; the rest resumes next job', flush=True)
            stats['stopped_early'] = 1
            break
        refill()
    rec = dict(stats, arm=kind, model_key=mk, seconds=time.monotonic() - started,
               gpu=torch.cuda.get_device_name(0), job=os.environ.get('PBS_JOBID'), max_num_seqs=max_num_seqs,
               max_model_len=max_len, pending_at_start=pending_at_start, unfinished_at_stop=len(meta),
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-%s-%s-%d.json' % (kind, mk, time.time_ns()))).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def candidate_text(arm, bnd, gen_row):
    """The whole output a cut block or non-CoT draw stands for (what `full_code` reads)."""
    if arm == NONCOT:
        return gen_row['text']
    return bnd['prefix_text'] + gen_row['text']


def shared_cache():
    """Verdicts under the 016 policy by code hash: the development banks', 166's, then F2's own."""
    cache = {}
    for b in BANKS:
        cache.update(r1.bank_cache(b))
        for r in read_jsonl(R1_WORK / ('verify-%s.jsonl' % b)):
            if r.get('code_sha256') and r['kind'] in ('verified', 'lean_error', 'cpu_limit', 'silence'):
                cache.setdefault(r['code_sha256'], dict(kind=r['kind'], passed=r['passed'], source='r1'))
    return cache


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    shared = shared_cache()
    for a in ARMS:
        vp = work / ('verify-%s.jsonl' % a)
        for r in (read_jsonl(vp) if vp.exists() else []):
            if r.get('code_sha256') and r['kind'] in ('verified', 'lean_error', 'cpu_limit', 'silence'):
                shared.setdefault(r['code_sha256'], dict(kind=r['kind'], passed=r['passed'], source='f2'))
    order = {}
    # cut arms first (178 dev log, 2026-11-19: Lean throughput), then the non-CoT passes
    for i, x in enumerate(queue(work, 'cut', 'goedel') + queue(work, 'cut', 'deepseek')
                          + queue(work, 'noncot', 'deepseek')):
        order[x[:4]] = i
    theorems = {b: r1.bank_theorems(b)[1] for b in BANKS}
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            jobs = []
            for a in ARMS:
                if not (work / ('gen-%s.jsonl' % a)).exists():
                    continue
                bank = source(a)
                bnds = {} if a == NONCOT else load_boundaries(work, a)
                vp = work / ('verify-%s.jsonl' % a)
                vdone = {(r['theorem'], r['sample'], r['k']) for r in read_jsonl(vp)} if vp.exists() else set()
                for key, row in gen_done(work, a).items():
                    if key in vdone:
                        continue
                    name, s, k = key
                    if row['finish_reason'] != 'stop':
                        code, why = None, 'truncated'
                    else:
                        code, why = full_code(theorems[bank][name]['lean4_code'],
                                              candidate_text(a, bnds.get((name, s)), row))
                    jobs.append((order.get((a,) + key, 1 << 30), a, key, code, why,
                                 theorems[bank][name].get('theorem', name)))
            jobs = sorted(jobs)[:args.batch]   # rescan often, so newly generated rows earlier in the order go first
            if not jobs:
                if not args.follow or (work / 'verify-stop').exists():
                    break
                time.sleep(args.poll)
                continue
            fresh, waiting = [], collections.defaultdict(list)
            for _, a, key, code, why, thm in jobs:
                row = dict(theorem=key[0], sample=key[1], k=key[2])
                if code is None:
                    write_line(work / ('verify-%s.jsonl' % a), dict(row, kind=why, passed=False))
                    continue
                h = sha(code)
                if h in shared:
                    c = shared[h]
                    write_line(work / ('verify-%s.jsonl' % a), dict(row, code_sha256=h, kind=c['kind'],
                                                                     passed=c['passed'], cached=c['source']))
                    continue
                if h not in waiting:
                    fresh.append((h, code, thm))
                waiting[h].append((a, row))
            print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs), time.monotonic() - t0), flush=True)
            for i, ((h, _, _), res) in enumerate(zip(fresh, pool.map(r1._compile, [(c, n) for _, c, n in fresh],
                                                                     chunksize=1)), 1):
                shared[h] = dict(kind=res['kind'], passed=res['passed'], source='f2')
                for j, (a, row) in enumerate(waiting.pop(h)):
                    extra = dict(res, compiled=True) if j == 0 else dict(kind=res['kind'], passed=res['passed'],
                                                                         cached='f2')
                    write_line(work / ('verify-%s.jsonl' % a), dict(row, code_sha256=h, **extra))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            if not args.follow:
                break


def draws(c, y, blocks, rng):
    """166's replay draws, in its order, from its generator: (order, kperm, sigma)."""
    first = list(rng.permutation(NESTED))
    rest = list(NESTED + rng.permutation(SAMPLES - NESTED))
    kperm = {s: list(rng.permutation(len(v))) for s, v in sorted(blocks.items())}
    pool = sorted(blocks)
    sigma = [pool[i] for i in rng.permutation(len(pool))] if pool else []
    return first + rest, kperm, sigma


def sequences(c, y, blocks, blocks4, cuts, ndraws, rng, rng2):
    """Item sequences (generated, prefix, passed, kind) of every policy for one ordering.

    rng is 166's replay generator (Fresh, R and U are 166's exactly); rng2 draws U4's and the cut
    arms' shared slot order and block order, and the non-CoT draw order. kind: 'f' a bank attempt,
    'b' a block, 'n' a non-CoT draw."""
    order, kperm, sigma = draws(c, y, blocks, rng)
    pool4 = sorted(blocks4)
    sigma4 = [pool4[i] for i in rng2.permutation(len(pool4))] if pool4 else []
    kperm4 = {s: list(rng2.permutation(CUT_M)) for s in pool4}
    npi = list(rng2.permutation(len(ndraws))) if ndraws else []
    pol = {p: [] for p in POLICIES}
    pol['N'] = [ndraws[i] + ('n',) for i in npi]
    slot = 0
    for s in order:
        it = (c[s], 0, y[s], 'f')
        for v in pol.values():
            v.append(it)
        if not y[s] and s in blocks:
            pol['R'].extend(blocks[s][k] + ('b',) for k in kperm[s])
            q = sigma[slot]
            pol['U'].extend(blocks[q][k] + ('b',) for k in kperm[q])
            if slot < len(sigma4):
                q = sigma4[slot]
                pol['U4'].extend(blocks4[q][k] + ('b',) for k in kperm4[q])
                for arm, cb in cuts.items():
                    if q in cb:
                        pol[arm].extend(cb[q][k] + ('b',) for k in kperm4[q])
            slot += 1
    return pol


def walk(items, budget, charge):
    """(items spent, generated tokens of bank attempts, of new candidates) under the stop rule."""
    total, n, gf, gn = 0.0, 0, 0, 0
    for g, p, ok, kind in items:
        if total + g + charge * p > budget * (1 + 1e-9):
            break
        total += g + charge * p
        n += 1
        if kind == 'f':
            gf += g
        else:
            gn += g
        if ok:
            break
    return n, gf, gn


def theorem_scores(bank, name, c, y, blocks, blocks4, cuts, ndraws, replicates):
    import numpy as np
    rng = np.random.default_rng(seed_of('r1-replay', bank, name))
    rng2 = np.random.default_rng(seed_of('f2-replay', bank, name))
    unit = sum(c) / len(c)
    acc = collections.defaultdict(float)
    for _ in range(replicates):
        for p, items in sequences(c, y, blocks, blocks4, cuts, ndraws, rng, rng2).items():
            fc = first_success_cost([x[:3] for x in items])
            for b in BUDGETS:
                for lam in CHARGES:
                    acc['%s|%d|%g' % (p, b, lam)] += fc is not None and fc[0] + lam * fc[1] <= b * unit * (1 + 1e-9)
            for lam in (0.0, 0.3):
                n, gf, gn = walk(items, 16 * unit, lam)
                acc['%s|16|%g|candidates' % (p, lam)] += n
                acc['%s|16|%g|tok_fresh' % (p, lam)] += gf
                acc['%s|16|%g|tok_new' % (p, lam)] += gn
    return {k: v / replicates for k, v in acc.items()}


def load_arm(work, arm):
    gens = gen_done(work, arm)
    ver = {}
    vp = Path(work) / ('verify-%s.jsonl' % arm)
    for r in (read_jsonl(vp) if vp.exists() else []):
        ver.setdefault((r['theorem'], r['sample'], r['k']), r)
    return gens, ver


def r1_blocks(bank):
    """{theorem: {sample: [(generated, prefix, passed)] * 4}} from 166's text-free rows."""
    out = collections.defaultdict(dict)
    rows = collections.defaultdict(dict)
    for r in read_jsonl(R1_BLOCKS / ('blocks-%s.jsonl' % bank)):
        rows[(r['theorem'], r['sample'])][r['k']] = r
    for (name, s), ks in rows.items():
        if sorted(ks) != list(range(r1.M)):
            raise SystemExit('166 rows incomplete: %s/%d' % (name, s))
        out[name][s] = [(ks[k]['output_tokens'], ks[k]['prefix_tokens'], ks[k]['passed'] is True)
                        for k in range(r1.M)]
    return out


def cut_complete(work, bank):
    """Per cut arm, {theorem: {sample: [(g, p, passed)] * CUT_M}}, and the theorems whose cut rows are
    not all generated and verified (the GPU or Lean stop): they leave every contrast with a cut arm or
    U4 in this bank. None for the theorems when the bank's cut arms never ran."""
    want = cut_attempts(bank)
    if not any(gen_done(work, a) for a in cut_arms(bank)):
        return {a: {} for a in FRACTIONS}, None
    arms, missing = {}, set()
    for arm in cut_arms(bank):
        bp = Path(work) / ('boundary-%s.jsonl' % arm)
        bnds = load_boundaries(work, arm) if bp.exists() else {}
        gens, ver = load_arm(work, arm)
        out = collections.defaultdict(dict)
        for name, ss in want.items():
            for s in ss:
                if (name, s) not in bnds:
                    continue
                keys = [(name, s, k) for k in range(CUT_M)]
                if not all(x in gens and x in ver for x in keys):
                    missing.add(name)
                    continue
                pre = bnds[(name, s)]['prefix_tokens'] + len(bnds[(name, s)]['forced_ids'])
                out[name][s] = [(gens[x]['output_tokens'], pre, ver[x]['passed'] is True) for x in keys]
        arms[arm.rsplit('-', 1)[1]] = out
    return arms, missing


def noncot_complete(work):
    """(D, {theorem: [(g, 0, passed)] * D}): D the largest pass end with every theorem's draws < D
    generated and verified (0 if none)."""
    gens, ver = load_arm(work, NONCOT)
    names = noncot_theorems()
    for d in range(DRAWS, 0, -DRAW_PASS):
        if all((n, i, 0) in gens and (n, i, 0) in ver for n in names for i in range(d)):
            return d, {n: [(gens[(n, i, 0)]['output_tokens'], 0, ver[(n, i, 0)]['passed'] is True)
                           for i in range(d)] for n in names}
    return 0, {}


def analyse(args):
    work = Path(args.work)
    if args.out and Path(args.out).exists():
        raise SystemExit(args.out + ' exists: the analysis runs once')
    r1_totals = json.loads(Path(args.r1_analysis).read_text())['totals']
    per_bank, cut_scores, report, fit = {}, {}, {}, []
    nd, ndraws_by = noncot_complete(work)
    for bank in BANKS:
        rows = r1.bank_rows(bank)
        strata = {r['theorem']: r['stratum'] for r in r1_sample(bank)}
        blocks_by = r1_blocks(bank)
        cuts_by, dropped = cut_complete(work, bank)
        pool4 = cut_attempts(bank)
        scores = {}
        for name, att in sorted(rows.items()):
            c = [att[s][0]['output_tokens'] for s in range(SAMPLES)]
            y = [att[s][1]['passed'] is True for s in range(SAMPLES)]
            blocks = blocks_by.get(name, {})
            blocks4 = {s: blocks[s][:CUT_M] for s in pool4.get(name, [])}
            cuts = {a: dict(cuts_by[a].get(name, {})) for a in FRACTIONS}
            nds = ndraws_by.get(name, []) if bank == NONCOT_SOURCE else []
            if nds:
                fit.append(sum(g for g, _, _ in nds) <= 8 * sum(c) / len(c))
            scores[name] = theorem_scores(bank, name, c, y, blocks, blocks4, cuts, nds, args.replicates)
        per_bank[bank] = scores
        cut_scores[bank] = None if dropped is None else {n: v for n, v in scores.items() if n not in dropped}
        check = {}
        if args.replicates == REPLICATES:
            for p in ('fresh', 'R', 'U'):
                for b in BUDGETS:
                    for lam in r1.CHARGES:
                        k = '%s|%d|%g' % (p, b, lam)
                        check[k] = abs(sum(t[k] for t in scores.values()) - r1_totals['%s|%s' % (bank, k)]) < 1e-6
        report[bank] = dict(theorems=len(scores), cut_arms_ran=dropped is not None,
                            cut_dropped_theorems=sorted(dropped or ()),
                            strata=dict(collections.Counter(strata.get(n, 'always') for n in scores)),
                            reproduces_r1_totals=all(check.values()) if check else None,
                            noncot_draws=nd if bank == NONCOT_SOURCE else None)
    pairs = (('U', 'fresh'), ('U4', 'fresh'), ('c50', 'fresh'), ('c25', 'fresh'), ('N', 'fresh'), ('c50', 'U4'),
             ('c25', 'U4'), ('c50', 'U'), ('c25', 'U'), ('N', 'U'), ('U', 'U4'), ('R', 'U'))
    labels = [('goedel', GOEDEL)] + [(b, [b]) for b in BANKS]
    res = {}
    for b in BUDGETS:
        for lam in CHARGES:
            for pa, pb in pairs:
                for label, banks in labels:
                    if 'N' in (pa, pb) and (label != NONCOT_SOURCE or not nd):
                        continue
                    pool = per_bank
                    if {pa, pb} & {'U4', 'c50', 'c25'}:
                        if any(cut_scores[x] is None for x in banks):
                            continue
                        pool = cut_scores
                    res['%s-%s|%s|b%d|c%g' % (pa, pb, label, b, lam)] = bootstrap(
                        pool, '%s|%d|%g' % (pa, b, lam), '%s|%d|%g' % (pb, b, lam), banks,
                        seed_of('f2-boot', label, b, lam, pa, pb))
    readings = {}
    for prover, label, contrasts in (('goedel', 'goedel', ('c50-U4', 'c25-U4')),
                                     ('deepseek', NONCOT_SOURCE, ('c50-U4', 'c25-U4', 'N-U'))):
        got = {x: res.get('%s|%s|b%d|c%g' % (x, label, PRIMARY[0], PRIMARY[1])) for x in contrasts}
        got = {x: v for x, v in got.items() if v is not None}
        banks = GOEDEL if prover == 'goedel' else [NONCOT_SOURCE]
        sample_n = sum(len(r1_sample_theorems(b)) for b in banks)
        cover = {}
        for x in got:
            pool = cut_scores if x.endswith('U4') else per_bank
            cover[x] = sum(len(set(pool[b]) & r1_sample_theorems(b)) for b in banks) / sample_n
        if not got:
            reading = 'INCOMPLETE'
        elif max(v['point_pp'] for v in got.values()) >= -0.5:
            reading = 'CHEAP CANDIDATES'
        elif all(v['point_pp'] <= -1.0 and v['hi_pp'] < 0 for v in got.values()):
            reading = 'FULL TRACE'
        else:
            reading = 'NOT RESOLVED'
        readings[prover] = dict(reading=reading, contrasts=got, sample_coverage=cover,
                                flag_low_coverage=reading in ('CHEAP CANDIDATES', 'FULL TRACE')
                                and min(cover.values()) < 0.75)
    totals = {'%s|%s' % (bank, k): sum(t[k] for t in per_bank[bank].values())
              for bank in per_bank if per_bank[bank] for k in next(iter(per_bank[bank].values()))}
    out = dict(readings=readings, noncot_draws_within_8_units=sum(fit) / len(fit) if fit else None, banks=report, all_differences=res, totals=totals,
               strata=strata_totals(per_bank), candidates=candidate_report(work),
               lean=lean_cost(work), generation=gen_cost(work), replicates=args.replicates, boot=BOOT)
    out['gpu_seconds_per_solved'] = gpu_per_solved(per_bank, out['generation']['jobs'])
    text = json.dumps(out, indent=1, default=float) + '\n'
    if args.out:
        Path(args.out).write_text(text)
    print(json.dumps(dict(readings=readings, banks=report), indent=1, default=float))


def strata_totals(per_bank):
    out = {}
    for bank, scores in per_bank.items():
        st = {r['theorem']: r['stratum'] for r in r1_sample(bank)}
        for s in ('never', 'mixed'):
            names = [n for n in scores if st.get(n) == s]
            out['%s|%s|theorems' % (bank, s)] = len(names)
            for p in POLICIES:
                for lam in (0.0, 0.3):
                    k = '%s|16|%g' % (p, lam)
                    out['%s|%s|%s' % (bank, s, k)] = sum(scores[n][k] for n in names)
    return out


def candidate_report(work):
    """Per arm: tokens, truncation, no new closed block after the cut, near-copies of the attempt's
    own final block, cut position, pass rate by stratum and by the original attempt's verdict."""
    out = {}
    for a in ARMS:
        gens, ver = load_arm(work, a)
        if not gens:
            continue
        bank = source(a)
        st = {r['theorem']: r['stratum'] for r in r1_sample(bank)}
        rows = r1.bank_rows(bank)
        bnds = {} if a == NONCOT else load_boundaries(work, a)
        c = collections.Counter()
        toks = []
        for (name, s, k), g in gens.items():
            v = ver.get((name, s, k))
            toks.append(g['output_tokens'])
            c['n'] += 1
            c['truncated'] += g['finish_reason'] != 'stop'
            if v is None:
                c['unverified'] += 1
                continue
            ok = v['passed'] is True
            c['passed'] += ok
            c['kind|' + v['kind']] += 1
            c['n|' + st.get(name, '?')] += 1
            c['pass|' + st.get(name, '?')] += ok
            if a == NONCOT:
                continue
            gen_b, ver_b = rows[name][s]
            tag = 'orig_passed' if ver_b['passed'] is True else 'orig_failed'
            c['n|%s|%s' % (st.get(name, '?'), tag)] += 1
            c['pass|%s|%s' % (st.get(name, '?'), tag)] += ok
            b = bnds[(name, s)]
            if g['finish_reason'] == 'stop':
                pre = b['prefix_text']
                nb = new_block(pre + g['text'], len(pre) - len(FORCED))
                if nb is None:
                    c['no_new_block'] += 1
                else:
                    _, orig = last_block(gen_b['text'])
                    sim = similarity(nb, orig.group(1))
                    c['near_copy'] += sim >= NEAR_COPY
                    c['exact_copy'] += sim == 1.0
        rec = dict(c, mean_output_tokens=sum(toks) / len(toks))
        fr = [b['realised_fraction'] for b in bnds.values()]
        if fr:
            fr.sort()
            rec['realised_fraction_quartiles'] = [fr[int(q * (len(fr) - 1))] for q in (0.25, 0.5, 0.75)]
        out[a] = rec
    return out


def lean_cost(work):
    out = {}
    for a in ARMS:
        vp = Path(work) / ('verify-%s.jsonl' % a)
        rows = list(read_jsonl(vp)) if vp.exists() else []
        comp = [r for r in rows if r.get('compiled')]
        out[a] = dict(rows=len(rows), compiled=len(comp), cpu_seconds=sum(r.get('cpu', 0) for r in comp),
                      wall_seconds=sum(r.get('wall', 0) for r in comp),
                      kinds=dict(collections.Counter(r['kind'] for r in rows)))
    return out


def gen_cost(work):
    out = {}
    for a in ARMS:
        rows = list(gen_done(work, a).values())
        out[a] = dict(candidates=len(rows), output_tokens=sum(r['output_tokens'] for r in rows),
                      input_tokens=sum(r['input_tokens'] for r in rows),
                      truncated=sum(r['finish_reason'] != 'stop' for r in rows))
    out['jobs'] = [json.loads(p.read_text()) for p in sorted(Path(work).glob('generate-*.json'))]
    return out


def gpu_per_solved(per_bank, jobs):
    """Expected generator GPU-seconds per solved theorem at 16 equivalents, from tokens spent: bank
    attempts at the bank's own per-token rate, new candidates at F2's (cut: the model's cut jobs;
    non-CoT: its jobs). 166's blocks are charged at the cut rate of the same model."""
    out = {}
    for bank, scores in per_bank.items():
        run = Path(r1.BANKS[bank]['run'])
        recs = [json.loads(p.read_text()) for p in run.glob('generate-valid-*.json')]
        sec = sum(r.get('seconds', 0) for r in recs)
        tok = sum(r.get('output_tokens', 0) for r in recs)
        fresh = sec / tok if sec and tok else None
        mk = r1.BANKS[bank]['model']
        rate = {}
        for kind in ('cut', 'noncot'):
            js = [j for j in jobs if j['arm'] == kind and j['model_key'] == mk and j.get('output_tokens')]
            rate[kind] = sum(j['seconds'] for j in js) / sum(j['output_tokens'] for j in js) if js else None
        for p in POLICIES:
            r_new = rate['noncot'] if p == 'N' else rate['cut']
            if fresh is None or r_new is None:
                continue
            for lam in (0.0, 0.3):
                k = '%s|16|%g' % (p, lam)
                if k not in next(iter(scores.values())):
                    continue
                solved = sum(t[k] for t in scores.values())
                gpu = sum(t[k + '|tok_fresh'] * fresh + t[k + '|tok_new'] * r_new for t in scores.values())
                out['%s|%s|c%g' % (bank, p, lam)] = dict(solved=solved, gpu_seconds=gpu,
                                                         per_solved=gpu / solved if solved else None)
        out[bank + '|fresh_rate_s_per_token'] = fresh
    return out


def self_test():
    import numpy as np
    for i in range(50):
        g = np.random.default_rng(100 + i)
        c = [int(g.integers(50, 200)) for _ in range(SAMPLES)]
        y = [bool(g.random() < 0.3) for _ in range(SAMPLES)]
        blocks = {s: [(int(g.integers(10, 60)), 70, bool(g.random() < 0.2)) for _ in range(4)]
                  for s in range(NESTED) if g.random() < 0.8}
        b4 = {s: blocks[s][:CUT_M] for s in sorted(blocks)[:CUT_ATTEMPTS]}
        cuts = {a: {s: [(int(g.integers(10, 60)), 30, bool(g.random() < 0.2)) for _ in range(CUT_M)]
                    for s in b4 if g.random() < 0.9} for a in FRACTIONS}
        nds = [(int(g.integers(5, 20)), 0, bool(g.random() < 0.1)) for _ in range(DRAWS)]
        old = r1.replay(c, y, blocks, np.random.default_rng(i))
        new = sequences(c, y, blocks, b4, cuts, nds, np.random.default_rng(i), np.random.default_rng(7))
        for o, k in zip(old, ('fresh', 'R', 'U')):
            assert o == [x[:3] for x in new[k]], k
        nfail = sum(1 for s in range(NESTED) if not y[s] and s in blocks)
        assert sum(x[3] == 'b' for x in new['U4']) == CUT_M * min(nfail, len(b4))
        for a in FRACTIONS:
            assert sum(x[3] == 'b' for x in new[a]) <= CUT_M * min(nfail, len(b4))
        assert [x[3] for x in new['N']][:DRAWS] == ['n'] * DRAWS
        assert [x[:3] for x in new['N'][DRAWS:]] == [x[:3] for x in new['fresh']]
        assert sorted(x[:3] for x in new['N'][:DRAWS]) == sorted(nds)
    items = [(10, 5, False, 'f'), (4, 10, False, 'b'), (4, 10, True, 'b'), (100, 0, True, 'f')]
    assert walk(items, 100, 0) == (3, 10, 8)
    assert walk(items, 20, 0.3) == (2, 10, 4)
    cot = ('Complete the following Lean 4 code:\n\n```lean4\ntheorem t : 1 = 1 := by sorry```' + COT_SUFFIX)
    assert noncot_prompt(cot) == 'Complete the following Lean 4 code:\n\n```lean4\ntheorem t : 1 = 1 := by sorry```'
    assert source('goedel-proofnet-c25') == 'goedel-proofnet' and fraction_of('deepseek-minif2f-c50') == 0.5
    assert source(NONCOT) == 'deepseek-minif2f' and len(ARMS) == 7
    t = 'Plan. Step one.\n\n### Complete Lean 4 Proof\n\n```lean4\ntheorem t : 1 = 1 := by\n  rfl\n```'
    pre = 'Plan.' + FORCED
    assert new_block(pre + 'theorem t : 1 = 1 := by\n  rfl\n```', len(pre) - len(FORCED)).endswith('rfl')
    assert new_block('Plan.' + FORCED + 'no closing', len('Plan.')) is None
    assert t.endswith('```')
    print('reformalise_f2 self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['cut', 'generate', 'verify', 'analyse', 'self-test'])
    p.add_argument('--work', default='work/f2/work')
    p.add_argument('--arm', choices=['cut', 'noncot'])
    p.add_argument('--model-key', choices=list(r1.MODELS))
    p.add_argument('--model', type=Path)
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--limit', type=int, default=0, help='generate only the first N pending (a smoke run)')
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--project', type=Path)
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--batch', type=int, default=200, help='rows per verify round')
    p.add_argument('--follow', action='store_true')
    p.add_argument('--poll', type=float, default=300)
    p.add_argument('--replicates', type=int, default=REPLICATES)
    p.add_argument('--r1-analysis', default='experiments/166-reformalise/analysis.json')
    p.add_argument('--out')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        globals()[a.phase](a)


if __name__ == '__main__':
    main()
