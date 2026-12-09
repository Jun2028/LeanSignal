#!/usr/bin/env python3
"""362: after 16 failed original checks, resample the original or search its negation at 8 checks.

323 measured the negation search: 10 of 60 audited-false ProofNet# statements have a Lean-verified
disproof at 16 samples, and 0 of 60 audited-true-hard controls. It did not compare that action with
the default action a proving loop takes after a failed check: draw another sample of the original
statement. This study asks the equal-budget question. Every statement has failed 16 original proof
checks; at 8 **further** Lean checks, which action returns more statements with at least one
verified result, and at what cost?

  original (A, new generation)  8 fresh samples of the original statement, indices 16-23
  negation (B, 323, read-only) the first 8 samples (s < 8) of the saved cued-false 16 for the
                                false class and the saved cued-true 8 for the true-hard class

The 120 statements are exactly 323's frozen population: 60 audited-false (31 valid / 29 test) and
the 60 audited-true-hard guard rows (30 / 30). One false row is the known audit-label error,
proofnet_Ireland_Rosen_exercise_2_21 (10/16 original proofs in 197); it stays in the primary
because the labels are frozen, and is excluded in a pre-declared sensitivity. The primary table is
descriptive: per class and per arm, statements with at least one verified result, exact
Clopper-Pearson 95% intervals, the paired 2x2, the exact McNemar p, a statement-level paired
bootstrap interval, the class-routed oracle, and the union at 16 checks. No test-label tuning; no
outcome-dependent 8-sample subset.

Phases (the work folder holds model text, proofs and timings; it stays outside Git):
  bank         (CPU)  reconstruct the 323 population, join the original statement rows and prompts,
                      extract the saved 8-check negation read with per-row hashes, write the bank
  compile      (Lean) compile-gate the 120 original statements the verifier will restore
  freeze       (CPU)  hash plan, module, sources, bank, protocol, negation read; write freeze.json
  check-freeze (CPU)  re-hash the frozen inputs against the staged work folder
  generate     (GPU)  one engine, 8 fresh draws per statement at indices 16-23, both splits
  analyse      (CPU)  the frozen reading; refuses a partial or inconsistent population
  self-test
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import random
import resource
import sys
import time

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/362-resample-vs-refute'
WORK = Path('work/leansignal-362')
NEG = Path('work/leansignal-323')
MODEL = Path('models/Goedel-LM__Goedel-Prover-V2-8B')
FRESH = (16, 24)                 # fresh sample indices for the original arm
BUDGET = 8                       # checks per arm per statement in the primary
KNOWN = 'proofnet_Ireland_Rosen_exercise_2_21'   # 197: 10/16 original proofs, audit label error
POLICY = dict(wall_limit=3600.0, cpu_limit=300, heartbeats=400000, silence=300.0)
COMPILED = ('verified', 'lean_error', 'cpu_limit', 'timeout', 'silence')
NO_CODE = ('no_code_block', 'no_theorem', 'search_tactic', 'truncated')
LEAN_ARCHIVE_SHA = 'd48db361bccb3696799de620aec8588fb0afc33308ee34ec76541deb5406985e'
A40_RATE = 81.5                  # measured aggregate tok/s of 323's A40 test-tail job (record below)
A40_SOURCE = ('323 cued-false test: 2,129,650 output tokens in 26,136 s = 81.5 tok/s at '
              '--max-num-seqs 4 (generate-test-1795618591874230510.json; resources_used.walltime '
              '7:17:26)')
RECORDED_323 = dict(false_valid_gpu_hours=3.51, guard_gpu_hours=3.34,
                    source='experiments/323-negation/README.md, 2026-11-25: valid-half false arm '
                           '(496 draws, 16 checks) and the full guard (480 draws, 8 checks); the '
                           'surviving generate records understate and are not the 8-check cost')
SEED = 20261126
BOOT = 10000
DEADLINE = '2026-12-01T12:00:00+08:00'   # no partial read after this instant


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def write_new(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'x') as f:
        json.dump(data, f, indent=1)
        f.write('\n')


def read_json(path):
    return json.loads(Path(path).read_text())


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def first_per_sample(rows):
    """Generation/verify rows of one theorem: the first written row of each sample."""
    out = {}
    for r in rows:
        out.setdefault(r['sample'], r)
    return out


def sample_seed(name, sample):
    return int(sha('%s/%d' % (name, sample))[:8], 16)


# --- population and the original arm's bank -------------------------------------------------------

def population():
    """323's frozen 60 false rows and 60 true-hard guard rows, in one deterministic order."""
    from leansignal.studies import negation
    master, counts = negation.master_rows()
    guard = negation.guard_sample(master)
    false = [r for r in master if r['cls'] == 'false']
    if len(false) != 60 or len(guard) != 60 or counts['false'] != 60 or counts['true_hard'] != 248:
        raise ValueError('population is not 323 frozen 60 + 60')
    rows = false + guard
    return sorted(rows, key=lambda r: sha('362-order/' + r['name']))


def existing_arm(name, cls, split):
    """The 16 original draws a statement already has; the 0/16 selection is re-checked, not assumed."""
    base = Path('data')
    if cls == 'false':
        folder = base / '197-misformalisation/bank-20261124b/verify' / split
    elif split == 'valid':
        folder = base / '038-proofnet-valid-20261114/verify/valid'
    else:
        folder = base / '145-proofnet-test/verify/test'
    path = folder / (name + '.jsonl')
    rows = first_per_sample(read_jsonl(path))
    if set(rows) != set(range(16)):
        raise ValueError('%s: existing original arm is not 16 samples: %r' % (name, sorted(rows)))
    hits = sorted(s for s, r in rows.items() if r.get('kind') == 'verified')
    kinds = {k: sum(r.get('kind') == k for r in rows.values()) for k in
             sorted({r.get('kind') for r in rows.values()})}
    return dict(n=16, verified=hits, kinds=kinds, file=str(path), sha256=sha_file(path))


def original_bank_rows():
    """The 120 original-statement rows with the exact prompt the 16 existing draws used."""
    from leansignal.harness.rollouts import GOEDEL_PROMPT
    from leansignal.studies import negation
    rows197 = {r['name']: r for r in read_json(negation.BANK_197)['theorems']}
    rows009 = {r['name']: r for r in read_json(negation.BANK_009)['theorems']}
    out = []
    for r in population():
        src, bank_rows = ('197', rows197) if r['cls'] == 'false' else ('009', rows009)
        if r['name'] not in bank_rows:
            raise ValueError('%s missing from the %s bank' % (r['name'], src))
        bank = bank_rows[r['name']]
        code, prompt = bank['lean4_code'], bank['prompt']
        formula = GOEDEL_PROMPT.format(statement=code.split(':= by')[0] + ':= by sorry')
        if prompt != formula:
            raise ValueError('%s: bank prompt is not the frozen official prompt' % r['name'])
        if bank.get('statement_sha256') != sha(code):
            raise ValueError('%s: bank statement hash does not match its code' % r['name'])
        if bank.get('theorem') != r['name']:
            raise ValueError('%s: bank theorem name differs' % r['name'])
        existing = existing_arm(r['name'], r['cls'], r['split'])
        old = {sample_seed(r['name'], s) for s in range(FRESH[0])}
        fresh = {sample_seed(r['name'], s) for s in range(*FRESH)}
        if len(fresh) != FRESH[1] - FRESH[0] or old & fresh:
            raise ValueError('%s: fresh sample seeds collide with the existing 16' % r['name'])
        out.append(dict(
            name=r['name'], family='proofnet', split=r['split'], cls=r['cls'], q4=r.get('q4'),
            theorem=bank['theorem'], lean4_code=code, prompt=prompt,
            statement_sha256=sha(code), source=dict(bank=src, file=str(
                negation.BANK_197 if src == '197' else negation.BANK_009),
                sha256=sha_file(negation.BANK_197 if src == '197' else negation.BANK_009)),
            existing=dict(samples=16, verified=existing['verified'], kinds=existing['kinds'],
                          verify_file=existing['file'], verify_sha256=existing['sha256']),
            fresh=dict(samples=list(range(*FRESH)), seeds=[sample_seed(r['name'], s)
                                                           for s in range(*FRESH)])))
    return out


def negation_read():
    """The saved 323 8-check arm: first 8 samples by frozen sample index, per-row and file hashes."""
    from leansignal.studies import negation
    master, _ = negation.master_rows()
    by_name = {r['name']: r for r in master}
    guard = [r['name'] for r in negation.guard_sample(master)]
    false = [r for r in master if r['cls'] == 'false']
    rows, files = [], []
    bank_paths = {run: NEG / run / 'bank.json' for run in ('cued-false', 'cued-true')}
    for r, run, n in [(x, 'cued-false', 16) for x in false] + \
                     [(by_name[k], 'cued-true', 8) for k in guard]:
        split = r['split']
        vpath = NEG / run / 'verify' / split / (r['name'] + '.jsonl')
        gpath = NEG / run / 'gen' / split / (r['name'] + '.jsonl')
        brpath = bank_paths[run]
        vs = first_per_sample(read_jsonl(vpath))
        gs = first_per_sample(read_jsonl(gpath))
        if set(vs) != set(range(n)):
            raise ValueError('%s: %s verify rows are not %d samples' % (r['name'], run, n))
        if set(gs) != set(range(n)):
            raise ValueError('%s: %s generation rows are not %d samples' % (r['name'], run, n))
        for s, v in vs.items():
            if v.get('kind') in COMPILED and v.get('policy') != POLICY:
                raise ValueError('%s sample %d: %s verify policy is not the frozen 016 policy'
                                 % (r['name'], s, run))
        bank = {x['name']: x for x in read_json(brpath)['theorems']}[r['name']]
        src = negation.BANK_197 if r['cls'] == 'false' else negation.BANK_009
        src_code = {x['name']: x for x in read_json(src)['theorems']}[r['name']]['lean4_code']
        neg = negation.negate(src_code)
        if bank['theorem'] != r['name'] + '_neg' or bank['statement_sha256'] != sha(neg['code']):
            raise ValueError('%s: the saved row is not the negation of the original statement' % r['name'])
        hits = [s for s, v in vs.items() if v.get('kind') == 'verified']
        rows.append(dict(
            name=r['name'], cls=r['cls'], split=split, run=run, samples=n,
            hits8=sorted(s for s in hits if s < 8), hits=sorted(hits),
            tokens8=sum(gs[s]['output_tokens'] for s in range(8)),
            tokens_all=sum(gs[s]['output_tokens'] for s in range(n)),
            lean_cpu8=round(sum(vs[s].get('cpu_seconds') or 0.0 for s in range(8)), 2),
            lean_wall8=round(sum(vs[s].get('wall_seconds') or 0.0 for s in range(8)), 2),
            verify=[dict(sample=s, kind=vs[s].get('kind'), passed=vs[s].get('passed'),
                         code_sha256=vs[s].get('code_sha256'),
                         cpu_seconds=vs[s].get('cpu_seconds'),
                         wall_seconds=vs[s].get('wall_seconds')) for s in range(n)],
            verify_file=str(vpath), verify_sha256=sha_file(vpath),
            gen_file=str(gpath), gen_sha256=sha_file(gpath)))
        files.extend([str(vpath), str(gpath)])
    files.extend(str(p) for p in bank_paths.values())
    files.append(str(NEG / 'guard.json'))
    source_sha256 = sha('\n'.join('%s %s' % (p, sha_file(p)) for p in sorted(files)))
    rows_sha256 = sha(json.dumps([{k: r[k] for k in ('name', 'samples', 'hits8', 'hits')} for r in rows],
                                 sort_keys=True))
    return dict(
        study='362: the read-only 323 8-check negation arm', issue=362,
        rule='the first 8 samples in the frozen sample-index order (s < 8), never selected by outcome',
        runs={run: dict(bank=str(NEG / run / 'bank.json'), bank_sha256=sha_file(NEG / run / 'bank.json'),
                        verify_dir=str(NEG / run / 'verify'), gen_dir=str(NEG / run / 'gen'))
              for run in ('cued-false', 'cued-true')},
        source_sha256=source_sha256, rows_sha256=rows_sha256, files=len(files), rows=rows)


def protocol():
    return dict(
        study='362: after 16 failed original checks, resample the original or search its negation '
              'at an equal 8-check budget?',
        issue=362,
        frozen='written before any sample at indices 16-23 of any statement existed; the 323 '
               'negation rows are frozen inputs',
        model='Goedel-LM/Goedel-ProVer-V2-8B (local copy %s, BF16)' % MODEL,
        generation=dict(
            prompt='official DeepSeekCoTHandler.prover_inference (Goedel-ProVer-V2@2e9036e); the '
                   'exact bank `prompt` field the 16 existing draws used',
            temperature=1.0, top_p=0.95, max_model_len=40960,
            max_tokens='max_model_len - prompt tokens',
            seed='sha256(name/sample)[:8]',
            samples_per_theorem=FRESH[1] - FRESH[0], sample_indices=list(FRESH),
            order='bank order: sha256("362-order/" + name); the two splits stream valid then test',
            truncation='a draw that reaches max_tokens counts as a failed check'),
        engine=dict(vllm='0.8.5.post1 V0', enable_prefix_caching=False, max_num_seqs=4,
                    host='GPU-cluster free queue, NVIDIA A40 nodes',
                    preemption='impossible: 4 x 40960 tokens fit the 184,448-token KV cache; the '
                               'engine refuses otherwise',
                    reason='GPU-cluster structure.md: the free queue KV cache fits 4 full-length sequences'),
        verification=dict(
            statement='rollouts.full_code restores the ORIGINAL bank row statement; axiom check on '
                      'the original theorem name',
            lean='Lean 4.9.0, Mathlib f0957a7 (lean49 archive %s)' % LEAN_ARCHIVE_SHA,
            policy='frozen 016: --heartbeats 400000 --cpu-limit 300 --timeout 3600 --silence 300',
            accept='returncode 0 and axioms subset of {propext, Classical.choice, Quot.sound}',
            truncated_outputs='count as failures (no code returned)'),
        negation_arm=dict(
            runs=['cued-false', 'cued-true'], samples=8,
            rule='the first 8 samples in the frozen sample-index order (s < 8); no new generation',
            source='%s (frozen 323 work folder)' % NEG),
        bank='120 original rows joined from the frozen 197 false bank and 009 hard bank; prompts are '
             'the exact bank fields the 16 existing draws used; see experiments/362-resample-vs-refute/PLAN.md')


def bank(args):
    """Write the run bank, protocol and the frozen negation read; optionally compile-gate."""
    from leansignal.studies import negation
    work = args.work
    rows = original_bank_rows()
    neg = negation_read()
    by = {r['name']: r for r in rows}
    if set(by) != {r['name'] for r in neg['rows']}:
        raise ValueError('the two arms do not name the same statements')
    guard = [r['name'] for r in negation.guard_sample(negation.master_rows()[0])]
    if set(guard) != {r['name'] for r in rows if r['cls'] == 'true_hard'}:
        raise ValueError('the run bank is not the 323 guard sample')
    counts = dict(false=sum(r['cls'] == 'false' for r in rows),
                  true_hard=sum(r['cls'] == 'true_hard' for r in rows),
                  valid=sum(r['split'] == 'valid' for r in rows),
                  test=sum(r['split'] == 'test' for r in rows))
    if counts != dict(false=60, true_hard=60, valid=61, test=59):
        raise ValueError('bank class/split counts are not frozen: %r' % counts)
    if len(rows) != 120 or len(neg['rows']) != 120:
        raise ValueError('bank or negation read is not 120 statements')
    doc = dict(
        study='362: after 16 failed original checks, resample the original or search its negation?',
        issue=362, run='original',
        population=dict(classes=counts, source='323 frozen 60 audited-false + 60 true-hard guard',
                        guard_rule="within each split, sort true_hard by sha256('negation-guard/'+name) "
                                   "and take the first 30",
                        guard_sha256=negation.sha('\n'.join(guard) + '\n'),
                        known_audit_error=KNOWN,
                        known_audit_error_existing_verified=len(
                            by[KNOWN]['existing']['verified']),
                        selection='119 of 120 statements failed all 16 existing original checks; the '
                                  'known row verified %d/16 (kept by the frozen labels)'
                                  % len(by[KNOWN]['existing']['verified'])),
        sources=dict(labels=dict(file=str(negation.LABELS), sha256=sha_file(negation.LABELS)),
                     bank_197=dict(file=str(negation.BANK_197), sha256=sha_file(negation.BANK_197)),
                     bank_009=dict(file=str(negation.BANK_009), sha256=sha_file(negation.BANK_009)),
                     negation_module=dict(file=str(Path(negation.__file__)),
                                          sha256=sha_file(Path(negation.__file__)))),
        samples_per_theorem=FRESH[1] - FRESH[0], sample_indices=list(FRESH),
        seed='sha256(name/sample)[:8]',
        order='sha256("362-order/" + name)',
        theorems=rows)
    if args.check:
        if args.project is None:
            raise SystemExit('compile gate needs --project')
        _compile(work, rows, args)
    write_new(work / 'bank.json', doc)
    write_new(work / 'protocol.json', protocol())
    write_new(work / 'negation_read.json', neg)
    print('bank: %d rows (%s); negation read %s' % (
        len(rows), ', '.join('%s %d' % (k, v) for k, v in counts.items()), neg['source_sha256'][:16]))


def _compile(work, rows, args):
    from concurrent.futures import ProcessPoolExecutor
    from leansignal.harness.lean import lean_path
    from leansignal.harness.rollouts import check_statement, remove_comments
    lib_path = lean_path(args.project)
    jobs = []
    for r in rows:
        statement = remove_comments(r['lean4_code'].split(':= by')[0] + ':= by sorry')
        jobs.append((statement, r['name'], str(args.lean), lib_path))
    out = []
    with ProcessPoolExecutor(args.workers) as pool:
        for (code, name, _, _), res in zip(jobs, pool.map(check_statement, jobs, chunksize=1)):
            out.append(dict(name=name, code_sha256=sha(code), passed=res['passed'], kind=res['kind'],
                            wall_seconds=round(res['wall_seconds'], 2),
                            cpu_seconds=round(res['cpu_seconds'], 2),
                            messages=res.get('messages', '')[-800:]))
    with open(work / 'bank-check.jsonl', 'w') as f:
        for r in out:
            f.write(json.dumps(r) + '\n')
    failed = [r['name'] for r in out if not r['passed']]
    if failed:
        raise SystemExit('compile gate failed on %d statements: %r' % (len(failed), failed[:5]))
    write_new(work / 'bank-summary.json', dict(
        statements=len(out), passed=sum(r['passed'] for r in out),
        wall_seconds=round(sum(r['wall_seconds'] for r in out), 1),
        cpu_seconds=round(sum(r['cpu_seconds'] for r in out), 1),
        workers=args.workers, lean_project=str(args.project), host=os.uname().nodename,
        note='the exact comment-stripped statement the verifier restores, closed by sorry'))
    print('compile gate: %d/%d passed, %.0f CPU-s' % (
        sum(r['passed'] for r in out), len(out), sum(r['cpu_seconds'] for r in out)))


# --- freeze ----------------------------------------------------------------------------------------

def freeze_paths(work):
    from leansignal.studies import negation
    files = dict(plan=RECORD / 'PLAN.md', module=Path(__file__),
                 negation_module=Path(negation.__file__),
                 labels=negation.LABELS, bank_197=negation.BANK_197, bank_009=negation.BANK_009,
                 bank=work / 'bank.json', protocol=work / 'protocol.json',
                 negation_read=work / 'negation_read.json',
                 bank_summary=work / 'bank-summary.json', bank_check=work / 'bank-check.jsonl',
                 neg_bank_false=NEG / 'cued-false/bank.json',
                 neg_bank_guard=NEG / 'cued-true/bank.json',
                 neg_guard=NEG / 'guard.json',
                 neg_freeze=REPO / 'experiments/323-negation/freeze.json')
    return files


def freeze(args):
    work = args.work
    files = freeze_paths(work)
    missing = [k for k, p in files.items() if not Path(p).is_file()]
    if missing:
        raise SystemExit('missing freeze inputs: %r' % missing)
    bank = read_json(work / 'bank.json')
    neg = read_json(work / 'negation_read.json')
    check = read_jsonl(work / 'bank-check.jsonl') if (work / 'bank-check.jsonl').is_file() else []
    if len(check) != 120 or not all(r['passed'] for r in check):
        raise SystemExit('compile gate is not 120/120 passed')
    doc = dict(
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'), analysis='362-resample-vs-refute', issue=362,
        module=sha_file(Path(__file__)), plan=sha_file(RECORD / 'PLAN.md'),
        samples_per_theorem=FRESH[1] - FRESH[0], fresh_sample_indices=list(FRESH), draws=960,
        classes=bank['population']['classes'], known_audit_error=KNOWN,
        negation_arm=dict(samples=8, source_sha256=neg['source_sha256'],
                          rows_sha256=neg['rows_sha256']),
        lean_archive_sha256=LEAN_ARCHIVE_SHA, policy=POLICY,
        inputs={k: sha_file(p) for k, p in files.items()},
        compile_gate=dict(passed=sum(r['passed'] for r in check), total=len(check)),
        expected=dict(statements=120, gen_rows=960, verify_rows=960,
                      gen_rows_by_split=dict(valid=61 * 8, test=59 * 8)))
    write_new(RECORD / 'freeze.json', doc)
    print(json.dumps(dict(module=doc['module'][:16], plan=doc['plan'][:16],
                          negation=doc['negation_arm']['source_sha256'][:16],
                          compile=doc['compile_gate'], draws=doc['draws'],
                          inputs=len(doc['inputs'])), indent=1))


def check_freeze(args):
    doc = read_json(RECORD / 'freeze.json')
    files = freeze_paths(args.work)
    bad = [k for k, p in files.items() if k not in doc['inputs'] or sha_file(p) != doc['inputs'][k]]
    if doc['module'] != sha_file(Path(__file__)) or doc['plan'] != sha_file(RECORD / 'PLAN.md'):
        bad.append('module/plan')
    print('freeze %s: %d inputs, %d mismatched %r' % (
        'ok' if not bad else 'MOVED', len(files), len(bad), bad))
    if bad:
        raise SystemExit(1)


# --- generation (GPU) ------------------------------------------------------------------------------

def generate(args):
    """One engine, both splits, fresh samples only; resumes by (theorem, sample)."""
    import importlib.metadata
    import torch
    from transformers import AutoTokenizer
    from vllm import SamplingParams
    from leansignal.harness import rollouts
    from leansignal.harness.engine import generation_engine
    run = args.run
    process_started = time.time()
    protocol_doc = read_json(run / 'protocol.json')
    gen = protocol_doc['generation']
    bank = read_json(run / 'bank.json')['theorems']
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    engine = generation_engine(args.model, gen['max_model_len'], args.max_num_seqs)
    started = time.monotonic()
    deadline = started + args.max_seconds
    totals = dict(finished=0, output_tokens=0)
    for split in ('valid', 'test'):
        theorems = [t for t in bank if t['split'] == split]
        out_dir = run / 'gen' / split
        out_dir.mkdir(parents=True, exist_ok=True)
        groups, pending, total = [], 0, 0
        for t in theorems:
            done = {r['sample'] for r in rollouts.read_jsonl(out_dir / (t['name'] + '.jsonl'))}
            todo = [s for s in range(*FRESH) if s not in done]
            total += FRESH[1] - FRESH[0]
            pending += len(todo)
            if todo:
                ids = tokenizer.apply_chat_template([{'role': 'user', 'content': t['prompt']}],
                                                    tokenize=True, add_generation_prompt=True)
                groups.append((t['name'], ids, todo))
        print('split %s: %d theorems, %d samples pending of %d' % (
            split, len(theorems), pending, total), flush=True)
        if not groups:
            continue

        def make_params(name, s, n_in):
            return SamplingParams(temperature=gen['temperature'], top_p=gen['top_p'],
                                  max_tokens=gen['max_model_len'] - n_in,
                                  seed=rollouts.sample_seed(name, s))

        split_started = time.monotonic()
        stats = rollouts.stream_samples(engine.llm_engine, groups, out_dir, make_params,
                                        deadline, window=args.window)
        split_seconds = time.monotonic() - split_started
        totals['finished'] += stats['finished']
        totals['output_tokens'] += stats['output_tokens']
        record = dict(split=split, family=None, samples=list(FRESH), shard=None, descending=False,
                      theorems=len(theorems), pending_at_start=pending,
                      finished=stats['finished'], output_tokens=stats['output_tokens'],
                      duplicates_discarded=stats['duplicates'],
                      skipped_already_written=stats['skipped'],
                      stopped_early=stats['stopped_early'],
                      seconds=split_seconds, gpu=torch.cuda.get_device_name(0),
                      job=os.environ.get('PBS_JOBID'),
                      process_started_unix=process_started, process_ended_unix=time.time(),
                      versions={p: importlib.metadata.version(p)
                                for p in ('torch', 'transformers', 'vllm')})
        write_new(run / ('generate-%s-%d.json' % (split, time.time_ns())), record)
        print(json.dumps(record), flush=True)
    print('generation finished: %d draws, %d output tokens, %.1f engine-min' % (
        totals['finished'], totals['output_tokens'], (time.monotonic() - started) / 60), flush=True)


# --- statistics ------------------------------------------------------------------------------------

def binom_cdf(k, n, p):
    if p <= 0:
        return 1.0
    if p >= 1:
        return 0.0 if k < n else 1.0
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def _bisect(f, target, increasing, lo=0.0, hi=1.0, steps=200):
    for _ in range(steps):
        mid = (lo + hi) / 2
        move_right = f(mid) < target if increasing else f(mid) > target
        if move_right:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def clopper_pearson(k, n, alpha=0.05):
    """Exact two-sided interval by bisection on the binomial CDF (no scipy)."""
    if n == 0:
        return 0.0, 1.0
    lo = 0.0 if k == 0 else _bisect(lambda p: 1 - binom_cdf(k - 1, n, p), alpha / 2, increasing=True)
    hi = 1.0 if k == n else _bisect(lambda p: binom_cdf(k, n, p), alpha / 2, increasing=False)
    return lo, hi


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p on b discordant pairs for B and c for A."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n
    return min(1.0, 2.0 * tail)


def paired_bootstrap(pairs, reps=BOOT, seed=SEED):
    """Percentile interval for mean(B-A) resampling statements (pure Python, no numpy)."""
    n = len(pairs)
    rng = random.Random(seed)
    diffs = []
    for _ in range(reps):
        total = 0
        for _ in range(n):
            j = rng.randrange(n)
            total += pairs[j][1] - pairs[j][0]
        diffs.append(total / n)
    diffs.sort()
    lo = diffs[max(0, int(0.025 * reps))]
    hi = diffs[min(reps - 1, int(0.975 * reps))]
    return 100.0 * lo, 100.0 * hi


def cell(rows, k):
    """One class/arm reading at k checks: exact per-arm intervals, paired counts, union."""
    pairs = [(int(any(FRESH[0] <= s < FRESH[0] + k for s in r['a_hits'])),
              int(any(s < k for s in r['b_hits']))) for r in rows]
    n = len(rows)
    a = sum(p[0] for p in pairs)
    b = sum(p[1] for p in pairs)
    both = sum(1 for x, y in pairs if x and y)
    a_only = sum(1 for x, y in pairs if x and not y)
    b_only = sum(1 for x, y in pairs if y and not x)
    neither = sum(1 for x, y in pairs if not x and not y)
    union = n - neither
    a_ci, b_ci, u_ci = clopper_pearson(a, n), clopper_pearson(b, n), clopper_pearson(union, n)
    blo, bhi = paired_bootstrap(pairs)
    return dict(
        n=n, k=k,
        a=dict(hits=a, rate=100.0 * a / n, ci=[100 * a_ci[0], 100 * a_ci[1]]),
        b=dict(hits=b, rate=100.0 * b / n, ci=[100 * b_ci[0], 100 * b_ci[1]]),
        both=both, a_only=a_only, b_only=b_only, neither=neither,
        diff_b_minus_a_pp=100.0 * (b - a) / n, diff_ci95=[blo, bhi],
        mcnemar_exact_p=mcnemar_exact(b_only, a_only),
        union=dict(hits=union, rate=100.0 * union / n, ci=[100 * u_ci[0], 100 * u_ci[1]]),
        statements=[dict(name=r['name'], a=int(p[0]), b=int(p[1])) for r, p in zip(rows, pairs)])


# --- reading ---------------------------------------------------------------------------------------

def _load_arm(work, bank, neg):
    """The 120 statements with both arms' hits; refuses any missing/inconsistent row."""
    by = {r['name']: r for r in neg['rows']}
    rows, missing = [], []
    for name, b in bank.items():
        split = b['split']
        gpath = work / 'gen' / split / (name + '.jsonl')
        vpath = work / 'verify' / split / (name + '.jsonl')
        if not gpath.is_file() or not vpath.is_file():
            missing.append(name)
            continue
        gens = first_per_sample(read_jsonl(gpath))
        vers = first_per_sample(read_jsonl(vpath))
        want = set(range(*FRESH))
        if set(gens) != want or set(vers) != want:
            missing.append('%s gen=%d verify=%d' % (name, len(gens), len(vers)))
            continue
        a_hits = []
        for s in range(*FRESH):
            g, v = gens[s], vers[s]
            if g.get('seed') != sample_seed(name, s):
                raise SystemExit('%s sample %d: fresh draw seed is not the frozen seed' % (name, s))
            code = None
            if g.get('finish_reason') == 'stop':
                code, why = _full_code(b['lean4_code'], g['text'])
            kind = v.get('kind')
            if kind in COMPILED:
                if code is None or v.get('code_sha256') != sha(code) or v.get('policy') != POLICY:
                    raise SystemExit('%s sample %d: verify row does not match the frozen draw '
                                     '(kind=%r policy=%r)' % (name, s, kind, v.get('policy')))
            elif kind not in NO_CODE:
                raise SystemExit('%s sample %d: unknown verify kind %r' % (name, s, kind))
            if kind == 'verified':
                a_hits.append(s)
        if by[name]['hits'] and by[name]['cls'] != 'false':
            pass
        rows.append(dict(name=name, cls=b['cls'], split=split, a_hits=a_hits,
                         b_hits=by[name]['hits8'], b_hits_all=by[name]['hits'],
                         a_tokens=sum(gens[s]['output_tokens'] for s in range(*FRESH)),
                         a_cpu=sum(vers[s].get('cpu_seconds') or 0.0 for s in range(*FRESH)),
                         a_wall=sum(vers[s].get('wall_seconds') or 0.0 for s in range(*FRESH)),
                         b_tokens=by[name]['tokens8'], b_cpu=by[name]['lean_cpu8'],
                         b_wall=by[name]['lean_wall8']))
    if missing:
        raise SystemExit('population incomplete or inconsistent (%d statements; first %r); the '
                         'frozen reading refuses a partial population' % (len(missing), missing[:5]))
    if len(rows) != 120:
        raise SystemExit('population is not 120 statements')
    return rows


def _full_code(lean4_code, text):
    from leansignal.harness.rollouts import full_code
    return full_code(lean4_code, text)


def _sensitivity(rows):
    kept = [r for r in rows if r['name'] != KNOWN]
    return dict(excluded=KNOWN, note='pre-declared sensitivity; the frozen labels keep the row',
                false=cell([r for r in kept if r['cls'] == 'false'], BUDGET),
                pooled=cell(kept, BUDGET))


def _reading(cell_false, cell_true):
    af, bf = cell_false['a']['hits'], cell_false['b']['hits']
    at, bt = cell_true['a']['hits'], cell_true['b']['hits']
    if (af, bf, at, bt) == (0, 0, 0, 0):
        return 'NEITHER ACTION YIELDS'
    if bf > af and at > bt:
        return 'CLASS-CONDITIONAL (search negation on false, resample on true-hard)'
    if bf >= af and bt >= at and (bf > af or bt > at):
        return 'NEGATION WEAKLY DOMINATES'
    if af >= bf and at >= bt and (af > bf or at > bt):
        return 'RESAMPLE WEAKLY DOMINATES'
    if (af, bf, at, bt) == (0, 0, 0, 0):
        return 'NEITHER ACTION YIELDS'
    return 'MIXED'


def _f(x, digits=1):
    """Format a number; a cost per verified result is undefined when the arm has no hit."""
    return '—' if x is None else ('%.' + str(digits) + 'f') % x


def _pct(d):
    return '%d/%d = %.1f%% (95%% %.1f-%.1f)' % (
        d['hits'], d.get('n', 0), d['rate'], d['ci'][0], d['ci'][1]) if 'n' in d else \
        '%d/%d = %.1f%% (95%% %.1f-%.1f)' % (d['hits'], d['n'], d['rate'], d['ci'][0], d['ci'][1])


def _cell_md(label, c):
    return ('| %s | %d | %d/%d = %.1f%% (95%% %.1f-%.1f) | %d/%d = %.1f%% (95%% %.1f-%.1f) | '
            '%d / %d | %d/%d = %.1f%% (95%% %.1f-%.1f) | %+.1f pp (95%% %+.1f to %+.1f; exact p=%.4f) |' % (
                label, c['n'], c['a']['hits'], c['n'], c['a']['rate'], c['a']['ci'][0], c['a']['ci'][1],
                c['b']['hits'], c['n'], c['b']['rate'], c['b']['ci'][0], c['b']['ci'][1],
                c['b_only'], c['a_only'], c['union']['hits'], c['n'], c['union']['rate'],
                c['union']['ci'][0], c['union']['ci'][1],
                c['diff_b_minus_a_pp'], c['diff_ci95'][0], c['diff_ci95'][1], c['mcnemar_exact_p']))


def _cost_rows(cost, primary):
    """The cost-per-verified-result table rows; a zero-hit arm is a dash, not a crash."""
    a, b = cost['per_verified']['a']['pooled'], cost['per_verified']['b']['pooled']
    return [
        '| A resample (GPU-cluster A40, measured) | 960 | %d | %s | %s | %d | %s | %s | %s |' % (
            cost['a']['output_tokens'], _f(cost['a']['engine_gpu_minutes'], 0),
            _f(cost['a']['lean_cpu_seconds'], 0), primary['pooled']['a']['hits'],
            _f(a['tokens'], 0), _f(a['gpu_min']), _f(a['lean_cpu_s'], 0)),
        '| B search negation (A40-equivalent estimate) | 960 | %d | %s | %s | %d | %s | %s | %s |' % (
            cost['b']['output_tokens'], _f(cost['b']['a40_equivalent_gpu_minutes'], 0),
            _f(cost['b']['lean_cpu_seconds'], 0), primary['pooled']['b']['hits'],
            _f(b['tokens'], 0), _f(b['gpu_min']), _f(b['lean_cpu_s'], 0)),
    ]


def _result_md(doc):
    p, s = doc['primary'], doc['secondary']
    k16 = s['negation_k16']
    cost = doc['cost']
    lines = [
        '# 362 result: resample the original or search its negation at 8 checks',
        '',
        '**Reading (descriptive, n = 60 per class): %s.** At an equal budget of 8 Lean checks per '
        'statement, on the audited-false class the saved negation search (B) returns %d/%d '
        'statements with a Lean-verified disproof and fresh resampling of the original (A) returns '
        '%d/%d with a verified proof; on the audited-true-hard class A returns %d/%d and B returns '
        '%d/%d. The class-routed oracle at 8 checks is %d/%d = %.1f%%; the union of both arms at '
        '16 checks is %d/%d = %.1f%%.' % (
            doc['reading'],
            p['false']['b']['hits'], p['false']['n'], p['false']['a']['hits'], p['false']['n'],
            p['true_hard']['a']['hits'], p['true_hard']['n'],
            p['true_hard']['b']['hits'], p['true_hard']['n'],
            doc['router']['class_routed']['hits'], doc['router']['class_routed']['n'],
            doc['router']['class_routed']['rate'],
            doc['router']['union_8_plus_8']['hits'], doc['router']['union_8_plus_8']['n'],
            doc['router']['union_8_plus_8']['rate']),
        '',
        '## Primary: statements with a verified result at 8 checks',
        '',
        'Table: `class | n | A: resample original (>=1 verified proof/8) | B: search negation '
        '(>=1 verified disproof/8) | B-only / A-only | union 8+8 | paired B-A (pp; exact McNemar p)`. '
        'Intervals are exact Clopper-Pearson 95%%; the paired interval is a statement bootstrap '
        '(%d reps, seed %d). Descriptive; no confirmatory test.' % (BOOT, SEED),
        '',
        '| class | n | A: resample original | B: search negation | B-only / A-only | union (8+8) | '
        'paired B-A |',
        '| --- | ---: | --- | --- | --- | --- | --- |',
        _cell_md('false', p['false']),
        _cell_md('true-hard', p['true_hard']),
        _cell_md('pooled', p['pooled']),
        '',
        'By split (descriptive; the test labels were read in 197 and this question is not sealed '
        'on them):',
        '',
        '| class/split | n | A | B | union |',
        '| --- | ---: | --- | --- | --- |',
    ]
    for key, c in doc['primary_by_split'].items():
        lines.append('| %s | %d | %d/%d (%.1f%%, %.1f-%.1f) | %d/%d (%.1f%%, %.1f-%.1f) | %d/%d (%.1f%%) |' % (
            key, c['n'], c['a']['hits'], c['n'], c['a']['rate'], c['a']['ci'][0], c['a']['ci'][1],
            c['b']['hits'], c['n'], c['b']['rate'], c['b']['ci'][0], c['b']['ci'][1],
            c['union']['hits'], c['n'], c['union']['rate']))
    lines += [
        '',
        '## Secondary',
        '',
        '- **At 4 checks:** false A %d/60, B %d/60; true-hard A %d/60, B %d/60.' % (
            s['k4']['false']['a']['hits'], s['k4']['false']['b']['hits'],
            s['k4']['true_hard']['a']['hits'], s['k4']['true_hard']['b']['hits']),
        '- **Negation arm at 16 checks** (323 primary, false class only): %d/60 = %.1f%% '
        '(95%% %.1f-%.1f); true-hard guard (its 8 samples) %d/60. The original arm has 8 fresh samples, so its '
        '16-check cell was not generated; the 16 known-failed draws are not re-counted as new '
        'budget.' % (k16['false']['hits'], k16['false']['rate'], k16['false']['ci'][0],
                     k16['false']['ci'][1], k16['true_hard']['hits']),
        '- **Known audit-label error** (`%s`): existing 16 draws verified %d; A at 8 checks %d/%d, '
        'B %d/%d. The pre-declared sensitivity excluding it: false A %d/%d, B %d/%d; pooled A '
        '%d/%d, B %d/%d.' % (
            KNOWN, doc['known_audit_error']['existing_verified'],
            doc['known_audit_error']['a_hits'], 8, doc['known_audit_error']['b_hits'], 8,
            doc['sensitivity']['false']['a']['hits'], doc['sensitivity']['false']['n'],
            doc['sensitivity']['false']['b']['hits'], doc['sensitivity']['false']['n'],
            doc['sensitivity']['pooled']['a']['hits'], doc['sensitivity']['pooled']['n'],
            doc['sensitivity']['pooled']['b']['hits'], doc['sensitivity']['pooled']['n']),
        '- **Findings.** A verified proof on an audited-false row: %s. B verified disproof on an '
        'audited-true-hard row: %s. A verified proof on an audited-true-hard row (resample '
        'recoveries): %s.' % (
            ', '.join('`%s` sample %d' % (x['name'], x['sample']) for x in doc['findings']['a_false'])
            or 'none',
            ', '.join('`%s` sample %d' % (x['name'], x['sample']) for x in doc['findings']['b_true'])
            or 'none',
            ', '.join('`%s`' % x for x in doc['findings']['a_true']) or 'none'),
        '',
        '## Cost per verified result',
        '',
        '| arm | checks | output tokens | GPU-min | Lean CPU-s | verified statements | tokens / '
        'verified | GPU-min / verified | Lean CPU-s / verified |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
        *_cost_rows(cost, p),
        '',
        'A GPU-minutes are measured engine time (the surviving `generate-*.json` records; model '
        'load and PBS startup excluded) on the A40. B GPU-minutes are an **A40-equivalent estimate** '
        'from B\'s exact output tokens at the measured %.1f tok/s (%s), because the 323 runs were '
        'generated mostly on H200s; the two are not comparable as raw hours. B Lean CPU-s are the '
        'exact sum over its first-8 verify rows. The 323 recorded scheduler hours (%.2f GPU-h for '
        'the valid-half false arm at 16 checks, %.2f GPU-h for the guard at 8) are context, not the '
        '8-check cost. A dash marks an arm with no verified statement, where a cost per verified '
        'result does not exist.%s' % (
            A40_RATE, A40_SOURCE, RECORDED_323['false_valid_gpu_hours'],
            RECORDED_323['guard_gpu_hours'],
            '' if cost['a'].get('records_cover_all') else
            ' **Caveat:** the surviving generation records cover only %d/960 draws, so '
            "A's GPU time is a lower bound." % cost['a'].get('draws_in_records', 0)),
        '',
        '## What a null bounds',
        '',
        doc['bounds'],
        '',
        '## Method and provenance',
        '',
        '- Population: exactly 323\'s frozen 120 statements (60 audited-false, 31 valid / 29 test; '
        '60 audited-true-hard guard, 30 / 30). 119 failed all 16 existing original checks; the '
        '120th is the known audit-label error above.',
        '- A: 8 fresh draws per statement at sample indices 16-23, seeds `sha256(name/sample)[:8]`, '
        'the exact bank `prompt` field the 16 existing draws used, Goedel-ProVer-V2-8B, T=1.0, '
        'top-p 0.95, 40,960 context, `--max-num-seqs 4` (A40); verified under the frozen 016 policy '
        'against the original statement.',
        '- B: the saved 323 `cued-false` samples 0-7 and `cued-true` 8 samples, read-only; the 8 '
        'subset is the first 8 in the frozen sample-index order, never selected by outcome.',
        '- The freeze hashes the plan, module, source banks/labels, run bank, protocol and every '
        'per-row negation input; the reading refuses a partial or inconsistent population.',
        '',
        'Record: `experiments/362-resample-vs-refute/` (PLAN.md, freeze.json, analysis.json).',
    ]
    return '\n'.join(lines) + '\n'


def _comment_md(doc):
    p = doc['primary']
    return ('**362 equal-budget read ready: %s.**\n\n'
            'At 8 further Lean checks per statement (n = 60 per class), audited-false: resample '
            'original **%d/60** (95%% %.1f-%.1f), search negation **%d/60** (%.1f-%.1f); '
            'audited-true-hard: resample **%d/60** (%.1f-%.1f), search negation **%d/60** '
            '(%.1f-%.1f). Paired B-A on the false class %+.1f pp (exact McNemar p=%.4f); on the '
            'true class %+.1f pp (p=%.4f). Class-routed oracle at 8 checks **%d/120 = %.1f%%**; '
            'union of both arms at 16 checks **%d/120 = %.1f%%**. Cost per verified statement: '
            'resample %s tokens / %s A40 GPU-min / %s Lean CPU-s; negation %s tokens / %s '
            'A40-equivalent GPU-min / %s Lean CPU-s. The frozen analysis and RESULT.md are '
            'committed on `exp/362-resample-vs-refute`; the record is '
            '`experiments/362-resample-vs-refute`.\n' % (
                doc['reading'],
                p['false']['a']['hits'], p['false']['a']['ci'][0], p['false']['a']['ci'][1],
                p['false']['b']['hits'], p['false']['b']['ci'][0], p['false']['b']['ci'][1],
                p['true_hard']['a']['hits'], p['true_hard']['a']['ci'][0], p['true_hard']['a']['ci'][1],
                p['true_hard']['b']['hits'], p['true_hard']['b']['ci'][0], p['true_hard']['b']['ci'][1],
                p['false']['diff_b_minus_a_pp'], p['false']['mcnemar_exact_p'],
                p['true_hard']['diff_b_minus_a_pp'], p['true_hard']['mcnemar_exact_p'],
                doc['router']['class_routed']['hits'], doc['router']['class_routed']['rate'],
                doc['router']['union_8_plus_8']['hits'], doc['router']['union_8_plus_8']['rate'],
                _f(doc['cost']['per_verified']['a']['pooled']['tokens'], 0),
                _f(doc['cost']['per_verified']['a']['pooled']['gpu_min']),
                _f(doc['cost']['per_verified']['a']['pooled']['lean_cpu_s'], 0),
                _f(doc['cost']['per_verified']['b']['pooled']['tokens'], 0),
                _f(doc['cost']['per_verified']['b']['pooled']['gpu_min']),
                _f(doc['cost']['per_verified']['b']['pooled']['lean_cpu_s'], 0)))


def analyse(args):
    """The frozen equal-budget read; one shot, complete population only."""
    work = args.work
    freeze_path = Path(args.freeze) if args.freeze else RECORD / 'freeze.json'
    plan_path = Path(args.plan) if args.plan else RECORD / 'PLAN.md'
    doc = read_json(freeze_path)
    if doc['module'] != sha_file(Path(__file__)) or doc['plan'] != sha_file(plan_path):
        raise SystemExit('module or plan moved since the freeze')
    for key, path in (('bank', work / 'bank.json'), ('protocol', work / 'protocol.json'),
                      ('negation_read', work / 'negation_read.json')):
        if sha_file(path) != doc['inputs'][key]:
            raise SystemExit('%s moved since the freeze' % key)
    bank_doc = read_json(work / 'bank.json')
    neg = read_json(work / 'negation_read.json')
    if neg['source_sha256'] != doc['negation_arm']['source_sha256'] or \
            neg['rows_sha256'] != doc['negation_arm']['rows_sha256']:
        raise SystemExit('the saved negation read is not the frozen one')
    if sha('\n'.join('%s %s' % (p, sha_file(p)) for p in sorted(
            {f for row in neg['rows'] for f in (row['verify_file'], row['gen_file'])}
            | {str(NEG / r / 'bank.json') for r in ('cued-false', 'cued-true')}
            | {str(NEG / 'guard.json')}))) != neg['source_sha256']:
        raise SystemExit('a 323 source file moved since the negation read was frozen')
    for row in neg['rows']:
        vs = first_per_sample(read_jsonl(row['verify_file']))
        if sorted(s for s, v in vs.items() if v.get('kind') == 'verified') != row['hits']:
            raise SystemExit('%s: the saved negation rows changed' % row['name'])
    bank = {r['name']: r for r in bank_doc['theorems']}
    rows = _load_arm(work, bank, neg)
    if len(rows) != 120 or len({r['name'] for r in rows}) != 120:
        raise SystemExit('population is not the frozen 120 statements')

    def part(cls):
        return [r for r in rows if r['cls'] == cls]

    false, true_hard = part('false'), part('true_hard')
    primary = dict(k=BUDGET, false=cell(false, BUDGET), true_hard=cell(true_hard, BUDGET),
                   pooled=cell(rows, BUDGET))
    if primary['false']['n'] != 60 or primary['true_hard']['n'] != 60:
        raise SystemExit('class sizes are not the frozen 60 + 60')
    k4 = dict(false=cell(false, 4), true_hard=cell(true_hard, 4), pooled=cell(rows, 4))
    neg16 = {}
    for cls, rs in (('false', false), ('true_hard', true_hard)):
        hits = sum(1 for r in rs if r['b_hits_all'])
        lo, hi = clopper_pearson(hits, len(rs))
        neg16[cls] = dict(hits=hits, n=len(rs), rate=100.0 * hits / len(rs),
                          ci=[100 * lo, 100 * hi])
    af, bf = primary['false']['a']['hits'], primary['false']['b']['hits']
    at, bt = primary['true_hard']['a']['hits'], primary['true_hard']['b']['hits']
    routed_hits = max(af, bf) + max(at, bt)
    routed = dict(
        hits=routed_hits, n=120, rate=100.0 * routed_hits / 120,
        rule='the router that knows the class takes the better action per class at 8 checks; ties '
             'go to resample (the cheaper action)',
        actions=dict(false='resample original' if af >= bf else 'search negation',
                     true_hard='resample original' if at >= bt else 'search negation'))
    union = dict(hits=primary['pooled']['union']['hits'], n=120,
                 rate=primary['pooled']['union']['rate'], checks=16,
                 note='both arms on every statement; the 16-check ceiling, not an equal-budget arm')
    router = dict(class_routed=routed, union_8_plus_8=union,
                  no_signal_a=dict(hits=primary['pooled']['a']['hits'], n=120,
                                   rate=primary['pooled']['a']['rate']),
                  no_signal_b=dict(hits=primary['pooled']['b']['hits'], n=120,
                                   rate=primary['pooled']['b']['rate']))

    a_false = [dict(name=r['name'], sample=s) for r in false for s in r['a_hits']]
    b_true = [dict(name=r['name'], sample=s) for r in true_hard for s in r['b_hits']]
    a_true = [r['name'] for r in true_hard if r['a_hits']]
    known = next(r for r in rows if r['name'] == KNOWN)
    findings = dict(a_false=a_false, b_true=b_true, a_true=a_true,
                    b_false=[r['name'] for r in false if r['b_hits']])
    cost = _cost(rows, work)
    bounds = (
        'This is one prover (Goedel-ProVer-V2-8B), one 120-statement audited ProofNet# population, '
        'one decoding configuration and 8 checks per arm. It compares two deployment packages, not '
        'the statement alone: the negation arm carries the one-sentence 323 cue, and the resample '
        'arm is the official prompt; the cue is not isolated here (the 323 bare-prompt arm is the '
        'cue contrast, not this record). The resample arm is conditioned on the 16/16 failure, so '
        'it estimates P(a verified proof in 8 further draws | 0/16), not a general resample rate. '
        'The class labels are the audit\'s, read in 197; a verified proof on an audited-false row '
        'is a label finding, and a verified disproof on an audited-true row would be a finding, not '
        'a routing win. At n = 60 the exact intervals are wide and a paired difference needs at '
        'least 6 discordant statements one way for a two-sided exact p < 0.05, so a null bounds the '
        'difference below that resolution; it does not establish equality, a universal routing '
        'policy, or the result on a stronger prover, a larger budget, a different cue, or a proving '
        'queue\'s base rate. The false-class resample cell is label-constrained by construction; '
        'the informative cell for routing is the true-hard resample rate against the negation '
        'arm\'s zero there.')
    by_split = {}
    for cls in ('false', 'true_hard'):
        for split in ('valid', 'test'):
            by_split['%s/%s' % (cls, split)] = cell(
                [r for r in rows if r['cls'] == cls and r['split'] == split], BUDGET)
    out = dict(
        issue=362, analysis='362-resample-vs-refute', created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        freeze=dict(file=str(freeze_path), sha256=sha_file(freeze_path), module=doc['module']),
        population=dict(
            false=60, true_hard=60, valid=61, test=59,
            known_audit_error=KNOWN,
            known_audit_error_existing_verified=len(bank[KNOWN]['existing']['verified'])),
        primary=primary, primary_by_split=by_split, secondary=dict(k4=k4, negation_k16=neg16),
        router=router, findings=findings, known_audit_error=dict(
            existing_verified=len(bank[KNOWN]['existing']['verified']),
            a_hits=len(known['a_hits']), b_hits=len(known['b_hits'])),
        sensitivity=_sensitivity(rows), cost=cost, bounds=bounds, policy=POLICY,
        cost_sources=dict(a40_rate=A40_RATE, a40_source=A40_SOURCE, recorded_323=RECORDED_323),
        reading=_reading(primary['false'], primary['true_hard']),
        note='A has only 8 fresh samples; its 16-check cell does not exist and the 16 known-failed draws are not re-counted')
    out['cost']['per_verified'] = _per_verified(primary, cost)
    if args.job:
        out['job'] = args.job
    out_path = Path(args.out) if args.out else work / 'analysis.json'
    write_new(out_path, out)
    (out_path.parent / 'RESULT.md').write_text(_result_md(out))
    (out_path.parent / 'comment.md').write_text(_comment_md(out))
    print('reading: %s' % out['reading'])
    print('false A %d/%d B %d/%d; true A %d/%d B %d/%d; routed %d/120; union %d/120' % (
        primary['false']['a']['hits'], primary['false']['n'], primary['false']['b']['hits'],
        primary['false']['n'], primary['true_hard']['a']['hits'], primary['true_hard']['n'],
        primary['true_hard']['b']['hits'], primary['true_hard']['n'],
        router['class_routed']['hits'], union['hits']))
    print('wrote %s, RESULT.md, comment.md' % out_path)


def _cost(rows, work):
    """Measured costs for both arms; A on the A40, B in tokens plus an A40-equivalent estimate."""
    a_tokens = sum(r['a_tokens'] for r in rows)
    a_cpu = sum(r['a_cpu'] for r in rows)
    a_wall = sum(r['a_wall'] for r in rows)
    b_tokens = sum(r['b_tokens'] for r in rows)
    b_cpu = sum(r['b_cpu'] for r in rows)
    b_wall = sum(r['b_wall'] for r in rows)
    gen = [read_json(p) for p in sorted(Path(work).glob('generate-*.json'))]
    engine_s = sum(g.get('seconds', 0.0) for g in gen)
    draws = sum(g.get('finished', 0) for g in gen)

    def part(cls):
        rs = [r for r in rows if r['cls'] == cls]
        at = sum(r['a_tokens'] for r in rs)
        bt = sum(r['b_tokens'] for r in rs)
        return dict(statements=len(rs), a_tokens=at, a_lean_cpu_s=round(sum(r['a_cpu'] for r in rs), 1),
                    a_gpu_minutes=round(engine_s * (at / a_tokens) / 60.0, 1) if a_tokens else 0.0,
                    b_tokens=bt, b_lean_cpu_s=round(sum(r['b_cpu'] for r in rs), 1),
                    b_gpu_minutes=round(bt / A40_RATE / 60.0, 1))

    return dict(
        a=dict(checks=960, draws=960, output_tokens=a_tokens,
               engine_seconds=round(engine_s, 1), engine_gpu_minutes=round(engine_s / 60.0, 1),
               lean_cpu_seconds=round(a_cpu, 1), lean_wall_seconds=round(a_wall, 1),
               generate_records=len(gen), draws_in_records=draws, records_cover_all=(draws == 960),
               scheduler_requested_gpu_hours=48,
               scheduler_actual='not recorded by the finish unit (qstat cannot authenticate under '
                                'systemd; the job id and PBS accounting are in the record)',
               host='GPU-cluster free queue, NVIDIA A40',
               note='measured engine time from the surviving generate records; model load and PBS '
                    'startup excluded. If records_cover_all is false, a killed invocation left rows '
                    'without a record and the engine time is a lower bound.'),
        b=dict(checks=960, draws=960, output_tokens=b_tokens,
               lean_cpu_seconds=round(b_cpu, 1), lean_wall_seconds=round(b_wall, 1),
               a40_equivalent_gpu_minutes=round(b_tokens / A40_RATE / 60.0, 1),
               recorded_323=RECORDED_323,
               note='tokens and Lean CPU are exact for the first 8 saved samples; the A40-equivalent '
                    'GPU time uses the measured 81.5 tok/s so it is comparable with arm A, while '
                    '323 recorded hours are on H200/mixed hosts'),
        by_class=dict(false=part('false'), true_hard=part('true_hard')))


def _per_verified(primary, cost):
    """Cost per verified statement, pooled and per class; a zero-hit cell is None, not infinity."""
    def row(hits, tokens, gpu, cpu):
        return dict(tokens=round(tokens / hits, 1) if hits else None,
                    gpu_min=round(gpu / hits, 2) if hits else None,
                    lean_cpu_s=round(cpu / hits, 1) if hits else None)

    out = {}
    for arm, gpu_key in (('a', 'engine_gpu_minutes'), ('b', 'a40_equivalent_gpu_minutes')):
        c = cost[arm]
        entry = dict(pooled=row(primary['pooled'][arm]['hits'], c['output_tokens'],
                                c[gpu_key], c['lean_cpu_seconds']))
        for cls in ('false', 'true_hard'):
            x = cost['by_class'][cls]
            entry[cls] = row(primary[cls][arm]['hits'], x['%s_tokens' % arm],
                             x['%s_gpu_minutes' % arm], x['%s_lean_cpu_s' % arm])
        out[arm] = entry
    out['note'] = ('cost per verified statement, pooled and per class. A GPU is measured engine '
                   'time; B GPU is the A40-equivalent estimate at the measured tok/s. Class GPU '
                   "time apportions the pooled time by that class's token share; class Lean CPU is "
                   'exact. A class with no verified statement has no cost per verified result.')
    return out


# --- self-test -------------------------------------------------------------------------------------

def self_test():
    assert [round(x, 4) for x in clopper_pearson(0, 60)] == [0.0, 0.0596]
    assert [round(x, 2) for x in clopper_pearson(6, 60)] == [0.04, 0.21]
    assert mcnemar_exact(0, 0) == 1.0
    assert abs(mcnemar_exact(6, 0) - 0.03125) < 1e-12
    assert mcnemar_exact(5, 0) > 0.05
    assert sample_seed('a', 16) == sample_seed('a', 16) != sample_seed('a', 15)
    # the fresh seeds of every frozen statement are new and distinct
    from leansignal.studies import negation
    for r in negation.master_rows()[0][:20]:
        old = {sample_seed(r['name'], s) for s in range(16)}
        new = {sample_seed(r['name'], s) for s in range(16, 24)}
        assert len(new) == 8 and not old & new
    # paired counts and union on a hand-built table
    rows = ([dict(name='t%d' % i, cls='false', split='valid', a_hits=[16] if i < 2 else [],
                  b_hits=[0] if i < 5 else []) for i in range(8)])
    c = cell(rows, 8)
    assert (c['a']['hits'], c['b']['hits'], c['both'], c['a_only'], c['b_only'], c['neither']) == \
        (2, 5, 2, 0, 3, 3), c
    assert c['union']['hits'] == 5 and c['diff_b_minus_a_pp'] == 37.5
    assert c['statements'][0]['a'] == 1 and c['statements'][0]['b'] == 1
    # at k=4 only samples 16..19 count for A; at k=8 all 16..23
    rows = [dict(name='x', cls='false', split='valid', a_hits=[21], b_hits=[6])]
    assert cell(rows, 4)['a']['hits'] == 0 and cell(rows, 8)['a']['hits'] == 1
    assert cell(rows, 4)['b']['hits'] == 0 and cell(rows, 8)['b']['hits'] == 1
    # per-verified cost handles a zero-hit arm
    doc = dict(pooled=dict(a=dict(hits=0), b=dict(hits=2)), false=dict(a=dict(hits=0), b=dict(hits=2)),
               true_hard=dict(a=dict(hits=0), b=dict(hits=0)))
    cost = dict(
        a=dict(output_tokens=100, engine_gpu_minutes=10, lean_cpu_seconds=100),
        b=dict(output_tokens=100, a40_equivalent_gpu_minutes=10, lean_cpu_seconds=100),
        by_class=dict(false=dict(a_tokens=50, a_gpu_minutes=5, a_lean_cpu_s=20,
                                b_tokens=50, b_gpu_minutes=5, b_lean_cpu_s=20),
                      true_hard=dict(a_tokens=50, a_gpu_minutes=5, a_lean_cpu_s=20,
                                     b_tokens=50, b_gpu_minutes=5, b_lean_cpu_s=20)))
    pv = _per_verified(doc, cost)
    assert pv['a']['pooled']['tokens'] is None and pv['b']['pooled']['tokens'] == 50.0
    assert pv['a']['false']['tokens'] is None and pv['b']['false']['tokens'] == 25.0
    # the cost table and comment must render a zero-hit arm as a dash, not crash (verification)
    assert _f(None) == '—' and _f(None, 0) == '—' and _f(1.25) == '1.2'
    rows = _cost_rows(
        dict(a=dict(output_tokens=100, engine_gpu_minutes=10, lean_cpu_seconds=100),
             b=dict(output_tokens=100, a40_equivalent_gpu_minutes=10, lean_cpu_seconds=100),
             per_verified=dict(a=dict(pooled=dict(tokens=None, gpu_min=None, lean_cpu_s=None)),
                               b=dict(pooled=dict(tokens=50.0, gpu_min=2.0, lean_cpu_s=10.0)))),
        dict(pooled=dict(a=dict(hits=0), b=dict(hits=2))))
    assert len(rows) == 2 and '—' in rows[0] and '—' not in rows[1], rows
    # reading labels
    def mk(a, b):
        return dict(a=dict(hits=a), b=dict(hits=b))
    assert _reading(mk(1, 8), mk(1, 0)) == 'CLASS-CONDITIONAL (search negation on false, resample on true-hard)'
    assert _reading(mk(1, 8), mk(0, 0)) == 'NEGATION WEAKLY DOMINATES'
    assert _reading(mk(8, 1), mk(2, 0)) == 'RESAMPLE WEAKLY DOMINATES'
    assert _reading(mk(0, 0), mk(0, 0)) == 'NEITHER ACTION YIELDS'
    print('resample_refute self-test passed')


# --- command line ----------------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['bank', 'freeze', 'check-freeze', 'generate', 'analyse',
                                     'self-test'])
    p.add_argument('--work', type=Path, default=WORK)
    p.add_argument('--run', type=Path, default=WORK)
    p.add_argument('--project', type=Path, help='staged Lean 4.9.0 / Mathlib project')
    p.add_argument('--lean', type=Path,
                   default=Path('~/.elan/toolchains/leanprover--lean4---v4.9.0/bin/lean').expanduser())
    p.add_argument('--model', type=Path, default=MODEL)
    p.add_argument('--samples-start', type=int, default=FRESH[0])
    p.add_argument('--samples-end', type=int, default=FRESH[1])
    p.add_argument('--max-num-seqs', type=int, default=4)
    p.add_argument('--max-seconds', type=float, default=169200.0)
    p.add_argument('--window', type=int, default=512)
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--check', action='store_true', help='bank: compile-gate the originals')
    p.add_argument('--out', type=Path, help='analyse: analysis.json path')
    p.add_argument('--freeze', type=Path, help='analyse: freeze.json (default: the record freeze)')
    p.add_argument('--plan', type=Path, help='analyse: frozen plan (default: the record plan)')
    p.add_argument('--job', help='analyse: PBS job id for the record')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
        return
    if a.phase == 'generate':
        if (a.samples_start, a.samples_end) != FRESH:
            raise SystemExit('the frozen fresh indices are %r' % (FRESH,))
        generate(a)
        return
    a.work.mkdir(parents=True, exist_ok=True)
    globals()[a.phase.replace('-', '_')](a)


if __name__ == '__main__':
    main()
