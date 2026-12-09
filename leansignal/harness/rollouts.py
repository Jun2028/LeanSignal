#!/usr/bin/env python3
"""Study 002 rollout bank: whole-proof samples from one prover, Lean-checked.

Phases:
  bank      (CPU) freeze the miniF2F statement bank and prompts
  hard-bank (CPU) freeze a harder bank (MathOlympiadBench, ProofNet#), keeping statements that compile;
            --audit keep also keeps ProofNet# rows the external audit labels unprovable, and
            --audit unprovable keeps only those (a study's false-statement bank, never a hard bank)
  generate  (GPU) sample proofs with vLLM, streaming each finished sample to disk; jobs may share a
            split (--shard K/N, --descending) and never write a (theorem, sample) twice
  verify    (CPU) check every sample with Lean 4.9/Mathlib, in parallel
  summary   (CPU) per-theorem outcome table (refuses sealed splits unless --unseal)

Prompt, decoding and statement handling follow the official Goedel-Prover-V2
pipeline (Goedel-LM/Goedel-Prover-V2 @ 2e9036e, src/inference.py and src/utils.py).
"""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
try:
    import resource
except ImportError:
    resource = None
import tempfile
import time

from leansignal.harness.lean import CPU_KILLED, LEAN, lean_path, run_lean

HEADER = 'import Mathlib\nimport Aesop\n\nset_option maxHeartbeats 0\n\nopen BigOperators Real Nat Topology Rat\n\n'
GOEDEL_PROMPT = ("Complete the following Lean 4 code:\n\n```lean4\n{statement}```\n\n"
    "Before producing the Lean 4 code to formally prove the given theorem, provide a detailed proof plan "
    "outlining the main proof steps and strategies.\nThe plan should highlight key ideas, intermediate "
    "lemmas, and proof structures that will guide the construction of the final formal proof.")
ALLOWED_AXIOMS = {'propext', 'Classical.choice', 'Quot.sound'}


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def write_new(path, data):
    with open(path, 'x') as f:
        json.dump(data, f, indent=1)
        f.write('\n')


def read_jsonl(path):
    """Rows of a JSONL file; a torn final line from an interrupted writer is ignored."""
    rows = []
    if not path.exists():
        return rows
    opener = gzip.open if path.suffix == '.gz' else open
    with opener(path, 'rt') as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                break
    return rows


# --- Official Goedel-Prover-V2 statement handling (src/utils.py @ 2e9036e), copied verbatim in logic.
def remove_comments(text):
    text = re.sub(r'/-.*?-/', '', text, flags=re.DOTALL)
    return '\n'.join(line.split('--', 1)[0] for line in text.split('\n')).strip()


def return_theorem_to_prove(text):
    match = re.search(r'((?:theorem).*?:=\s*by\s*sorry)', text, re.DOTALL)
    return match.span() if match else None


def return_theorem_to_replace(text):
    match = re.search(r'((?:^|\s)theorem\s+.*?:=\s*by)', text, re.DOTALL)
    return match.span() if match else None


def extract_code(output):
    for pattern in (r'```lean4\n(.*?)\n```', r'```lean4\n(.*?)```', r'```lean\n(.*?)```'):
        matches = re.findall(pattern, output, re.DOTALL)
        if matches:
            return HEADER + matches[-1]
    return None


def full_code(lean4_code, output):
    """Return (code, None) with the original statement restored, or (None, reason)."""
    proof = extract_code(output)
    if proof is None:
        return None, 'no_code_block'
    if 'apply?' in proof or 'exact?' in proof:
        return None, 'search_tactic'
    # inference.py first rewrites lean4_code as split(':= by')[0] + ':= by sorry'.
    statement = remove_comments(lean4_code.split(':= by')[0] + ':= by sorry')
    span = return_theorem_to_prove(statement)
    proof = remove_comments(proof)
    target = return_theorem_to_replace(proof)
    if span is None or target is None:
        return None, 'no_theorem'
    return statement[:span[1]].replace('sorry', '') + proof[target[1]:], None
# ---


def axioms_ok(stdout, name):
    reports = re.findall(r"'" + re.escape(name) + r"' depends on axioms: \[([^\]]*)\]", stdout)
    if len(reports) == 1:
        return {x.strip() for x in reports[0].split(',') if x.strip()} <= ALLOWED_AXIOMS
    return stdout.count("'" + name + "' does not depend on any axioms") == 1


def bank(args):
    import tarfile
    rows = []
    with tarfile.open(args.lean_archive) as tf:
        valid = tf.extractfile('data/valid.jsonl').read()
    for line in valid.decode().splitlines():
        r = json.loads(line)
        rows.append(dict(name=r['name'], split='valid',
                         lean4_code=r['header'] + r['informal_prefix'] + r['formal_statement']))
    test_bytes = args.test_jsonl.read_bytes()
    for line in test_bytes.decode().splitlines():
        r = json.loads(line)
        rows.append(dict(name=r['name'], split='test', lean4_code=r['lean4_code']))
    names = [r['name'] for r in rows]
    if len(set(names)) != len(names) or len(rows) != 488:
        raise ValueError('Expected 488 uniquely named miniF2F statements')
    for r in rows:
        if not r['lean4_code'].startswith(HEADER):
            raise ValueError('Unexpected header: ' + r['name'])
        if re.search(r'theorem\s+' + re.escape(r['name']) + r'\b', r['lean4_code']) is None:
            raise ValueError('Theorem name not found: ' + r['name'])
        statement = r['lean4_code'].split(':= by')[0] + ':= by sorry'
        r['prompt'] = GOEDEL_PROMPT.format(statement=statement)
        r['statement_sha256'] = sha(r['lean4_code'])
    args.run.mkdir(parents=True, exist_ok=True)
    write_new(args.run / 'bank.json', dict(
        sources=dict(valid=dict(archive=str(args.lean_archive), member='data/valid.jsonl', sha256=sha(valid)),
                     test=dict(file=str(args.test_jsonl), sha256=sha(test_bytes),
                               origin='Goedel-LM/Goedel-Prover-V2@2e9036e dataset/minif2f.jsonl')),
        theorems=rows))
    print('Bank: %d valid, %d test' % tuple(sum(r['split'] == s for r in rows) for s in ('valid', 'test')))


def hash_split(key):
    """Deterministic half split that uses only the identifier, never an outcome."""
    return 'valid' if int(sha('hard-bank-split/' + key)[:8], 16) % 2 == 0 else 'test'


def check_statement(job):
    """Compile the exact statement the verifier restores, closed by sorry; job = (code, name, lean, lean_path).

    Lean runs through check_one, so it waits for a host-wide slot (lean_slots.py)."""
    code, name, lean, lean_path = job
    res = check_one((code, name, lean, lean_path, 300))
    out = res.get('messages', '')
    res['passed'] = (res['kind'] != 'timeout' and res['returncode'] == 0
                     and out.count("declaration uses 'sorry'") == 1
                     and re.search(r"'" + re.escape(name) + r"' depends on axioms: \[[^\]]*sorryAx", out) is not None)
    return res


def hard_bank(args):
    """MathOlympiadBench (hash-split halves) and ProofNet# (its own valid/test), Lean-checked with sorry.

    'valid' rows are development and 'test' rows are sealed, as in the miniF2F bank. Rows whose
    statement the official pipeline cannot restore, or that fail the pinned toolchain check (exit 0,
    one sorry warning, sorryAx under the bare theorem name the verifier's axiom check uses), are
    dropped and listed. No model outcome, upstream 'solved' flag or reference proof is read for
    selection; ProofNet# rows the external audit labels unprovable are dropped unless --audit says
    otherwise.
    """
    from concurrent.futures import ProcessPoolExecutor
    rows, dropped, sources = [], [], {}
    if args.audit != 'unprovable':
        mob = args.mobench.read_bytes()
        sources['mobench'] = dict(file=str(args.mobench), sha256=sha(mob),
                                  origin='Goedel-LM/Goedel-Prover-V2@2e9036e dataset/MOBench.jsonl')
        for line in mob.decode().splitlines():
            r = json.loads(line)
            rows.append(dict(name=r['name'], family='mobench', split=hash_split(r['name']),
                             theorem=re.search(r'theorem\s+(\S+)', remove_comments(r['lean4_code'])).group(1),
                             lean4_code=r['lean4_code']))
    audit_index = {json.loads(l)['index']: json.loads(l)['name'] for l in args.proofnet_audit_index.read_text().splitlines()}
    unprovable, audited = set(), set()
    for line in args.proofnet_audit.read_text().splitlines():
        a = json.loads(line)
        key = audit_index[int(a['stem'].split('-')[1])].replace('-', '_')
        audited.add(key)
        if a['q3_provability'] == 'false':
            unprovable.add(key)
    for split, path in (('valid', args.proofnet_valid), ('test', args.proofnet_test)):
        data = path.read_bytes()
        sources['proofnet_' + split] = dict(file=str(path), sha256=sha(data),
            origin='PAug/ProofNetSharp@a8da405 data/%s-00000-of-00001.parquet, rows as JSONL' % split)
        for line in data.decode().splitlines():
            r = json.loads(line)
            key = r['id'].replace('|', '_').replace('-', '_')
            name = 'proofnet_' + key
            if key in unprovable and args.audit == 'drop':
                dropped.append(dict(name=name, reason='audit_unprovable'))
                continue
            if key not in unprovable and args.audit == 'unprovable':
                continue
            header = r['lean4_src_header'].replace('import Mathlib\n', 'import Mathlib\n\nset_option maxHeartbeats 0\n', 1)
            statement = re.sub(r'theorem\s+\S+', 'theorem ' + name, r['lean4_formalization'].rstrip(), count=1)
            if not statement.endswith(':='):
                raise ValueError('Unexpected ProofNet# statement end: ' + name)
            rows.append(dict(name=name, family='proofnet', split=split, theorem=name, audited=key in audited,
                             lean4_code=header + '/-- ' + r['nl_statement'].strip() + ' -/\n' + statement + ' by\n'))
    sources['proofnet_audit'] = dict(file=str(args.proofnet_audit), sha256=sha(args.proofnet_audit.read_bytes()),
        origin='marcusm117/ProofNet-Verified@1604143 error_taxonomy/proofnet#/results.jsonl')
    sources['proofnet_audit_index'] = dict(file=str(args.proofnet_audit_index),
        sha256=sha(args.proofnet_audit_index.read_bytes()),
        origin='marcusm117/ProofNet-Verified@1604143 data/proofnet-verified.jsonl (index to name only)')
    names = [r['name'] for r in rows]
    if len(set(names)) != len(names) or any(not re.fullmatch(r'[\w.]+', n) for n in names):
        raise ValueError('Bank names must be unique and filename-safe')
    jobs = []
    for r in rows:
        statement = remove_comments(r['lean4_code'].split(':= by')[0] + ':= by sorry')
        span = return_theorem_to_prove(statement)
        if span is None or span[1] != len(statement) or \
                re.search(r'theorem\s+' + re.escape(r['theorem']) + r'\b', statement[span[0]:]) is None:
            r['drop'] = 'statement_not_restorable'
        jobs.append((statement, r['theorem'], str(args.lean), lean_path(args.project)))
    started = time.monotonic()
    args.run.mkdir(parents=True, exist_ok=True)
    cache_path = args.run / 'statement-check.jsonl'
    cache = {(c['code_sha256'], c['name']): c for c in read_jsonl(cache_path)}
    todo = [(r, j) for r, j in zip(rows, jobs) if 'drop' not in r]
    pending = list({(sha(j[0]), j[1]): j for _, j in todo if (sha(j[0]), j[1]) not in cache}.values())
    print('Statements to compile: %d (cached %d)' % (len(pending), len(todo) - len(pending)), flush=True)
    with ProcessPoolExecutor(args.workers) as pool, open(cache_path, 'a') as out:
        for i, (j, res) in enumerate(zip(pending, pool.map(check_statement, pending, chunksize=1)), 1):
            c = dict(code_sha256=sha(j[0]), name=j[1], passed=res['passed'], kind=res['kind'],
                     wall_seconds=round(res['wall_seconds'], 2), cpu_seconds=round(res['cpu_seconds'], 2),
                     messages=res.get('messages', '')[-1500:])
            out.write(json.dumps(c) + '\n')
            out.flush()
            cache[(c['code_sha256'], c['name'])] = c
            if i % 50 == 0:
                print('compiled %d/%d  %.0fs' % (i, len(pending), time.monotonic() - started), flush=True)
    for r, j in todo:
        c = cache[(sha(j[0]), j[1])]
        r['check'] = dict(kind='compiled_with_sorry' if c['passed'] else c['kind'],
                          wall_seconds=c['wall_seconds'], cpu_seconds=c['cpu_seconds'])
        if not c['passed']:
            r['drop'] = 'statement_check_failed'
            r['check']['messages'] = c['messages']
    kept = []
    for r in rows:
        if 'drop' in r:
            dropped.append(dict(name=r['name'], family=r['family'], reason=r['drop'], **({'check': r['check']} if 'check' in r else {})))
            continue
        r.pop('check')
        statement = r['lean4_code'].split(':= by')[0] + ':= by sorry'
        r['prompt'] = GOEDEL_PROMPT.format(statement=statement)
        r['statement_sha256'] = sha(r['lean4_code'])
        kept.append(r)
    bank = dict(sources=sources, theorems=kept, dropped=dropped,
        split_rule="MathOlympiadBench: sha256('hard-bank-split/'+name) even -> valid (development), odd -> test "
                   "(sealed). ProofNet#: its own valid (development) and test (sealed) splits.")
    if args.audit != 'drop':                  # absent by default, so the frozen 009 bank's bytes reproduce
        bank['audit_mode'] = args.audit
    write_new(args.run / 'bank.json', bank)
    children_cpu = (
        (lambda r: r.ru_utime + r.ru_stime)(resource.getrusage(resource.RUSAGE_CHILDREN))
        if resource is not None else None
    )
    write_new(args.run / ('statement-check-%d.json' % time.time_ns()), dict(
        statements=len(todo), wall_seconds=time.monotonic() - started, children_cpu_seconds=children_cpu,
        workers=args.workers, host=os.uname().nodename if hasattr(os, 'uname') else os.name, gpu_seconds=0))
    for fam in ('mobench', 'proofnet'):
        print(fam, {s: sum(r['family'] == fam and r['split'] == s for r in kept) for s in ('valid', 'test')},
              'dropped', sum(d.get('family', 'proofnet') == fam for d in dropped))


def sample_seed(name, sample):
    return int(sha('%s/%d' % (name, sample))[:8], 16)


def select_theorems(theorems, shard=None, descending=False):
    """Theorems one job generates: index % N == K in the given (bank) order, optionally reversed.

    Two jobs on one split pass the same split and --family, so their indices agree."""
    if shard is not None:
        k, n = shard
        theorems = [t for i, t in enumerate(theorems) if i % n == k]
    return theorems[::-1] if descending else list(theorems)


def parse_shard(text):
    k, n = (int(x) for x in text.split('/'))
    if not 0 <= k < n:
        raise argparse.ArgumentTypeError('--shard K/N needs 0 <= K < N')
    return k, n


def gen_samples(path):
    """Generation rows of one theorem, first row per sample only.

    Jobs sharing a split write each (theorem, sample) once, but a job started before the guard
    existed can still append a second row; the first written row is the sample."""
    rows = {}
    for r in read_jsonl(path):
        rows.setdefault(r['sample'], r)
    return list(rows.values())


def stream_samples(core, groups, out_dir, make_params, deadline, window):
    """Run (name, prompt_ids, samples) groups through a vLLM engine core, writing each finished sample.

    Requests are added lazily, at most `window` unfinished at once, so that samples another job
    wrote meanwhile are dropped before they are enqueued (`skipped`). Before each write the
    theorem's file is re-read; a sample already present is discarded (`duplicates`). Each row is
    appended in one write, so two writers never interleave inside a line."""
    stats = dict(finished=0, output_tokens=0, duplicates=0, skipped=0, stopped_early=False)
    queue, meta, started = list(groups), {}, time.monotonic()

    def refill():
        while queue and len(meta) < window:
            name, ids, samples = queue.pop(0)
            done = {r['sample'] for r in read_jsonl(out_dir / (name + '.jsonl'))}
            for s in samples:
                if s in done:
                    stats['skipped'] += 1
                    continue
                rid = '%s|%d' % (name, s)
                core.add_request(rid, {'prompt_token_ids': ids}, make_params(name, s, len(ids)))
                meta[rid] = (name, s, len(ids), time.time())

    refill()
    while core.has_unfinished_requests():
        for out in core.step():
            if not out.finished:
                continue
            name, s, n_in, t0 = meta.pop(out.request_id)
            o = out.outputs[0]
            if any(r['sample'] == s for r in read_jsonl(out_dir / (name + '.jsonl'))):
                stats['duplicates'] += 1
                continue
            write_row(out_dir, name, dict(sample=s, seed=sample_seed(name, s), prompt_tokens=n_in,
                      output_tokens=len(o.token_ids), finish_reason=o.finish_reason, text=o.text,
                      token_ids=list(o.token_ids), wall_seconds_since_enqueue=time.time() - t0))
            stats['finished'] += 1
            stats['output_tokens'] += len(o.token_ids)
            if stats['finished'] % 100 == 0:
                el = time.monotonic() - started
                print('done %d  out_tokens %d  %.0f tok/s  %.0fs  duplicates %d' % (
                      stats['finished'], stats['output_tokens'], stats['output_tokens'] / el, el,
                      stats['duplicates']), flush=True)
        if time.monotonic() > deadline:
            print('Stopping before walltime; unfinished samples resume next job', flush=True)
            stats['stopped_early'] = True
            break
        refill()
    return stats


def generate(args):
    import importlib.metadata
    import torch
    from transformers import AutoTokenizer
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    protocol = json.loads((args.run / 'protocol.json').read_text())
    theorems = [t for t in json.loads((args.run / 'bank.json').read_text())['theorems'] if t['split'] == args.split
                and (args.family is None or t.get('family') == args.family)]
    theorems = select_theorems(theorems, args.shard, args.descending)
    gen = protocol['generation']
    out_dir = args.run / 'gen' / args.split
    out_dir.mkdir(parents=True, exist_ok=True)
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    groups, pending, total = [], 0, 0
    for t in theorems:
        done = {r['sample'] for r in read_jsonl(out_dir / (t['name'] + '.jsonl'))}
        todo = [s for s in range(args.samples_start, args.samples_end) if s not in done]
        total += args.samples_end - args.samples_start
        pending += len(todo)
        if todo:
            ids = tokenizer.apply_chat_template([{'role': 'user', 'content': t['prompt']}],
                                                tokenize=True, add_generation_prompt=True)
            groups.append((t['name'], ids, todo))
    print('Theorems %d, samples pending %d of %d' % (len(theorems), pending, total), flush=True)
    if not pending:
        return
    engine = generation_engine(args.model, gen['max_model_len'], args.max_num_seqs)

    def make_params(name, s, n_in):
        return SamplingParams(temperature=gen['temperature'], top_p=gen['top_p'],
                              max_tokens=gen['max_model_len'] - n_in, seed=sample_seed(name, s))
    started = time.monotonic()
    stats = stream_samples(engine.llm_engine, groups, out_dir, make_params, started + args.max_seconds,
                           window=args.window)
    record = dict(split=args.split, family=args.family, samples=[args.samples_start, args.samples_end],
                  shard=None if args.shard is None else '%d/%d' % args.shard, descending=args.descending,
                  theorems=len(theorems), pending_at_start=pending, finished=stats['finished'],
                  output_tokens=stats['output_tokens'], duplicates_discarded=stats['duplicates'],
                  skipped_already_written=stats['skipped'], stopped_early=stats['stopped_early'],
                  seconds=time.monotonic() - started, gpu=torch.cuda.get_device_name(0),
                  job=os.environ.get('PBS_JOBID'),
                  versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    write_new(args.run / ('generate-%s-%d.json' % (args.split, time.time_ns())), record)
    print(json.dumps(record), flush=True)


HEADER_HEARTBEATS = 'set_option maxHeartbeats 0\n'


def with_heartbeats(code, heartbeats):
    """Replace the bank header's unlimited heartbeat option by a fixed limit (once, before the theorem).

    Every bank statement carries exactly this header line; options the proof itself sets are left alone."""
    head = code.split(':= by', 1)[0]
    if head.count(HEADER_HEARTBEATS) != 1:
        raise ValueError('Expected one header line %r' % HEADER_HEARTBEATS)
    return code.replace(HEADER_HEARTBEATS, 'set_option maxHeartbeats %d\n' % heartbeats, 1)


def check_one(job):
    """Compile one candidate; job = (code, name, lean, lean_path, timeout[, cpu_limit, heartbeats]).

    timeout is wall seconds after a slot is held; cpu_limit (RLIMIT_CPU seconds) and heartbeats
    (replacing the header's maxHeartbeats 0) are off when None. A heartbeat overrun is an ordinary
    Lean error (kind lean_error, heartbeat_limit True); a CPU-limit kill is kind cpu_limit, a failure."""
    code, name, lean, lean_path, timeout = job[:5]
    cpu_limit, heartbeats = (tuple(job[5:7]) + (None, None))[:2]
    if heartbeats is not None:
        code = with_heartbeats(code, heartbeats)
    with tempfile.TemporaryDirectory(prefix='ls-verify-') as tmp:
        path = Path(tmp) / 'Candidate.lean'
        path.write_text(code + '\n\n#print axioms ' + name + '\n')
        run = run_lean(path, lean_path, silence=timeout, wall=timeout, cpu_limit=cpu_limit, merge_output=False,
                       lean=lean)
    out = run.stdout + run.stderr
    if run.killed:
        res = dict(kind='timeout', passed=None)
    elif cpu_limit is not None and run.returncode in CPU_KILLED:
        res = dict(kind='cpu_limit', passed=False, returncode=run.returncode, messages=out[-4000:])
    else:
        ok = run.returncode == 0 and axioms_ok(run.stdout, name)
        res = dict(kind='verified' if ok else 'lean_error', passed=ok, returncode=run.returncode,
                   messages=out[-4000:])
    if heartbeats is not None and not run.killed:
        res['heartbeat_limit'] = 'maximum number of heartbeats' in out
    res.update(wall_seconds=run.wall_seconds, cpu_seconds=run.cpu_seconds)
    if cpu_limit is not None or heartbeats is not None:
        res['policy'] = dict(wall_limit=timeout, cpu_limit=cpu_limit, heartbeats=heartbeats)
    return res


def check_watched(job):
    """144's silence watchdog on top of check_one: job = (check_one job, silence). Lean prints only at the
    end, so a compile silent for `silence` wall seconds is one that runs that long; it is killed (the
    check_one timeout), retried once, and a second overrun is a failure (kind 'silence')."""
    inner, silence = job
    if silence is None:
        return check_one(inner)
    watched = inner[:4] + (silence,) + tuple(inner[5:])
    res = check_one(watched)
    if res['kind'] == 'timeout':
        first = res['wall_seconds']
        res = check_one(watched)
        res.update(retried=True, first_wall_seconds=first)
        if res['kind'] == 'timeout':
            res.update(kind='silence', passed=False)
    if 'policy' in res:
        res['policy'].update(wall_limit=inner[4], silence=silence)
    return res


def verdict_row(sample, code_hash, res):
    return dict(sample=sample, code_sha256=code_hash,
                **{k: v for k, v in res.items() if k not in ('sample', 'code_sha256')})


def write_row(out_dir, name, row):
    """Append one complete line in a single write, so a kill never leaves a torn row."""
    fd = os.open(out_dir / (name + '.jsonl'), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o640)
    try:
        os.write(fd, (json.dumps(row) + '\n').encode())
    finally:
        os.close(fd)


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    theorems = {t['name']: t for t in json.loads((args.run / 'bank.json').read_text())['theorems']}
    lib_path = lean_path(args.project)
    out_dir = args.run / 'verify' / args.split
    out_dir.mkdir(parents=True, exist_ok=True)
    policy = dict(wall_limit=args.timeout, cpu_limit=args.cpu_limit, heartbeats=args.heartbeats) \
        if args.cpu_limit is not None or args.heartbeats is not None else None
    if policy is not None and args.silence is not None:
        policy['silence'] = args.silence
    cache = {}
    for path in out_dir.glob('*.jsonl'):
        for r in read_jsonl(path):
            if 'code_sha256' in r and r['kind'] != 'timeout' and r.get('policy') == policy:
                cache[r['code_sha256']] = r
    jobs, todo = [], []
    for gen_path in sorted((args.run / 'gen' / args.split).glob('*.jsonl')):
        name = gen_path.stem
        done = {r['sample'] for r in read_jsonl(out_dir / gen_path.name)}
        for g in gen_samples(gen_path):
            if g['sample'] in done:
                continue
            code, reason = full_code(theorems[name]['lean4_code'], g['text']) if g['finish_reason'] == 'stop' \
                else (None, 'truncated')
            todo.append((name, g['sample'], code, reason))
    print('To verify: %d samples' % len(todo), flush=True)
    unique = {}
    for name, s, code, reason in todo:
        if code is not None:
            unique.setdefault(sha(code), (code, theorems[name].get('theorem', name)))
    pending = [(h, c, n) for h, (c, n) in unique.items() if h not in cache]
    print('Unique new Lean candidates: %d (cached %d)' % (len(pending), len(unique) - len(pending)), flush=True)
    waiting = {}
    for name, s, code, reason in todo:
        if code is None:
            write_row(out_dir, name, dict(sample=s, kind=reason, passed=False))
        else:
            h = sha(code)
            if h in cache:
                write_row(out_dir, name, verdict_row(s, h, cache[h]))
            else:
                waiting.setdefault(h, []).append((name, s))
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        results = pool.map(check_watched, [((c, n, str(args.lean), lib_path, args.timeout, args.cpu_limit,
                                             args.heartbeats), args.silence) for _, c, n in pending],
                           chunksize=1)
        for i, ((h, _, _), res) in enumerate(zip(pending, results), 1):
            for name, s in waiting.pop(h):
                write_row(out_dir, name, verdict_row(s, h, res))
            if i % 200 == 0:
                print('checked %d/%d  %.0fs' % (i, len(pending), time.monotonic() - started), flush=True)
    children_cpu = (
        (lambda r: r.ru_utime + r.ru_stime)(resource.getrusage(resource.RUSAGE_CHILDREN))
        if resource is not None else None
    )
    write_new(args.run / ('verify-%s-%d.json' % (args.split, time.time_ns())), dict(
        split=args.split, samples=len(todo), unique_compiled=len(pending), workers=args.workers,
        wall_seconds=time.monotonic() - started, children_cpu_seconds=children_cpu,
        host=os.uname().nodename if hasattr(os, 'uname') else os.name, gpu_seconds=0))


def summary(args):
    if args.split == 'test' and not args.unseal:
        raise SystemExit('Test split is sealed until the selector and analysis are frozen')
    rows = []
    for gen_path in sorted((args.run / 'gen' / args.split).glob('*.jsonl')):
        ver = {r['sample']: r for r in read_jsonl(args.run / 'verify' / args.split / gen_path.name)}
        gens = gen_samples(gen_path)
        passed = [ver.get(g['sample'], {}).get('passed') for g in gens]
        rows.append(dict(name=gen_path.stem, samples=len(gens), verified=sum(p is True for p in passed),
                         unknown=sum(p is None for p in passed),
                         mean_tokens=sum(g['output_tokens'] for g in gens) / max(1, len(gens)),
                         truncated=sum(g['finish_reason'] != 'stop' for g in gens)))
    solved = sum(r['verified'] > 0 for r in rows)
    samples = sum(r['samples'] for r in rows)
    print(json.dumps(dict(theorems=len(rows), solved_any=solved, samples=samples,
                          verified=sum(r['verified'] for r in rows), unknown=sum(r['unknown'] for r in rows),
                          truncated=sum(r['truncated'] for r in rows),
                          output_tokens=sum(r['mean_tokens'] * r['samples'] for r in rows)), indent=1))


def self_test():
    stmt = HEADER + '/-- doc -/\ntheorem t (x : Nat) : x = x := by\n'
    out = 'plan\n```lean4\nimport Mathlib\n\ntheorem t (x : Nat) : x = x := by\n  rfl\n```\n'
    code, why = full_code(stmt, out)
    assert why is None and code.endswith('\n  rfl') and 'theorem t (x : Nat) : x = x' in code, code
    code, _ = full_code(stmt, out.replace('x = x', 'True'))
    assert 'theorem t (x : Nat) : x = x := by' in code and 'True' not in code.split(':= by')[0]
    assert full_code(stmt, 'no code')[1] == 'no_code_block'
    assert full_code(stmt, '```lean4\ntheorem t : 1 = 1 := by\n  exact?\n```')[1] == 'search_tactic'
    assert axioms_ok("'t' depends on axioms: [propext, Quot.sound]", 't')
    assert not axioms_ok("'t' depends on axioms: [propext, sorryAx]", 't')
    code = HEADER + 'theorem t : 1 = 1 := by\n  set_option maxHeartbeats 0 in rfl'
    assert with_heartbeats(code, 400000) == code.replace('maxHeartbeats 0\n', 'maxHeartbeats 400000\n', 1)
    assert with_heartbeats(code, 400000).endswith('maxHeartbeats 0 in rfl')
    try:
        with_heartbeats('theorem t : 1 = 1 := by rfl', 400000)
        raise AssertionError('a missing header line must be refused')
    except ValueError:
        pass
    assert axioms_ok("'t' does not depend on any axioms", 't')
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / 'x.jsonl'
        p.write_text('{"sample": 0}\n{"sample": 1')
        assert read_jsonl(p) == [{'sample': 0}]
    assert sample_seed('a', 1) == sample_seed('a', 1) != sample_seed('a', 2)
    assert hash_split('x') == hash_split('x') and {hash_split(str(i)) for i in range(20)} == {'valid', 'test'}
    test_sharing()
    global check_one
    real, seen = check_one, []

    def fake(job):
        seen.append(job[4])
        k = 'timeout' if len(seen) <= fake.timeouts else 'verified'
        return dict(kind=k, passed=None if k == 'timeout' else True, wall_seconds=job[4],
                    policy=dict(wall_limit=job[4], cpu_limit=job[5], heartbeats=job[6]))
    try:
        check_one = fake
        for n, kind in ((0, 'verified'), (1, 'verified'), (2, 'silence')):
            seen.clear()
            fake.timeouts = n
            r = check_watched((('c', 'n', 'lean', 'p', 3600, 300, 400000), 300))
            assert r['kind'] == kind and seen == [300] * min(n + 1, 2), (n, r, seen)
            assert r['policy'] == dict(wall_limit=3600, cpu_limit=300, heartbeats=400000, silence=300), r
            assert (r['passed'] is False) == (kind == 'silence') and r.get('retried', False) == (n > 0)
    finally:
        check_one = real
    print('rollouts self-test passed')


def test_sharing():
    """Shard selection, descending order and the duplicate guard, with a fake engine core."""
    bank_order = [dict(name='t%d' % i) for i in range(7)]
    names = lambda ts: [t['name'] for t in ts]  # noqa: E731
    assert names(select_theorems(bank_order)) == ['t%d' % i for i in range(7)]
    assert names(select_theorems(bank_order, (0, 2))) == ['t0', 't2', 't4', 't6']
    assert names(select_theorems(bank_order, (1, 2), descending=True)) == ['t5', 't3', 't1']
    assert names(select_theorems(bank_order, descending=True))[0] == 't6'
    shards = [names(select_theorems(bank_order, (k, 3))) for k in range(3)]
    assert sorted(sum(shards, [])) == names(bank_order)
    assert parse_shard('1/2') == (1, 2)
    for bad in ('2/2', '-1/2'):
        try:
            parse_shard(bad)
            raise AssertionError(bad)
        except argparse.ArgumentTypeError:
            pass

    class Out:
        def __init__(self, rid, n):
            self.request_id, self.finished = rid, True
            self.outputs = [type('O', (), dict(token_ids=[1] * n, text='x' * n, finish_reason='stop'))()]

    class FakeCore:
        """Finishes one request per step, oldest first; `hook` runs before each step (the other job)."""
        def __init__(self, hook=None):
            self.queue, self.added, self.hook, self.peak = [], [], hook, 0

        def add_request(self, rid, prompt, params):
            assert params == ('params', rid)
            self.queue.append(rid)
            self.added.append(rid)
            self.peak = max(self.peak, len(self.queue))

        def has_unfinished_requests(self):
            return bool(self.queue)

        def step(self):
            if self.hook:
                self.hook(self)
            return [Out(self.queue.pop(0), 3)]

    params = lambda name, s, n: ('params', '%s|%d' % (name, s))  # noqa: E731
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        write_row(out, 'a', dict(sample=0, seed=sample_seed('a', 0), other_job=True))
        groups = [('a', [1, 2], [0, 1, 2]), ('b', [3], [0, 1])]

        def other_job(core):
            if core.added == ['a|1', 'a|2']:
                for name, s in (('a', 2), ('b', 0)):
                    write_row(out, name, dict(sample=s, seed=sample_seed(name, s), other_job=True))
        core = FakeCore(other_job)
        stats = stream_samples(core, groups, out, params, time.monotonic() + 60, window=2)
        assert core.peak <= 2, core.peak
        assert core.added == ['a|1', 'a|2', 'b|1'], core.added
        assert stats['skipped'] == 2 and stats['duplicates'] == 1 and stats['finished'] == 2, stats
        rows = {n: read_jsonl(out / (n + '.jsonl')) for n in 'ab'}
        for n, rs in rows.items():
            assert len({r['sample'] for r in rs}) == len(rs), rs
        assert [r['sample'] for r in rows['a']] == [0, 2, 1] and rows['a'][1].get('other_job')
        assert {r['sample'] for r in rows['b']} == {0, 1}
        assert all(r['seed'] == sample_seed(n, r['sample']) for n, rs in rows.items() for r in rs)
        write_row(out, 'a', dict(sample=1, seed=0, late=True))
        kept = gen_samples(out / 'a.jsonl')
        assert [r['sample'] for r in kept] == [0, 2, 1] and not any(r.get('late') for r in kept)
        core = FakeCore()
        stats = stream_samples(core, [('a', [1], [0, 1, 2])], out, params, time.monotonic() + 60, window=8)
        assert core.added == [] and stats['skipped'] == 3


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['bank', 'hard-bank', 'generate', 'verify', 'summary', 'self-test'])
    p.add_argument('--run', type=Path)
    p.add_argument('--split', choices=['valid', 'test'])
    p.add_argument('--model', type=Path)
    p.add_argument('--lean-archive', type=Path)
    p.add_argument('--test-jsonl', type=Path)
    p.add_argument('--family', choices=['mobench', 'proofnet'], help='generate: only this hard-bank family')
    p.add_argument('--mobench', type=Path)
    p.add_argument('--proofnet-valid', type=Path)
    p.add_argument('--proofnet-test', type=Path)
    p.add_argument('--proofnet-audit', type=Path)
    p.add_argument('--proofnet-audit-index', type=Path)
    p.add_argument('--audit', choices=['drop', 'keep', 'unprovable'], default='drop',
                   help='hard-bank: drop audit-unprovable ProofNet# rows (default), keep them, or keep '
                        'only them (skips MathOlympiadBench; a false-statement bank for a study)')
    p.add_argument('--project', type=Path)
    p.add_argument('--lean', type=Path, default=LEAN)
    p.add_argument('--samples-start', type=int, default=0)
    p.add_argument('--samples-end', type=int, default=16)
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--shard', type=parse_shard, help='generate: only theorems with bank index %% N == K, as K/N')
    p.add_argument('--descending', action='store_true', help='generate: enqueue theorems in reverse bank order')
    p.add_argument('--window', type=int, default=512, help='generate: most unfinished requests in the engine')
    p.add_argument('--max-num-seqs', type=int, default=18,
                   help='generate: concurrent sequences; must fit the KV cache at full length (no preemption)')
    p.add_argument('--workers', type=int, default=4, help='Lean also waits for a host-wide slot (harness/lean.py)')
    p.add_argument('--timeout', type=float, default=120, help='wall seconds per Lean check, after a slot is held')
    p.add_argument('--cpu-limit', type=int, help='RLIMIT_CPU seconds per Lean check; a kill is kind cpu_limit (failure)')
    p.add_argument('--heartbeats', type=int,
                   help="replace the header's 'set_option maxHeartbeats 0' by this limit (default: header unchanged)")
    p.add_argument('--silence', type=float,
                   help='verify: kill a compile after this many wall seconds, retry once, then fail (kind silence)')
    p.add_argument('--unseal', action='store_true')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        globals()[a.phase.replace('-', '_')](a)
