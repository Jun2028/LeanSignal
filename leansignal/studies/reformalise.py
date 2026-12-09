#!/usr/bin/env python3
"""R1 (166): re-formalise, don't resample.

Each saved whole-proof attempt is branched at its own reasoning->code boundary: the prefix is
the attempt's generated text up to and including the opening fence of its *last* Lean block
(the block `rollouts.full_code` extracts), and only the final block is resampled, with no error
feedback. Policies are compared with fresh sampling at equal generated tokens by replaying the
bank's own attempts and the new blocks (no new fresh attempts are generated).

Phases (the work folder holds generated text; it stays outside Git):
  sample    (CPU) nested sample: theorems not always solved, their first 8 attempts, scope
  boundary  (CPU, in the study container: needs the tokenizer) the prefix's token boundary
  generate  (GPU) m = 4 final blocks per in-scope sampled attempt, bank protocol, resumable
  verify    (Lean) each new attempt under the 016 policy
  analyse   (CPU) policy replay, paired bootstrap, the frozen rule, reported quantities
  self-test
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import time

from leansignal.harness.rollouts import HEADER, extract_code, full_code, read_jsonl, remove_comments
from leansignal.harness.lean import use_project

ROOT = 'data'
BANKS = {
    'goedel-minif2f': dict(run=ROOT + '/002-rollouts-v2-20261114', features=ROOT + '/002-features-v2-20261114/bank',
                           model='goedel'),
    'goedel-proofnet': dict(run=ROOT + '/038-proofnet-valid-20261114', features=ROOT + '/038-features-20261114/bank',
                            model='goedel'),
    'deepseek-minif2f': dict(run=ROOT + '/054-second-prover-valid-20261114',
                             features=ROOT + '/054-features-20261114/valid/bank', model='deepseek'),
}
MODELS = {'goedel': dict(banks=['goedel-minif2f', 'goedel-proofnet'], max_num_seqs=18),
          'deepseek': dict(banks=['deepseek-minif2f'], max_num_seqs=7)}
SPLIT = 'valid'
NESTED = 8
M = 4
M_MIN = 2
SAMPLES = 16
BUDGETS = (4, 16)
CHARGES = (0.0, 0.1, 0.3)
REPLICATES = 200
BOOT = 2000
NEAR_COPY = 0.9
POLICY = dict(wall_limit=3600.0, cpu_limit=300, heartbeats=400000)  # 016, as in the banks' rows
PATTERNS = (r'```lean4\n(.*?)\n```', r'```lean4\n(.*?)```', r'```lean\n(.*?)```')  # rollouts.extract_code


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def seed_of(*parts):
    return int(sha('/'.join(str(p) for p in parts))[:8], 16)


def write_line(path, row):
    """Append one complete line in a single write, so a kill never leaves a torn row."""
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o640)
    try:
        os.write(fd, (json.dumps(row, ensure_ascii=False) + '\n').encode())
    finally:
        os.close(fd)


def last_block(text):
    """The match `extract_code` uses (last match of the first pattern that matches), or None."""
    for p in PATTERNS:
        ms = list(re.finditer(p, text, re.DOTALL))
        if ms:
            return ms, ms[-1]
    return [], None


def bank_theorems(bank):
    run = Path(BANKS[bank]['run'])
    th = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    return run, th


def bank_rows(bank):
    """{theorem: {sample: (gen_row, verify_row)}} for the development split only."""
    run, th = bank_theorems(bank)
    out = {}
    for gp in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        if th[gp.stem]['split'] != SPLIT:
            raise SystemExit('refusing a non-development theorem: ' + gp.stem)
        gens = {}
        for g in read_jsonl(gp):
            gens.setdefault(g['sample'], g)
        ver = {r['sample']: r for r in read_jsonl(run / 'verify' / SPLIT / gp.name)}
        out[gp.stem] = {s: (g, ver[s]) for s, g in gens.items()}
    return out


def scope(g):
    """(in_scope, reason, boundary_char) for one bank attempt."""
    if g['finish_reason'] != 'stop':
        return False, 'not_stopped', None
    ms, last = last_block(g['text'])
    if len(ms) < 2:
        return False, 'fewer_than_two_blocks', None
    return True, None, last.start(1)


def sample(args):
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    out = work / 'sample.jsonl'
    if out.exists():
        raise SystemExit('sample.jsonl exists; the sample is frozen')
    counts = {}
    rows = []
    for bank in BANKS:
        c = collections.Counter()
        for name, att in sorted(bank_rows(bank).items()):
            if len(att) != SAMPLES:
                raise SystemExit('%s/%s has %d samples' % (bank, name, len(att)))
            npass = sum(v['passed'] is True for _, v in att.values())
            c['theorems'] += 1
            if npass == SAMPLES:
                c['always'] += 1
                continue
            stratum = 'never' if npass == 0 else 'mixed'
            c[stratum] += 1
            for s in range(NESTED):
                g, v = att[s]
                ok, why, b = scope(g)
                c['attempts'] += 1
                c['in_scope' if ok else 'out_' + why] += 1
                if ok:
                    c['in_scope_' + ('passed' if v['passed'] is True else 'failed')] += 1
                rows.append(dict(bank=bank, theorem=name, sample=s, stratum=stratum, in_scope=ok, reason=why,
                                 boundary_char=b, passed=v['passed'] is True))
        counts[bank] = dict(c)
    for r in rows:
        write_line(out, r)
    (work / 'sample-counts.json').write_text(json.dumps(counts, indent=1) + '\n')
    print(json.dumps(counts, indent=1))


def load_sample(work):
    return read_jsonl(Path(work) / 'sample.jsonl')


def token_boundary(decode, ids, text, b):
    """Largest j with decode(ids[:j]) a prefix of text[:b], found from the smallest j covering b.

    Returns (j, prefix_text, exact): exact when decode(ids[:j]) == text[:b]."""
    lo, hi = 0, len(ids)
    while lo < hi:
        mid = (lo + hi) // 2
        if len(decode(ids[:mid])) >= b:
            hi = mid
        else:
            lo = mid + 1
    j = lo
    while j > 0:
        p = decode(ids[:j])
        if text.startswith(p) and len(p) <= b:
            return j, p, p == text[:b]
        j -= 1
    return 0, '', b == 0


def sentence_ends(text, end):
    """Candidate cut positions in text[:end], outside fenced code: just after '.', '!' or '?' followed
    by whitespace, and just after a blank line."""
    fenced = []
    pos = [m.start() for m in re.finditer(r'```', text[:end])]
    for a, b in zip(pos[0::2], pos[1::2] + [end]):
        fenced.append((a, b + 3))

    def inside(i):
        return any(a <= i < b for a, b in fenced)
    out = set()
    for m in re.finditer(r'[.!?](?=\s)|\n\n', text[:end]):
        i = m.end()
        if 0 < i < end and not inside(m.start()):
            out.add(i)
    return sorted(out)


def cut_point(decode, ids, text, prefix_tokens, fraction):
    """(token index, prefix text, char) of the sentence end nearest `fraction` of the prefix tokens,
    or None if there is no candidate."""
    target_tok = int(round(fraction * prefix_tokens))
    target = len(decode(ids[:target_tok]))
    b = len(decode(ids[:prefix_tokens]))
    cands = sentence_ends(text, b)
    if not cands:
        return None
    c = min(cands, key=lambda i: (abs(i - target), i))
    j, p, _ = token_boundary(decode, ids, text, c)
    return j, p, c


def boundary(args):
    from transformers import AutoTokenizer
    work = Path(args.work)
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)

    def decode(x):
        return tok.decode(x, skip_special_tokens=True)
    for bank in MODELS[args.model_key]['banks']:
        out = work / ('boundary-%s.jsonl' % bank)
        if out.exists():
            raise SystemExit(str(out) + ' exists')
        run, th = bank_theorems(bank)
        want = collections.defaultdict(list)
        for r in load_sample(work):
            if r['bank'] == bank and r['in_scope']:
                want[r['theorem']].append(r)
        c = collections.Counter()
        for name in sorted(want):
            ids_p = tok.apply_chat_template([{'role': 'user', 'content': th[name]['prompt']}], tokenize=True,
                                            add_generation_prompt=True)
            gens = {}
            for g in read_jsonl(run / 'gen' / SPLIT / (name + '.jsonl')):
                gens.setdefault(g['sample'], g)
            for r in want[name]:
                g = gens[r['sample']]
                if len(ids_p) != g['prompt_tokens']:
                    raise SystemExit('prompt tokens differ from the bank: %s/%d' % (name, r['sample']))
                ids = g['token_ids']
                full = decode(ids)
                j, p, exact = token_boundary(decode, ids, g['text'], r['boundary_char'])
                row = dict(bank=bank, theorem=name, sample=r['sample'], prompt_tokens=len(ids_p),
                           prefix_tokens=j, prefix_chars=len(p), exact=exact, decode_matches_text=full == g['text'],
                           output_tokens=g['output_tokens'])
                if not g['text'].startswith(p):
                    row['prefix_text'] = p
                write_line(out, row)
                c['rows'] += 1
                c['exact'] += exact
                c['decode_matches_text'] += full == g['text']
        print(bank, dict(c), flush=True)


def prefix_of(bnd, gen_text):
    return bnd['prefix_text'] if 'prefix_text' in bnd else gen_text[:bnd['prefix_chars']]


def load_boundaries(work, bank):
    return {(r['theorem'], r['sample']): r for r in read_jsonl(Path(work) / ('boundary-%s.jsonl' % bank))}


def queue_order(work, banks, m=M):
    """Requests in the frozen order: blocks k < M_MIN for every attempt first, then the rest; inside
    a pass, theorems in a seeded label-independent order, attempts by sample index."""
    items = []
    for bank in banks:
        for (name, s), b in load_boundaries(work, bank).items():
            items.append((bank, name, s, b))
    items.sort(key=lambda x: (seed_of('r1-order', x[0], x[1]), x[0], x[1], x[2]))
    passes = [range(0, M_MIN), range(M_MIN, m)]
    return [(bank, name, s, k, b) for ks in passes for (bank, name, s, b) in items for k in ks]


def gen_done(work, bank):
    done = {}
    for r in read_jsonl(Path(work) / ('gen-%s.jsonl' % bank)):
        done.setdefault((r['theorem'], r['sample'], r['k']), r)
    return done


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    banks = MODELS[args.model_key]['banks']
    max_num_seqs = MODELS[args.model_key]['max_num_seqs']
    protos = {b: json.loads((Path(BANKS[b]['run']) / 'protocol.json').read_text()) for b in banks}
    gens = {b: p['generation'] for b, p in protos.items()}
    max_len = {gens[b]['max_model_len'] for b in banks}
    assert len(max_len) == 1 and all(g['temperature'] == 1.0 and g['top_p'] == 0.95 for g in gens.values())
    max_len = max_len.pop()
    done = {b: gen_done(work, b) for b in banks}
    bank_ids = {}
    for b in banks:
        run = Path(BANKS[b]['run'])
        for name in {n for (n, _) in load_boundaries(work, b)}:
            for g in read_jsonl(run / 'gen' / SPLIT / (name + '.jsonl')):
                if g['sample'] < NESTED:
                    bank_ids.setdefault((b, name, g['sample']), g)
    todo = [x for x in queue_order(work, banks) if (x[1], x[2], x[3]) not in done[x[0]]]
    print('pending %d blocks' % len(todo), flush=True)
    if not todo:
        return
    engine = generation_engine(args.model, max_len, max_num_seqs)
    tok = engine.get_tokenizer()
    core = engine.llm_engine
    started = time.monotonic()
    deadline = started + args.max_seconds
    meta, stats = {}, collections.Counter()
    theorems = {b: bank_theorems(b)[1] for b in banks}
    prompt_cache = {}
    pending_at_start = len(todo)

    def prompt_ids(bank, name):
        if (bank, name) not in prompt_cache:
            prompt_cache[(bank, name)] = tok.apply_chat_template(
                [{'role': 'user', 'content': theorems[bank][name]['prompt']}], tokenize=True,
                add_generation_prompt=True)
        return prompt_cache[(bank, name)]

    def refill():
        while todo and len(meta) < args.window:
            bank, name, s, k, b = todo.pop(0)
            g = bank_ids[(bank, name, s)]
            pids = prompt_ids(bank, name)
            assert len(pids) == b['prompt_tokens']
            ids = list(pids) + list(g['token_ids'][:b['prefix_tokens']])
            mx = max_len - len(ids)
            rid = '%s|%s|%d|%d' % (bank, name, s, k)
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                            seed=seed_of('r1', bank, name, s, k)))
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
                seed=seed_of('r1', bank, name, s, k), wall_seconds_since_enqueue=time.time() - t0))
            stats['finished'] += 1
            stats['output_tokens'] += len(c.token_ids)
            stats['input_tokens'] += n_in
            if stats['finished'] % 200 == 0:
                print('done %d  in %d  out %d  %.0fs' % (stats['finished'], stats['input_tokens'],
                      stats['output_tokens'], time.monotonic() - started), flush=True)
        if time.monotonic() > deadline:
            print('stopping before walltime; the rest resumes next job', flush=True)
            stats['stopped_early'] = 1
            break
        refill()
    rec = dict(stats, model_key=args.model_key, seconds=time.monotonic() - started,
               gpu=torch.cuda.get_device_name(0), job=os.environ.get('PBS_JOBID'), max_num_seqs=max_num_seqs,
               max_model_len=max_len, pending_at_start=pending_at_start, unfinished_at_stop=len(meta),
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-%s-%d.json' % (args.model_key, time.time_ns()))).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def verify_pending(work, bank):
    """[(key, code_or_None, reason, theorem_name)] for generated blocks without a verify row."""
    run, th = bank_theorems(bank)
    bnds = load_boundaries(work, bank)
    vdone = {(r['theorem'], r['sample'], r['k']) for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))}
    texts = {}
    out = []
    for key, row in gen_done(work, bank).items():
        if key in vdone:
            continue
        name, s, k = key
        if (name, s) not in texts:
            for g in read_jsonl(run / 'gen' / SPLIT / (name + '.jsonl')):
                texts.setdefault((name, g['sample']), g['text'])
        text = prefix_of(bnds[(name, s)], texts[(name, s)]) + row['text']
        if row['finish_reason'] != 'stop':
            code, why = None, 'truncated'
        else:
            code, why = full_code(th[name]['lean4_code'], text)
        out.append((key, code, why, th[name].get('theorem', name)))
    return out


def bank_cache(bank):
    """Bank verdicts under the 016 policy by code hash (identical code is not recompiled)."""
    run = Path(BANKS[bank]['run'])
    cache = {}
    for p in (run / 'verify' / SPLIT).glob('*.jsonl'):
        for r in read_jsonl(p):
            if 'code_sha256' in r and r.get('policy') == POLICY and r['kind'] in ('verified', 'lean_error',
                                                                                  'cpu_limit'):
                cache[r['code_sha256']] = dict(kind=r['kind'], passed=r['passed'] is True, source='bank')
    return cache


def _compile(job):
    code, name = job
    from leansignal.studies import splice
    res = splice.compile_code(code, name)
    res.pop('messages', None)
    return res


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    banks = args.banks or list(BANKS)
    caches = {b: bank_cache(b) for b in banks}
    for b in banks:
        for r in read_jsonl(work / ('verify-%s.jsonl' % b)):
            if r.get('code_sha256') and r['kind'] in ('verified', 'lean_error', 'cpu_limit', 'silence'):
                caches[b].setdefault(r['code_sha256'], dict(kind=r['kind'], passed=r['passed'], source='r1'))
    order = {}
    for i, (bank, name, s, k, _) in enumerate(queue_order(work, banks)):
        order[(bank, name, s, k)] = i
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            jobs = []
            for b in banks:
                for key, code, why, thm in verify_pending(work, b):
                    jobs.append((order.get((b,) + key, 1 << 30), b, key, code, why, thm))
            jobs.sort()
            if not jobs:
                if not args.follow or (work / 'verify-stop').exists() or all_generated(work, banks):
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
                if (b, h) not in waiting:
                    fresh.append((b, h, code, thm))
                waiting[(b, h)].append(row)
            print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs), time.monotonic() - t0), flush=True)
            for i, ((b, h, _, _), res) in enumerate(zip(fresh, pool.map(_compile, [(c, n) for _, _, c, n in fresh],
                                                                          chunksize=1)), 1):
                caches[b][h] = dict(kind=res['kind'], passed=res['passed'], source='r1')
                for j, row in enumerate(waiting.pop((b, h))):
                    extra = dict(res, compiled=True) if j == 0 else dict(kind=res['kind'], passed=res['passed'],
                                                                         cached='r1')
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, code_sha256=h, **extra))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            if not args.follow:
                break


def all_generated(work, banks):
    for b in banks:
        want = len(load_boundaries(work, b)) * M
        if len(gen_done(work, b)) < want:
            return False
    return True


def levenshtein(a, b):
    """Edit distance (Myers/Hyyro bit-parallel)."""
    if len(a) < len(b):
        a, b = b, a
    m = len(b)
    if m == 0:
        return len(a)
    peq = {}
    for i, c in enumerate(b):
        peq[c] = peq.get(c, 0) | (1 << i)
    mask, hb = (1 << m) - 1, 1 << (m - 1)
    pv, mv, score = mask, 0, m
    for c in a:
        eq = peq.get(c, 0)
        xv = eq | mv
        xh = ((((eq & pv) + pv) & mask) ^ pv) | eq
        ph = (mv | ~(xh | pv)) & mask
        mh = pv & xh
        if ph & hb:
            score += 1
        elif mh & hb:
            score -= 1
        ph = ((ph << 1) | 1) & mask
        mh = (mh << 1) & mask
        pv = (mh | ~(xv | ph)) & mask
        mv = ph & xv
    return score


def norm_code(s):
    return re.sub(r'\s+', ' ', remove_comments(s)).strip()


def similarity(a, b):
    a, b = norm_code(a), norm_code(b)
    if not a and not b:
        return 1.0
    return 1 - levenshtein(a, b) / max(len(a), len(b))


def new_block(text, prefix_chars):
    """The final Lean block written after the boundary, or None (no closed block after it)."""
    _, last = last_block(text)
    if last is None or last.start(1) < prefix_chars:
        return None
    return last.group(1)


def load_all(work, bank):
    """Per theorem: bank attempts, nested blocks; per-block rows with verdicts and copy similarity."""
    rows = bank_rows(bank)
    smp = [r for r in load_sample(work) if r['bank'] == bank]
    bnds = load_boundaries(work, bank)
    gens = gen_done(work, bank)
    ver = {}
    for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank)):
        ver.setdefault((r['theorem'], r['sample'], r['k']), r)
    return rows, smp, bnds, gens, ver


def m_effective(bnds, gens, ver):
    """M if every in-scope attempt has M generated and verified blocks; else M_MIN if all have that."""
    for m in (M, M_MIN):
        if all((n, s, k) in gens and (n, s, k) in ver for (n, s) in bnds for k in range(m)):
            return m
    return None


def theorem_inputs(name, att, smp_t, bnds, gens, ver, m):
    """Arrays for the replay of one theorem."""
    c = [att[s][0]['output_tokens'] for s in range(SAMPLES)]
    y = [att[s][1]['passed'] is True for s in range(SAMPLES)]
    blocks = {}
    for r in smp_t:
        s = r['sample']
        if r['in_scope'] and (name, s) in bnds and m is not None:
            b = bnds[(name, s)]
            blocks[s] = [(gens[(name, s, k)]['output_tokens'], b['prefix_tokens'],
                          ver[(name, s, k)]['passed'] is True) for k in range(m)]
    return c, y, blocks


def replay(c, y, blocks, rng):
    """Item sequences (generated tokens, prefix tokens, passed) of Fresh, R and U for one ordering."""
    first = list(rng.permutation(NESTED))
    rest = list(NESTED + rng.permutation(SAMPLES - NESTED))
    order = first + rest
    kperm = {s: list(rng.permutation(len(v))) for s, v in sorted(blocks.items())}
    pool = sorted(blocks)
    sigma = [pool[i] for i in rng.permutation(len(pool))] if pool else []
    fresh, r_items, u_items = [], [], []
    slot = 0
    for s in order:
        it = (c[s], 0, y[s])
        fresh.append(it)
        r_items.append(it)
        u_items.append(it)
        if not y[s] and s in blocks:
            r_items.extend(blocks[s][k] for k in kperm[s])
            q = sigma[slot]
            slot += 1
            u_items.extend(blocks[q][k] for k in kperm[q])
    return fresh, r_items, u_items


def solved_within(items, budget, charge):
    """1 if a verified item is reached with cumulative cost within budget, stopping at the first item
    that would exceed it."""
    total = 0.0
    for g, p, ok in items:
        total += g + charge * p
        if total > budget * (1 + 1e-9):
            return 0
        if ok:
            return 1
    return 0


def first_success_cost(items):
    """(generated, prefix) tokens spent up to and including the first verified item, or None.

    Costs are positive, so a policy that stops at the first item exceeding the budget solves the
    theorem iff this cost fits the budget (same as solved_within)."""
    g = p = 0
    for gi, pi, ok in items:
        g += gi
        p += pi
        if ok:
            return g, p
    return None


def theorem_scores(bank, name, c, y, blocks):
    """Mean over seeded orderings of solved (0/1) per policy, budget and charge."""
    import numpy as np
    rng = np.random.default_rng(seed_of('r1-replay', bank, name))
    unit = sum(c) / len(c)
    acc = collections.defaultdict(float)
    for _ in range(REPLICATES):
        for pol, items in zip(('fresh', 'R', 'U'), replay(c, y, blocks, rng)):
            fc = first_success_cost(items)
            for b in BUDGETS:
                for lam in CHARGES:
                    acc['%s|%d|%g' % (pol, b, lam)] += fc is not None and fc[0] + lam * fc[1] <= b * unit * (1 + 1e-9)
    return {k: v / REPLICATES for k, v in acc.items()}


def bootstrap(per_bank, key_a, key_b, banks, seed):
    """Point and 95% percentile interval (pp of theorems) of sum(a - b) / n, theorem-clustered and
    stratified by bank, paired."""
    import numpy as np
    rng = np.random.default_rng(seed)
    diffs = [np.array([t[key_a] - t[key_b] for t in per_bank[b].values()]) for b in banks]
    n = sum(len(d) for d in diffs)
    point = 100 * sum(d.sum() for d in diffs) / n
    reps = np.zeros(BOOT)
    for d in diffs:
        idx = rng.integers(0, len(d), size=(BOOT, len(d)))
        reps += d[idx].sum(axis=1)
    reps = 100 * reps / n
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point_pp=point, lo_pp=float(lo), hi_pp=float(hi), theorems=n,
                point_theorems=point * n / 100)


def variance_split(name, smp_t, bnds, ver, m):
    """One-way ANOVA components (between plans, within plan) over a theorem's in-scope attempts."""
    ys = []
    for r in smp_t:
        if r['in_scope'] and (name, r['sample']) in bnds:
            ys.append([1.0 if ver[(name, r['sample'], k)]['passed'] is True else 0.0 for k in range(m)])
    if len(ys) < 2:
        return None
    a = len(ys)
    means = [sum(v) / m for v in ys]
    grand = sum(means) / a
    msb = m * sum((x - grand) ** 2 for x in means) / (a - 1)
    msw = sum((v - mu) ** 2 for vs, mu in zip(ys, means) for v in vs) / (a * (m - 1))
    return max(0.0, (msb - msw) / m), msw


def auroc_within(groups):
    """Pooled within-group AUROC (pairs inside each group, ties 0.5) over groups with both classes."""
    num = den = 0.0
    for xs in groups:
        pos = [x for x, l in xs if l]
        neg = [x for x, l in xs if not l]
        for p in pos:
            for q in neg:
                num += 1.0 if p > q else 0.5 if p == q else 0.0
                den += 1
    return (num / den if den else None), int(den)


def features_for(bank, name, s, prefix_tokens):
    """Confidence features of one bank attempt from its prefill-v1 file, or None."""
    import numpy as np
    p = Path(BANKS[bank]['features']) / SPLIT / ('%s.%d.npz' % (name, s))
    if not p.exists():
        return None
    d = np.load(p)
    conf = -d['top20_mean_logprob']
    lp = d['logprob']
    j = prefix_tokens
    if j < 1 or j >= len(lp):
        return None
    w = min(1024, j)
    cs = np.concatenate([[0.0], np.cumsum(conf[:j])])
    low = float(np.min((cs[w:] - cs[:-w]) / w))
    layers = json.loads((Path(BANKS[bank]['features']) / 'features.json').read_text())['features']['layers']
    pos = list(d['positions'])
    hid = d['hidden'][pos.index('end'), 2] if 'end' in pos else None
    return dict(prefix_conf_mean=float(conf[:j].mean()), prefix_conf_lowest_window=low,
                block_logprob_mean=float(lp[j:].mean()), block_conf_mean=float(conf[j:].mean()),
                hidden=hid, hidden_layer=layers[2])


def ridge_probe_scores(rows, alpha=1000.0, folds=5):
    """Out-of-fold scores of a theorem-centred ridge probe, folds grouped by theorem (seeded)."""
    import numpy as np
    names = sorted({r['theorem'] for r in rows})
    fold = {n: seed_of('r1-fold', n) % folds for n in names}
    X = np.stack([r['hidden'] for r in rows]).astype(np.float64)
    yv = np.array([1.0 if r['label'] else 0.0 for r in rows])
    by = collections.defaultdict(list)
    for i, r in enumerate(rows):
        by[r['theorem']].append(i)
    for n, ix in by.items():
        X[ix] -= X[ix].mean(axis=0)
        yv[ix] -= yv[ix].mean()
    out = np.zeros(len(rows))
    for f in range(folds):
        te = np.array([fold[r['theorem']] == f for r in rows])
        tr = ~te
        if tr.sum() < 10 or te.sum() == 0:
            continue
        mu, sd = X[tr].mean(axis=0), X[tr].std(axis=0) + 1e-6
        A = (X[tr] - mu) / sd
        K = A @ A.T
        coef = np.linalg.solve(K + alpha * np.eye(len(A)), yv[tr])
        out[te] = ((X[te] - mu) / sd) @ (A.T @ coef)
    return out


def analyse(args):
    import numpy as np
    work = Path(args.work)
    per_bank, report, blocks_all, mixed_ratio = {}, {}, [], []
    salv = collections.defaultdict(list)
    missing = {}
    for bank in BANKS:
        rows, smp, bnds, gens, ver = load_all(work, bank)
        m = m_effective(bnds, gens, ver)
        missing[bank] = sum(1 for r in smp if r['in_scope'] and (r['theorem'], r['sample']) not in bnds)
        smp_by = collections.defaultdict(list)
        for r in smp:
            smp_by[r['theorem']].append(r)
        strata = {n: v[0]['stratum'] for n, v in smp_by.items()}
        scores, vs = {}, collections.defaultdict(lambda: [0.0, 0.0, 0])
        cond = collections.Counter()
        for name, att in sorted(rows.items()):
            c, y, blocks = theorem_inputs(name, att, smp_by.get(name, []), bnds, gens, ver, m)
            scores[name] = theorem_scores(bank, name, c, y, blocks)
            if name not in strata:
                continue
            st = strata[name]
            v = variance_split(name, smp_by[name], bnds, ver, m) if m else None
            if v:
                vs[st][0] += v[0]
                vs[st][1] += v[1]
                vs[st][2] += 1
            for s, bl in blocks.items():
                for _, _, ok in bl:
                    cond[(st, y[s], 'n')] += 1
                    cond[(st, y[s], 'pass')] += ok
            if st == 'mixed':
                fb = [ok for s, bl in blocks.items() if not y[s] for _, _, ok in bl]
                if fb:
                    mixed_ratio.append((sum(fb) / len(fb)) / (sum(y) / SAMPLES))
            for s, bl in blocks.items():
                if y[s]:
                    continue
                g = att[s][0]
                _, orig = last_block(g['text'])
                b = bnds[(name, s)]
                pre = prefix_of(b, g['text'])
                sal = False
                for k in range(m):
                    row = gens[(name, s, k)]
                    nb = new_block(pre + row['text'], len(pre)) if row['finish_reason'] == 'stop' else None
                    simv = similarity(nb, orig.group(1)) if nb is not None else None
                    ok = ver[(name, s, k)]['passed'] is True
                    sal |= ok
                    blocks_all.append(dict(bank=bank, stratum=st, sim=simv, passed=ok,
                                           truncated=row['finish_reason'] != 'stop'))
                f = features_for(bank, name, s, b['prefix_tokens']) if not args.no_features else None
                salv[bank].append(dict(theorem=name, sample=s, label=sal, feats=f))
        per_bank[bank] = scores
        report[bank] = dict(m=m, theorems=len(scores), strata=dict(collections.Counter(strata.values())),
                            variance_split={st: dict(between=a, within=b_, theorems=n,
                                                     between_share=a / (a + b_) if a + b_ else None)
                                            for st, (a, b_, n) in vs.items()},
                            block_pass_by_original={'%s|%s' % (st, 'orig_passed' if yy else 'orig_failed'):
                                                    dict(blocks=cond[(st, yy, 'n')],
                                                         pass_rate=cond[(st, yy, 'pass')] / cond[(st, yy, 'n')]
                                                         if cond[(st, yy, 'n')] else None)
                                                    for st in ('never', 'mixed') for yy in (True, False)})
    goedel = MODELS['goedel']['banks']
    deep = MODELS['deepseek']['banks']
    res = {}
    for b in BUDGETS:
        for lam in CHARGES:
            for pol_a, pol_b in (('R', 'fresh'), ('U', 'fresh'), ('R', 'U')):
                ka, kb = '%s|%d|%g' % (pol_a, b, lam), '%s|%d|%g' % (pol_b, b, lam)
                for label, banks in (('goedel', goedel), ('deepseek', deep)) + tuple((x, [x]) for x in BANKS):
                    res['%s-%s|%s|b%d|c%g' % (pol_a, pol_b, label, b, lam)] = bootstrap(
                        per_bank, ka, kb, banks, seed_of('r1-boot', label, b, lam, pol_a, pol_b))
    totals = {'%s|%s' % (bank, k): sum(t[k] for t in per_bank[bank].values())
              for bank in BANKS for k in next(iter(per_bank[bank].values()))}
    strata_res = {}
    for bank in BANKS:
        smp = [r for r in load_sample(work) if r['bank'] == bank]
        st = {r['theorem']: r['stratum'] for r in smp}
        for s in ('never', 'mixed'):
            names = [n for n in per_bank[bank] if st.get(n) == s]
            for k in ('fresh', 'R', 'U'):
                strata_res['%s|%s|%s' % (bank, s, k)] = sum(per_bank[bank][n]['%s|16|0' % k] for n in names)
            strata_res['%s|%s|theorems' % (bank, s)] = len(names)
    copies = [x for x in blocks_all]
    near = sum(1 for x in copies if x['sim'] is not None and x['sim'] >= NEAR_COPY)
    near_by = {}
    for bank in BANKS:
        xs = [x for x in copies if x['bank'] == bank]
        near_by[bank] = dict(blocks=len(xs), near_copies=sum(1 for x in xs if x['sim'] is not None and
                                                             x['sim'] >= NEAR_COPY),
                             exact_copies=sum(1 for x in xs if x['sim'] == 1.0),
                             no_new_block=sum(1 for x in xs if x['sim'] is None),
                             truncated=sum(1 for x in xs if x['truncated']),
                             near_copy_passed=sum(1 for x in xs if x['sim'] is not None and x['sim'] >= NEAR_COPY
                                                  and x['passed']))
    near_share = near / len(copies) if copies else None
    med_ratio = float(np.median(mixed_ratio)) if mixed_ratio else None
    salv_res = {}
    for bank, rs in salv.items():
        ok = [r for r in rs if r['feats'] is not None]
        out = dict(attempts=len(rs), with_features=len(ok), salvageable=sum(r['label'] for r in rs))
        for f in ('prefix_conf_mean', 'prefix_conf_lowest_window', 'block_logprob_mean', 'block_conf_mean'):
            g = collections.defaultdict(list)
            for r in ok:
                g[r['theorem']].append((r['feats'][f], r['label']))
            a, pairs = auroc_within(g.values())
            out[f] = dict(auroc_within=a, pairs=pairs)
        hid = [dict(theorem=r['theorem'], hidden=r['feats']['hidden'], label=r['label']) for r in ok
               if r['feats']['hidden'] is not None]
        if len({h['theorem'] for h in hid}) >= 10:
            sc = ridge_probe_scores(hid)
            g = collections.defaultdict(list)
            for h, x in zip(hid, sc):
                g[h['theorem']].append((float(x), h['label']))
            a, pairs = auroc_within(g.values())
            out['hidden_end_ridge'] = dict(auroc_within=a, pairs=pairs, layer=ok[0]['feats']['hidden_layer'])
        salv_res[bank] = out
    a = res['R-fresh|goedel|b16|c0']
    a3 = res['R-fresh|goedel|b16|c0.3']
    d = res['R-fresh|deepseek|b16|c0']
    ru = res['R-U|goedel|b16|c0']
    ms = [report[b]['m'] for b in BANKS]
    go = dict(a=a['point_pp'] >= 1.5 and a['lo_pp'] > 0, b=d['point_pp'] > 0 and d['lo_pp'] > 0,
              c=a['point_pp'] > 0 and a3['point_pp'] >= 0.5 * a['point_pp'], d=ru['point_pp'] >= 0,
              e=near_share is not None and near_share < 0.5)
    kill = dict(goedel_small=a['point_pp'] < 0.5 or a['lo_pp'] <= 0, deepseek_nonpositive=d['point_pp'] <= 0,
                charge_gone=a3['point_pp'] <= 0, near_copies=near_share is not None and near_share >= 0.5,
                per_block=med_ratio is not None and med_ratio < 0.25)
    verdict = 'INCOMPLETE' if None in ms or any(missing.values()) else 'GO' if all(go.values()) else 'KILL' if any(kill.values()) \
        else 'DESCRIPTIVE'
    out = dict(verdict=verdict, go=go, kill=kill, m_effective=dict(zip(BANKS, ms)), missing_boundaries=missing,
               primary=dict(goedel_R_minus_fresh=a, goedel_R_minus_fresh_c03=a3, deepseek_R_minus_fresh=d,
                            goedel_R_minus_U=ru),
               near_copy_share=near_share, near_copy=near_by, mixed_per_block_ratio_median=med_ratio,
               mixed_theorems_in_ratio=len(mixed_ratio), all_differences=res, totals=totals, strata=strata_res,
               banks=report, salvageability=salv_res, lean=lean_cost(work), generation=gen_cost(work))
    Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
    print(json.dumps(dict(verdict=verdict, go=go, kill=kill, primary=out['primary'], near=near_share,
                          ratio=med_ratio), indent=1, default=float))


def lean_cost(work):
    out = {}
    for bank in BANKS:
        rows = read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))
        comp = [r for r in rows if r.get('compiled')]
        run = Path(BANKS[bank]['run'])
        bank_cpu = sum(json.loads(p.read_text()).get('children_cpu_seconds', 0) for p in run.glob('verify-valid-*.json'))
        out[bank] = dict(rows=len(rows), compiled=len(comp), cpu_seconds=sum(r.get('cpu', 0) for r in comp),
                         wall_seconds=sum(r.get('wall', 0) for r in comp),
                         kinds=dict(collections.Counter(r['kind'] for r in rows)),
                         bank_verify_cpu_seconds=bank_cpu)
    return out


def gen_cost(work):
    out = {}
    for bank in BANKS:
        rows = list(gen_done(work, bank).values())
        out[bank] = dict(blocks=len(rows), output_tokens=sum(r['output_tokens'] for r in rows),
                         input_tokens=sum(r['input_tokens'] for r in rows),
                         truncated=sum(r['finish_reason'] != 'stop' for r in rows))
    out['jobs'] = [json.loads(p.read_text()) for p in sorted(Path(work).glob('generate-*.json'))]
    return out


def self_test():
    import random
    import numpy as np

    def dp(a, b):
        prev = list(range(len(b) + 1))
        for i, x in enumerate(a, 1):
            cur = [i]
            for j, z in enumerate(b, 1):
                cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != z)))
            prev = cur
        return prev[-1]
    rnd = random.Random(0)
    for _ in range(300):
        a = ''.join(rnd.choice('abc') for _ in range(rnd.randint(0, 70)))
        b = ''.join(rnd.choice('abc') for _ in range(rnd.randint(0, 70)))
        assert levenshtein(a, b) == dp(a, b), (a, b)
    assert similarity('by\n  simp -- x\n', 'by simp') == 1.0
    text = 'plan\n```lean4\ntheorem t : 1 = 1 := by\n  sorry\n```\nmore\n```lean4\ntheorem t : 1 = 1 := by\n  rfl\n```\n'
    ok, why, b = scope(dict(finish_reason='stop', text=text))
    assert ok and text[:b].endswith('more\n```lean4\n'), text[:b]
    assert scope(dict(finish_reason='length', text=text))[1] == 'not_stopped'
    assert scope(dict(finish_reason='stop', text=text.split('more')[0]))[1] == 'fewer_than_two_blocks'
    assert extract_code(text) == HEADER + text[b:].split('\n```')[0]
    toks = ['p', 'l', 'a', 'n', '\n', '```', 'lean4', '\nth', 'e']
    dec = lambda ids: ''.join(toks[i] for i in ids)  # noqa: E731
    ids = list(range(len(toks)))
    t = dec(ids)
    j, p, exact = token_boundary(dec, ids, t, t.index('lean4') + 6)
    assert (j, p, exact) == (7, 'plan\n```lean4', False), (j, p, exact)
    j, p, exact = token_boundary(dec, ids, t, t.index('lean4') + 5)
    assert (j, p, exact) == (7, 'plan\n```lean4', True)
    pre = text[:b]
    assert new_block(pre + 'theorem t : 1 = 1 := by\n  simp\n```', len(pre)).endswith('simp')
    assert new_block(pre + 'no fence', len(pre)) is None
    c = [100] * SAMPLES
    y = [False] * SAMPLES
    blocks = {0: [(25, 75, False), (25, 75, True), (25, 75, False), (25, 75, False)]}
    rng = np.random.default_rng(1)
    f, r, u = replay(c, y, blocks, rng)
    assert len(f) == 16 and len(r) == 20 and len(u) == 20
    assert solved_within(f, 1600, 0) == 0 and solved_within(r, 1600, 0) == 1
    assert solved_within([(100, 0, False), (60, 0, True)], 150, 0) == 0
    assert solved_within([(100, 0, False), (50, 0, True)], 150, 0) == 1
    assert solved_within([(100, 0, False), (40, 100, True)], 150, 0.1) == 1
    assert solved_within([(100, 0, False), (40, 100, True)], 150, 0.3) == 0
    y2 = [True] + [False] * 15
    blocks2 = {0: [(25, 0, True)] * 4, 1: [(25, 0, False)] * 4}
    hit = 0
    for i in range(200):
        f, r, u = replay(c, y2, blocks2, np.random.default_rng(i))
        hit += any(ok and g == 25 for g, _, ok in u)
    assert 0 < hit < 200
    for i in range(20):
        f, _, _ = replay([50 + i * 3 for i in range(16)], [False] * 15 + [True], {}, np.random.default_rng(i))
        assert solved_within(f, sum(50 + i * 3 for i in range(16)), 0) == 1
    rr = np.random.default_rng(5)
    for i in range(300):
        items = [(int(rr.integers(1, 200)), int(rr.integers(0, 300)), bool(rr.random() < 0.2)) for _ in range(30)]
        for bud in (300, 1000, 3000):
            for lam in CHARGES:
                fc = first_success_cost(items)
                fast = fc is not None and fc[0] + lam * fc[1] <= bud * (1 + 1e-9)
                assert fast == bool(solved_within(items, bud, lam))
    assert auroc_within([[(1, True), (0, False)], [(0, True), (1, False)]]) == (0.5, 2)
    assert auroc_within([[(1, True), (1, True)]]) == (None, 0)
    print('reformalise self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['sample', 'boundary', 'generate', 'verify', 'analyse', 'self-test'])
    p.add_argument('--work', default='work/r1/work')
    p.add_argument('--model-key', choices=list(MODELS))
    p.add_argument('--model', type=Path)
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--project', type=Path)
    p.add_argument('--banks', nargs='*', choices=list(BANKS))
    p.add_argument('--workers', type=int, default=5)
    p.add_argument('--follow', action='store_true')
    p.add_argument('--poll', type=float, default=300)
    p.add_argument('--no-features', action='store_true')
    p.add_argument('--out')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        globals()[a.phase](a)


if __name__ == '__main__':
    main()
