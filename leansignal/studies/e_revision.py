#!/usr/bin/env python3
"""E (213): after a failed Lean check, does the compiler diagnostic change the next block?

166 (R1) resampled only the final Lean block of an attempt after its own reasoning, with no error
feedback (U). E holds the attempt prefix fixed and compares four revisions of the same failed
attempt, at the same number of generated blocks:

  U4  166's own blocks k = 0, 1 of the attempt (no regeneration): a blind redraw
  F4  the attempt's text up to the final-block heading, then the bare failure cue
      "Your previous final Lean block failed to compile. Write a corrected complete Lean 4 proof.",
      then the heading and the opening fence
  E4  F4 plus the original final block's Lean diagnostic, captured under the 016 policy, with the
      compile path normalised and the text deterministically truncated
  G4  F4 plus a *wrong* diagnostic drawn from another theorem of the same bank under a pre-declared
      matching rule (same error class, closest truncated length, deterministic seed); the placebo
      that separates "an explanation" from "a correct explanation" (2610.22698's control)

Only attempts whose own final block failed the 016 check are revised (F4's cue would be false on a
passing attempt, and E4 has no diagnostic there). All four arms share slots, pool and block count,
so every contrast is prompt-only. The revision candidate is a randomly drawn own failed attempt (a
seeded permutation of the theorem's pool): the cue/diagnostic the model sees belongs to that drawn
attempt q, not the slot's failed attempt s. Scores are replayed at equal generated tokens (the 4
attempts x 2 blocks pool) and every theorem-clustered interval is a paired bootstrap over 200
seeded orderings and 2,000 replicates. Primary contrast: E4 - G4 (correct vs wrong diagnostic).
Secondaries: G4 - F4 (any error text), E4 - F4, F4 - U4 (the cue).

Phases (the work folder holds generated text and diagnostics; they stay outside Git):
  sample    (CPU) the first 4 in-scope attempts of every theorem of 166's sample, with the
            original verdict; only the failed ones enter the revised pool
  freeze    (CPU) hash the plan, the module, the inputs and the sample into freeze.json; commit it
  boundary  (CPU, study container: needs the tokenizer) token boundary at the final-block heading
  diagnose  (Lean) compile each pooled attempt's original final block once under the 016 policy
  match     (CPU) draw every pooled attempt's wrong diagnostic under the frozen matching rule
  generate  (GPU) 2 blocks per pooled attempt for F4, E4 and G4, the banks' protocol, resumable
  verify    (Lean) every generated block under the 016 policy; follows the generation job
  analyse   (CPU) the frozen reading, the contrasts and every reported quantity
  self-test
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time

from leansignal.studies import reformalise as r1
from leansignal.studies.reformalise import (NESTED, SAMPLES, BOOT, NEAR_COPY, sha, seed_of, write_line, last_block,
                                            prefix_of, similarity, new_block, first_success_cost, bootstrap,
                                            load_boundaries)
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import use_project

R1_BLOCKS = Path('work/r1/blocks')
BANKS = ['goedel-minif2f', 'goedel-proofnet']   # Goedel-Prover-V2-8B, the two development banks
GOEDEL = BANKS
CUT_ATTEMPTS = 4
M = 2
ARMS = ('U4', 'F4', 'E4', 'G4')
NEW_ARMS = ('F4', 'E4', 'G4')                    # generated; U4 is 166's own rows
CANDIDATES = CUT_ATTEMPTS * M                    # the replay's candidate budget
CUE = 'Your previous final Lean block failed to compile. Write a corrected complete Lean 4 proof.'
HEAD = '\n\n### Complete Lean 4 Proof\n\n'                # the heading before every Goedel final block
CANON = HEAD + '```lean4\n'                               # heading plus the opening fence
DIAG_LABEL = 'The Lean 4 compiler reported:'
# The pre-declared shallow/semantic split of the error classes (2610.26942's step-level claim is
# descriptive here; never a gate).
SHALLOW_CLASSES = ('tactic_failure', 'unknown_identifier', 'parse_error', 'no_goals')
DIAG_CHARS = 1200
DIAG_MESSAGES = 6
BUDGETS = (4, 16)
CHARGES = (0.0, 0.1, 0.3, 1.0)
REPLICATES = r1.REPLICATES
BOOTSTRAP = r1.BOOT
POLICY = dict(r1.POLICY)                        # 016: wall 3600 s, 300 CPU-s, 400,000 heartbeats
POLICY.update(silence=300)                      # 144's watchdog on top, as in the banks' checks
PRIMARY_PP = 1.0
COMPLETE_SHARE = 0.75                      # theorem-level floor, as in the plan
ATTEMPT_SHARE = 1.0                        # every pooled attempt must carry all 3 arms x M rows
REPO = Path(__file__).resolve().parents[2]

ERROR_CLASSES = (
    ('heartbeat_timeout', r'maximum number of heartbeats|timeout at `'),
    ('unsolved_goals', r'unsolved goals'),
    ('unknown_identifier', r'unknown (?:identifier|constant|tactic|namespace|field|declaration)'),
    ('type_mismatch', r'type mismatch|application type mismatch|failed to synthesize|'
                      r'expected .* but|does not match'),
    ('tactic_failure', r'linarith failed|omega could not|`simp` failed|simp failed|'
                       r'norm_num failed|`ring` failed|ring failed|failed to prove|'
                       r'`nlinarith` failed|`polyrith` failed'),
    ('parse_error', r'unexpected (?:token|end)|syntax error|parser|unexpected syntax'),
    ('no_goals', r'no goals to be solved'),
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def sha256_dir(path):
    """One digest over a directory of JSONL files: names in sorted order, each file's sha256."""
    h = hashlib.sha256()
    for p in sorted(Path(path).iterdir()):
        if p.is_file():
            h.update(p.name.encode() + b'\0' + bytes.fromhex(sha256_file(p)))
    return h.hexdigest()


def freeze_inputs():
    """Every input generation and the reading depend on, by name and sha256 (the module is separate)."""
    out = dict(plan=sha256_file(REPO / 'experiments/213-e-revision/PLAN.md'))
    for bank in BANKS:
        run = Path(r1.BANKS[bank]['run'])
        out['%s/protocol.json' % bank] = sha256_file(run / 'protocol.json')
        for phase in ('gen', 'verify'):
            out['%s/%s/%s' % (bank, phase, r1.SPLIT)] = sha256_dir(run / phase / r1.SPLIT)
        out['%s/r1-blocks' % bank] = sha256_file(R1_BLOCKS / ('blocks-%s.jsonl' % bank))
    return out


def check_freeze(work, phase):
    """`sample` writes freeze.json; generation, verification and the reading check it.

    Input or sample drift after the freeze is fatal. The module hash is checked by
    `check_frozen_code` where a changed module would silently change what is generated or read."""
    path = Path(work) / 'freeze.json'
    if not path.exists():
        raise SystemExit('no freeze.json: run the sample phase first')
    frozen = json.loads(path.read_text())
    now = freeze_inputs()
    changed = sorted(k for k in frozen['inputs'] if frozen['inputs'][k] != now.get(k))
    if changed:
        raise SystemExit('%s: frozen inputs changed after the freeze: %s' % (phase, ', '.join(changed)))
    sample = Path(work) / 'sample.jsonl'
    if sha256_file(sample) != frozen['sample_sha256']:
        raise SystemExit('%s: sample.jsonl changed after the freeze' % phase)


def check_frozen_code(work):
    if module_frozen(work) is False:
        raise SystemExit('the module changed after the freeze; re-freeze before generating or verifying')


def module_frozen(work):
    """Whether the module is still the one the freeze recorded (False = edited after the freeze)."""
    path = Path(work) / 'freeze.json'
    if not path.exists():
        return None
    return json.loads(path.read_text())['module'] == sha256_file(Path(__file__).resolve())


def appended_text(arm, diagnostic):
    """The prompt text appended after the attempt's own prefix, before the model continues.

    F4 shows only the cue; E4 shows the attempt's own diagnostic; G4 shows the matched wrong one.
    With an empty diagnostic E4 and G4 are exactly F4 (the shared rows)."""
    if arm == 'F4' or not diagnostic:
        return '\n\n' + CUE + CANON
    return '\n\n' + CUE + '\n\n' + DIAG_LABEL + '\n\n' + diagnostic + CANON


def arm_diagnostic(arm, diag_row, wrong_row):
    """The diagnostic text the arm's prompt shows ('' for F4 and the shared rows)."""
    if arm == 'E4':
        return diag_text(diag_row)
    if arm == 'G4':
        return (wrong_row or {}).get('wrong_diagnostic', '')
    return ''


def normalise_diag(text):
    """The compile temp path normalised, fences defused, trailing whitespace removed."""
    text = re.sub(r'/tmp/[^\s:]+/Candidate\.lean', 'Candidate.lean', text)
    text = text.replace('```', "'''")
    return text.rstrip()


def truncate_diag(text):
    """The frozen truncation rule: first 6 Lean messages, then the first 1,200 characters.

    Lean writes one block per message, each starting `Candidate.lean:line:col: error: ...`. The
    text is cut at the 7th such start (keeping the first 6 messages), then at 1,200 characters."""
    starts = [m.start() for m in re.finditer(r'(?m)^Candidate\.lean:\d+:\d+: (?:error|warning): ', text)]
    if len(starts) > DIAG_MESSAGES:
        text = text[:starts[DIAG_MESSAGES]]
    return text[:DIAG_CHARS].rstrip()


def diag_text(row):
    """The diagnostic as the prompt shows it (never the untruncated capture)."""
    return truncate_diag((row or {}).get('diagnostic', ''))


def first_message(diagnostic):
    """The first `error:` message of a normalised diagnostic, for the descriptive class table."""
    m = re.search(r'(?m)^Candidate\.lean:\d+:\d+: error: (.*)', diagnostic)
    if not m:
        m = re.search(r'(?m)^error: (.*)', diagnostic)
    return m.group(1) if m else ''


def error_class(diagnostic):
    """The pre-declared class of the first error message (descriptive, never a gate)."""
    head = first_message(diagnostic)
    for name, pattern in ERROR_CLASSES:
        if re.search(pattern, head):
            return name
    return 'other'


def class_split(cls):
    """The pre-declared descriptive split: shallow tactic-execution vs semantic failure."""
    return 'shallow' if cls in SHALLOW_CLASSES else 'semantic'


def wrong_of(work, bank):
    """{(theorem, sample): row} of the frozen wrong-diagnostic draw."""
    return {(r['theorem'], r['sample']): r for r in read_jsonl(Path(work) / ('wrong-%s.jsonl' % bank))}


def draw_wrong(work, bank):
    """The frozen G4 matching rule, for every pooled attempt whose own capture is non-empty.

    The wrong diagnostic is another theorem's capture from the same bank, preferring the same
    pre-declared error class, then the closest truncated character length; the seed breaks ties.
    Attempts with an empty capture get no row (their G4 is the shared F4 row)."""
    diags = diag_of(work, bank)
    pool = pool_attempts(work, bank)
    have = [(n, s) for n, ss in sorted(pool.items()) for s in ss if diag_text(diags.get((n, s)))]
    by_class = collections.defaultdict(list)
    for n, s in have:
        by_class[diags[(n, s)]['diagnostic_class']].append((n, s))
    rows = []
    for n, s in have:
        d = diag_text(diags[(n, s)])
        cls = diags[(n, s)]['diagnostic_class']
        cand = [x for x in by_class[cls] if x[0] != n]
        class_match = True
        if not cand:                     # a class with no other theorem: fall back, count it
            cand = [x for x in have if x[0] != n]
            class_match = False
        if not cand:
            raise SystemExit('no wrong diagnostic available: %s/%d' % (n, s))
        cand.sort(key=lambda x: (abs(len(diag_text(diags[x])) - len(d)),
                                 seed_of('e-wrong', bank, n, s, x[0], x[1])))
        w = cand[0]
        wd = diag_text(diags[w])
        rows.append(dict(bank=bank, theorem=n, sample=s, diagnostic_class=cls,
                         shallow=class_split(cls) == 'shallow', class_match=class_match,
                         source_theorem=w[0], source_sample=w[1],
                         source_class=diags[w]['diagnostic_class'],
                         right_chars=len(d), wrong_chars=len(wd), abs_delta=abs(len(wd) - len(d)),
                         rel_delta=abs(len(wd) - len(d)) / len(d), seed=seed_of('e-wrong', bank, n, s),
                         wrong_diagnostic=wd))
    return rows


def match(args):
    """Write every pooled attempt's wrong diagnostic under the frozen matching rule (CPU)."""
    work = Path(args.work)
    check_freeze(work, 'match')
    check_frozen_code(work)
    for bank in (args.banks or BANKS):
        out = work / ('wrong-%s.jsonl' % bank)
        if out.exists():
            raise SystemExit(str(out) + ' exists')
        rows = draw_wrong(work, bank)
        for r in rows:
            write_line(out, r)
        print(bank, 'wrong diagnostics %d' % len(rows), flush=True)


def pool_attempts(work, bank):
    """{theorem: [sample, ...]} of the pooled attempts of one bank: the first 4 in-scope attempts of
    every theorem of 166's sample whose own final block failed the 016 check.

    Attempts the boundary phase skipped (no canonical final-block heading) are dropped here, so
    every later phase and the reading see one pool."""
    skipped = {(r['theorem'], r['sample']) for r in read_jsonl(Path(work) / ('boundary-%s.jsonl' % bank))
               if r.get('skipped')}
    out = collections.defaultdict(list)
    for r in read_jsonl(Path(work) / 'sample.jsonl'):
        if r['bank'] == bank and r['pool'] and (r['theorem'], r['sample']) not in skipped:
            out[r['theorem']].append(r['sample'])
    return {n: sorted(s) for n, s in out.items()}


def sample(args):
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    out = work / 'sample.jsonl'
    if out.exists():
        raise SystemExit('sample.jsonl exists; the sample is frozen')
    counts, rows = {}, []
    for bank in BANKS:
        c = collections.Counter()
        for name, att in sorted(r1.bank_rows(bank).items()):
            if len(att) != SAMPLES:
                raise SystemExit('%s/%s has %d samples' % (bank, name, len(att)))
            npass = sum(v['passed'] is True for _, v in att.values())
            c['theorems'] += 1
            if npass == SAMPLES:
                c['always'] += 1
                continue
            c['never' if npass == 0 else 'mixed'] += 1
            cut = []
            for s in range(NESTED):
                g, v = att[s]
                ok, why, boundary = r1.scope(g)
                if ok:
                    cut.append((s, g, v, boundary))
                else:
                    c['out_' + why] += 1
            c['cut_attempts'] += len(cut)
            for s, g, v, boundary in cut[:CUT_ATTEMPTS]:
                rows.append(dict(bank=bank, theorem=name, sample=s, stratum='never' if npass == 0 else 'mixed',
                                 passed=v['passed'] is True, pool=v['passed'] is not True,
                                 boundary_char=boundary))
                c['pool' if v['passed'] is not True else 'passed'] += 1
        counts[bank] = dict(c)
    for r in rows:
        write_line(out, r)
    (work / 'sample-counts.json').write_text(json.dumps(counts, indent=1) + '\n')
    print(json.dumps(counts, indent=1))


def freeze(args):
    """Write the frozen hashes (record copy, plus the work copy every later phase checks)."""
    work = Path(args.work)
    out = REPO / 'experiments/213-e-revision/freeze.json'
    sample = work / 'sample.jsonl'
    frozen = dict(created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                  module=sha256_file(Path(__file__).resolve()),
                  code={str(p.relative_to(REPO)): sha256_file(p) for p in (
                      Path(__file__).resolve(),
                      REPO / 'leansignal/studies/reformalise.py',
                      REPO / 'leansignal/studies/splice.py',
                      REPO / 'leansignal/harness/lean.py',
                      REPO / 'leansignal/harness/engine.py',
                      REPO / 'leansignal/harness/submit.py',
                      REPO / 'leansignal/harness/rollouts.py',
                      REPO / 'experiments/213-e-revision/PLAN.md')},
                  inputs=freeze_inputs(), sample_sha256=sha256_file(sample),
                  commands=['python3 -m leansignal.studies.e_revision sample --work <work>',
                            'python3 -m leansignal.studies.e_revision boundary --work <work> --model <model>',
                            'python3 -m leansignal.studies.e_revision diagnose --work <work> --project <cache> --workers 3',
                            'python3 -m leansignal.studies.e_revision match --work <work>',
                            'python3 -m leansignal.harness.submit ... -- generate --work <work> --model <model>',
                            'python3 -m leansignal.studies.e_revision verify --work <work> --project <cache> --workers 3 --follow',
                            'python3 -m leansignal.studies.e_revision analyse --work <work> --out <record>/analysis.json'],
                  compute=dict(gpu_hours_cap=12, lean_cpu_hours_cap=80, lean_workers=3))
    text = json.dumps(frozen, indent=1) + '\n'
    out.write_text(text)
    (work / 'freeze.json').write_text(text)
    print(str(out), 'written; commit it before diagnose/generate')


def boundary(args):
    from transformers import AutoTokenizer
    work = Path(args.work)
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)

    def decode(x):
        return tok.decode(x, skip_special_tokens=True)
    rows = read_jsonl(work / 'sample.jsonl')
    for bank in BANKS:
        out = work / ('boundary-%s.jsonl' % bank)
        if out.exists():
            raise SystemExit(str(out) + ' exists')
        run, th = r1.bank_theorems(bank)
        want = collections.defaultdict(list)
        for r in rows:
            if r['bank'] == bank and r['pool']:
                want[r['theorem']].append(r['sample'])
        c = collections.Counter()
        for name in sorted(want):
            ids_p = tok.apply_chat_template([{'role': 'user', 'content': th[name]['prompt']}], tokenize=True,
                                            add_generation_prompt=True)
            gens = {}
            for g in read_jsonl(run / 'gen' / r1.SPLIT / (name + '.jsonl')):
                gens.setdefault(g['sample'], g)
            for s in sorted(want[name]):
                g = gens[s]
                if len(ids_p) != g['prompt_tokens']:
                    raise SystemExit('prompt tokens differ from the bank: %s/%d' % (name, s))
                ms, last = r1.last_block(g['text'])
                if last is None or not g['text'][:last.start(0)].endswith(HEAD):
                    write_line(out, dict(bank=bank, theorem=name, sample=s, skipped='no_canonical_heading',
                                         prompt_tokens=len(ids_p), output_tokens=g['output_tokens']))
                    c['skipped_no_canonical_heading'] += 1
                    print('skip no canonical heading: %s/%d' % (name, s), flush=True)
                    continue
                cut = last.start(0) - len(HEAD)
                j, p, exact = r1.token_boundary(decode, g['token_ids'], g['text'], cut)
                write_line(out, dict(bank=bank, theorem=name, sample=s, prompt_tokens=len(ids_p),
                                     prefix_tokens=j, prefix_chars=len(p), cut_chars=cut, exact=exact,
                                     decode_matches_text=decode(g['token_ids']) == g['text'],
                                     output_tokens=g['output_tokens']))
                c['rows'] += 1
                c['exact'] += exact
                c['decode_matches_text'] += decode(g['token_ids']) == g['text']
        print(bank, dict(c), flush=True)


def _compile(job):
    """One compile under the 016 policy; the full output is kept for the diagnostic capture."""
    code, name = job
    from leansignal.studies import splice
    return splice.compile_code(code, name)


def diagnose(args):
    """Compile every pooled attempt's original final block once; store the diagnostic outside Git."""
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    check_freeze(work, 'diagnose')
    check_frozen_code(work)
    for bank in (args.banks or BANKS):
        out = work / ('diag-%s.jsonl' % bank)
        done = {(r['theorem'], r['sample']) for r in read_jsonl(out)}
        run, th = r1.bank_theorems(bank)
        todo = []
        for name, samples in sorted(pool_attempts(work, bank).items()):
            gens, vers = {}, {}
            for g in read_jsonl(run / 'gen' / r1.SPLIT / (name + '.jsonl')):
                gens.setdefault(g['sample'], g)
            for r in read_jsonl(run / 'verify' / r1.SPLIT / (name + '.jsonl')):
                vers.setdefault(r['sample'], r)
            for s in samples:
                if (name, s) in done:
                    continue
                code, why = full_code(th[name]['lean4_code'], gens[s]['text'])
                if code is None:
                    write_line(out, dict(bank=bank, theorem=name, sample=s, kind=why, passed=False,
                                         bank_kind=vers[s]['kind'], diagnostic='', diagnostic_class=why,
                                         diagnostic_chars=0, diagnostic_truncated=0))
                    continue
                todo.append((name, s, code, vers[s]))
        print(bank, 'to diagnose %d' % len(todo), flush=True)
        if not todo:
            continue
        with ProcessPoolExecutor(args.workers) as pool:
            for i, ((name, s, code, v), res) in enumerate(
                    zip(todo, pool.map(_compile, [(c, th[n].get('theorem', n)) for n, _, c, _ in todo],
                                       chunksize=1)), 1):
                diag = normalise_diag(res['messages']) if res['kind'] == 'lean_error' else ''
                cls = error_class(diag) if diag else res['kind']
                bank_norm = normalise_diag(v.get('messages', ''))
                row = dict(bank=bank, theorem=name, sample=s, code_sha256=sha(code), kind=res['kind'],
                           passed=res['passed'], rc=res.get('rc'), cpu=res.get('cpu'), wall=res.get('wall'),
                           bank_kind=v['kind'],
                           bank_first_error=bool(first_message(diag) and
                                                 first_message(diag) in first_message(bank_norm)),
                           diagnostic_chars=len(diag), diagnostic_truncated=len(truncate_diag(diag)),
                           diagnostic_class=cls, diagnostic=diag)
                write_line(out, row)
                if i % 100 == 0:
                    print('diagnosed %d/%d' % (i, len(todo)), flush=True)


def diag_of(work, bank):
    return {(r['theorem'], r['sample']): r for r in read_jsonl(Path(work) / ('diag-%s.jsonl' % bank))}


def gen_queue(work, bank):
    """Attempt-major, label-independent order: theorem by seed, attempt by sample, F4 k=0,1 then E4
    k=0,1 then G4 k=0,1. E4/G4 are generated only where the original compile left a diagnostic;
    elsewhere they copy F4."""
    order = []
    for name, samples in pool_attempts(work, bank).items():
        order.append((seed_of('e-order', bank, name), name, samples))
    out = []
    for _, name, samples in sorted(order):
        for s in samples:
            for arm in NEW_ARMS:
                for k in range(M):
                    out.append((name, s, arm, k))
    return out


def gen_done(work, bank):
    return {(r['arm'], r['theorem'], r['sample'], r['k']): r
            for r in read_jsonl(Path(work) / ('gen-%s.jsonl' % bank))}


def fill_shared(work, bank):
    """E4 and G4 rows for attempts whose original compile has no diagnostic copy their F4 rows."""
    done = gen_done(work, bank)
    diags = diag_of(work, bank)
    out = work / ('gen-%s.jsonl' % bank)
    wrote = 0
    for name, samples in pool_attempts(work, bank).items():
        for s in samples:
            if diag_text(diags.get((name, s))):
                continue
            for arm in ('E4', 'G4'):
                for k in range(M):
                    key = (arm, name, s, k)
                    f4 = done.get(('F4', name, s, k))
                    if key in done or f4 is None:
                        continue
                    write_line(out, dict(f4, arm=arm, shared=True))
                    wrote += 1
    return wrote


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    check_freeze(work, 'generate')
    check_frozen_code(work)
    max_num_seqs = r1.MODELS['goedel']['max_num_seqs']
    protos = {b: json.loads((Path(r1.BANKS[b]['run']) / 'protocol.json').read_text()) for b in BANKS}
    gens = {b: p['generation'] for b, p in protos.items()}
    max_len = {g['max_model_len'] for g in gens.values()}
    assert len(max_len) == 1 and all(g['temperature'] == 1.0 and g['top_p'] == 0.95 for g in gens.values())
    max_len = max_len.pop()
    for b in BANKS:
        pool = sum(len(s) for s in pool_attempts(work, b).values())
        if len(load_boundaries(work, b)) < pool:
            raise SystemExit('boundary rows missing: run the boundary phase first')
        diags_b = diag_of(work, b)
        if len(diags_b) < pool:
            raise SystemExit('diagnostic rows missing: run the diagnose phase first')
        have = sum(1 for n, ss in pool_attempts(work, b).items() for s in ss
                   if diag_text(diags_b.get((n, s))))
        if len(wrong_of(work, b)) < have:
            raise SystemExit('wrong diagnostics missing: run the match phase first')
    done = {b: gen_done(work, b) for b in BANKS}
    for b in BANKS:
        fill_shared(work, b)
        done[b] = gen_done(work, b)
    bank_ids, diags, wrongs, bnds, theorems = {}, {}, {}, {}, {}
    for b in BANKS:
        run, th = r1.bank_theorems(b)
        theorems[b] = th
        bnds[b] = load_boundaries(work, b)
        diags[b] = diag_of(work, b)
        wrongs[b] = wrong_of(work, b)
        for name in {n for (n, _) in bnds[b]}:
            for g in read_jsonl(run / 'gen' / r1.SPLIT / (name + '.jsonl')):
                if g['sample'] < NESTED:
                    bank_ids.setdefault((b, name, g['sample']), g)
    todo = []
    for b in BANKS:
        for name, s, arm, k in gen_queue(work, b):
            if (arm, name, s, k) in done[b]:
                continue
            if arm in ('E4', 'G4') and not diag_text(diags[b].get((name, s))):
                continue                # copies of F4; fill_shared writes them
            todo.append((b, name, s, arm, k))
    print('pending %d blocks' % len(todo), flush=True)
    if not todo:
        return
    engine = generation_engine(args.model, max_len, max_num_seqs)
    tok = engine.get_tokenizer()
    core = engine.llm_engine
    started = time.monotonic()
    deadline = started + args.max_seconds
    meta, stats = {}, collections.Counter()
    pending_at_start = len(todo)
    prompt_cache = {}

    def prompt_ids(bank, name):
        if (bank, name) not in prompt_cache:
            prompt_cache[(bank, name)] = tok.apply_chat_template(
                [{'role': 'user', 'content': theorems[bank][name]['prompt']}], tokenize=True,
                add_generation_prompt=True)
        return prompt_cache[(bank, name)]

    def refill():
        while todo and len(meta) < args.window:
            bank, name, s, arm, k = todo.pop(0)
            g = bank_ids[(bank, name, s)]
            b = bnds[bank][(name, s)]
            pids = prompt_ids(bank, name)
            assert len(pids) == b['prompt_tokens']
            add = tok.encode(appended_text(arm, arm_diagnostic(arm, diags[bank].get((name, s)),
                                                               wrongs[bank].get((name, s)))),
                             add_special_tokens=False)
            ids = list(pids) + list(g['token_ids'][:b['prefix_tokens']]) + list(add)
            mx = max_len - len(ids)
            rid = '%s|%s|%d|%d|%s|%d' % (bank, name, s, k, arm, time.time_ns())
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                            seed=seed_of('e', bank, name, s, arm, k)))
            meta[rid] = (bank, name, s, arm, k, len(ids), b['prefix_tokens'], len(add), mx, time.time())
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            bank, name, s, arm, k, n_in, n_pre, n_add, mx, t0 = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(work / ('gen-%s.jsonl' % bank), dict(
                bank=bank, theorem=name, sample=s, arm=arm, k=k, input_tokens=n_in, prefix_tokens=n_pre,
                appended_tokens=n_add, max_tokens=mx, output_tokens=len(c.token_ids),
                finish_reason=c.finish_reason, text=c.text, shared=False,
                seed=seed_of('e', bank, name, s, arm, k), wall_seconds_since_enqueue=time.time() - t0))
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
    for b in BANKS:
        fill_shared(work, b)
    rec = dict(stats, model_key='goedel', seconds=time.monotonic() - started,
               gpu=torch.cuda.get_device_name(0), job=os.environ.get('PBS_JOBID'),
               max_num_seqs=max_num_seqs, max_model_len=max_len, pending_at_start=pending_at_start,
               unfinished_at_stop=len(meta),
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-goedel-%d.json' % time.time_ns())).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def attempt_text(g, bnd, arm, diag_row, wrong_row, continuation):
    """The whole text a candidate would have produced: attempt prefix, appended prompt, continuation."""
    return prefix_of(bnd, g['text']) + appended_text(arm, arm_diagnostic(arm, diag_row, wrong_row)) + continuation


def candidate_block(whole, bound):
    """The Lean block the candidate wrote after the prompt's appended opening fence, or None.

    The block starts at the fence that ends the appended text (````lean4\\n`, 9 characters), never
    inside the prefix: the token boundary can drop 1-2 characters at the cut, and when the attempt's
    reasoning ends with a closing fence those characters are its last backtick(s). Searching the
    whole text for the last closed block lets that truncated fence swallow the appended one, so the
    candidate's own block is never seen (64-74% of the pooled attempts). Parse from the fence."""
    fence = len('```lean4\n')
    _, last = r1.last_block(whole[bound - fence:])
    return last.group(1) if last is not None else None


def bank_texts(work, bank):
    """{(theorem, sample): the bank attempt's generated text} for the pooled attempts, read once."""
    run = Path(r1.BANKS[bank]['run'])
    out = {}
    for name in pool_attempts(work, bank):
        for g in read_jsonl(run / 'gen' / r1.SPLIT / (name + '.jsonl')):
            out[(name, g['sample'])] = g['text']
    return out


def verify_pending(work, bank, texts):
    """[(key, code_or_None, reason)] for generated blocks without a verify row."""
    th = r1.bank_theorems(bank)[1]
    bnds = load_boundaries(work, bank)
    diags, wrongs = diag_of(work, bank), wrong_of(work, bank)
    vdone = {(r['arm'], r['theorem'], r['sample'], r['k'])
             for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))}
    out = []
    for key, row in gen_done(work, bank).items():
        arm, name, s, k = key
        if key in vdone:
            continue
        g = {'text': texts[(name, s)]}
        b = bnds[(name, s)]
        whole = attempt_text(g, b, arm, diags.get((name, s)), wrongs.get((name, s)), row['text'])
        bound = len(prefix_of(b, g['text'])) + len(appended_text(
            arm, arm_diagnostic(arm, diags.get((name, s)), wrongs.get((name, s)))))
        nb = candidate_block(whole, bound)
        if row['finish_reason'] != 'stop':
            out.append((key, None, 'truncated'))
        elif nb is None:
            out.append((key, None, 'no_code_block'))
        else:
            code, why = full_code(th[name]['lean4_code'], '```lean4\n' + nb + '\n```')
            out.append((key, code, why))
    return out


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    check_freeze(work, 'verify')
    check_frozen_code(work)
    banks = args.banks or BANKS
    caches = {b: r1.bank_cache(b) for b in banks}
    for b in banks:
        for r in read_jsonl(work / ('verify-%s.jsonl' % b)):
            if r.get('code_sha256') and r['kind'] in ('verified', 'lean_error', 'cpu_limit', 'silence'):
                caches[b].setdefault(r['code_sha256'], dict(kind=r['kind'], passed=r['passed'], source='e'))
    names = {b: r1.bank_theorems(b)[1] for b in banks}
    texts = {b: bank_texts(work, b) for b in banks}
    order = {(b, arm, name, s, k): i for b in banks for i, (name, s, arm, k) in enumerate(gen_queue(work, b))}
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            jobs = []
            for b in banks:
                for key, code, why in verify_pending(work, b, texts[b]):
                    jobs.append((order.get((b,) + key, 1 << 30), b, key, code, why))
            jobs.sort()
            if not jobs:
                if not args.follow or (work / 'verify-stop').exists() or all_generated(work, banks):
                    break
                time.sleep(args.poll)
                continue
            fresh, waiting = [], collections.defaultdict(list)
            for _, b, key, code, why in jobs:
                row = dict(arm=key[0], theorem=key[1], sample=key[2], k=key[3])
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
                    fresh.append((b, h, code, key[1]))
                waiting[(b, h)].append(row)
            print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs), time.monotonic() - t0),
                  flush=True)
            for i, ((b, h, _, name), res) in enumerate(zip(
                    fresh, pool.map(_compile, [(c, names[b][n].get('theorem', n)) for b, _, c, n in fresh],
                                    chunksize=1)), 1):
                caches[b][h] = dict(kind=res['kind'], passed=res['passed'], source='e')
                for j, row in enumerate(waiting.pop((b, h))):
                    extra = dict(res, compiled=True, policy=POLICY) if j == 0 else dict(
                        kind=res['kind'], passed=res['passed'], cached='e')
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, code_sha256=h, **extra))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            if not args.follow:
                break


def all_generated(work, banks):
    for b in banks:
        rows = gen_done(work, b)
        if len(rows) < len(NEW_ARMS) * M * sum(len(s) for s in pool_attempts(work, b).values()):
            return False
    return True


# --- analysis -------------------------------------------------------------------------------------

def load_blocks(work, bank):
    """({arm: {(theorem, sample): [(generated tokens, charged prefix, passed), ...]}}, pool_by_theorem)
    for the attempts whose U4, F4 and E4 rows are all present."""
    bnds = load_boundaries(work, bank)
    diags = diag_of(work, bank)
    gens, ver = gen_done(work, bank), {}
    for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank)):
        ver.setdefault((r['arm'], r['theorem'], r['sample'], r['k']), r)
    u4 = collections.defaultdict(list)
    for r in read_jsonl(R1_BLOCKS / ('blocks-%s.jsonl' % bank)):
        if r['k'] < M:
            u4[(r['theorem'], r['sample'])].append(r)
    out = {arm: {} for arm in ARMS}
    for name, samples in pool_attempts(work, bank).items():
        for s in samples:
            u = sorted(u4.get((name, s), []), key=lambda r: r['k'])
            rows = {arm: ([gens.get((arm, name, s, k)) for k in range(M)],
                          [ver.get((arm, name, s, k)) for k in range(M)]) for arm in NEW_ARMS}
            if len(u) < M or any(x is None for gs, vs in rows.values() for x in gs + vs):
                continue
            b = bnds[(name, s)]
            out['U4'][(name, s)] = [(x['output_tokens'], x['prefix_tokens'], x['passed'] is True) for x in u]
            for arm, (gs, vs) in rows.items():
                out[arm][(name, s)] = [(g['output_tokens'], b['prefix_tokens'] + g['appended_tokens'],
                                        v['passed'] is True) for g, v in zip(gs, vs)]
    return out


def replay_e(c, y, blocks, rng):
    """(candidate policy items, F2 token-policy items) of every arm for one ordering.

    The fresh order is 166's. After each failed in-scope fresh attempt a 2-block slot opens from a
    seeded permutation of the complete pool, the same permutation and block order for all arms. The
    candidate policy ends after the pool's last block (at most 8 candidates); the token policy keeps
    the remaining fresh attempts, as 166/F2's budgets do."""
    first = list(rng.permutation(NESTED))
    rest = list(NESTED + rng.permutation(SAMPLES - NESTED))
    order = first + rest
    pool = sorted(blocks['U4'])
    sigma = [pool[i] for i in rng.permutation(len(pool))] if pool else []
    kperm = {s: list(rng.permutation(len(blocks['U4'][s]))) for s in pool}
    seqs = {arm: [] for arm in ARMS}
    slot = 0
    for s in order:
        for arm in ARMS:
            seqs[arm].append((c[s], 0, y[s], False))
        if not y[s] and s in blocks['U4'] and slot < len(sigma):
            q = sigma[slot]
            slot += 1
            for arm in ARMS:
                seqs[arm].extend((blocks[arm][q][k][0], blocks[arm][q][k][1], blocks[arm][q][k][2], True)
                                 for k in kperm[q])
    cand = {}
    for arm, items in seqs.items():
        last = max((i for i, x in enumerate(items) if x[3]), default=-1)
        cand[arm] = items[:last + 1]
    return cand, seqs


def candidate_score(items):
    """Solved within the 8-candidate policy: walk to the pool's last block, stop before a 9th."""
    n = 0
    for _, _, ok, cand in items:
        if cand:
            if n >= CANDIDATES:
                return 0
            n += 1
        if ok:
            return 1
    return 0


def token_score(items, budget, charge):
    total = 0.0
    for g, p, ok, _ in items:
        total += g + charge * p
        if total > budget * (1 + 1e-9):
            return 0
        if ok:
            return 1
    return 0


def theorem_scores_e(bank, name, c, y, blocks):
    """Mean over the 200 seeded orderings of the candidate policy and the F2 token budgets."""
    import numpy as np
    rng = np.random.default_rng(seed_of('e-replay', bank, name))
    unit = sum(c) / len(c)
    acc = collections.defaultdict(float)
    for _ in range(REPLICATES):
        cand, full = replay_e(c, y, blocks, rng)
        for arm in ARMS:
            acc['%s|cand' % arm] += candidate_score(cand[arm])
            for b in BUDGETS:
                for lam in CHARGES:
                    acc['%s|%d|%g' % (arm, b, lam)] += token_score(full[arm], b * unit, lam)
    return {k: v / REPLICATES for k, v in acc.items()}


def analyse(args):
    import numpy as np
    work = Path(args.work)
    check_freeze(work, 'analyse')
    per_bank, report, candidate_stats = {}, {}, []
    class_rows = collections.defaultdict(collections.Counter)
    primary_theorems, coverage, wrong_report, shared = {}, {}, {}, {}
    for bank in BANKS:
        rows = r1.bank_rows(bank)
        smp = [r for r in read_jsonl(work / 'sample.jsonl') if r['bank'] == bank]
        blocks = load_blocks(work, bank)
        pool = pool_attempts(work, bank)
        missing = sorted((n, s) for n, ss in pool.items() for s in ss if (n, s) not in blocks['U4'])
        coverage[bank] = dict(pool_attempts=sum(len(s) for s in pool.values()),
                              complete_attempts=sum(len(s) for s in pool.values()) - len(missing),
                              missing_count=len(missing), missing=[list(x) for x in missing[:50]])
        bnds, diags, wrongs = load_boundaries(work, bank), diag_of(work, bank), wrong_of(work, bank)
        empty = sorted((n, s) for n, ss in pool.items() for s in ss if not diag_text(diags.get((n, s))))
        shared[bank] = dict(attempts=len(empty), blocks=len(empty) * M * 2, rows=[list(x) for x in empty])
        wr = list(wrongs.values())
        wrong_report[bank] = dict(
            draws=len(wr), class_match=sum(1 for r in wr if r['class_match']),
            class_mismatch=sum(1 for r in wr if not r['class_match']),
            sources=len({r['source_theorem'] for r in wr}),
            max_source_reuse=max(collections.Counter(r['source_theorem'] for r in wr).values(), default=0),
            mean_abs_delta=float(np.mean([r['abs_delta'] for r in wr])) if wr else None,
            median_rel_delta=float(np.median([r['rel_delta'] for r in wr])) if wr else None,
            max_rel_delta=max((r['rel_delta'] for r in wr), default=None),
            classes=dict(collections.Counter(r['diagnostic_class'] for r in wr)))
        ver = collections.defaultdict(dict)
        for r in read_jsonl(work / ('verify-%s.jsonl' % bank)):
            ver[(r['theorem'], r['sample'], r['k'])][r['arm']] = r
        gens = gen_done(work, bank)
        strata = {r['theorem']: r['stratum'] for r in smp}
        scores = {}
        for name, att in sorted(rows.items()):
            c = [att[s][0]['output_tokens'] for s in range(SAMPLES)]
            y = [att[s][1]['passed'] is True for s in range(SAMPLES)]
            bl = {arm: {s: v[(name, s)] for (n, s) in v if n == name} for arm, v in blocks.items()}
            if not bl['U4']:
                continue
            scores[name] = theorem_scores_e(bank, name, c, y, bl)
            primary_theorems.setdefault(bank, []).append(name)
        per_bank[bank] = scores
        # per-block statistics, near copies and the descriptive class table
        for (arm, name, s, k), row in gens.items():
            if arm not in NEW_ARMS:
                continue
            v = ver[(name, s, k)].get(arm)
            if v is None:
                continue
            g = rows[name][s][0]
            _, orig = last_block(g['text'])
            b = bnds[(name, s)]
            shown = arm_diagnostic(arm, diags.get((name, s)), wrongs.get((name, s)))
            whole = attempt_text(g, b, arm, diags.get((name, s)), wrongs.get((name, s)), row['text'])
            nb = candidate_block(whole, len(prefix_of(b, g['text'])) + len(appended_text(arm, shown)))
            simv = similarity(nb, orig.group(1)) if nb is not None else None
            cls = (diags.get((name, s)) or {}).get('diagnostic_class', 'none')
            candidate_stats.append(dict(bank=bank, arm=arm, theorem=name, sample=s, k=k, sim=simv,
                                        passed=v['passed'] is True, truncated=row['finish_reason'] != 'stop',
                                        shared=bool(row.get('shared')), output_tokens=row['output_tokens'],
                                        prefix_tokens=row['prefix_tokens'],
                                        appended_tokens=row['appended_tokens'], cls=cls))
            if arm in ('E4', 'G4'):
                class_rows[bank][(arm, cls, v['passed'] is True)] += 1
        report[bank] = dict(theorems=len(rows), primary_theorems=len(primary_theorems.get(bank, [])),
                            pool_theorems=len(pool), pool_attempts=sum(len(s) for s in pool.values()),
                            strata=dict(collections.Counter(strata.values())))
    # --- contrasts over the primary theorems (a non-empty, complete pool)
    res = {}

    def add(label, a, b, key, banks, seed):
        sub = {bank: {n: per_bank[bank][n] for n in primary_theorems.get(bank, [])} for bank in banks}
        if any(len(v) == 0 for v in sub.values()):
            return
        res[label] = bootstrap(sub, '%s|%s' % (a, key), '%s|%s' % (b, key), banks, seed_of('e-boot', label, key))
    cand_pairs = (('E4', 'G4'), ('G4', 'F4'), ('E4', 'F4'), ('F4', 'U4'), ('E4', 'U4'), ('G4', 'U4'))
    for i, (a, b) in enumerate(cand_pairs):
        add('%s-%s|goedel' % (a, b), a, b, 'cand', BANKS, 100 + i)
        for j, bank in enumerate(BANKS):
            add('%s-%s|%s' % (a, b, bank), a, b, 'cand', [bank], 110 + i * 10 + j)
    for b in BUDGETS:
        for lam in CHARGES:
            key = '%d|%g' % (b, lam)
            for label, banks in (('goedel', BANKS),) + tuple((x, [x]) for x in BANKS):
                for i, (a, c) in enumerate((('E4', 'G4'), ('G4', 'F4'), ('E4', 'F4'), ('F4', 'U4'))):
                    add('%s-%s|%s|%s' % (a, c, label, key), a, c, key, banks,
                        b * 100 + int(lam * 10) + i * 7 + (0 if banks == BANKS else 1))
    # --- totals per arm over the primary theorems
    totals = {}
    keys = ['%s|cand' % arm for arm in ARMS]
    for bank in BANKS:
        ns = primary_theorems.get(bank, [])
        for k in keys:
            totals['%s|%s' % (bank, k)] = sum(per_bank[bank][n][k] for n in ns)
        totals['%s|theorems' % bank] = len(ns)
    for k in keys:
        totals['goedel|%s' % k] = sum(totals['%s|%s' % (b, k)] for b in BANKS)
    totals['goedel|theorems'] = totals['goedel-minif2f|theorems'] + totals['goedel-proofnet|theorems']
    # --- near copies (U4 over the pooled attempts only) and truncations
    near = {}
    for bank in BANKS:
        pool = {(n, s) for n, ss in pool_attempts(work, bank).items() for s in ss}
        for arm in ARMS:
            if arm == 'U4':
                xs = [r for r in read_jsonl(R1_BLOCKS / ('blocks-%s.jsonl' % bank))
                      if r['k'] < M and (r['theorem'], r['sample']) in pool]
            else:
                xs = [x for x in candidate_stats if x['bank'] == bank and x['arm'] == arm]
            if arm == 'U4':
                near['%s|U4' % bank] = dict(
                    blocks=len(xs), near_copies=sum(1 for r in xs if r.get('similarity') is not None and
                                                   r['similarity'] >= NEAR_COPY),
                    exact_copies=sum(1 for r in xs if r.get('similarity') == 1.0),
                    no_new_block=sum(1 for r in xs if r.get('similarity') is None), truncated=0,
                    shared=0, passed=sum(1 for r in xs if r['passed']),
                    mean_output_tokens=sum(r['output_tokens'] for r in xs) / len(xs) if xs else None,
                    mean_charged_prefix=sum(r['prefix_tokens'] for r in xs) / len(xs) if xs else None)
            else:
                near['%s|%s' % (bank, arm)] = dict(
                    blocks=len(xs), near_copies=sum(1 for x in xs if x['sim'] is not None and x['sim'] >= NEAR_COPY),
                    exact_copies=sum(1 for x in xs if x['sim'] == 1.0),
                    no_new_block=sum(1 for x in xs if x['sim'] is None),
                    truncated=sum(1 for x in xs if x['truncated']),
                    shared=sum(1 for x in xs if x['shared']), passed=sum(1 for x in xs if x['passed']),
                    mean_output_tokens=sum(x['output_tokens'] for x in xs) / len(xs) if xs else None,
                    mean_charged_prefix=sum(x['prefix_tokens'] + x['appended_tokens'] for x in xs) / len(xs)
                    if xs else None)
    for arm in NEW_ARMS:
        xs = [x for x in candidate_stats if x['arm'] == arm]
        near['goedel|%s' % arm] = dict(
            blocks=len(xs), near_copies=sum(1 for x in xs if x['sim'] is not None and x['sim'] >= NEAR_COPY),
            exact_copies=sum(1 for x in xs if x['sim'] == 1.0),
            no_new_block=sum(1 for x in xs if x['sim'] is None),
            truncated=sum(1 for x in xs if x['truncated']),
            shared=sum(1 for x in xs if x['shared']), passed=sum(1 for x in xs if x['passed']))
    # --- diagnostics report (descriptive)
    diag_report = {}
    for bank in BANKS:
        ds = list(diag_of(work, bank).values())
        diag_report[bank] = dict(
            attempts=len(ds), kinds=dict(collections.Counter(d['kind'] for d in ds)),
            classes=dict(collections.Counter(d['diagnostic_class'] for d in ds)),
            with_diagnostic=sum(1 for d in ds if d.get('diagnostic')),
            truncated_rows=sum(1 for d in ds if d.get('diagnostic') and
                               len(d['diagnostic']) > len(truncate_diag(d['diagnostic']))),
            mean_chars=float(np.mean([len(d['diagnostic']) for d in ds])) if ds else None,
            bank_kind_match=sum(1 for d in ds if d['kind'] == d['bank_kind']),
            bank_first_error_match=sum(1 for d in ds if d.get('bank_first_error')))
    classes = {}
    for bank in BANKS:
        for (arm, cls, ok), n in sorted(class_rows[bank].items()):
            c = classes.setdefault(cls, {a: collections.Counter() for a in ('E4', 'G4')})
            c[arm]['blocks'] += n
            c[arm]['passed'] += n if ok else 0
    for cls, c in classes.items():
        for arm in ('E4', 'G4'):
            b = c[arm]['blocks']
            c[arm]['pass_rate'] = c[arm]['passed'] / b if b else None
        e, g = c['E4'].get('pass_rate'), c['G4'].get('pass_rate')
        c['E4_minus_G4_pp'] = 100.0 * (e - g) if e is not None and g is not None else None
        c['split'] = class_split(cls)
    split_tot = collections.defaultdict(lambda: collections.Counter())
    for cls, c in classes.items():
        for arm in ('E4', 'G4'):
            split_tot[c['split']][arm + '_blocks'] += c[arm]['blocks']
            split_tot[c['split']][arm + '_passed'] += c[arm]['passed']
    for sp, c in split_tot.items():
        e = c['E4_passed'] / c['E4_blocks'] if c['E4_blocks'] else None
        g = c['G4_passed'] / c['G4_blocks'] if c['G4_blocks'] else None
        c['E4_pass_rate'] = e
        c['G4_pass_rate'] = g
        c['E4_minus_G4_pp'] = 100.0 * (e - g) if e is not None and g is not None else None
    # --- the frozen reading: E4 - G4 (correct vs wrong diagnostic), 8-candidate policy
    primary = res.get('E4-G4|goedel', dict(point_pp=0.0, lo_pp=0.0, hi_pp=0.0, theorems=0,
                                           point_theorems=0.0))
    n_primary = totals['goedel|theorems']
    expected = sum(len(pool_attempts(work, b)) for b in BANKS)
    complete_share = n_primary / expected if expected else 0.0
    att_expected = sum(c['pool_attempts'] for c in coverage.values())
    att_complete = sum(c['complete_attempts'] for c in coverage.values())
    attempt_coverage = att_complete / att_expected if att_expected else 0.0
    if n_primary == 0 or complete_share < COMPLETE_SHARE or attempt_coverage < ATTEMPT_SHARE:
        verdict = 'INCOMPLETE'
    elif primary['point_pp'] >= PRIMARY_PP and primary['lo_pp'] > 0:
        verdict = 'DIAGNOSTIC HELPS'
    elif primary['point_pp'] <= -PRIMARY_PP and primary['hi_pp'] < 0:
        verdict = 'DIAGNOSTIC HURTS'
    else:
        verdict = 'NO DETECTABLE EFFECT'
    out = dict(
        verdict=verdict, primary=primary, contrast='E4-G4',
        reading=dict(primary='E4-G4', threshold_pp=PRIMARY_PP, point_pp=primary['point_pp'],
                     lo_pp=primary['lo_pp'], hi_pp=primary['hi_pp'],
                     mde_pp=(primary['hi_pp'] - primary['lo_pp']) / 2.0,
                     budget='8 candidates (4 attempts x 2)',
                     attempt_coverage_gate=ATTEMPT_SHARE),
        m=M, cut_attempts=CUT_ATTEMPTS, arms=list(ARMS), charges=list(CHARGES), budgets=list(BUDGETS),
        diagnostics=diag_report, classes={k: dict(v) for k, v in classes.items()},
        class_split={k: dict(v) for k, v in split_tot.items()}, wrong_diagnostic=wrong_report,
        shared_diagnostic=shared, near_copy=near, totals=totals, contrasts=res, banks=report,
        complete_share=complete_share, attempt_coverage=attempt_coverage, coverage=coverage,
        freeze=dict(module_matches_freeze=module_frozen(work),
                    inputs=json.loads((work / 'freeze.json').read_text())['inputs'],
                    created=json.loads((work / 'freeze.json').read_text())['created']),
        lean=lean_cost_e(work), generation=gen_cost_e(work))
    Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
    print(json.dumps(dict(verdict=verdict, primary=primary, totals=totals,
                          complete_share=complete_share, attempt_coverage=attempt_coverage),
                     indent=1, default=float))


def lean_cost_e(work):
    out = {}
    for bank in BANKS:
        d = read_jsonl(Path(work) / ('diag-%s.jsonl' % bank))
        v = read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))
        comp = [r for r in v if r.get('compiled')]
        out[bank] = dict(
            diagnostics=len(d), diagnostic_cpu_seconds=sum(r.get('cpu') or 0 for r in d),
            diagnostic_wall_seconds=sum(r.get('wall') or 0 for r in d),
            verify_rows=len(v), verify_compiled=len(comp),
            verify_cpu_seconds=sum(r.get('cpu') or 0 for r in comp),
            verify_wall_seconds=sum(r.get('wall') or 0 for r in comp),
            kinds=dict(collections.Counter(r['kind'] for r in v)))
    return out


def gen_cost_e(work):
    out = {}
    for bank in BANKS:
        rows = list(gen_done(work, bank).values())
        out[bank] = dict(blocks=len(rows), generated=sum(not r.get('shared') for r in rows),
                         output_tokens=sum(r['output_tokens'] for r in rows),
                         generated_output_tokens=sum(r['output_tokens'] for r in rows if not r.get('shared')),
                         input_tokens=sum(r['input_tokens'] for r in rows),
                         truncated=sum(r['finish_reason'] != 'stop' for r in rows))
    out['jobs'] = [json.loads(p.read_text()) for p in sorted(Path(work).glob('generate-*.json'))]
    return out


def self_test():
    import random
    import numpy as np

    assert appended_text('F4', '') == '\n\n' + CUE + CANON
    assert appended_text('F4', 'x') == '\n\n' + CUE + CANON
    e = appended_text('E4', 'Candidate.lean:3:1: error: unsolved goals')
    assert CUE in e and DIAG_LABEL in e and 'unsolved goals' in e and e.endswith(CANON)
    assert appended_text('G4', 'Candidate.lean:3:1: error: wrong') == appended_text(
        'E4', 'Candidate.lean:3:1: error: wrong')
    assert class_split('tactic_failure') == 'shallow' and class_split('unsolved_goals') == 'semantic'
    # the appended fence anchors extraction even when the prefix's own closing fence lost a backtick
    pref = 'reasoning with a block\n```lean4\nby simp\n``'
    tail = 'theorem t : True := by\n  trivial\n```'
    whole = pref + appended_text('F4', '') + tail
    assert candidate_block(whole, len(pref) + len(appended_text('F4', ''))) == 'theorem t : True := by\n  trivial'
    assert candidate_block(pref + appended_text('F4', '') + 'no block',
                          len(pref) + len(appended_text('F4', ''))) is None
    raw = ('/tmp/ls-splice-abc/Candidate.lean:1:1: error: unsolved goals\n' + 'goal\n' * 10 +
           ''.join('/tmp/ls-splice-abc/Candidate.lean:%d:1: error: e%d\n' % (i, i) for i in range(2, 10)))
    d = normalise_diag(raw)
    assert '/tmp' not in d and d.startswith('Candidate.lean:1:1')
    t = truncate_diag(d)
    assert t.count('Candidate.lean:') == DIAG_MESSAGES, t.count('Candidate.lean:')
    assert len(t) <= DIAG_CHARS
    assert normalise_diag('a ```lean4 b') == "a '''lean4 b"
    assert truncate_diag('') == ''
    assert error_class('Candidate.lean:1:1: error: unsolved goals') == 'unsolved_goals'
    assert error_class('Candidate.lean:1:1: error: unknown identifier x') == 'unknown_identifier'
    assert error_class('Candidate.lean:1:1: error: maximum number of heartbeats') == 'heartbeat_timeout'
    assert error_class('Candidate.lean:1:1: error: linarith failed to find a contradiction') == 'tactic_failure'
    assert error_class('Candidate.lean:1:1: error: type mismatch') == 'type_mismatch'
    assert error_class('whatever') == 'other'
    assert candidate_score([(50, 0, False, True)] * 7 + [(50, 0, True, True)]) == 1
    assert candidate_score([(50, 0, False, True)] * 8 + [(50, 0, True, True)]) == 0
    assert candidate_score([(1, 0, True, False)]) == 1
    rr = random.Random(1)
    for _ in range(100):
        items = [(rr.randint(1, 200), rr.randint(0, 300), rr.random() < 0.2, True) for _ in range(10)]
        for bud in (5, 20):
            for lam in CHARGES:
                fc = first_success_cost([x[:3] for x in items])
                fast = fc is not None and fc[0] + lam * fc[1] <= bud * (1 + 1e-9)
                assert token_score(items, bud, lam) == fast
    c = [100] * SAMPLES
    y = [False] * SAMPLES
    blocks = {arm: {0: [(10, 5, False), (10, 5, False)],
                    1: [(10, 5, False), (10, 5, True)],
                    2: [(10, 5, False), (10, 5, False)],
                    3: [(10, 5, False), (10, 5, False)]} for arm in ARMS}
    cand, full = replay_e(c, y, blocks, np.random.default_rng(3))
    for arm in ARMS:
        n = sum(1 for x in full[arm] if x[3])
        assert n == CANDIDATES and len(cand[arm]) <= SAMPLES + n, (arm, n, len(cand[arm]))
        assert all(x[3] for x in cand[arm][-2:]) and sum(1 for x in cand[arm] if x[3]) == CANDIDATES
    y2 = [True] + [False] * 15
    cand2, _ = replay_e(c, y2, blocks, np.random.default_rng(4))
    for arm in ARMS:
        assert sum(1 for x in cand2[arm] if x[3]) <= CANDIDATES
    assert similarity('by simp -- x', 'by\n simp') == 1.0
    with tempfile.TemporaryDirectory() as td:
        w = Path(td)
        write_line(w / 'sample.jsonl', dict(bank=BANKS[0], theorem='t', sample=0, pool=True))
        write_line(w / 'sample.jsonl', dict(bank=BANKS[0], theorem='t', sample=1, pool=True))
        assert pool_attempts(w, BANKS[0]) == {'t': [0, 1]}
        write_line(w / ('boundary-%s.jsonl' % BANKS[0]), dict(theorem='t', sample=1,
                                                             skipped='no_canonical_heading'))
        assert pool_attempts(w, BANKS[0]) == {'t': [0]}
        assert pool_attempts(w, BANKS[1]) == {}
        # the frozen wrong-diagnostic rule: another theorem, same class, closest truncated length
        write_line(w / 'sample.jsonl', dict(bank=BANKS[0], theorem='u', sample=0, pool=True))
        write_line(w / ('diag-%s.jsonl' % BANKS[0]), dict(
            theorem='t', sample=0, kind='lean_error', diagnostic_class='tactic_failure',
            diagnostic='Candidate.lean:1:1: error: linarith failed\n' + 'goal ' * 20))
        write_line(w / ('diag-%s.jsonl' % BANKS[0]), dict(
            theorem='u', sample=0, kind='lean_error', diagnostic_class='tactic_failure',
            diagnostic='Candidate.lean:1:1: error: linarith failed\n' + 'goal ' * 21))
        wr = draw_wrong(w, BANKS[0])
        assert len(wr) == 2 and all(r['class_match'] for r in wr), wr
        assert all(r['source_theorem'] != r['theorem'] and r['wrong_diagnostic'] for r in wr)
        assert abs(wr[0]['right_chars'] - wr[0]['wrong_chars']) <= 10
    print('e_revision self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['sample', 'freeze', 'boundary', 'diagnose', 'match', 'generate',
                                     'verify', 'analyse', 'self-test'])
    p.add_argument('--work', default='work/e/work')
    p.add_argument('--model', type=Path)
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--project', type=Path)
    p.add_argument('--banks', nargs='*', choices=list(BANKS))
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--follow', action='store_true')
    p.add_argument('--poll', type=float, default=60)
    p.add_argument('--out')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        globals()[a.phase](a)


if __name__ == '__main__':
    main()
