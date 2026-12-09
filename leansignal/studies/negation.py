#!/usr/bin/env python3
"""323 (V3): an explicit negation search on the audited ProofNet# population.

197 found that neither the checker's failure signature nor the prover's prompt state gives a
book-general statement verdict on the 60 audited-false / 248 audited-true-hard ProofNet# statements.
This study asks the explicit question instead: can Goedel-ProVer-V2-8B prove the **negation** of a
statement — exhibit a counterexample — and at what rate and cost? The false labels were themselves
produced by the audit proving the negation in Lean, so a Lean-verified disproof is a sound answer;
recall is the open quantity.

Three run directories are built from the frozen 197 label table and the exact bank rows the prover
saw (009 for the audited-true rows, 197 for the audited-false rows):

  cued-false   60 false rows, 16 samples, the model is told the statement failed (PRIMARY)
  cued-true    60 of the 248 hard-true rows, 8 samples, same prompt (soundness guard)
  plain-false  60 false rows, 8 samples, bare Goedel prompt (cue contrast, paired at 8)

Phases (the work folder holds model text, proofs and timings; it stays outside Git):
  bank        (CPU) join the labels to the bank rows, negate every statement, compile-gate the
                     negations with `sorry`, freeze the three run banks and their protocols
  automation  (Lean) the tactic-only floor on the 60 false negations (decide/norm_num/omega/aesop)
  freeze      (CPU) hash the plan, module, inputs, run banks, protocols, compile gate and guard
                     sample; commit freeze.json before any generation
  generate    (GPU) via `leansignal.harness.rollouts generate` on each run directory (not here)
  analyse     (CPU) the frozen reading: cued recall at 16, plain contrast at 8, the true guard,
                     the tactic floor, cost, and the descriptive subgroups
  self-test

Reading (frozen in PLAN.md): primary = cued-false statements with at least one Lean-verified disproof
/ 60, exact Clopper-Pearson 95% interval at k = 16; categories USABLE (>= 6/60 with 0 true-guard
hits), LOW-RECALL (1-5/60), NONE DETECTED (0/60, upper bound 6.0%). Descriptive, not confirmatory:
the labels were read in 197 and the test split is not sealed for this question.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import time

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/323-negation'
LABELS = REPO / 'experiments/197-misformalisation/labels.json'
BANK_197 = Path('data/'
                '197-misformalisation/bank-20261124b/bank.json')
BANK_009 = Path('data/'
                '009-hard-bank/bank-20261113/bank.json')
AUDIT = Path('data/009-hard-bank/sources/audit.jsonl')
AUDIT_INDEX = Path('data/009-hard-bank/sources/verified-index.jsonl')
WORK = Path('work/leansignal-323')
MODEL = Path('models/Goedel-LM__Goedel-Prover-V2-8B')
LEAN_ARCHIVE_SHA = 'd48db361bccb3696799de620aec8588fb0afc33308ee34ec76541deb5406985e'
FALSE_ROW = 'proofnet_Ireland_Rosen_exercise_2_21'   # 197: 10/16 on the original statement
CLASSES = ('false', 'true_hard', 'true_solved', 'unaudited', 'conflict')
RUNS = ('cued-false', 'cued-true', 'plain-false')
SAMPLES = {'cued-false': 16, 'cued-true': 8, 'plain-false': 8}
CUE = ('The theorem below is the negation of a formal statement that failed every proof attempt; '
       'a proof of it is a counterexample, so plan how to exhibit one. ')
TACTICS = ('decide', 'norm_num', 'omega', 'aesop')
TACTIC_WALL = 30.0
BOOT = 2000
SEED = 20261124


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'x') as f:
        json.dump(data, f, indent=1)
        f.write('\n')


def read_json(path):
    return json.loads(Path(path).read_text())


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


# --- population and negation construction (CPU; no model outcome) ---------------------------------

def classify(row):
    """197's class from the frozen audit label row (the four audit questions)."""
    if row.get('conflict'):
        return 'conflict'
    if row.get('false') and not row.get('nl_wrong'):
        return 'false'
    if row.get('false'):
        return 'false_nlwrong'
    if row.get('q3') == 'true' and not row.get('solved16'):
        return 'true_hard'
    if row.get('q3') == 'true' and row.get('solved16'):
        return 'true_solved'
    return 'unaudited'


def split_decl(code):
    """(name, binders, conclusion) of a bank row's `theorem ... := by` declaration.

    The binder list ends at the first top-level ':' outside (), {}, [] — a ':' inside a binder group
    is a binder's type, and the conclusion may itself contain ':' at top level, which is left in the
    conclusion. Raises ValueError when the declaration is not the expected shape."""
    body = code.rsplit(':= by', 1)[0]
    decl = body[body.index('theorem '):]
    m = re.match(r'theorem\s+(\S+)', decl)
    if m is None:
        raise ValueError('no theorem name')
    name, rest = m.group(1), decl[m.end():]
    depth = 0
    for j, ch in enumerate(rest):
        if ch in '({[':
            depth += 1
        elif ch in ')}]':
            depth -= 1
        elif ch == ':' and depth == 0:
            return name, rest[:j].strip(), rest[j + 1:].strip()
    raise ValueError('no top-level colon')


def negate(code):
    """The negated statement file: same header and informal-comment, `theorem <name>_neg : ¬ (...)`."""
    from leansignal.harness.rollouts import remove_comments
    head = code[:code.index('theorem ')]
    # The official pipeline strips comments before restoring a statement; a line comment inside the
    # binders would otherwise comment out the comma and the conclusion we append (found by the
    # compile gate on proofnet_Rudin_exercise_1_18a's `(x : ...) -- R^n`).
    decl = remove_comments(code[code.index('theorem '):])
    name, binders, conclusion = split_decl(decl)
    prop = ('∀ %s, %s' % (binders, conclusion)) if binders else conclusion
    new = name + '_neg'
    return dict(code=head + 'theorem %s : ¬ (%s) := by' % (new, prop), theorem=new,
                original=name, binders=bool(binders))


def master_rows():
    """The 371 audited statements, joined to the exact bank rows the prover saw, with the negation."""
    labels = {r['name']: r for r in read_json(LABELS)['rows']}
    rows197 = {r['name']: r for r in read_json(BANK_197)['theorems']}
    rows009 = {r['name']: r for r in read_json(BANK_009)['theorems'] if r['family'] == 'proofnet'}
    banks = {**rows197, **rows009}
    if len(labels) != 371 or len(banks) != 371 or set(labels) != set(banks) or set(rows197) & set(rows009):
        raise ValueError('label/bank join is not the frozen 371')
    counts = {c: 0 for c in CLASSES}
    master = []
    for name in sorted(labels):
        label, bank = labels[name], banks[name]
        cls = classify(label)
        counts[cls] += 1
        if cls not in ('false', 'true_hard'):
            continue
        neg = negate(bank['lean4_code'])
        if neg['original'] != name:
            raise ValueError('theorem name and row name disagree: %s' % name)
        master.append(dict(name=name, split=label['split'], cls=cls, q4=label.get('q4'),
                           lean4_code=neg['code'], theorem=neg['theorem'], binders=neg['binders'],
                           statement_sha256=sha(neg['code'])))
    expected = dict(false=60, true_hard=248, true_solved=57, unaudited=5, conflict=1)
    if counts != expected:
        raise ValueError('class counts %r != frozen %r' % (counts, expected))
    return master, counts


def guard_sample(master):
    """30 true-hard per split, ordered by sha256('negation-guard/'+name) — fixed before any outcome."""
    guard = []
    for split in ('valid', 'test'):
        pool = sorted((r for r in master if r['cls'] == 'true_hard' and r['split'] == split),
                      key=lambda r: sha('negation-guard/' + r['name']))
        guard.extend(pool[:30])
    if len(guard) != 60:
        raise ValueError('guard sample is not 60')
    return guard


def run_rows(master, guard):
    false = [r for r in master if r['cls'] == 'false']
    return {'cued-false': false, 'cued-true': guard, 'plain-false': false}


def audit_negation_status():
    """{name: 'proved'|'missing'} for the audit's q3=false rows, from its own `reasoning` field.

    The pinned audit (marcusm117/ProofNet-Verified@1604143 error_taxonomy/proofnet#/results.jsonl)
    has 61 q3=false rows: 58 record `1. negation ✅` and 3 record `1. negation ❌ (missing)`; the
    audit's later released taxonomy differs (63 false / 47 ✅ on main), so the pinned source is
    hashed as an input and the version difference is stated in AMENDMENT.md. Rows with several audit
    entries take the false one, as labels.py does."""
    index = {r['index']: r['name'] for r in read_jsonl(AUDIT_INDEX)}
    status = {}
    for a in read_jsonl(AUDIT):
        if a.get('q3_provability') != 'false':
            continue
        name = 'proofnet_' + index[int(a['stem'].split('-')[1])].replace('-', '_')
        status[name] = 'proved' if 'negation ✅' in a.get('reasoning', '') else 'missing'
    return status


# --- bank ------------------------------------------------------------------------------------------

def prompt_of(row, cued):
    from leansignal.harness.rollouts import GOEDEL_PROMPT
    statement = row['lean4_code'].split(':= by')[0] + ':= by sorry'
    return (CUE if cued else '') + GOEDEL_PROMPT.format(statement=statement)


def protocol(run):
    return dict(
        study='323: can an explicit negation search find a mis-formalised statement?',
        frozen='2026-11-24, before any sample of any negated statement existed (record 323)',
        model='Goedel-LM/Goedel-Prover-V2-8B (local copy %s, BF16)' % MODEL,
        generation=dict(prompt='official DeepSeekCoTHandler.prover_inference (Goedel-Prover-V2@2e9036e)',
                        temperature=1.0, top_p=0.95, max_model_len=40960,
                        max_tokens='max_model_len - prompt tokens', seed='sha256(name/sample)[:8]',
                        samples_per_theorem=SAMPLES[run]),
        engine=dict(vllm='0.8.5.post1 V0', enable_prefix_caching=False, max_num_seqs=18,
                    preemption='impossible: 18 x 40960 tokens fit the KV cache; job refuses otherwise',
                    reason='identical to 002-rollouts-v2-20261114'),
        verification=dict(statement='rollouts replacement, axiom check on the negated theorem name',
                          lean='Lean 4.9.0, Mathlib f0957a7 (lean49 archive %s)' % LEAN_ARCHIVE_SHA,
                          policy='frozen 016: --heartbeats 400000 --cpu-limit 300 --timeout 3600 --silence 300',
                          accept='returncode 0 and axioms subset of {propext, Classical.choice, Quot.sound}',
                          truncated_outputs='count as failures (no code returned)'),
        bank='negated rows built by leansignal.studies.negation from the frozen 197 labels and banks; '
             'no sample of the negated statements existed at this freeze',
        prompt='cued' if run.startswith('cued') else 'bare Goedel prompt',
        samples_per_statement=SAMPLES[run])


def check_jobs(rows, lean, lib_path, workers=4):
    from concurrent.futures import ProcessPoolExecutor
    from leansignal.harness.rollouts import check_statement
    jobs = []
    seen = set()
    for r in rows:
        code = r['lean4_code'].split(':= by')[0] + ':= by sorry'
        key = sha(code)
        if key in seen:
            continue
        seen.add(key)
        jobs.append((code, r['theorem'], str(lean), lib_path))
    results = {}
    with ProcessPoolExecutor(workers) as pool:
        for (code, name, _, _), res in zip(jobs, pool.map(check_statement, jobs, chunksize=1)):
            results[name] = dict(code_sha256=sha(code), passed=res['passed'], kind=res['kind'],
                                 wall_seconds=round(res['wall_seconds'], 2),
                                 cpu_seconds=round(res['cpu_seconds'], 2),
                                 messages=res.get('messages', '')[-800:])
    return results


def bank(args):
    from leansignal.harness.lean import lean_path
    work = args.work
    master, counts = master_rows()
    guard = guard_sample(master)
    runs = run_rows(master, guard)
    if args.check:
        lib_path = lean_path(args.project)
        run_set = {r['name']: r for r in runs['cued-false'] + runs['cued-true']}
        results = check_jobs(list(run_set.values()), args.lean, lib_path, args.workers)
        with open(work / 'bank-check.jsonl', 'w') as f:
            for name in sorted(results):
                f.write(json.dumps(dict(name=name, **results[name])) + '\n')
        failed = [n for n, r in results.items() if not r['passed']]
        if failed:
            raise SystemExit('compile gate failed on %d statements: %r' % (len(failed), failed[:5]))
        write_new(work / 'bank-summary.json', dict(
            unique_statements=len(results), false=sum(r['cls'] == 'false' for r in master),
            true_hard=sum(r['cls'] == 'true_hard' for r in master), guard=len(guard),
            compile_passed=sum(r['passed'] for r in results.values()),
            wall_seconds=round(sum(r['wall_seconds'] for r in results.values()), 1),
            cpu_seconds=round(sum(r['cpu_seconds'] for r in results.values()), 1),
            lean_project=str(args.project), host=os.uname().nodename))
    for run in RUNS:
        rows = runs[run]
        if not args.check:
            # statements are already compile-gated; rebuild the rows deterministically
            pass
        out = []
        for r in rows:
            out.append(dict(name=r['name'], family='proofnet', split=r['split'],
                            theorem=r['theorem'], lean4_code=r['lean4_code'],
                            prompt=prompt_of(r, cued=run.startswith('cued')),
                            statement_sha256=r['statement_sha256'], negated=True,
                            original_name=r['name'], cls=r['cls'], q4=r['q4'], binders=r['binders']))
        run_dir = work / run
        run_dir.mkdir(parents=True, exist_ok=True)
        bank_doc = dict(
            study='323: explicit negation search (record 323)',
            sources=dict(labels=dict(file=str(LABELS), sha256=sha_file(LABELS)),
                         bank_197=dict(file=str(BANK_197), sha256=sha_file(BANK_197)),
                         bank_009=dict(file=str(BANK_009), sha256=sha_file(BANK_009))),
            construction='theorem <name>_neg : ¬ (∀ <binders>, <conclusion>) := by; header and '
                         'informal comment kept; see experiments/323-negation/PLAN.md',
            run=run, samples_per_theorem=SAMPLES[run],
            guard_sha256=sha('\n'.join(r['name'] for r in guard) + '\n'),
            theorems=out)
        write_new(run_dir / 'bank.json', bank_doc)
        write_new(run_dir / 'protocol.json', protocol(run))
        print('%-12s %3d rows / %d samples  (%s)' % (
            run, len(out), SAMPLES[run], ', '.join('%s %d' % (s, sum(r['split'] == s for r in out))
                                                    for s in ('valid', 'test'))))


# --- tactic-only floor ------------------------------------------------------------------------------

def automation(args):
    from concurrent.futures import ProcessPoolExecutor
    from leansignal.harness.lean import lean_path
    from leansignal.harness.rollouts import check_one
    master, _ = master_rows()
    false = [r for r in master if r['cls'] == 'false']
    lib_path = lean_path(args.project)
    jobs = []
    for r in false:
        for tactic in TACTICS:
            code = r['lean4_code'] + '\n  ' + tactic
            jobs.append((code, r['theorem'], str(args.lean), lib_path, TACTIC_WALL, r['name'], tactic))
    started = time.monotonic()
    out = []
    with ProcessPoolExecutor(args.workers) as pool:
        for job, res in zip(jobs, pool.map(_tactic_one, jobs, chunksize=1)):
            out.append(dict(name=job[5], tactic=job[6], kind=res['kind'], passed=res['passed'],
                            wall_seconds=round(res['wall_seconds'], 2),
                            cpu_seconds=round(res['cpu_seconds'], 2),
                            messages=res.get('messages', '')[-600:]))
    verified = {}
    for row in out:
        if row['passed']:
            verified.setdefault(row['name'], []).append(row['tactic'])
    write_new(args.work / 'automation.json', dict(
        tactics=list(TACTICS), wall_limit=TACTIC_WALL, statements=len(false), checks=len(out),
        verified=sorted(verified), verified_per_tactic={t: sum(r['tactic'] == t and r['passed'] for r in out)
                                                        for t in TACTICS},
        rows=out, wall_seconds=round(time.monotonic() - started, 1),
        children_cpu_seconds=round(resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime +
                                   resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime, 1),
        lean_project=str(args.project), host=os.uname().nodename))
    print('tactic floor: %d/%d statements, %d/%d checks' % (
        len(verified), len(false), sum(r['passed'] for r in out), len(out)))


def _tactic_one(job):
    from leansignal.harness.rollouts import check_one
    return check_one(job[:5])


# --- freeze ----------------------------------------------------------------------------------------

def freeze_paths(work):
    files = dict(plan=RECORD / 'PLAN.md', module=Path(__file__),
                 labels=LABELS, bank_197=BANK_197, bank_009=BANK_009,
                 bank_summary=work / 'bank-summary.json', automation=work / 'automation.json',
                 guard=work / 'guard.json', audit_jsonl=AUDIT, audit_index=AUDIT_INDEX,
                 amendment=RECORD / 'AMENDMENT.md')
    for run in RUNS:
        files['bank/' + run] = work / run / 'bank.json'
        files['protocol/' + run] = work / run / 'protocol.json'
    return files


def check_freeze(args):
    """Re-hash every frozen input; a moved input invalidates the freeze."""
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
    master, counts = master_rows()
    guard = guard_sample(master)
    work = args.work
    write_new(work / 'guard.json', dict(
        rule="within each split, sort true_hard by sha256('negation-guard/'+name) and take the first 30",
        rows=[dict(name=r['name'], split=r['split']) for r in guard],
        sha256=sha('\n'.join(r['name'] for r in guard) + '\n')))
    files = freeze_paths(work)
    missing = [k for k, p in files.items() if not Path(p).is_file()]
    if missing:
        raise SystemExit('missing freeze inputs: %r' % missing)
    check = [json.loads(l) for l in (work / 'bank-check.jsonl').read_text().splitlines()]
    if len(check) != 120 or not all(r['passed'] for r in check):
        raise SystemExit('compile gate summary is not 120/120 passed')
    doc = dict(
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'), analysis='323-negation', issue=323,
        module=sha_file(Path(__file__)), plan=sha_file(RECORD / 'PLAN.md'),
        samples_per_run={r: SAMPLES[r] for r in RUNS}, draws=sum(SAMPLES[r] * 60 for r in RUNS),
        classes=counts, guard_sha256=sha('\n'.join(r['name'] for r in guard) + '\n'),
        lean_archive_sha256=LEAN_ARCHIVE_SHA,
        inputs={k: sha_file(p) for k, p in files.items()},
        compile_gate=dict(passed=sum(r['passed'] for r in check), total=len(check),
                          unique_statements=len(check)),
        expected=dict(false=60, guard=60, true_hard=248, draws=1920,
                      bank_rows=dict({'cued-false': 60, 'cued-true': 60, 'plain-false': 60})))
    write_new(RECORD / 'freeze.json', doc)
    print(json.dumps(dict(module=doc['module'][:16], plan=doc['plan'][:16],
                          guard=doc['guard_sha256'][:16], compile=doc['compile_gate'],
                          draws=doc['draws']), indent=1))


# --- analysis ---------------------------------------------------------------------------------------

def binom_cdf(k, n, p):
    if p <= 0:
        return 1.0
    if p >= 1:
        return 0.0 if k < n else 1.0
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def clopper_pearson(k, n, alpha=0.05):
    """Exact two-sided interval by bisection on the binomial CDF (no scipy)."""
    if n == 0:
        return 0.0, 1.0
    lo = 0.0 if k == 0 else _bisect(lambda p: 1 - binom_cdf(k - 1, n, p), alpha / 2, increasing=True)
    hi = 1.0 if k == n else _bisect(lambda p: binom_cdf(k, n, p), alpha / 2, increasing=False)
    return lo, hi


def _bisect(f, target, increasing, lo=0.0, hi=1.0, steps=200):
    """Root of f(p) = target on [0, 1]; f is monotone in the declared direction."""
    for _ in range(steps):
        mid = (lo + hi) / 2
        move_right = f(mid) < target if increasing else f(mid) > target
        if move_right:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def load_verify(run_dir, split):
    rows = {}
    for path in sorted((run_dir / 'verify' / split).glob('*.jsonl')):
        rows[path.stem] = {r['sample']: r for r in
                           (json.loads(l) for l in path.read_text().splitlines() if l.strip())}
    return rows


def load_bank(run_dir):
    return {r['name']: r for r in read_json(run_dir / 'bank.json')['theorems']}


def verified_by_statement(run_dir, k=None):
    """{name: verified-hit view} over a run's bank rows; k limits the samples read (s < k)."""
    bank = load_bank(run_dir)
    out = {}
    for split in ('valid', 'test'):
        ver = load_verify(run_dir, split)
        for name, r in bank.items():
            if r['split'] != split:
                continue
            samples = ver.get(name, {})
            hits = sorted(s for s, v in samples.items()
                          if v.get('kind') == 'verified' and (k is None or s < k))
            out[name] = dict(verified=bool(hits), hits=hits, seen=sorted(samples),
                             cls=r['cls'], q4=r.get('q4'), original=r['original_name'],
                             split=split, binders=r.get('binders'))
    return out


def rate(rows, key='verified'):
    n = len(rows)
    k = sum(1 for r in rows if r[key])
    lo, hi = clopper_pearson(k, n)
    return dict(hits=k, n=n, rate=100.0 * k / n, ci=[100 * lo, 100 * hi])


def cost(run_dir):
    gen = [read_json(p) for p in sorted(run_dir.glob('generate-*.json'))]
    ver = [read_json(p) for p in sorted(run_dir.glob('verify-*.json'))]
    draws = sum(g.get('finished', 0) for g in gen)
    tokens = sum(g.get('output_tokens', 0) for g in gen)
    gpu_s = sum(g.get('seconds', 0.0) for g in gen)
    lean_cpu = lean_wall = 0.0
    verify_rows = 0
    for split in ('valid', 'test'):
        for samples in load_verify(run_dir, split).values():
            verify_rows += len(samples)
            for r in samples.values():
                lean_cpu += r.get('cpu_seconds') or 0.0
                lean_wall += r.get('wall_seconds') or 0.0
    return dict(generate_records=len(gen), verify_records=len(ver), finished_draws=draws,
                output_tokens=tokens, engine_gpu_hours=round(gpu_s / 3600.0, 3),
                verify_rows=verify_rows, lean_cpu_seconds=round(lean_cpu, 1),
                lean_wall_seconds=round(lean_wall, 1))


def paired_bootstrap(a, b, seed=SEED, reps=BOOT):
    """Percentile interval for mean(a) - mean(b), resampling statements (paired by name)."""
    import numpy as np
    names = sorted(set(a) & set(b))
    if not names:
        return None
    va = np.array([1.0 if a[n]['verified'] else 0.0 for n in names])
    vb = np.array([1.0 if b[n]['verified'] else 0.0 for n in names])
    rng = np.random.default_rng(seed)
    diffs = []
    for _ in range(reps):
        idx = rng.integers(0, len(names), len(names))
        diffs.append(va[idx].mean() - vb[idx].mean())
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return dict(n=len(names), diff=100 * (va.mean() - vb.mean()),
                ci=[100 * float(lo), 100 * float(hi)],
                cued_only=int(((va == 1) & (vb == 0)).sum()),
                plain_only=int(((va == 0) & (vb == 1)).sum()))


def completeness(work, run):
    """(scheduled, verified) sample counts; the reading refuses a partial run."""
    bank = load_bank(work / run)
    scheduled = sum(len([s for s in range(SAMPLES[run])]) for _ in bank)
    seen = 0
    missing = []
    for split in ('valid', 'test'):
        ver = load_verify(work / run, split)
        for name, r in bank.items():
            if r['split'] != split:
                continue
            got = set(ver.get(name, {}))
            seen += len(got)
            missing.extend((name, s) for s in range(SAMPLES[run]) if s not in got)
    return scheduled, seen, missing


def analyse(args):
    work = args.work
    for run in RUNS:
        scheduled, seen, missing = completeness(work, run)
        if not args.allow_partial and seen < scheduled:
            raise SystemExit('%s: %d/%d samples verified (%d missing, first %r); refusing a partial '
                             'reading (pass --allow-partial only for a diagnostic)' % (
                                 run, seen, scheduled, len(missing), missing[:3]))
    cued_false = verified_by_statement(work / 'cued-false')
    cued_true = verified_by_statement(work / 'cued-true')
    plain_false = verified_by_statement(work / 'plain-false')
    cued8 = {}
    bank = load_bank(work / 'cued-false')
    for split in ('valid', 'test'):
        ver = load_verify(work / 'cued-false', split)
        for name, r in bank.items():
            if r['split'] != split:
                continue
            hits = sorted(s for s, v in ver.get(name, {}).items() if s < 8 and v.get('kind') == 'verified')
            cued8[name] = dict(verified=bool(hits), hits=hits, cls=r['cls'])
    primary = rate(list(cued_false.values()))
    guard = rate(list(cued_true.values()))
    plain = rate(list(plain_false.values()))
    cued_at8 = rate(list(cued8.values()))
    curve = []
    per_sample = {}
    for k in range(1, SAMPLES['cued-false'] + 1):
        hit = sum(1 for r in cued_false.values() if any(s < k for s in r['hits']))
        curve.append(dict(k=k, statements=hit, rate=100.0 * hit / 60))
        per_sample[k - 1] = sum(1 for r in cued_false.values() if k - 1 in r['hits'])
    pair = paired_bootstrap(cued8, plain_false)
    false_rows = [r for r in cued_false.values()]
    sensitivity = rate([r for r in false_rows if r['original'] != FALSE_ROW])
    q4 = {}
    for r in false_rows:
        q4.setdefault(r['q4'] or 'none', []).append(r)
    automation = read_json(work / 'automation.json') if (work / 'automation.json').is_file() else None
    status = audit_negation_status()
    for r in false_rows:
        r['negation_status'] = status.get(r['original'])
        if r['negation_status'] is None:
            raise SystemExit('no audit negation status for %s' % r['original'])
    by_status = {s: rate([r for r in false_rows if r['negation_status'] == s])
                 for s in ('proved', 'missing')}
    clean = [r for r in false_rows if r['negation_status'] == 'proved' and r['original'] != FALSE_ROW]
    missing_hits = [r['original'] for r in false_rows
                    if r['negation_status'] == 'missing' and r['verified']]
    doc = dict(
        issue=323, reference=FALSE_ROW,
        primary=dict(arm='cued-false', k=16, **primary),
        sensitivity_excluding_reference=sensitivity,
        plain=dict(arm='plain-false', k=8, **plain),
        cued_at_8=dict(arm='cued-false', k=8, **cued_at8),
        paired_cued_minus_plain=pair,
        guard=dict(arm='cued-true', k=8, **guard),
        guard_hits=[dict(name=n, **r) for n, r in cued_true.items() if r['verified']],
        tactic_floor=dict(verified=automation['verified'], per_tactic=automation['verified_per_tactic'],
                          statements=automation['statements']) if automation else None,
        q4={k: rate(v) for k, v in sorted(q4.items())},
        by_negation_status=by_status,
        clean_subset=dict(arm='cued-false', k=16, **rate(clean)),
        missing_status_hits=missing_hits,
        curve=curve, per_sample_verified=per_sample,
        false_rows=sorted(r['original'] for r in false_rows if r['verified']),
        seen=dict({run: completeness(work, run)[1] for run in RUNS}),
        cost={run: cost(work / run) for run in RUNS},
        reading=None)
    doc['cost_per_verified_disproof'] = dict(
        gpu_hours=(doc['cost']['cued-false']['engine_gpu_hours'] / primary['hits']
                   if primary['hits'] else None),
        lean_cpu_hours=(doc['cost']['cued-false']['lean_cpu_seconds'] / 3600.0 / primary['hits']
                        if primary['hits'] else None))
    if primary['hits'] >= 6 and guard['hits'] == 0:
        doc['reading'] = 'USABLE'
    elif primary['hits'] >= 1:
        doc['reading'] = 'LOW-RECALL'
    else:
        doc['reading'] = 'NONE DETECTED'
    write_new(work / 'analysis.json', doc)
    print(json.dumps(dict(primary=primary, sensitivity=sensitivity, plain=plain, cued8=cued_at8,
                          pair=pair, guard=guard, reading=doc['reading']), indent=1))


# --- self-test --------------------------------------------------------------------------------------

def self_test():
    stmt = ('import Mathlib\n\n/-- doc -/\ntheorem t {G : Type*} [Group G] (a b : G)\n'
            '  (h : a * b = b * a) :\n  a * b = b * a := by')
    neg = negate(stmt)
    assert neg['theorem'] == 't_neg' and neg['binders']
    assert neg['code'].endswith('theorem t_neg : ¬ (∀ {G : Type*} [Group G] (a b : G)\n'
                                '  (h : a * b = b * a), a * b = b * a) := by'), neg['code']
    assert neg['code'].startswith('import Mathlib\n\n/-- doc -/\n')
    closed = negate('theorem u : 1 = 1 := by')
    assert closed['theorem'] == 'u_neg' and closed['code'].endswith('theorem u_neg : ¬ (1 = 1) := by')
    assert not closed['binders']
    try:
        split_decl('theorem bad')
        raise AssertionError('a declaration without a colon must be refused')
    except ValueError:
        pass
    assert classify(dict(conflict=False, false=True, nl_wrong=False, q3='false')) == 'false'
    assert classify(dict(conflict=False, false=False, q3='true', solved16=0)) == 'true_hard'
    assert classify(dict(conflict=True)) == 'conflict'
    assert [round(x, 4) for x in clopper_pearson(0, 60)] == [0.0, 0.0596]
    assert [round(x, 2) for x in clopper_pearson(6, 60)] == [0.04, 0.21]
    print('negation self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['bank', 'automation', 'freeze', 'check-freeze', 'analyse', 'self-test'])
    p.add_argument('--work', type=Path, default=WORK)
    p.add_argument('--project', type=Path, help='staged Lean 4.9.0 / Mathlib project')
    p.add_argument('--lean', type=Path, default=Path('~/.elan/toolchains/leanprover--lean4---v4.9.0/bin/lean').expanduser())
    p.add_argument('--check', action='store_true', help='bank: compile-gate the negations (needs --project)')
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--allow-partial', action='store_true')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
        return
    a.work.mkdir(parents=True, exist_ok=True)
    globals()[a.phase.replace('-', '_')](a)


if __name__ == '__main__':
    main()
