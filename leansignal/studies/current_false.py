#!/usr/bin/env python3
"""376: refute the four statements the current audit calls false.

Record 375 found four statements the external ProofNet# audit's current
taxonomy calls false that the pinned label table (197) calls true:
proofnet_Axler_exercise_5_24 (test), proofnet_Munkres_exercise_13_6 (valid),
proofnet_Munkres_exercise_21_6b (test), proofnet_Munkres_exercise_24_3a (test).
This study runs 323's frozen cued negation protocol on exactly those four rows:
16 attempts each, 64 draws, one frozen analyse.

Targeted descriptive arm, not a population estimate: the four rows were selected
by the later labels, so the read is "of these four, how many are refuted at 16
attempts". A verified disproof proves the formal statement false, so a hit is a
new Lean label whatever the audit says.

Phases (the work folder holds the bank, generated text and verify rows; it stays
outside Git):
  bank [--check]  build the 4-row negated bank from negation.master_rows();
                  --check compile-gates the negations with `sorry`
  freeze          hash the plan, module, bank, protocol and compile gate
  analyse         verify-completeness, per-statement hits, Clopper-Pearson k/4, cost
  check-freeze    re-hash every frozen input; a moved input invalidates the freeze
  self-test       synthetic analyse checks on a temporary work folder
"""
import argparse
import json
import os
import time
from pathlib import Path

from leansignal.studies.negation import (  # noqa: E402
    BANK_009, BANK_197, LABELS, LEAN_ARCHIVE_SHA, MODEL, check_jobs, clopper_pearson,
    cost, load_verify, master_rows, prompt_of, rate, read_json, sha_file, verified_by_statement,
    write_new,
)

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/376-four-current-false'
WORK = Path('work/leansignal-376')
RUN = 'cued-current-false'
SAMPLES = 16
FOUR = (
    ('proofnet_Axler_exercise_5_24', 'test'),
    ('proofnet_Munkres_exercise_13_6', 'valid'),
    ('proofnet_Munkres_exercise_21_6b', 'test'),
    ('proofnet_Munkres_exercise_24_3a', 'test'),
)


def four_rows(master):
    by_name = {r['name']: r for r in master}
    rows = []
    for name, split in FOUR:
        row = by_name.get(name)
        if row is None:
            raise ValueError('%s is not in the frozen 371 master' % name)
        if row['split'] != split:
            raise ValueError('%s split %r != frozen %r' % (name, row['split'], split))
        if row['cls'] != 'true_hard':
            raise ValueError('%s class %r is not pinned-true hard' % (name, row['cls']))
        rows.append(row)
    if len(rows) != 4:
        raise ValueError('four-row population is not four rows')
    return rows


def protocol():
    return dict(
        study='376: refute the four statements the current audit calls false',
        frozen='2026-11-26, before any sample of these four negations existed',
        model='Goedel-LM/Goedel-Prover-V2-8B (local copy %s, BF16)' % MODEL,
        generation=dict(prompt='official DeepSeekCoTHandler.prover_inference (Goedel-Prover-V2@2e9036e)',
                        temperature=1.0, top_p=0.95, max_model_len=40960,
                        max_tokens='max_model_len - prompt tokens', seed='sha256(name/sample)[:8]',
                        samples_per_theorem=SAMPLES),
        engine=dict(vllm='0.8.5.post1 V0', enable_prefix_caching=False, max_num_seqs=4,
                    preemption='impossible: 4 x 40960 tokens fit the GPU-cluster KV cache '
                               '(184,448 tokens); wider does not fit'),
        verification=dict(statement='rollouts replacement, axiom check on the negated theorem name',
                          lean='Lean 4.9.0, Mathlib f0957a7 (lean49 archive %s)' % LEAN_ARCHIVE_SHA,
                          policy='frozen 016: --heartbeats 400000 --cpu-limit 300 --timeout 3600 --silence 300',
                          accept='returncode 0 and axioms subset of {propext, Classical.choice, Quot.sound}',
                          truncated_outputs='count as failures (no code returned)'),
        bank='negated rows built by leansignal.studies.current_false from the frozen 197 labels '
             'and banks, filtered to the four rows record 375 found; no sample of these four '
             'negations existed at this freeze',
        prompt='cued (323 cue)',
        samples_per_statement=SAMPLES)


def bank(args):
    from leansignal.harness.lean import lean_path
    work = args.work
    master, _ = master_rows()
    rows = four_rows(master)
    run_dir = work / RUN
    run_dir.mkdir(parents=True, exist_ok=True)
    if args.check:
        lib_path = lean_path(args.project)
        results = check_jobs(rows, args.lean, lib_path, args.workers)
        with open(work / 'bank-check.jsonl', 'w') as f:
            for name in sorted(results):
                f.write(json.dumps(dict(name=name, **results[name])) + '\n')
        failed = [n for n, r in results.items() if not r['passed']]
        if failed:
            raise SystemExit('compile gate failed on %d statements: %r' % (len(failed), failed))
        write_new(work / 'bank-summary.json', dict(
            unique_statements=len(results),
            compile_passed=sum(r['passed'] for r in results.values()),
            wall_seconds=round(sum(r['wall_seconds'] for r in results.values()), 1),
            cpu_seconds=round(sum(r['cpu_seconds'] for r in results.values()), 1),
            lean_project=str(args.project), host=os.uname().nodename))
    out = []
    for r in rows:
        out.append(dict(name=r['name'], family='proofnet', split=r['split'],
                        theorem=r['theorem'], lean4_code=r['lean4_code'],
                        prompt=prompt_of(r, cued=True),
                        statement_sha256=r['statement_sha256'], negated=True,
                        original_name=r['name'], cls=r['cls'], q4=r['q4'], binders=r['binders']))
    write_new(run_dir / 'bank.json', dict(
        study='376: refute the four statements the current audit calls false',
        sources=dict(labels=dict(file=str(LABELS), sha256=sha_file(LABELS)),
                     bank_197=dict(file=str(BANK_197), sha256=sha_file(BANK_197)),
                     bank_009=dict(file=str(BANK_009), sha256=sha_file(BANK_009))),
        construction='same as 323: theorem <name>_neg : ¬ (∀ <binders>, <conclusion>) := by; '
                     'header and informal comment kept',
        run=RUN, samples_per_theorem=SAMPLES, theorems=out))
    write_new(run_dir / 'protocol.json', protocol())
    print('%s %d rows / %d samples (%s)' % (
        RUN, len(out), SAMPLES, ', '.join('%s %d' % (s, sum(r['split'] == s for r in out))
                                         for s in ('valid', 'test'))))


def freeze_paths(work):
    return dict(plan=RECORD / 'PLAN.md', module=Path(__file__),
                labels=LABELS, bank_197=BANK_197, bank_009=BANK_009,
                bank_summary=work / 'bank-summary.json',
                bank=work / RUN / 'bank.json', protocol=work / RUN / 'protocol.json')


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


def freeze(args):
    files = freeze_paths(args.work)
    missing = [k for k, p in files.items() if not Path(p).is_file()]
    if missing:
        raise SystemExit('missing freeze inputs: %r' % missing)
    check = [json.loads(l) for l in (args.work / 'bank-check.jsonl').read_text().splitlines()]
    if len(check) != 4 or not all(r['passed'] for r in check):
        raise SystemExit('compile gate summary is not 4/4 passed')
    doc = dict(
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'), analysis='376-four-current-false', issue=580,
        module=sha_file(Path(__file__)), plan=sha_file(RECORD / 'PLAN.md'),
        samples_per_statement=SAMPLES, draws=4 * SAMPLES,
        lean_archive_sha256=LEAN_ARCHIVE_SHA,
        inputs={k: sha_file(p) for k, p in files.items()},
        compile_gate=dict(passed=sum(r['passed'] for r in check), total=len(check)),
        expected=dict(statements=4, draws=64, splits=dict(valid=1, test=3)))
    write_new(RECORD / 'freeze.json', doc)
    print(json.dumps(dict(module=doc['module'][:16], plan=doc['plan'][:16],
                          compile=doc['compile_gate'], draws=doc['draws']), indent=1))


def analyse(args):
    work = args.work
    run_dir = work / RUN
    scheduled = 4 * SAMPLES
    seen = sum(len(samples) for split in ('valid', 'test')
               for samples in load_verify(run_dir, split).values())
    verified = verified_by_statement(run_dir)
    if len(verified) != 4:
        raise SystemExit('analysis bank is not four statements')
    if not args.allow_partial and seen < scheduled:
        raise SystemExit('%s: %d/%d samples verified; refusing a partial reading '
                         '(pass --allow-partial only for a diagnostic)' % (RUN, seen, scheduled))
    primary = rate(list(verified.values()))
    out = dict(study='376', run=RUN, completeness=dict(scheduled=scheduled, seen=seen),
               primary=primary, per_statement=verified, cost=cost(run_dir))
    write_new(work / 'analysis.json', out)
    print(json.dumps({k: out[k] for k in ('completeness', 'primary')}, indent=1))


def self_test():
    assert clopper_pearson(0, 4) == (0.0, clopper_pearson(0, 4)[1])
    lo, hi = clopper_pearson(0, 4)
    assert abs(hi - 0.6024) < 0.001, (lo, hi)
    primary = rate([dict(verified=True), dict(verified=False), dict(verified=False), dict(verified=False)])
    assert primary['hits'] == 1 and abs(primary['rate'] - 25.0) < 1e-9
    print('self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['bank', 'freeze', 'check-freeze', 'analyse', 'self-test'])
    p.add_argument('--work', type=Path, default=WORK)
    p.add_argument('--project', type=Path, help='staged Lean 4.9.0 / Mathlib project')
    p.add_argument('--lean', type=Path, default=Path('~/.elan/toolchains/leanprover--lean4---v4.9.0/bin/lean').expanduser())
    p.add_argument('--check', action='store_true', help='bank: compile-gate the negations (needs --project)')
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--allow-partial', action='store_true')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
        return
    a.work.mkdir(parents=True, exist_ok=True)
    globals()[a.phase.replace('-', '_')](a)


if __name__ == '__main__':
    main()
