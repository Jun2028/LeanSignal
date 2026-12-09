#!/usr/bin/env python3
"""368: the resample rate on the full audited-true-hard failure population.

362 measures q8, the share of audited-true-hard statements that yield a verified proof in 8
fresh draws after failing 16, on 60 statements. The frozen deployment decision (362 DECISION.md)
turns that number into a rule: at the audited 19.5% false share a negation search beats
resampling iff q8 < 3.23%, and certifying negation needs q8's 95% upper bound below 1.44% -
about 255 zero-hit statements, more than the 248 audited-true 16-check failures that exist.
Sixty statements bound q8 at 6.0%, too wide to decide. This study measures the 188 statements
362's hash-selected guard does not cover, so the combined 248 give the tightest q8 the audited
bank admits, and records what that bound can and cannot certify.

The arm is the same as 362's resample (A) arm, on the same population, protocol, seeds and
verification policy; only the statement set changes, by complement of a hash rule fixed before
any outcome. No negation arm is generated: this record measures q8, the one number the decision
needs; the negation rate b_f is 323's frozen 8/60.

Phases (the work folder holds model text, proofs and timings; it stays outside Git):
  bank          (CPU)  188 original rows joined from the 009 hard bank, exact bank prompts
  compile       (Lean) compile-gate the 188 statements with `sorry`
  freeze        (CPU)  hash plan, module, sources, bank, protocol, compile gate
  check-freeze  (CPU)  re-hash the frozen inputs against the staged work folder
  analyse       (CPU)  the frozen q8 read and the pre-declared decision reading; complete only
  self-test     (CPU)  the arithmetic and the posterior, on synthetic counts

Generation and verification run through `python3 -m leansignal.harness.rollouts` on the work
folder (four `generate --shard K/4` jobs at samples 16-23, then `verify`); nothing here generates.
"""
import argparse
import json
import math
import os
import random
import time
from pathlib import Path

from leansignal.studies import negation, resample_refute as r362
from leansignal.studies.resample_refute import (FRESH, sha, sha_file, read_json, read_jsonl,
                                                write_new, sample_seed, first_per_sample,
                                                clopper_pearson)

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/368-resample-population'
PLAN = RECORD / 'PLAN.md'
NEED = 188                        # the population size, frozen before any sample
DRAWS = NEED * (FRESH[1] - FRESH[0])
SHARDS = 4
# 362's frozen decision inputs (experiments/362-resample-vs-refute/DECISION.md): the audited
# 16-check failure population's false share, and the negation arm's 8-check statement rate on the
# false class from 323's saved first eight draws. Both are frozen before this study's sample.
AUDIT = dict(false=60, audited=308)
B_F = dict(hits=8, n=60)
BUDGET = 8
POSTERIOR_REPS = 20000
POSTERIOR_SEED = 368


def population():
    """The 188 audited-true-hard statements outside 323's 60-statement guard, in name order."""
    master, counts = negation.master_rows()
    if counts['true_hard'] != 248:
        raise ValueError('the audited-true-hard population is not the frozen 248')
    guard = {r['name'] for r in negation.guard_sample(master)}
    if len(guard) != 60:
        raise ValueError('the 323 guard is not 60 statements')
    rows = [r for r in master if r['cls'] == 'true_hard' and r['name'] not in guard]
    rows.sort(key=lambda r: r['name'])
    if len(rows) != NEED or {r['name'] for r in rows} & guard:
        raise ValueError('the population is not the 188-statement complement')
    if sum(r['split'] == 'valid' for r in rows) != 93 or \
            sum(r['split'] == 'test' for r in rows) != 95:
        raise ValueError('the population split is not the frozen 93 + 95')
    return rows, counts, sorted(guard)


def bank_rows():
    """The 188 original-statement rows with the exact prompt and seeds the 16 existing draws used."""
    from leansignal.harness.rollouts import GOEDEL_PROMPT
    rows009 = {r['name']: r for r in read_json(negation.BANK_009)['theorems']}
    rows, _, _ = population()
    out = []
    for r in rows:
        if r['name'] not in rows009:
            raise ValueError('%s missing from the 009 bank' % r['name'])
        bank = rows009[r['name']]
        code, prompt = bank['lean4_code'], bank['prompt']
        formula = GOEDEL_PROMPT.format(statement=code.split(':= by')[0] + ':= by sorry')
        if prompt != formula:
            raise ValueError('%s: bank prompt is not the frozen official prompt' % r['name'])
        if bank.get('statement_sha256') != sha(code) or bank.get('theorem') != r['name']:
            raise ValueError('%s: 009 bank row is not the statement it names' % r['name'])
        existing = r362.existing_arm(r['name'], r['cls'], r['split'])
        if existing['verified']:
            raise ValueError('%s: existing 16 draws are not 0/16' % r['name'])
        old = {sample_seed(r['name'], s) for s in range(FRESH[0])}
        fresh = [sample_seed(r['name'], s) for s in range(*FRESH)]
        if len(set(fresh)) != len(fresh) or old & set(fresh):
            raise ValueError('%s: fresh sample seeds collide with the existing 16' % r['name'])
        out.append(dict(
            name=r['name'], family='proofnet', split=r['split'], cls=r['cls'], q4=r.get('q4'),
            theorem=bank['theorem'], lean4_code=code, prompt=prompt,
            statement_sha256=sha(code),
            source=dict(bank='009', file=str(negation.BANK_009),
                        sha256=sha_file(negation.BANK_009)),
            existing=dict(samples=16, verified=existing['verified'], kinds=existing['kinds'],
                          verify_file=existing['file'], verify_sha256=existing['sha256']),
            fresh=dict(samples=list(range(*FRESH)), seeds=fresh)))
    return out


def protocol():
    base = r362.protocol()
    return dict(
        base,
        study='368: the resample rate q8 on the full audited-true-hard failure population '
              '(extends 362\'s 60-statement arm to the 188 it does not cover)',
        issue=368,
        frozen='written before any sample at indices 16-23 of any of the 188 statements existed',
        negation_arm=dict(rule='no new negation generation; this record reads 362\'s frozen '
                               'true-hard A arm and 323\'s frozen 8/60 b_f for the decision'),
        bank='188 original rows joined from the frozen 009 hard bank; prompts are the exact bank '
             'fields the 16 existing draws used; see experiments/368-resample-population/PLAN.md')


# --- phases -----------------------------------------------------------------------------------------

def bank(args):
    """Write the run bank and protocol; optionally compile-gate the 188 statements."""
    work = args.work
    rows = bank_rows()
    _, counts, guard = population()
    doc = dict(
        study=protocol()['study'], issue=368, run='original',
        population=dict(classes=dict(true_hard=NEED, valid=93, test=95),
                        source='the 248 audited-true ProofNet# 16-check failures of 197, minus '
                               '323\'s 60-statement hash guard',
                        guard_rule="within each split, sort true_hard by sha256('negation-guard/'"
                                   "+name) and take the first 30; 362 measured those",
                        guard_sha256=sha('\n'.join(guard) + '\n'),
                        selection='complement of the guard rule, fixed before any outcome; no '
                                  'statement was chosen by its result'),
        sources=dict(labels=dict(file=str(negation.LABELS),
                                 sha256=sha_file(negation.LABELS)),
                     bank_009=dict(file=str(negation.BANK_009),
                                   sha256=sha_file(negation.BANK_009)),
                     bank_197=dict(file=str(negation.BANK_197),
                                   sha256=sha_file(negation.BANK_197))),
        samples_per_theorem=FRESH[1] - FRESH[0], sample_indices=list(FRESH), draws=DRAWS,
        shards=SHARDS, seed='sha256(name/sample)[:8]', order='bank order, by statement name',
        theorems=rows)
    if args.check:
        if args.project is None:
            raise SystemExit('compile gate needs --project')
        r362._compile(work, rows, args)
    write_new(work / 'bank.json', doc)
    write_new(work / 'protocol.json', protocol())
    print('bank: %d rows (93 valid, 95 test), %d draws' % (len(rows), DRAWS))


def generate(args):
    """Fresh samples 16-23 for one shard of both splits; resumes by (theorem, sample)."""
    import importlib.metadata
    import torch
    from transformers import AutoTokenizer
    from vllm import SamplingParams
    from leansignal.harness import rollouts
    from leansignal.harness.engine import generation_engine
    run = args.work
    protocol_doc = read_json(run / 'protocol.json')
    gen = protocol_doc['generation']
    bank = read_json(run / 'bank.json')['theorems']
    shard = None
    if args.shard:
        k, n = args.shard.split('/')
        shard = (int(k), int(n))
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    engine = generation_engine(args.model, gen['max_model_len'], args.max_num_seqs)
    started = time.monotonic()
    deadline = started + args.max_seconds
    totals = dict(finished=0, output_tokens=0)
    for split in ('valid', 'test'):
        theorems = rollouts.select_theorems([t for t in bank if t['split'] == split], shard, False)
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
        record = dict(split=split, family=None, samples=list(FRESH),
                      shard=args.shard, descending=False, theorems=len(theorems),
                      pending_at_start=pending, finished=stats['finished'],
                      output_tokens=stats['output_tokens'],
                      duplicates_discarded=stats['duplicates'],
                      skipped_already_written=stats['skipped'],
                      stopped_early=stats['stopped_early'], seconds=split_seconds,
                      gpu=torch.cuda.get_device_name(0), job=os.environ.get('PBS_JOBID'),
                      process_started_unix=time.time(), versions={
                          p: importlib.metadata.version(p)
                          for p in ('torch', 'transformers', 'vllm')})
        write_new(run / ('generate-%s-%d.json' % (split, time.time_ns())), record)
    print('finished %d samples, %d output tokens' % (totals['finished'],
                                                     totals['output_tokens']), flush=True)


def freeze_paths(work):
    return dict(plan=PLAN, module=Path(__file__),
                negation_module=Path(negation.__file__),
                labels=negation.LABELS, bank_009=negation.BANK_009,
                bank=work / 'bank.json', protocol=work / 'protocol.json',
                bank_summary=work / 'bank-summary.json', bank_check=work / 'bank-check.jsonl')


def freeze(args):
    work = args.work
    files = freeze_paths(work)
    missing = [k for k, p in files.items() if not Path(p).is_file()]
    if missing:
        raise SystemExit('missing freeze inputs: %r' % missing)
    check = read_jsonl(work / 'bank-check.jsonl')
    if len(check) != NEED or not all(r['passed'] for r in check):
        raise SystemExit('compile gate is not %d/%d passed' % (NEED, NEED))
    doc = dict(
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'), analysis='368-resample-population',
        issue=368, module=sha_file(Path(__file__)), plan=sha_file(PLAN),
        samples_per_theorem=FRESH[1] - FRESH[0], fresh_sample_indices=list(FRESH), draws=DRAWS,
        shards=SHARDS, classes=dict(true_hard=NEED, valid=93, test=95),
        inputs={k: sha_file(p) for k, p in files.items()},
        expected=dict(statements=NEED, gen_rows=DRAWS, verify_rows=DRAWS),
        read='q8 = share of the 188 statements with at least one verified result in 8 fresh '
             'draws; exact Clopper-Pearson 95%; combined with 362\'s frozen 60-statement arm '
             'by the pre-declared rule in PLAN.md')
    write_new(RECORD / 'freeze.json', doc)
    print('frozen: module %s, plan %s' % (doc['module'][:12], doc['plan'][:12]))


def check_freeze(args):
    work = args.work
    doc = read_json(RECORD / 'freeze.json')
    for k, p in freeze_paths(work).items():
        if sha_file(p) != doc['inputs'][k]:
            raise SystemExit('%s moved since the freeze' % k)
    if doc['module'] != sha_file(Path(__file__)) or doc['plan'] != sha_file(PLAN):
        raise SystemExit('module or plan moved since the freeze')
    print('check-freeze: all %d inputs match' % len(doc['inputs']))


# --- the read ---------------------------------------------------------------------------------------

def load_arm(work):
    """Per-statement hits over the 8 fresh draws; refuses a partial or inconsistent population."""
    bank = read_json(work / 'bank.json')
    rows = bank['theorems']
    if len(rows) != NEED or len({r['name'] for r in rows}) != NEED:
        raise SystemExit('the run bank is not the frozen 188 statements')
    out = []
    for r in rows:
        name, split = r['name'], r['split']
        gpath = work / 'gen' / split / (name + '.jsonl')
        vpath = work / 'verify' / split / (name + '.jsonl')
        gen = first_per_sample(read_jsonl(gpath)) if gpath.is_file() else {}
        ver = first_per_sample(read_jsonl(vpath)) if vpath.is_file() else {}
        missing = [s for s in range(*FRESH) if s not in gen or s not in ver]
        if missing:
            raise SystemExit('%s: draws %r are missing; the population is partial' % (name, missing))
        hits = [s for s in range(*FRESH) if ver[s].get('passed')]
        no_code = [s for s in range(*FRESH) if gen[s].get('finish_reason') != 'stop']
        out.append(dict(name=name, split=split, hits=hits, no_code=no_code,
                        output_tokens=sum(int(gen[s].get('output_tokens') or 0)
                                          for s in range(*FRESH)),
                        cpu_seconds=sum(float(ver[s].get('cpu_seconds') or 0)
                                        for s in range(*FRESH))))
    return out


def zero_upper(n, draws=BUDGET):
    """95% upper bound on the per-statement 8-check rate from n statements with zero hits."""
    per_draw = 1.0 - 0.025 ** (1.0 / (n * draws))
    return 1.0 - (1.0 - per_draw) ** draws


def break_even(q8, b_f):
    return q8 / (b_f + q8)


def conservative_verdict(k, n):
    """362 DECISION.md's rule at the audited false share: both arms' 95% bounds must agree."""
    p = AUDIT['false'] / AUDIT['audited']
    b_lo, b_hi = clopper_pearson(B_F['hits'], B_F['n'])
    lo, hi = clopper_pearson(k, n)
    negate_thr = p * b_lo / (1.0 - p)
    resample_thr = p * b_hi / (1.0 - p)
    if hi < negate_thr:
        verdict = 'NEGATION certified'
    elif lo > resample_thr:
        verdict = 'RESAMPLE certified'
    else:
        verdict = 'unresolved'
    return dict(p=p, q8=k / n, ci=[lo, hi], negate_threshold=negate_thr,
                resample_threshold=resample_thr, verdict=verdict,
                statements_for_negation=math.ceil(math.log(0.025) /
                                                  math.log(1.0 - negate_thr)))


def posterior(k, n, reps=POSTERIOR_REPS, seed=POSTERIOR_SEED):
    """P(p*b_f > (1-p)*q8 | counts), uniform priors on the three proportions.

    p is the false share of the audited 16-check failure population (60/308), b_f the negation
    arm's 8-check statement rate (8/60) and q8 this read's resample rate (k/n). The probability
    is the pre-declared decision reading in PLAN.md; it is not 362's conservative rule.
    """
    rng = random.Random(seed)
    beat = 0
    for _ in range(reps):
        p = rng.betavariate(AUDIT['false'] + 1, AUDIT['audited'] - AUDIT['false'] + 1)
        b_f = rng.betavariate(B_F['hits'] + 1, B_F['n'] - B_F['hits'] + 1)
        q8 = rng.betavariate(k + 1, n - k + 1)
        if p * b_f > (1.0 - p) * q8:
            beat += 1
    return beat / reps


def reading(hits, n):
    p = AUDIT['false'] / AUDIT['audited']
    b_f = B_F['hits'] / B_F['n']
    q8 = hits / n
    lo, hi = clopper_pearson(hits, n)
    return dict(hits=hits, n=n, q8=q8, ci=[lo, hi],
                q8_upper_zero=zero_upper(n) if hits == 0 else None,
                break_even=break_even(q8, b_f),
                break_even_at_p=p * b_f / (1.0 - p),
                conservative=conservative_verdict(hits, n),
                posterior_negation=posterior(hits, n))


def outcome_map(n):
    out = []
    for k in range(0, 13):
        lo, hi = clopper_pearson(k, n)
        out.append(dict(hits=k, n=n, rate=100.0 * k / n, ci=[100 * lo, 100 * hi],
                        conservative=conservative_verdict(k, n)['verdict'],
                        posterior_negation=posterior(k, n)))
    return out


def cost(rows, work):
    records = [read_json(p) for p in sorted(work.glob('generate-*.json'))]
    gpu_seconds = sum(r.get('seconds') or 0.0 for r in records)
    return dict(draws=len(rows) * (FRESH[1] - FRESH[0]),
                output_tokens=sum(r['output_tokens'] for r in rows),
                gpu_hours=gpu_seconds / 3600.0,
                lean_cpu_hours=sum(r['cpu_seconds'] for r in rows) / 3600.0,
                shards=len({r.get('shard') for r in records} - {None}) or SHARDS,
                records=len(records) or None)


def analyse(args):
    """The frozen q8 read and the pre-declared decision reading; complete population only."""
    work = args.work
    doc = read_json(RECORD / 'freeze.json')
    for key in ('bank', 'protocol'):
        if sha_file(work / (key + '.json')) != doc['inputs'][key]:
            raise SystemExit('%s moved since the freeze' % key)
    if doc['module'] != sha_file(Path(__file__)) or doc['plan'] != sha_file(PLAN):
        raise SystemExit('module or plan moved since the freeze')
    rows = load_arm(work)
    if len(rows) != NEED:
        raise SystemExit('the population is not the frozen 188 statements')
    hits = sum(1 for r in rows if r['hits'])
    primary = reading(hits, NEED)

    combined = None
    path = Path(args.analysis_362)
    if path.is_file():
        other = read_json(path)
        if other.get('analysis') != '362-resample-vs-refute':
            raise SystemExit('%s is not the 362 analysis' % path)
        th = other['primary']['true_hard']
        if th['n'] != 60:
            raise SystemExit('the 362 true-hard arm is not the frozen 60 statements')
        combined = reading(hits + th['a']['hits'], NEED + 60)
        combined['source'] = dict(record='362-resample-vs-refute', hits=th['a']['hits'], n=th['n'],
                                 analysis=str(path), analysis_sha256=sha_file(path))
        combined['conservative_362_60'] = conservative_verdict(th['a']['hits'], th['n'])

    out = dict(analysis='368-resample-population', issue=368,
               created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               inputs=dict(module=sha_file(Path(__file__)), plan=sha_file(PLAN),
                           bank=sha_file(work / 'bank.json'),
                           protocol=sha_file(work / 'protocol.json'),
                           freeze=sha_file(RECORD / 'freeze.json')),
               population=dict(true_hard=NEED, valid=93, test=95,
                               by_split={s: sum(1 for r in rows if r['split'] == s)
                                         for s in ('valid', 'test')}),
               primary=primary, combined=combined,
               secondary=dict(per_split={
                   s: reading(sum(1 for r in rows if r['split'] == s and r['hits']),
                              sum(1 for r in rows if r['split'] == s))
                   for s in ('valid', 'test')},
                   no_code_draws=sum(len(r['no_code']) for r in rows),
                   outcome_map=outcome_map(NEED + 60),
                   zero_statements_needed_for_conservative_certification=conservative_verdict(
                       0, NEED + 60)['statements_for_negation'],
                   audited_true_population=248),
               cost=cost(rows, work),
               bounds=(
                   'One prover (Goedel-ProVer-V2-8B), one audited ProofNet# population, one '
                   'decoding configuration and 8 further checks per statement, conditioned on '
                   'the 16/16 failure. It estimates P(verified in 8 further draws | 0/16), not a '
                   'general resample rate, not a proving queue and not another prover. The '
                   'conservative rule cannot certify negation at the audited 19.5% false share '
                   'even with all 248 statements: a zero result bounds q8 at 1.48% against a '
                   '1.44% threshold. The pre-declared posterior reading is the decision the '
                   'paper can state; the measured rate is the primary.'),
               reading=('NEGATION AHEAD'
                        if (combined or primary)['posterior_negation'] >= 0.95 else 'UNRESOLVED'))
    write_new(work / 'analysis.json', out)
    write_result(work, out)
    print(json.dumps(dict(reading=out['reading'], primary=dict(hits=primary['hits'],
                                                               n=primary['n'],
                                                               ci=primary['ci']),
                          combined=None if not combined else dict(hits=combined['hits'],
                                                                  n=combined['n'],
                                                                  ci=combined['ci'],
                                                                  posterior=combined[
                                                                      'posterior_negation']))))


def write_result(work, out):
    p = out['primary']
    c = out['combined']
    lines = ['# The frozen 368 read', '',
             '**%s.** Primary: **%d of %d** audited-true-hard statements yield a verified proof in '
             '8 fresh draws after failing 16 (**%.1f%%, exact 95%% %.1f-%.1f**).'
             % (out['reading'], p['hits'], p['n'], 100 * p['q8'], 100 * p['ci'][0],
                100 * p['ci'][1]), '']
    if c:
        lines += ['Combined with 362\'s frozen 60-statement arm: **%d of %d = %.1f%%** '
                  '(95%% %.1f-%.1f). The pre-declared posterior probability that a negation '
                  'search beats resampling at the audited false share is **%.3f**; the frozen '
                  'conservative rule reads **%s**.' % (
                      c['hits'], c['n'], 100 * c['q8'], 100 * c['ci'][0], 100 * c['ci'][1],
                      c['posterior_negation'], c['conservative']['verdict']), '']
        lines += ['| outcome | q8 | 95% | conservative | posterior P(negation) |',
                  '| --- | ---: | --- | --- | ---: |']
        for row in out['secondary']['outcome_map']:
            lines.append('| %d/%d | %.1f%% | %.1f-%.1f%% | %s | %.3f |' % (
                row['hits'], row['n'], row['rate'], row['ci'][0], row['ci'][1],
                row['conservative'], row['posterior_negation']))
        lines += ['']
    else:
        lines += ['The combined 248-statement reading waits on 362\'s frozen analysis; the '
                  '188-statement rate above is complete on its own.', '']
    lines += ['## What it bounds', '', out['bounds'], '',
              '## Compute', '',
              '- **Generation**: %d draws, %.0f GPU-min of A40 walltime across %s shard job(s), '
              '%.1fM output tokens.' % (out['cost']['draws'], 60 * out['cost']['gpu_hours'],
                                        out['cost']['shards'], out['cost']['output_tokens'] / 1e6),
              '- **Verification**: %.2f Lean CPU-hours; no GPU, no new model call in this read.'
              % out['cost']['lean_cpu_hours'], '']
    (work / 'RESULT.md').write_text('\n'.join(lines) + '\n')
    # the summary comment is self-contained: the verdict, the measured rates, the decision and the
    # compute, so its reader needs no second file.
    comment = ['The frozen 368 read (pre-registered in '
               '`experiments/368-resample-population/PLAN.md`).', '',
               '**%s.** Primary: **%d of %d** audited-true-hard statements yield a verified proof '
               'in 8 fresh draws after failing 16 (**%.1f%%, exact 95%% %.1f-%.1f**).'
               % (out['reading'], p['hits'], p['n'], 100 * p['q8'], 100 * p['ci'][0],
                  100 * p['ci'][1])]
    if c:
        comment += ['Combined with 362\'s frozen 60-statement arm: **%d of %d = %.1f%%** '
                    '(95%% %.1f-%.1f). Posterior P(negation beats resampling | measured rates) = '
                    '**%.3f**; the frozen conservative rule reads **%s**. The audited-true '
                    'population is 248, so the conservative rule cannot certify negation at the '
                    'audited 19.5%% share (255 zero-hit statements needed); the posterior is the '
                    'pre-declared decision reading.' % (
                        c['hits'], c['n'], 100 * c['q8'], 100 * c['ci'][0], 100 * c['ci'][1],
                        c['posterior_negation'], c['conservative']['verdict'])]
    else:
        comment += ['The combined 248-statement read waits on 362\'s frozen analysis; the '
                    '188-statement rate above is complete on its own.']
    comment += ['', 'Generation: %d draws, %.1f GPU-hours of A40 walltime, %.1fM output tokens; '
                'verification %.2f Lean CPU-hours. Full table and bounds: `RESULT.md`, '
                '`analysis.json`, record `experiments/368-resample-population`.'
                % (out['cost']['draws'], out['cost']['gpu_hours'],
                   out['cost']['output_tokens'] / 1e6, out['cost']['lean_cpu_hours'])]
    (work / 'comment.md').write_text('\n'.join(comment) + '\n')


# --- self-test --------------------------------------------------------------------------------------

def self_test(args=None):
    # the exact interval helpers the decision uses
    lo, hi = clopper_pearson(0, 60)
    assert abs(hi - 0.0596) < 5e-4
    lo, hi = clopper_pearson(60, 308)
    assert abs(lo - 0.1521) < 5e-4 and abs(hi - 0.2435) < 5e-4
    assert abs(100 * zero_upper(248) - 1.476) < 0.01
    thr = conservative_verdict(0, 255)['negate_threshold']
    assert zero_upper(255) <= thr < zero_upper(248)
    assert conservative_verdict(0, 248)['statements_for_negation'] == 255
    # the break-even reverses exactly
    p = AUDIT['false'] / AUDIT['audited']
    b_f = B_F['hits'] / B_F['n']
    q = p * b_f / (1 - p)
    assert abs(break_even(q, b_f) - p) < 1e-12
    # the conservative rule: zero at 248 is unresolved, zero at 60 is wider
    v248 = conservative_verdict(0, 248)
    v60 = conservative_verdict(0, 60)
    assert v248['verdict'] == 'unresolved' and v60['verdict'] == 'unresolved'
    assert v248['ci'][1] < v60['ci'][1]
    assert v248['statements_for_negation'] > 248
    # the posterior moves the right way and is deterministic
    a = posterior(0, 60, reps=3000)
    b = posterior(0, 248, reps=3000)
    assert a == posterior(0, 60, reps=3000)
    assert b > a and 0.0 < a < b <= 1.0
    # population construction is the frozen complement, where the frozen banks are present
    if negation.LABELS.is_file() and negation.BANK_197.is_file() and negation.BANK_009.is_file():
        rows, counts, guard = population()
        assert len(rows) == NEED and len(guard) == 60
        assert not ({r['name'] for r in rows} & set(guard))
        assert counts['true_hard'] == 248


def main():
    ap = argparse.ArgumentParser(prog='resample_population', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='phase', required=True)
    p = sub.add_parser('bank'); p.add_argument('--work', type=Path, required=True)
    p.add_argument('--check', action='store_true'); p.add_argument('--project', type=Path)
    p.add_argument('--lean', type=Path,
                   default=Path('~/.elan/toolchains/leanprover--lean4---v4.9.0/bin/lean').expanduser())
    p.add_argument('--workers', type=int, default=8); p.set_defaults(f=bank)
    p = sub.add_parser('generate'); p.add_argument('--work', type=Path, required=True)
    p.add_argument('--shard'); p.add_argument('--model', type=Path, default=Path(
        'models/Goedel-LM__Goedel-Prover-V2-8B'))
    p.add_argument('--max-num-seqs', type=int, default=4)
    p.add_argument('--max-seconds', type=float, default=63000.0)
    p.add_argument('--window', type=int, default=512); p.set_defaults(f=generate)
    p = sub.add_parser('freeze'); p.add_argument('--work', type=Path, required=True); p.set_defaults(f=freeze)
    p = sub.add_parser('check-freeze'); p.add_argument('--work', type=Path, required=True)
    p.set_defaults(f=check_freeze)
    p = sub.add_parser('analyse'); p.add_argument('--work', type=Path, required=True)
    p.add_argument('--analysis-362', type=Path,
                   default=Path('work/leansignal-362/analysis.json'))
    p.set_defaults(f=analyse)
    sub.add_parser('self-test').set_defaults(f=self_test)
    args = ap.parse_args()
    args.f(args)


if __name__ == '__main__':
    main()
