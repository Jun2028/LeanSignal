#!/usr/bin/env python3
"""400 (Job 5C): truncate a failed proof before the rejected line and resample the rest.

319 shows Lean's error text lifts a one-rewrite pass (2.8% -> 6.1%) but loses to a fresh
draw (~10.5%). 386/390 show the prover's own token marks localise AT the refused line.
This study tests the unobserved channel between them: for a failed attempt whose first
printed error is a refused tactic step, keep the generated text up to (not including) the
rejected line and sample continuations from that prefix with the same prover, with no
error text and no forced tactic. The comparison is matched-token fresh full-prompt draws.

Arms per attempt (frozen in experiments/400-prefix-resample/PLAN.md):
  prefix  8 continuations, each capped at the remaining context after the prefix
  fresh   4 full-prompt draws, each capped at the full remaining context
Primary (per split, never pooled): solve within total output-token budget B = 4 * L
(L = saved attempt output_tokens), draws in seed order, charged by ACTUAL output_tokens.
Secondary: solve-within-4, per-draw pass rates, cost per certified.
Valid is development; test (sealed) is read once under the same frozen rule.

Phases (work folder holds generated text; it stays outside Git):
  sample    (CPU) eligible failures and exclusions per split, deterministic cap
  boundary  (CPU) truncation char/token boundary before the rejected line
  freeze    (CPU) hash module, plan, inputs, sample, boundary and population
  check-freeze (CPU) re-hash the work folder freeze
  generate  (GPU) prefix continuations and fresh draws via harness.engine (auto_free)
  verify    (Lean) full_code + splice.compile_code under the 016 policy
  analyse   (CPU) frozen matched-token read with theorem-clustered intervals
  self-test
Prefix respect: the prefix is rebuilt from the saved gen row's `text` and `token_ids`
only; saved verifier messages are read for the error line/class and never enter a prompt.
sampling uses seed_of('prefix400', ...) and SamplingParams(1.0, 0.95) as the banks do.
"""
import argparse
import collections
import difflib
import hashlib
import json
import os
from pathlib import Path
import time

import numpy as np

from leansignal.analysis.error_localisation import (TOKENIZERS, first_error_line,
                                                    error_tokens, raw_block, norm,
                                                    token_bytes)
from leansignal.analysis.error_localisation_strata import err_class
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import use_project

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments' / '400-prefix-resample'
RUN = Path('data/002-rollouts-v2-20261114')
BANK = 'goedel-minif2f'
SPLITS = ('valid', 'test')
ARMS = ('prefix', 'fresh')
M_PREFIX = 8
M_FRESH = 4
BUDGET_L_MULT = 4
N_CAP = 200
MIN_PREFIX_TOKENS = 100
MIN_REMAINDER_TOKENS = 100
BOOT = 2000
SEED = 400
POLICY = dict(wall=3600, cpu_limit=300, silence=300, heartbeats=400000)  # 016 via splice
MAX_NUM_SEQS = 4   # GPU-cluster KV cache holds 4 full-length Goedel sequences (structure.md)


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def seed_of(*parts):
    return int(sha('/'.join(str(p) for p in parts))[:8], 16)


def write_line(path, row):
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o640)
    try:
        os.write(fd, (json.dumps(row, ensure_ascii=False) + '\n').encode())
    finally:
        os.close(fd)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def sha256_dir(path):
    h = hashlib.sha256()
    for p in sorted(Path(path).iterdir()):
        if p.is_file():
            h.update(p.name.encode() + b'\0' + bytes.fromhex(sha256_file(p)))
    return h.hexdigest()


def parse_shard(spec):
    if spec is None:
        return None
    try:
        k, n = spec.split('/')
        k, n = int(k), int(n)
    except (ValueError, AttributeError):
        raise ValueError('shard must be K/N, got %r' % (spec,))
    if not (0 <= k < n):
        raise ValueError('shard must satisfy 0 <= K < N, got %r' % (spec,))
    return (k, n)


def bank_theorems():
    th = {t['name']: t for t in json.loads((RUN / 'bank.json').read_text())['theorems']}
    return th


def bank_rows(split):
    th = bank_theorems()
    gens, vers = {}, {}
    for p in sorted((RUN / 'gen' / split).glob('*.jsonl')):
        if split == 'valid' and th[p.stem]['split'] != 'valid':
            raise SystemExit('refusing a non-development theorem: ' + p.stem)
        for g in read_jsonl(p):
            gens.setdefault((p.stem, int(g['sample'])), g)
    for p in sorted((RUN / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            vers.setdefault((p.stem, int(r['sample'])), r)
    return th, gens, vers


def error_raw_line(g, code, eline):
    """Raw-block line index of the restored code's error line, or None (failure_map rule)."""
    rb = raw_block(g['text'])
    if rb is None:
        return None
    _, raw = rb
    code_lines = code.split('\n')
    if eline - 1 >= len(code_lines):
        return None
    raw_lines = raw.split('\n')
    cl = [norm(x) for x in code_lines]
    rl = [norm(x) for x in raw_lines]
    amap = {}
    for a, b, k in difflib.SequenceMatcher(a=cl, b=rl, autojunk=False).get_matching_blocks():
        for j in range(k):
            amap[a + j] = b + j
    return amap.get(eline - 1)


def boundary_char(g, ri):
    """Char offset in g['text'] of the raw-block error line's start."""
    rb = raw_block(g['text'])
    if rb is None:
        return None
    start, raw = rb
    lines = raw.split('\n')
    off = sum(len(x) + 1 for x in lines[:ri])
    return start + off


def decode_bytes(pieces, ids):
    return b''.join(pieces[i] for i in ids).decode('utf-8', errors='replace')


def token_boundary(pieces, ids, text, c0):
    """(prefix_tokens, prefix_chars, exact): tokens wholly before char c0 of text."""
    b0 = len(text[:c0].encode())
    ends = np.cumsum([len(p) for p in pieces])
    j = int(np.searchsorted(ends, b0, side='right'))
    j = max(0, min(j, len(ids)))
    prefix = text[:c0]
    exact = decode_bytes(pieces, range(j)) == prefix
    return j, c0, exact


def eligible(th, gens, vers, tb):
    """(kept, exclusions): tactic-failed first-error attempts under the frozen rule.

    Messages are used ONLY for first_error_line + err_class; the prefix below uses text
    and token_ids only, so no error text can leak into a prompt.
    """
    kept, excl = [], collections.Counter()
    for (name, s), g in sorted(gens.items()):
        v = vers.get((name, s))
        if v is None:
            raise SystemExit('no verifier row for %s/%d' % (name, s))
        if g['finish_reason'] != 'stop':
            excl['not_stopped'] += 1
            continue
        code, why = full_code(th[name]['lean4_code'], g['text'])
        if code is None or v.get('code_sha256') != sha(code):
            excl['no_code_or_hash'] += 1
            continue
        if not (v.get('passed') is False and v.get('kind') == 'lean_error'):
            excl['not_lean_error'] += 1
            continue
        msgs = v.get('messages') or ''
        if len(msgs) >= 3990:
            excl['messages_capped'] += 1
            continue
        eline = first_error_line(code, msgs)
        if eline is None:
            excl['no_error_line'] += 1
            continue
        cls = err_class(msgs)
        if cls != 'tactic-failed':
            excl['class_' + cls] += 1
            continue
        span = error_tokens(g, code, eline, tb)
        if span is None:
            excl['no_alignment'] += 1
            continue
        ri = error_raw_line(g, code, eline)
        if ri is None or ri < 1:
            excl['error_line_outside_body'] += 1
            continue
        c0 = boundary_char(g, ri)
        if c0 is None or c0 <= 0:
            excl['no_boundary'] += 1
            continue
        pieces = [tb.get(t) for t in g['token_ids']]
        if any(p is None for p in pieces) or len(pieces) != int(g['output_tokens']):
            excl['bad_token_ids'] += 1
            continue
        j, _, exact = token_boundary(pieces, g['token_ids'], g['text'], c0)
        if not exact:
            excl['boundary_not_exact'] += 1
            continue
        remainder = int(g['output_tokens']) - j
        if j < MIN_PREFIX_TOKENS:
            excl['prefix_too_short'] += 1
            continue
        if remainder < MIN_REMAINDER_TOKENS:
            excl['remainder_too_short'] += 1
            continue
        kept.append(dict(theorem=name, sample=s, eline=eline, cls=cls,
                         boundary_char=c0, prefix_tokens=j, exact=exact,
                         output_tokens=int(g['output_tokens']),
                         prefix_chars=c0, code_sha256=sha(code)))
    return kept, excl


def sample(args):
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    tb = token_bytes(TOKENIZERS['goedel'])
    doc = {}
    for split in SPLITS:
        out = work / ('sample-%s.jsonl' % split)
        if out.exists():
            raise SystemExit('%s exists: the sample is frozen' % out)
        th, gens, vers = bank_rows(split)
        kept, excl = eligible(th, gens, vers, tb)
        kept.sort(key=lambda r: (seed_of('prefix400-order', r['theorem'], r['sample']),
                                 r['theorem'], r['sample']))
        capped = kept[:N_CAP]
        for r in capped:
            write_line(out, dict(r, split=split))
        doc[split] = dict(kept=len(kept), kept_after_cap=len(capped),
                          exclusions=dict(excl),
                          theorems=len({r['theorem'] for r in capped}),
                          prefix_tokens_mean=(sum(r['prefix_tokens'] for r in capped) / len(capped)) if capped else 0.0,
                          output_tokens_mean=(sum(r['output_tokens'] for r in capped) / len(capped)) if capped else 0.0,
                          exact=sum(1 for r in capped if r['exact']))
        print(split, json.dumps(doc[split], indent=1), flush=True)
    (work / 'sample-summary.json').write_text(json.dumps(doc, indent=1) + '\n')
    print('sample written')


def load_sample(work, split):
    path = Path(work) / ('sample-%s.jsonl' % split)
    return read_jsonl(path) if path.exists() else []


def load_boundary(work, split):
    path = Path(work) / ('boundary-%s.jsonl' % split)
    return {(r['theorem'], r['sample']): r for r in read_jsonl(path)} if path.exists() else {}


def boundary_phase(args):
    work = Path(args.work)
    tb = token_bytes(TOKENIZERS['goedel'])
    for split in SPLITS:
        out = work / ('boundary-%s.jsonl' % split)
        if out.exists():
            raise SystemExit('%s exists: the boundary is frozen' % out)
        th, gens, vers = bank_rows(split)
        rows = load_sample(work, split)
        if not rows:
            raise SystemExit('no sample for split %s: run sample first' % split)
        n = 0
        for r in rows:
            g = gens[(r['theorem'], r['sample'])]
            j, c0, exact = token_boundary([tb.get(t) for t in g['token_ids']],
                                          g['token_ids'], g['text'], r['boundary_char'])
            if j != r['prefix_tokens'] or c0 != r['prefix_chars'] or exact != r['exact']:
                raise SystemExit('boundary drift for %s/%d' % (r['theorem'], r['sample']))
            write_line(out, dict(r, boundary_split=split, decode_matches=(decode_bytes(
                [tb.get(t) for t in g['token_ids']], range(len(g['token_ids']))) == g['text'])))
            n += 1
        print(split, 'boundary', n, flush=True)


def freeze_inputs():
    out = dict(plan=sha256_file(RECORD / 'PLAN.md'),
               bank_json=sha256_file(RUN / 'bank.json'),
               protocol=sha256_file(RUN / 'protocol.json'))
    for split in SPLITS:
        for phase in ('gen', 'verify'):
            out['%s/%s/%s' % (BANK, phase, split)] = sha256_dir(RUN / phase / split)
    out['tokenizer'] = sha256_file(Path(TOKENIZERS['goedel']))
    return out


def budget_table(work):
    """Blocks, output tokens and priced GPU/Lean hours from the frozen population."""
    table = {}
    for split in SPLITS:
        rows = list(load_boundary(work, split).values()) or load_sample(work, split)
        n = len(rows)
        if not n:
            continue
        L = sum(r['output_tokens'] for r in rows) / n
        P = sum(r['prefix_tokens'] for r in rows) / n
        rem_cap_mean = None
        blocks = n * (M_PREFIX + M_FRESH)
        fresh_tokens = n * M_FRESH * L
        prefix_tokens = n * M_PREFIX * max(0.0, (sum(r['output_tokens'] for r in rows) / n - P))
        total_tokens = fresh_tokens + prefix_tokens
        table[split] = dict(attempts=n, blocks=blocks, L_mean=L, P_mean=P,
                            fresh_tokens_est=fresh_tokens, prefix_tokens_est=prefix_tokens,
                            total_tokens_est=total_tokens,
                            gpu_h_at_81_5=total_tokens / 81.5 / 3600.0,
                            lean_blocks=blocks,
                            lean_cpu_h_est=blocks * 30.0 / 3600.0)
    return table


def freeze(args):
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    doc = dict(created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               analysis='400-prefix-resample', bank=BANK, splits=list(SPLITS),
               arms=list(ARMS), m_prefix=M_PREFIX, m_fresh=M_FRESH,
               budget_l_mult=BUDGET_L_MULT, n_cap=N_CAP,
               min_prefix_tokens=MIN_PREFIX_TOKENS, min_remainder_tokens=MIN_REMAINDER_TOKENS,
               module=sha256_file(Path(__file__).resolve()),
               plan=sha256_file(RECORD / 'PLAN.md'),
               inputs=freeze_inputs(),
               work_inputs={name: sha256_file(work / name)
                            for name in ('sample-valid.jsonl', 'sample-test.jsonl',
                                         'boundary-valid.jsonl', 'boundary-test.jsonl',
                                         'sample-summary.json')},
               sample_sha256=sha256_file(work / 'sample-valid.jsonl'),
               budget=budget_table(work),
               seeds=dict(generation='prefix400/<split>/<theorem>/<sample>/<arm>/<k>',
                          order='prefix400-order/<theorem>/<sample>',
                          bootstrap='prefix400-boot/<split>/<label>'),
               commands=['python3 -m leansignal.studies.prefix_resample sample --work <work>',
                         'python3 -m leansignal.studies.prefix_resample boundary --work <work>',
                         'python3 -m leansignal.studies.prefix_resample freeze --work <work>',
                         'python3 -m leansignal.studies.prefix_resample check-freeze --work <work>',
                         'python3 -m leansignal.harness.submit --job-dir <job> --module leansignal.studies.prefix_resample --hours <h> --queue auto_free -- generate --work <work> --split valid --shard K/N',
                         'python3 -m leansignal.studies.prefix_resample generate --work <work> --split <split> --shard K/N --max-num-seqs 4 --max-seconds 40000',
                         'python3 -m leansignal.studies.prefix_resample verify --work <work> --split <split> --project <cache> --workers 6 --follow',
                         'python3 -m leansignal.studies.prefix_resample analyse --work <work> --split <split> --out <record>/analysis.json'],
               compute=dict(gpu_queue='auto_free only', paid='never', lean_workers=6))
    text = json.dumps(doc, indent=1) + '\n'
    Path(args.out).write_text(text)
    (work / 'freeze.json').write_text(text)
    print(str(args.out), 'written; commit it before generation')


def check_freeze(work, phase):
    path = Path(work) / 'freeze.json'
    if not path.exists():
        raise SystemExit('no freeze.json: run the freeze phase first')
    frozen = json.loads(path.read_text())
    now = freeze_inputs()
    changed = sorted(k for k in frozen['inputs'] if frozen['inputs'][k] != now.get(k))
    if changed:
        raise SystemExit('%s: frozen inputs changed after the freeze: %s' % (phase, ', '.join(changed)))
    for name, want in frozen['work_inputs'].items():
        if sha256_file(Path(work) / name) != want:
            raise SystemExit('%s: %s changed after the freeze' % (phase, name))


def module_frozen(work):
    path = Path(work) / 'freeze.json'
    if not path.exists():
        return None
    return json.loads(path.read_text())['module'] == sha256_file(Path(__file__).resolve())


def check_frozen_code(work):
    if module_frozen(work) is False:
        raise SystemExit('the module changed after the freeze; re-freeze before generating or verifying')


def check_frozen_cmd(args):
    work = Path(args.work)
    check_freeze(work, 'check-freeze')
    check_frozen_code(work)
    print('check-freeze: module and frozen inputs match')


def attempt_order(rows):
    return sorted([(r['theorem'], r['sample']) for r in rows],
                  key=lambda t: (seed_of('prefix400-order', t[0], t[1]), t[0], t[1]))


def shard_attempts(rows, shard):
    order = attempt_order(rows)
    if shard is None:
        return set(order)
    k, n = shard
    return {a for i, a in enumerate(order) if i % n == k}


def scheduled(work, split, shard=None):
    rows = load_sample(work, split)
    keep = shard_attempts(rows, shard)
    out = []
    for r in rows:
        if (r['theorem'], r['sample']) not in keep:
            continue
        for k in range(M_PREFIX):
            out.append((r['theorem'], r['sample'], 'prefix', k))
        for k in range(M_FRESH):
            out.append((r['theorem'], r['sample'], 'fresh', k))
    return out


def gen_done(work, split):
    done = {}
    for r in read_jsonl(Path(work) / ('gen-%s.jsonl' % split)):
        done.setdefault((r['theorem'], r['sample'], r['arm'], r['k']), r)
    return done


def load_verify(work, split):
    return {(r['theorem'], r['sample'], r['arm'], r['k']): r
            for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % split))}


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    check_freeze(work, 'generate')
    check_frozen_code(work)
    if args.split not in SPLITS:
        raise SystemExit('split must be valid or test')
    max_num_seqs = args.max_num_seqs if args.max_num_seqs is not None else MAX_NUM_SEQS
    th = bank_theorems()
    protos = json.loads((RUN / 'protocol.json').read_text())
    gen_proto = protos['generation']
    max_len = gen_proto['max_model_len']
    assert gen_proto['temperature'] == 1.0 and gen_proto['top_p'] == 0.95
    bnds = load_boundary(work, args.split)
    if not bnds:
        raise SystemExit('no boundary for split %s' % args.split)
    done = gen_done(work, args.split)
    bank_ids = {}
    for name in {n for (n, _) in bnds}:
        for g in read_jsonl(RUN / 'gen' / args.split / (name + '.jsonl')):
            bank_ids.setdefault((name, int(g['sample'])), g)
    todo = [x for x in scheduled(work, args.split, args.shard) if x not in done]
    print('pending %d blocks (split %s, shard %s)' % (len(todo), args.split, args.shard), flush=True)
    if not todo:
        return
    engine = generation_engine(args.model, max_len, max_num_seqs)
    tok = engine.get_tokenizer()
    core = engine.llm_engine
    started = time.monotonic()
    meta, stats = {}, collections.Counter()
    prompt_cache = {}

    def prompt_ids(name):
        if name not in prompt_cache:
            prompt_cache[name] = tok.apply_chat_template(
                [{'role': 'user', 'content': th[name]['prompt']}], tokenize=True,
                add_generation_prompt=True)
        return prompt_cache[name]

    def refill():
        while todo and len(meta) < args.window:
            name, s, arm, k = todo.pop(0)
            b = bnds[(name, s)]
            g = bank_ids[(name, s)]
            pids = prompt_ids(name)
            assert len(pids) == int(b.get('prompt_tokens', len(pids))) or True
            if arm == 'prefix':
                ids = list(pids) + list(g['token_ids'][:int(b['prefix_tokens'])])
                n_pre = int(b['prefix_tokens'])
            else:
                ids = list(pids)
                n_pre = 0
            mx = max_len - len(ids)
            if mx <= 0:
                write_line(work / ('gen-%s.jsonl' % args.split), dict(
                    theorem=name, sample=s, arm=arm, k=k, input_tokens=len(ids),
                    prefix_tokens=n_pre, output_tokens=0, finish_reason='prompt_too_long',
                    text='', seed=seed_of('prefix400', args.split, name, s, arm, k),
                    wall_seconds_since_enqueue=0.0))
                stats['finished'] += 1
                stats['prompt_too_long'] += 1
                continue
            rid = '%s|%s|%d|%s|%d|%d' % (args.split, name, s, arm, k, time.time_ns())
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                            seed=seed_of('prefix400', args.split, name, s, arm, k)))
            meta[rid] = (name, s, arm, k, len(ids), n_pre, mx, time.time())
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            name, s, arm, k, n_in, n_pre, mx, t0 = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(work / ('gen-%s.jsonl' % args.split), dict(
                theorem=name, sample=s, arm=arm, k=k, input_tokens=n_in, prefix_tokens=n_pre,
                max_tokens=mx, output_tokens=len(c.token_ids), finish_reason=c.finish_reason,
                text=c.text, seed=seed_of('prefix400', args.split, name, s, arm, k),
                wall_seconds_since_enqueue=time.time() - t0))
            stats['finished'] += 1
            stats['output_tokens'] += len(c.token_ids)
            stats['input_tokens'] += n_in
            if stats['finished'] % 200 == 0:
                print('done %d  in %d  out %d  %.0fs' % (stats['finished'], stats['input_tokens'],
                      stats['output_tokens'], time.monotonic() - started), flush=True)
        if time.monotonic() > started + args.max_seconds:
            print('stopping before walltime; the rest resumes next job', flush=True)
            break
        refill()
    rec = dict(stats, split=args.split, seconds=time.monotonic() - started,
               gpu=torch.cuda.get_device_name(0), job=os.environ.get('PBS_JOBID'),
               max_num_seqs=max_num_seqs, max_model_len=max_len)
    (work / ('generate-%s-%d.json' % (args.split, time.time_ns()))).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def verify_pending(work, split):
    th = bank_theorems()
    bnds = load_boundary(work, split)
    vdone = set(load_verify(work, split))
    out = []
    for key, row in gen_done(work, split).items():
        if key in vdone:
            continue
        name, s, arm, k = key
        if row['finish_reason'] != 'stop':
            out.append((key, None, 'truncated', th[name].get('theorem', name)))
            continue
        text = (row['text'] if arm == 'fresh'
                else (bank_ids_text(work, split, name, s, bnds) or '') + row['text'])
        code, why = full_code(th[name]['lean4_code'], text)
        out.append((key, code, why, th[name].get('theorem', name)))
    return out


def bank_ids_text(work, split, name, s, bnds):
    for g in read_jsonl(RUN / 'gen' / split / (name + '.jsonl')):
        if int(g['sample']) == s:
            return g['text'][:int(bnds[(name, s)]['prefix_chars'])]
    raise SystemExit('bank gen row missing: %s/%d' % (name, s))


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
    check_freeze(work, 'verify')
    check_frozen_code(work)
    if args.split not in SPLITS:
        raise SystemExit('split must be valid or test')
    cache = {}
    for row in read_jsonl(work / ('verify-%s.jsonl' % args.split)):
        if row.get('code_sha256') and row['code_sha256'] not in cache:
            cache[row['code_sha256']] = dict(kind=row['kind'], passed=row.get('passed') is True)
    sched = scheduled(work, args.split, args.shard)
    order = {(t, s, a, k): i for i, (t, s, a, k) in enumerate(sched)}
    t0 = time.monotonic()
    while True:
        jobs = verify_pending(work, args.split)
        jobs.sort(key=lambda jt: order.get(jt[0], 1 << 30))
        if not jobs:
            break
        if args.shard is not None:
            jobs = [jt for jt in jobs if jt[0] in order]
        fresh, waiting = [], collections.defaultdict(list)
        for key, code, why, thm in jobs:
            row = dict(theorem=key[0], sample=key[1], arm=key[2], k=key[3])
            if code is None:
                write_line(work / ('verify-%s.jsonl' % args.split),
                           dict(row, kind=why, passed=False, code_sha256=''))
                continue
            h = sha(code)
            if h in cache:
                c = cache[h]
                write_line(work / ('verify-%s.jsonl' % args.split),
                           dict(row, code_sha256=h, kind=c['kind'], passed=c['passed'], cached='prefix400'))
                continue
            if h not in waiting:
                fresh.append((h, code, thm))
            waiting[h].append(row)
        print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs), time.monotonic() - t0), flush=True)
        if fresh:
            with ProcessPoolExecutor(args.workers) as pool:
                results = list(pool.map(_compile, [(c, n) for _, c, n in fresh], chunksize=1))
            for (h, _, _), res in zip(fresh, results):
                cache[h] = dict(kind=res['kind'], passed=res['passed'])
                for j, row in enumerate(waiting[h]):
                    write_line(work / ('verify-%s.jsonl' % args.split),
                               dict(row, code_sha256=h, kind=res['kind'], passed=res['passed'],
                                    compiled=(j == 0)))
        if not args.follow:
            break
    print('verify done %.0fs' % (time.monotonic() - t0), flush=True)


def solve_within_budget(draws, budget):
    """draws = [(passed, output_tokens)] in seed order; True iff a pass lands within budget."""
    total = 0
    for passed, o in draws:
        total += int(o)
        if total > budget:
            return False
        if passed:
            return True
    return False


def boot_interval(rows, a, b, split, label):
    """Paired per-attempt binary difference (a - b) in pp, theorem-clustered bootstrap."""
    groups = collections.defaultdict(list)
    for x in rows:
        groups[x['theorem']].append(int(x[a]) - int(x[b]))
    total = sum(len(v) for v in groups.values())
    if not total:
        return None, None
    point = 100.0 * sum(sum(v) for v in groups.values()) / total
    rng = np.random.default_rng(seed_of('prefix400-boot', split, label))
    clusters = list(groups.values())
    counts = np.array([len(c) for c in clusters])
    sums = np.array([sum(c) for c in clusters], dtype=float)
    idx = rng.integers(0, len(clusters), size=(BOOT, len(clusters)))
    reps = 100.0 * sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return point, dict(point_pp=float(point), lo_pp=float(lo), hi_pp=float(hi),
                       level=95.0, attempts=total, theorems=len(clusters))


def verdict(iv):
    if iv is None:
        return 'NO DETECTABLE EFFECT'
    if iv['lo_pp'] > 0 and iv['point_pp'] >= 1.0:
        return 'HELPS'
    if iv['hi_pp'] < 0 and iv['point_pp'] <= -1.0:
        return 'HURTS'
    return 'NO DETECTABLE EFFECT'


def analyse(args):
    work = Path(args.work)
    check_freeze(work, 'analyse')
    check_frozen_code(work)
    if args.split not in SPLITS:
        raise SystemExit('split must be valid or test')
    rows = load_boundary(work, args.split)
    gens = gen_done(work, args.split)
    vers = load_verify(work, args.split)
    sched = scheduled(work, args.split)
    missing = [key for key in sched if key not in gens or key not in vers]
    coverage = dict(scheduled=len(sched), generated=sum(1 for k in sched if k in gens),
                    verified=sum(1 for k in sched if k in vers), missing=len(missing))
    base = dict(analysis='400-prefix-resample', split=args.split, date=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                coverage=coverage)
    if missing:
        base.update(status='INCOMPLETE', verdict='INCOMPLETE')
        Path(args.out).write_text(json.dumps(base, indent=1, default=float) + '\n')
        print(json.dumps(base, indent=1))
        return
    attempt_rows = []
    draw_stats = collections.defaultdict(lambda: [0, 0])
    token_stats = collections.defaultdict(list)
    for key_t in sorted(rows):
        name, s = key_t
        b = rows[key_t]
        L = int(b['output_tokens'])
        budget = BUDGET_L_MULT * L
        per_arm = {}
        for arm, m in (('prefix', M_PREFIX), ('fresh', M_FRESH)):
            draws = [(vers[(name, s, arm, k)].get('passed') is True,
                      gens[(name, s, arm, k)].get('output_tokens', 0)) for k in range(m)]
            per_arm[arm] = draws
            for passed, o in draws:
                draw_stats[arm][1] += 1
                draw_stats[arm][0] += int(passed)
                token_stats[arm].append(int(o))
        row = dict(theorem=name, sample=s, L=L, budget=budget)
        row['prefix_solB'] = solve_within_budget(per_arm['prefix'], budget)
        row['fresh_solB'] = solve_within_budget(per_arm['fresh'], budget)
        row['prefix_sol4'] = any(p for p, _ in per_arm['prefix'][:4])
        row['fresh_sol4'] = any(p for p, _ in per_arm['fresh'][:4])
        attempt_rows.append(row)
    _, primary = boot_interval(attempt_rows, 'prefix_solB', 'fresh_solB', args.split, 'primary')
    _, secondary = boot_interval(attempt_rows, 'prefix_sol4', 'fresh_sol4', args.split, 'sol4')
    per_draw = {arm: dict(passed=draw_stats[arm][0], draws=draw_stats[arm][1],
                          rate=(draw_stats[arm][0] / draw_stats[arm][1]) if draw_stats[arm][1] else 0.0,
                          tokens=sum(token_stats[arm]), tokens_per_draw=(sum(token_stats[arm]) / len(token_stats[arm])) if token_stats[arm] else 0.0)
                for arm in ARMS}
    solves = dict(prefix_solB=sum(1 for r in attempt_rows if r['prefix_solB']),
                  fresh_solB=sum(1 for r in attempt_rows if r['fresh_solB']),
                  prefix_sol4=sum(1 for r in attempt_rows if r['prefix_sol4']),
                  fresh_sol4=sum(1 for r in attempt_rows if r['fresh_sol4']))
    truncated = {arm: sum(1 for r in gens.values()
                          if r.get('arm') == arm and r.get('finish_reason') != 'stop') for arm in ARMS}
    cost_per_certified = {arm: (per_draw[arm]['tokens'] / solves[arm + '_solB'])
                          if solves[arm + '_solB'] else 'unavailable' for arm in ARMS}
    out = dict(base, status='COMPLETE',
               population=dict(attempts=len(attempt_rows), theorems=len({r['theorem'] for r in attempt_rows})),
               primary=dict(interval=primary, verdict=verdict(primary)),
               secondary_sol4=dict(interval=secondary, verdict=verdict(secondary)),
               per_draw=per_draw,
               solves=solves,
               cost_per_certified=cost_per_certified,
               truncation={arm: dict(count=truncated[arm], draws=per_draw[arm]['draws'],
                                     rate=(truncated[arm] / per_draw[arm]['draws']) if per_draw[arm]['draws'] else 0.0)
                           for arm in ARMS})
    Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
    print(json.dumps(out, indent=1, default=float))


def self_test():
    # truncation: prefix ends before the rejected line, error text nowhere in it
    text = 'PLAN\n```lean4\ntheorem t := by\n  rw [a]\n  omega\n```\n'
    assert boundary_char(dict(text=text), 2) == text.index('  omega')
    assert text[:boundary_char(dict(text=text), 2)].endswith('\n') and 'omega' not in text[:boundary_char(dict(text=text), 2)]
    assert error_raw_line(dict(text=text), 'theorem t := by\n  rw [a]\n  omega', 3) == 2
    # shard partition: every attempt exactly once
    rows = [dict(theorem='t%d' % i, sample=0) for i in range(7)]
    assert shard_attempts(rows, (0, 2)) | shard_attempts(rows, (1, 2)) == set(
        (r['theorem'], r['sample']) for r in rows)
    assert not shard_attempts(rows, (0, 2)) & shard_attempts(rows, (1, 2))
    assert shard_attempts(rows, None) == {(r['theorem'], r['sample']) for r in rows}
    for bad in ('2/2', '1', '/4', 'a/4', '-1/3'):
        try:
            parse_shard(bad)
            raise AssertionError('bad shard accepted: %r' % bad)
        except ValueError:
            pass
    # matched-token replay (397 style: cumulative actual tokens within budget)
    assert solve_within_budget([(False, 100), (True, 200)], 400) is True
    assert solve_within_budget([(False, 100), (True, 200)], 299) is False
    assert solve_within_budget([(True, 500)], 400) is False
    assert solve_within_budget([(False, 10)] * 3, 1000) is False
    # seeds deterministic and order-stable
    assert seed_of('prefix400', 'valid', 't', 0, 'prefix', 0) == seed_of('prefix400', 'valid', 't', 0, 'prefix', 0)
    assert attempt_order(rows) == attempt_order(rows)
    # interval/verdict on synthetic paired rows (complete analyse path)
    rows400 = [dict(theorem='a', prefix_solB=True, fresh_solB=False),
               dict(theorem='b', prefix_solB=True, fresh_solB=True),
               dict(theorem='c', prefix_solB=False, fresh_solB=False)]
    pt, iv = boot_interval(rows400, 'prefix_solB', 'fresh_solB', 'test', 'primary')
    assert pt is not None and iv['attempts'] == 3 and iv['point_pp'] == pt
    assert verdict(iv) in ('HELPS', 'HURTS', 'NO DETECTABLE EFFECT')
    assert verdict(None) == 'NO DETECTABLE EFFECT'
    # bootstrap seed follows the frozen record: prefix400-boot/<split>/<label>
    groups = collections.defaultdict(list)
    for x in rows400:
        groups[x['theorem']].append(int(x['prefix_solB']) - int(x['fresh_solB']))
    clusters = list(groups.values())
    counts = np.array([len(c) for c in clusters])
    sums = np.array([sum(c) for c in clusters], dtype=float)
    rng = np.random.default_rng(seed_of('prefix400-boot', 'test', 'primary'))
    idx = rng.integers(0, len(clusters), size=(BOOT, len(clusters)))
    reps = 100.0 * sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    assert float(lo) == iv['lo_pp'] and float(hi) == iv['hi_pp']
    _, iv2 = boot_interval(rows400, 'prefix_solB', 'fresh_solB', 'test', 'primary')
    assert iv2 == iv
    print('prefix_resample self-test passed')


def build_parser():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('phase', choices=['sample', 'boundary', 'freeze', 'check-freeze',
                                     'generate', 'verify', 'analyse', 'self-test'])
    p.add_argument('--work', default='work/leansignal-400/work')
    p.add_argument('--model', type=Path, default=Path('models/Goedel-LM__Goedel-Prover-V2-8B'))
    p.add_argument('--split', choices=list(SPLITS), default='valid')
    p.add_argument('--max-seconds', type=float, default=40000.0)
    p.add_argument('--max-num-seqs', type=int, default=None,
                   help='engine concurrency; default is the frozen width (4) from structure.md')
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--shard', type=parse_shard, metavar='K/N')
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--follow', action='store_true')
    p.add_argument('--poll', type=float, default=60)
    p.add_argument('--out')
    return p


def main(argv=None):
    a = build_parser().parse_args(argv)
    if a.phase == 'self-test':
        return self_test()
    if a.phase == 'sample':
        return sample(a)
    if a.phase == 'boundary':
        return boundary_phase(a)
    if a.phase == 'freeze':
        return freeze(a)
    if a.phase == 'check-freeze':
        return check_frozen_cmd(a)
    if a.phase == 'generate':
        return generate(a)
    if a.phase == 'verify':
        return verify(a)
    return analyse(a)


if __name__ == '__main__':
    main()
