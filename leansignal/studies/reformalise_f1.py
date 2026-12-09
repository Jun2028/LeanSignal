#!/usr/bin/env python3
"""F1 (176): held-out replication of re-formalisation's compression gain (166).

The outcome-blind U recipe of 166 (`reformalise.py`, frozen; its functions are reused unchanged)
on three test banks, plus a cut-at-half arm on the sealed ProofNet# test bank (145). This wrapper
exists because `reformalise.py` hard-codes the development banks and reads every bank's verdicts
in `sample`, which a sealed bank forbids.

  goedel-proofnet-test   Goedel-Prover-V2-8B, ProofNet# test (145), SEALED: no verdict is opened
                         before `analyse`; every theorem is generated
  goedel-minif2f-test    Goedel-Prover-V2-8B, miniF2F-test (051's bank, read before)
  deepseek-minif2f-test  DeepSeek-Prover-V2-7B, miniF2F-test (107's bank, read before)
  goedel-proofnet-test-cut  the cut arm: the reasoning cut at the sentence boundary nearest half
                         its tokens, the Lean header forced, 4 blocks from each of the first 4
                         in-scope attempts (145 only)

Phases: sample (CPU) · boundary, cut (CPU in the study container: tokenizer) · generate (GPU)
· verify (Lean) · analyse (CPU, opens 145's verdicts, once) · self-test.
"""
import argparse
import collections
import json
import os
from pathlib import Path
import re
import time

from leansignal.studies import reformalise as r1
from leansignal.studies.reformalise import (M, M_MIN, NESTED, SAMPLES, BOOT, NEAR_COPY, POLICY, sha, seed_of, write_line,
                         last_block, scope, token_boundary, sentence_ends, cut_point, prefix_of, similarity,
                         new_block, first_success_cost, bootstrap, variance_split, levenshtein)
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import use_project

ROOT = r1.ROOT
SPLIT = 'test'
BANKS = {
    'goedel-proofnet-test': dict(run=ROOT + '/145-proofnet-test', model='goedel', sealed=True),
    'goedel-minif2f-test': dict(run=ROOT + '/002-rollouts-v2-20261114', model='goedel', sealed=False),
    'deepseek-minif2f-test': dict(run=ROOT + '/054-second-prover-test-20261114', model='deepseek', sealed=False),
}
if os.environ.get('F1_MOCK_PROOFNET_RUN'):
    BANKS['goedel-proofnet-test']['run'] = os.environ['F1_MOCK_PROOFNET_RUN']
MOCK_THEOREMS = int(os.environ.get('F1_MOCK_THEOREMS', '0'))
CUT = 'goedel-proofnet-test-cut'
CUT_SOURCE = 'goedel-proofnet-test'
CUT_ATTEMPTS = 4
CUT_FRACTION = 0.5
FORCED = '\n\n### Complete Lean 4 Proof\n\n```lean4\n'   # Goedel's own heading before its final block
MODELS = {'goedel': dict(banks=['goedel-proofnet-test', 'goedel-minif2f-test'], cut=[CUT], max_num_seqs=18),
          'deepseek': dict(banks=['deepseek-minif2f-test'], cut=[], max_num_seqs=7)}
GOEDEL = MODELS['goedel']['banks']
BUDGETS = (4, 16)
CHARGES = (0.0, 0.1, 0.3, 1.0)
PRIMARY = (16, 0.3)

r1.BANKS = {**{k: dict(run=v['run'], model=v['model']) for k, v in BANKS.items()},
            CUT: dict(run=BANKS[CUT_SOURCE]['run'], model='goedel')}
r1.SPLIT = SPLIT
r1.MODELS = {k: dict(banks=v['banks'], max_num_seqs=v['max_num_seqs']) for k, v in MODELS.items()}


def source(bank):
    return CUT_SOURCE if bank == CUT else bank


def bank_gens(bank):
    """{theorem: {sample: gen_row}}; no verdict is read."""
    run, th = r1.bank_theorems(source(bank))
    out = {}
    for gp in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        if th[gp.stem]['split'] != SPLIT:
            raise SystemExit('unexpected split: ' + gp.stem)
        gens = {}
        for g in read_jsonl(gp):
            gens.setdefault(g['sample'], g)
        out[gp.stem] = gens
        if MOCK_THEOREMS and len(out) >= MOCK_THEOREMS:
            break
    return out


def bank_verdicts(bank, unseal=False):
    """{theorem: {sample: verify_row}}. A sealed bank is opened only by `analyse` (unseal=True)."""
    if BANKS[source(bank)]['sealed'] and not unseal:
        raise SystemExit('refusing to read the sealed bank before the analysis: ' + bank)
    run = Path(BANKS[source(bank)]['run'])
    out = {}
    for p in sorted((run / 'verify' / SPLIT).glob('*.jsonl')):
        out[p.stem] = {r['sample']: r for r in read_jsonl(p)}
    return out


def sample(args):
    """In-scope attempts among each theorem's first 8. Sealed bank: every theorem, no verdict read.
    Read banks: theorems solved 16/16 are skipped, as 166 did; their blocks never enter any replay
    (a U, U4 or C slot opens only after a failed fresh attempt), so the skip changes no number."""
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    out = work / 'sample.jsonl'
    if out.exists():
        raise SystemExit('sample.jsonl exists; the sample is frozen')
    counts, rows = {}, []
    for bank in BANKS:
        c = collections.Counter()
        gens = bank_gens(bank)
        ver = None if BANKS[bank]['sealed'] else bank_verdicts(bank)
        for name, att in sorted(gens.items()):
            if len(att) != SAMPLES:
                raise SystemExit('%s/%s has %d samples' % (bank, name, len(att)))
            c['theorems'] += 1
            if ver is not None:
                npass = sum(ver[name][s]['passed'] is True for s in range(SAMPLES))
                if npass == SAMPLES:
                    c['always_skipped'] += 1
                    continue
                stratum = 'never' if npass == 0 else 'mixed'
            else:
                stratum = None
            c['generated_theorems'] += 1
            for s in range(NESTED):
                ok, why, b = scope(att[s])
                c['attempts'] += 1
                c['in_scope' if ok else 'out_' + why] += 1
                rows.append(dict(bank=bank, theorem=name, sample=s, stratum=stratum, in_scope=ok, reason=why,
                                 boundary_char=b))
        counts[bank] = dict(c)
    for r in rows:
        write_line(out, r)
    (work / 'sample-counts.json').write_text(json.dumps(counts, indent=1) + '\n')
    print(json.dumps(counts, indent=1))


def boundary(args):
    r1.boundary(args)


def cut(args):
    from transformers import AutoTokenizer
    work = Path(args.work)
    out = work / ('boundary-%s.jsonl' % CUT)
    if out.exists():
        raise SystemExit(str(out) + ' exists')
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)

    def decode(x):
        return tok.decode(x, skip_special_tokens=True)
    forced_ids = tok.encode(FORCED, add_special_tokens=False)
    bnds = r1.load_boundaries(work, CUT_SOURCE)
    gens = bank_gens(CUT_SOURCE)
    c = collections.Counter()
    for name in sorted({n for n, _ in bnds}):
        ss = sorted(s for n, s in bnds if n == name)[:CUT_ATTEMPTS]
        for s in ss:
            b, g = bnds[(name, s)], gens[name][s]
            cp = cut_point(decode, g['token_ids'], g['text'], b['prefix_tokens'], CUT_FRACTION)
            c['attempts'] += 1
            if cp is None:
                c['no_cut_point'] += 1
                continue
            j, p, ch = cp
            write_line(out, dict(bank=CUT, theorem=name, sample=s, prompt_tokens=b['prompt_tokens'],
                                 prefix_tokens=j, cut_char=ch, full_prefix_tokens=b['prefix_tokens'],
                                 forced_ids=forced_ids, prefix_text=p + FORCED, exact=p == g['text'][:ch]))
            c['rows'] += 1
            c['exact'] += p == g['text'][:ch]
    print(dict(c), flush=True)


def queue_order(work, model_key):
    """U blocks of the model's banks (k < 2 for every attempt, then k = 2, 3; theorems in a seeded
    order), then the cut arm in the same way."""
    out = []
    for group in (MODELS[model_key]['banks'], MODELS[model_key]['cut']):
        items = []
        for bank in group:
            p = Path(work) / ('boundary-%s.jsonl' % bank)
            if not p.exists():
                continue
            for (name, s), b in r1.load_boundaries(work, bank).items():
                items.append((bank, name, s, b))
        items.sort(key=lambda x: (seed_of('f1-order', x[0], x[1]), x[0], x[1], x[2]))
        for ks in (range(0, M_MIN), range(M_MIN, M)):
            out += [(bank, name, s, k, b) for (bank, name, s, b) in items for k in ks]
    return out


def gen_done(work, bank):
    return r1.gen_done(work, bank) if (Path(work) / ('gen-%s.jsonl' % bank)).exists() else {}


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    mk = args.model_key
    banks = MODELS[mk]['banks'] + MODELS[mk]['cut']
    max_num_seqs = MODELS[mk]['max_num_seqs']
    protos = {b: json.loads((Path(BANKS[source(b)]['run']) / 'protocol.json').read_text())['generation']
              for b in banks}
    max_len = {g['max_model_len'] for g in protos.values()}
    assert len(max_len) == 1 and all(g['temperature'] == 1.0 and g['top_p'] == 0.95 for g in protos.values())
    max_len = max_len.pop()
    done = {b: gen_done(work, b) for b in banks}
    gens = {b: bank_gens(b) for b in banks}
    todo = [x for x in queue_order(work, mk) if (x[1], x[2], x[3]) not in done[x[0]]]
    print('pending %d blocks' % len(todo), flush=True)
    if not todo:
        return
    engine = generation_engine(args.model, max_len, max_num_seqs)
    tok = engine.get_tokenizer()
    core = engine.llm_engine
    started = time.monotonic()
    deadline = started + args.max_seconds
    meta, stats = {}, collections.Counter()
    theorems = {b: r1.bank_theorems(source(b))[1] for b in banks}
    prompt_cache = {}
    pending_at_start = len(todo)

    def prompt_ids(bank, name):
        key = (source(bank), name)
        if key not in prompt_cache:
            prompt_cache[key] = tok.apply_chat_template(
                [{'role': 'user', 'content': theorems[bank][name]['prompt']}], tokenize=True,
                add_generation_prompt=True)
        return prompt_cache[key]

    def refill():
        while todo and len(meta) < args.window:
            bank, name, s, k, b = todo.pop(0)
            g = gens[bank][name][s]
            pids = prompt_ids(bank, name)
            assert len(pids) == b['prompt_tokens'] == g['prompt_tokens']
            ids = list(pids) + list(g['token_ids'][:b['prefix_tokens']]) + list(b.get('forced_ids', []))
            mx = max_len - len(ids)
            rid = '%s|%s|%d|%d' % (bank, name, s, k)
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                            seed=seed_of('f1', bank, name, s, k)))
            meta[rid] = (bank, name, s, k, len(ids), b['prefix_tokens'], mx, time.time())
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            bank, name, s, k, n_in, n_pre, mx, t0 = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(work / ('gen-%s.jsonl' % bank), dict(
                bank=bank, theorem=name, sample=s, k=k, input_tokens=n_in, prefix_tokens=n_pre, max_tokens=mx,
                output_tokens=len(c.token_ids), finish_reason=c.finish_reason, text=c.text,
                seed=seed_of('f1', bank, name, s, k), wall_seconds_since_enqueue=time.time() - t0))
            stats['finished'] += 1
            stats['output_tokens'] += len(c.token_ids)
            stats['input_tokens'] += n_in
            stats['out|' + bank] += len(c.token_ids)
            if stats['finished'] % 200 == 0:
                print('done %d  in %d  out %d  %.0fs' % (stats['finished'], stats['input_tokens'],
                      stats['output_tokens'], time.monotonic() - started), flush=True)
        if time.monotonic() > deadline:
            print('stopping before walltime; the rest resumes next job', flush=True)
            stats['stopped_early'] = 1
            break
        refill()
    rec = dict(stats, model_key=mk, seconds=time.monotonic() - started,
               gpu=torch.cuda.get_device_name(0), job=os.environ.get('PBS_JOBID'), max_num_seqs=max_num_seqs,
               max_model_len=max_len, pending_at_start=pending_at_start, unfinished_at_stop=len(meta),
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-%s-%d.json' % (mk, time.time_ns()))).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def bank_cache(bank):
    """Bank verdicts by code hash, for a read bank only (never the sealed one)."""
    if BANKS[source(bank)]['sealed']:
        return {}
    cache = {}
    for att in bank_verdicts(bank).values():
        for r in att.values():
            if 'code_sha256' in r and r.get('policy') == POLICY and r['kind'] in ('verified', 'lean_error',
                                                                                  'cpu_limit'):
                cache[r['code_sha256']] = dict(kind=r['kind'], passed=r['passed'] is True, source='bank')
    return cache


def verify_pending(work, bank, gens_cache):
    th = r1.bank_theorems(source(bank))[1]
    bnds = r1.load_boundaries(work, bank)
    vp = Path(work) / ('verify-%s.jsonl' % bank)
    vdone = {(r['theorem'], r['sample'], r['k']) for r in read_jsonl(vp)} if vp.exists() else set()
    out = []
    for key, row in gen_done(work, bank).items():
        if key in vdone:
            continue
        name, s, k = key
        text = prefix_of(bnds[(name, s)], gens_cache[source(bank)][name][s]['text']) + row['text']
        if row['finish_reason'] != 'stop':
            code, why = None, 'truncated'
        else:
            code, why = full_code(th[name]['lean4_code'], text)
        out.append((key, code, why, th[name].get('theorem', name)))
    return out


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    banks = args.banks or (list(BANKS) + [CUT])
    # the sealed bank contributes nothing before its analysis
    shared = {}
    for b in BANKS:
        shared.update(bank_cache(b))
    for b in list(BANKS) + [CUT]:
        vp = work / ('verify-%s.jsonl' % b)
        for r in (read_jsonl(vp) if vp.exists() else []):
            if r.get('code_sha256') and r['kind'] in ('verified', 'lean_error', 'cpu_limit', 'silence'):
                shared.setdefault(r['code_sha256'], dict(kind=r['kind'], passed=r['passed'], source='f1'))
    caches = {b: shared for b in banks}
    order = {}
    for mk in MODELS:
        for i, (bank, name, s, k, _) in enumerate(queue_order(work, mk)):
            order[(bank, name, s, k)] = i
    gens_cache = {}
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            jobs = []
            for b in banks:
                if not (work / ('gen-%s.jsonl' % b)).exists():
                    continue
                if source(b) not in gens_cache:
                    gens_cache[source(b)] = bank_gens(source(b))
                for key, code, why, thm in verify_pending(work, b, gens_cache):
                    jobs.append((order.get((b,) + key, 1 << 30), b, key, code, why, thm))
            jobs.sort()
            if not jobs:
                if not args.follow or (work / 'verify-stop').exists():
                    break
                time.sleep(args.poll)
                continue
            fresh, waiting = [], collections.defaultdict(list)
            for _, b, key, code, why, thm in jobs:
                row = dict(theorem=key[0], sample=key[1], k=key[2])
                if code is None:
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, kind=why, passed=False))
                    continue
                h = sha(code)
                if h in caches[b]:
                    c = caches[b][h]
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, code_sha256=h, kind=c['kind'],
                                                                     passed=c['passed'], cached=c['source']))
                    continue
                if h not in waiting:
                    fresh.append((b, h, code, thm))
                waiting[h].append((b, row))
            print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs), time.monotonic() - t0), flush=True)
            for i, ((b, h, _, _), res) in enumerate(zip(fresh, pool.map(r1._compile, [(c, n) for _, _, c, n in fresh],
                                                                          chunksize=1)), 1):
                shared[h] = dict(kind=res['kind'], passed=res['passed'], source='f1')
                for j, (bb, row) in enumerate(waiting.pop(h)):
                    extra = dict(res, compiled=True) if j == 0 else dict(kind=res['kind'], passed=res['passed'],
                                                                         cached='f1')
                    write_line(work / ('verify-%s.jsonl' % bb), dict(row, code_sha256=h, **extra))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            if not args.follow:
                break


def walk(items, budget, charge):
    """(solved, items spent, generated tokens spent) under the stop-at-first-overflow rule."""
    total, n, g = 0.0, 0, 0
    for gi, pi, ok in items:
        if total + gi + charge * pi > budget * (1 + 1e-9):
            return 0, n, g
        total += gi + charge * pi
        n += 1
        g += gi
        if ok:
            return 1, n, g
    return 0, n, g


def sequences(c, y, blocks, blocks4, cblocks, rng):
    """Item sequences of the five policies for one ordering. Items carry (generated, prefix, passed,
    kind) with kind 'f' for a bank attempt and 'b' for a new block. Draw order: 166's replay first
    (so Fresh, R and U equal 166's procedure for the same generator state), then U4's and C's."""
    first = list(rng.permutation(NESTED))
    rest = list(NESTED + rng.permutation(SAMPLES - NESTED))
    order = first + rest
    kperm = {s: list(rng.permutation(len(v))) for s, v in sorted(blocks.items())}
    pool = sorted(blocks)
    sigma = [pool[i] for i in rng.permutation(len(pool))] if pool else []
    pool4 = sorted(blocks4)
    sigma4 = [pool4[i] for i in rng.permutation(len(pool4))] if pool4 else []
    poolc = sorted(cblocks)
    sigmac = [poolc[i] for i in rng.permutation(len(poolc))] if poolc else []
    kpermc = {s: list(rng.permutation(len(v))) for s, v in sorted(cblocks.items())}
    pol = {k: [] for k in ('fresh', 'R', 'U', 'U4', 'C')}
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
                pol['U4'].extend(blocks4[q][k] + ('b',) for k in kperm[q])
            if slot < len(sigmac):
                q = sigmac[slot]
                pol['C'].extend(cblocks[q][k] + ('b',) for k in kpermc[q])
            slot += 1
    return pol


def theorem_scores(bank, name, c, y, blocks, blocks4, cblocks, replicates):
    import numpy as np
    rng = np.random.default_rng(seed_of('f1-replay', bank, name))
    unit = sum(c) / len(c)
    acc = collections.defaultdict(float)
    for _ in range(replicates):
        for p, items in sequences(c, y, blocks, blocks4, cblocks, rng).items():
            trip = [(g, pp, ok) for g, pp, ok, _ in items]
            fc = first_success_cost(trip)
            for b in BUDGETS:
                for lam in CHARGES:
                    acc['%s|%d|%g' % (p, b, lam)] += fc is not None and fc[0] + lam * fc[1] <= b * unit * (1 + 1e-9)
            for lam in (0.0, 0.3):
                solved, n, _ = walk(trip, 16 * unit, lam)
                nf = nb = gf = gb = 0
                for g, pp, ok, kind in items[:n]:
                    if kind == 'f':
                        nf, gf = nf + 1, gf + g
                    else:
                        nb, gb = nb + 1, gb + g
                acc['%s|16|%g|lean_fresh' % (p, lam)] += nf
                acc['%s|16|%g|lean_blocks' % (p, lam)] += nb
                acc['%s|16|%g|tok_fresh' % (p, lam)] += gf
                acc['%s|16|%g|tok_blocks' % (p, lam)] += gb
    return {k: v / replicates for k, v in acc.items()}


def complete_m(keys, gens, ver):
    """Largest m in (4, 2) with every key's blocks k < m generated and verified, else None."""
    for m in (M, M_MIN):
        if all((n, s, k) in gens and (n, s, k) in ver for (n, s) in keys for k in range(m)):
            return m
    return None


def load_arm(work, bank):
    p = Path(work) / ('boundary-%s.jsonl' % bank)
    bnds = r1.load_boundaries(work, bank) if p.exists() else {}
    gens = gen_done(work, bank)
    ver = {}
    vp = Path(work) / ('verify-%s.jsonl' % bank)
    for r in (read_jsonl(vp) if vp.exists() else []):
        ver.setdefault((r['theorem'], r['sample'], r['k']), r)
    return bnds, gens, ver


def arm_blocks(bnds, gens, ver, m, dropped):
    """{theorem: {sample: [(generated, prefix, passed)] * m}} over complete theorems."""
    out = collections.defaultdict(dict)
    for (n, s), b in bnds.items():
        if n in dropped or m is None:
            continue
        pre = b['prefix_tokens'] + len(b.get('forced_ids', []))
        out[n][s] = [(gens[(n, s, k)]['output_tokens'], pre, ver[(n, s, k)]['passed'] is True) for k in range(m)]
    return out


def shrink(bnds, gens, ver):
    """166's shrink rule: m = 4 if complete, else m = 2; theorems missing a k < 2 block are dropped."""
    m = complete_m(bnds, gens, ver)
    if m is not None:
        return m, set()
    dropped = {n for (n, s) in bnds if not all((n, s, k) in gens and (n, s, k) in ver for k in range(M_MIN))}
    return M_MIN, dropped


def analyse(args):
    import numpy as np
    work = Path(args.work)
    if args.out and Path(args.out).exists():
        raise SystemExit(args.out + ' exists: the analysis runs once')
    per_bank, report, copies = {}, {}, []
    smp = list(read_jsonl(work / 'sample.jsonl'))
    cb, cg, cv = load_arm(work, CUT)
    mc, cdrop = shrink(cb, cg, cv) if cb else (None, set())
    cut_blocks = arm_blocks(cb, cg, cv, mc, cdrop)
    for bank in BANKS:
        gens_b = bank_gens(bank)
        verd = bank_verdicts(bank, unseal=True)
        bnds, gens, ver = load_arm(work, bank)
        generated = bool(gens)
        m, dropped = shrink(bnds, gens, ver) if generated else (None, set())
        blocks_by = arm_blocks(bnds, gens, ver, m, dropped)
        sm = collections.defaultdict(list)
        for r in smp:
            if r['bank'] == bank:
                sm[r['theorem']].append(r)
        scores, strata = {}, {}
        vs = collections.defaultdict(lambda: [0.0, 0.0, 0])
        cond = collections.Counter()
        for name, att in sorted(gens_b.items()):
            if name in dropped:
                continue
            c = [att[s]['output_tokens'] for s in range(SAMPLES)]
            y = [verd[name][s]['passed'] is True for s in range(SAMPLES)]
            np_ = sum(y)
            st = 'always' if np_ == SAMPLES else 'never' if np_ == 0 else 'mixed'
            strata[name] = st
            blocks = blocks_by.get(name, {})
            ins = sorted(blocks)[:CUT_ATTEMPTS]
            blocks4 = {s: blocks[s] for s in ins}
            cblocks = dict(cut_blocks.get(name, {})) if bank == CUT_SOURCE and name not in cdrop else {}
            scores[name] = theorem_scores(bank, name, c, y, blocks, blocks4, cblocks, args.replicates)
            if st == 'always' or not blocks:
                continue
            v = variance_split(name, [dict(r, in_scope=True) for r in sm[name]
                                      if (name, r['sample']) in bnds], bnds, ver, m)
            if v:
                vs[st][0] += v[0]
                vs[st][1] += v[1]
                vs[st][2] += 1
            for s, bl in blocks.items():
                for _, _, ok in bl:
                    cond[(st, y[s], 'n')] += 1
                    cond[(st, y[s], 'pass')] += ok
            for arm, bb, bn in (('U', blocks, bnds), ('C', cblocks, cb)):
                for s, bl in bb.items():
                    g = att[s]
                    _, orig = last_block(g['text'])
                    pre = prefix_of(bn[(name, s)], g['text'])
                    for k in range(len(bl)):
                        row = (gens if arm == 'U' else cg)[(name, s, k)]
                        nb = new_block(pre + row['text'], len(pre)) if row['finish_reason'] == 'stop' else None
                        simv = similarity(nb, orig.group(1)) if nb is not None else None
                        copies.append(dict(bank=bank, arm=arm, failed=not y[s], sim=simv, passed=bl[k][2],
                                           truncated=row['finish_reason'] != 'stop'))
        per_bank[bank] = scores
        report[bank] = dict(
            generated=generated, m=m, dropped_theorems=sorted(dropped), theorems=len(scores),
            strata=dict(collections.Counter(strata.values())),
            variance_split={st: dict(between=a, within=b_, theorems=n, between_share=a / (a + b_) if a + b_ else None)
                            for st, (a, b_, n) in vs.items()},
            block_pass_by_original={'%s|%s' % (st, 'orig_passed' if yy else 'orig_failed'):
                                    dict(blocks=cond[(st, yy, 'n')],
                                         pass_rate=cond[(st, yy, 'pass')] / cond[(st, yy, 'n')]
                                         if cond[(st, yy, 'n')] else None)
                                    for st in ('never', 'mixed') for yy in (True, False)})
    report[CUT] = dict(m=mc, dropped_theorems=sorted(cdrop), attempts=len(cb))
    labels = [('goedel', [b for b in GOEDEL if report[b]['generated']])] + \
        [(b, [b]) for b in BANKS if report[b]['generated']]
    res = {}
    pairs = (('U', 'fresh'), ('R', 'fresh'), ('R', 'U'), ('U4', 'fresh'), ('C', 'fresh'), ('C', 'U4'), ('C', 'U'))
    for b in BUDGETS:
        for lam in CHARGES:
            for pa, pb in pairs:
                for label, banks in labels:
                    if pa in ('C', 'U4') and label != CUT_SOURCE:
                        continue
                    if not banks:
                        continue
                    res['%s-%s|%s|b%d|c%g' % (pa, pb, label, b, lam)] = bootstrap(
                        per_bank, '%s|%d|%g' % (pa, b, lam), '%s|%d|%g' % (pb, b, lam), banks,
                        seed_of('f1-boot', label, b, lam, pa, pb))
    totals = {'%s|%s' % (bank, k): sum(t[k] for t in per_bank[bank].values())
              for bank in per_bank if per_bank[bank] for k in next(iter(per_bank[bank].values()))}
    p3 = res.get('U-fresh|goedel|b16|c0.3')
    p0 = res.get('U-fresh|goedel|b16|c0')
    by_bank = {b: res.get('U-fresh|%s|b16|c0.3' % b) for b in GOEDEL}
    complete = all(report[b]['generated'] and report[b]['m'] is not None for b in GOEDEL)
    if not complete or p3 is None:
        verdict = 'INCOMPLETE'
    elif p3['point_pp'] >= 1.0 and p3['lo_pp'] > 0 and all(v['point_pp'] > 0 for v in by_bank.values()):
        verdict = 'CONFIRMED'
    elif p0['lo_pp'] > 0:
        verdict = 'PARTIAL'
    else:
        verdict = 'NOT CONFIRMED'

    def near(xs):
        return dict(blocks=len(xs), near_copies=sum(1 for x in xs if x['sim'] is not None and x['sim'] >= NEAR_COPY),
                    exact_copies=sum(1 for x in xs if x['sim'] == 1.0),
                    no_new_block=sum(1 for x in xs if x['sim'] is None), truncated=sum(x['truncated'] for x in xs),
                    near_copy_passed=sum(1 for x in xs if x['sim'] is not None and x['sim'] >= NEAR_COPY
                                         and x['passed']))
    near_by = {}
    for bank in list(BANKS):
        for arm in ('U', 'C'):
            xs = [x for x in copies if x['bank'] == bank and x['arm'] == arm]
            if xs:
                near_by['%s|%s|all' % (bank, arm)] = near(xs)
                near_by['%s|%s|failed_original' % (bank, arm)] = near([x for x in xs if x['failed']])
    out = dict(verdict=verdict, rule=dict(primary_c03=p3, pooled_c0=p0, by_bank_c03=by_bank),
               banks=report, all_differences=res, totals=totals, near_copy=near_by,
               lean=lean_cost(work), generation=gen_cost(work), replicates=args.replicates, boot=BOOT)
    out['gpu_seconds_per_solved'] = gpu_per_solved(per_bank, gpu_rates(out['generation']['jobs']))
    text = json.dumps(out, indent=1, default=float) + '\n'
    if args.out:
        Path(args.out).write_text(text)
    print(json.dumps(dict(verdict=verdict, rule=out['rule']), indent=1, default=float))


# generator seconds per output token of the banks' own generation (fresh attempts), from their
# generate-test-*.json records: 145 (both shards) for Goedel, 054-second-prover-test for DeepSeek
FRESH_RATE = dict(goedel=(27692.156618679874 + 21838.42659519287) / (14641464 + 11704296),
                  deepseek=13424.38795368094 / 8429205)


def gpu_rates(jobs):
    """Per model: fresh and block generator seconds per output token (blocks: F1's own jobs)."""
    out = {}
    for mk in MODELS:
        js = [j for j in jobs if j['model_key'] == mk and j.get('output_tokens')]
        blk = sum(j['seconds'] for j in js) / sum(j['output_tokens'] for j in js) if js else None
        out[mk] = dict(fresh=FRESH_RATE[mk], blocks=blk)
    return out


def gpu_per_solved(per_bank, rates):
    """Expected GPU-seconds per solved theorem at 16 equivalents: tokens spent times the per-token
    GPU-second rates of the bank's own generation (fresh) and of F1's jobs (blocks), per model."""
    out = {}
    for bank, scores in per_bank.items():
        if not scores:
            continue
        mod = BANKS[bank]['model']
        if rates[mod]['blocks'] is None:
            continue
        for p in ('fresh', 'U', 'R', 'U4', 'C'):
            for lam in (0.0, 0.3):
                k = '%s|16|%g' % (p, lam)
                solved = sum(t[k] for t in scores.values())
                gpu = sum(t[k + '|tok_fresh'] * rates[mod]['fresh'] + t[k + '|tok_blocks'] * rates[mod]['blocks']
                          for t in scores.values())
                out['%s|%s|c%g' % (bank, p, lam)] = dict(solved=solved, gpu_seconds=gpu,
                                                         per_solved=gpu / solved if solved else None)
    return out


def lean_cost(work):
    out = {}
    for bank in list(BANKS) + [CUT]:
        vp = Path(work) / ('verify-%s.jsonl' % bank)
        rows = list(read_jsonl(vp)) if vp.exists() else []
        comp = [r for r in rows if r.get('compiled')]
        run = Path(BANKS[source(bank)]['run'])
        bank_cpu = sum(json.loads(p.read_text()).get('children_cpu_seconds', 0)
                       for p in run.glob('verify-%s-*.json' % SPLIT)) if bank != CUT else None
        out[bank] = dict(rows=len(rows), compiled=len(comp), cpu_seconds=sum(r.get('cpu', 0) for r in comp),
                         wall_seconds=sum(r.get('wall', 0) for r in comp),
                         kinds=dict(collections.Counter(r['kind'] for r in rows)),
                         bank_verify_cpu_seconds_all_splits_in_run=bank_cpu)
    return out


def gen_cost(work):
    out = {}
    for bank in list(BANKS) + [CUT]:
        rows = list(gen_done(work, bank).values())
        out[bank] = dict(blocks=len(rows), output_tokens=sum(r['output_tokens'] for r in rows),
                         input_tokens=sum(r['input_tokens'] for r in rows),
                         truncated=sum(r['finish_reason'] != 'stop' for r in rows))
    out['jobs'] = [json.loads(p.read_text()) for p in sorted(Path(work).glob('generate-*.json'))]
    return out


def self_test():
    import numpy as np
    r1.self_test()
    c = [100 + 7 * i for i in range(SAMPLES)]
    for i in range(50):
        g = np.random.default_rng(100 + i)
        y = [bool(g.random() < 0.3) for _ in range(SAMPLES)]
        blocks = {s: [(int(g.integers(10, 60)), 70, bool(g.random() < 0.2)) for _ in range(4)]
                  for s in range(NESTED) if g.random() < 0.8}
        b4 = {s: blocks[s] for s in sorted(blocks)[:4]}
        cb = {s: [(int(g.integers(10, 60)), 30, bool(g.random() < 0.2)) for _ in range(4)] for s in b4}
        old = r1.replay(c, y, blocks, np.random.default_rng(i))
        new = sequences(c, y, blocks, b4, cb, np.random.default_rng(i))
        for o, k in zip(old, ('fresh', 'R', 'U')):
            assert o == [x[:3] for x in new[k]], k
        nfail = sum(1 for s in range(NESTED) if not y[s] and s in blocks)
        assert sum(x[3] == 'b' for x in new['U4']) == 4 * min(nfail, len(b4))
        assert sum(x[3] == 'b' for x in new['C']) == 4 * min(nfail, len(cb))
    rr = np.random.default_rng(3)
    for _ in range(300):
        items = [(int(rr.integers(1, 200)), int(rr.integers(0, 300)), bool(rr.random() < 0.2)) for _ in range(30)]
        for bud in (300, 1000):
            for lam in CHARGES:
                fc = first_success_cost(items)
                assert walk(items, bud, lam)[0] == int(fc is not None and fc[0] + lam * fc[1] <= bud * (1 + 1e-9))
    t = 'One. Two words here.\n\n```lean4\nx. y\n```\nThree? Four.'
    ends = sentence_ends(t, len(t))
    assert all(not (t.index('```') < e < t.rindex('```') + 3) for e in ends), ends
    assert t[:ends[0]] == 'One.' and t[:ends[1]] == 'One. Two words here.'
    toks = list(t)
    dec = lambda ids: ''.join(toks[i] for i in ids)  # noqa: E731
    ids = list(range(len(toks)))
    j, p, ch = cut_point(dec, ids, t, len(t), 0.5)
    assert p == t[:ch] and ch in ends and j == ch
    assert levenshtein('abc', 'abd') == 1
    print('reformalise_f1 self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['sample', 'boundary', 'cut', 'generate', 'verify', 'analyse', 'self-test'])
    p.add_argument('--work', default='work/f1/work')
    p.add_argument('--model-key', choices=list(MODELS))
    p.add_argument('--model', type=Path)
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--project', type=Path)
    p.add_argument('--banks', nargs='*', choices=list(BANKS) + [CUT])
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--follow', action='store_true')
    p.add_argument('--poll', type=float, default=300)
    p.add_argument('--replicates', type=int, default=r1.REPLICATES)
    p.add_argument('--out')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        globals()[a.phase](a)


if __name__ == '__main__':
    main()
