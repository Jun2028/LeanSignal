#!/usr/bin/env python3
"""237: after a failed check, should the next attempt change the PLAN?

E (213) holds a failed attempt's reasoning prefix fixed and re-draws only the final Lean block:
the attempt's own diagnostic is not detectably better than a bare cue (E4 - F4 -0.28 pp) or than a
same-theorem wrong diagnostic (213b: E4 - G4P +0.38 pp, -0.56 to +1.27). That leaves the cell "the
model may write a new plan, and is given the diagnostic" untested. This experiment fills it on
213b's exact population and sibling draw, so the fixed-plan and free-plan cells are directly
comparable:

  plan fixed (213b)  E4 (own) vs G4P (same-theorem wrong)
  plan free  (this)  D  (own) vs G   (same-theorem wrong)

All three arms are free generation: the model writes a new proof plan and then the proof (the
bank's own prompt already asks for a plan). B is the bare failure cue; D adds the attempt's own
capture; G adds a same-theorem sibling's capture under 213b's frozen matching rule.

Phases (the work folder holds model text and diagnostics; they stay outside Git):
  prepare   (CPU) copy E's frozen sample and boundary rows; verify their hashes against 213b's freeze
  diagnose  (Lean) compile every pooled attempt's original final block once under the 016 policy
  populate  (CPU) 213b's population + sibling draw from the re-captured diagnostics; cross-check
            every frozen digest; refuse to continue if the control moved
  freeze    (CPU) hash the module, plan, inputs, diagnostics, population and draw; commit it
  generate  (GPU) 2 blocks per population attempt for B, D and G, the banks' protocol, resumable;
            a fresh bank self-stops after its first 100 blocks if >= 6 of them have no checkable
            Lean block (the frozen extraction pilot)
  verify    (Lean) every generated block under the 016 policy; follows the generation job
  analyse   (CPU) the frozen reading: D - G per-candidate pass rate, the theorem-solved replay,
            and the fixed-plan cross-references read from the merged records' work rows
  self-test

Reading (frozen in PLAN.md): D - G per-candidate pass rate on the fixed 788 attempts, paired by
(theorem, sample, k), theorem-clustered bootstrap stratified by bank (2,000 reps, 95% percentile);
HELPS if the interval is entirely above 0, HURTS if entirely below 0, otherwise NO DETECTABLE
EFFECT (never "no effect"). The theorem-solved replay is the pre-declared secondary, with its own
interval and prospective MDE.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import shutil
import time

from leansignal.studies import e_revision as e
from leansignal.studies import g4prime as g4
from leansignal.studies import reformalise as r1
from leansignal.studies.reformalise import (load_boundaries, seed_of, sha, write_line, bootstrap,
                                            NESTED, SAMPLES, BOOT)
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import use_project

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/237-plan-revision'
E_WORK = Path('work/e/work')           # E's frozen work folder, read-only
G4_WORK = Path('work/e-g4p/work')      # 213b's work folder, read-only
BANKS = list(e.BANKS)
M = e.M
ARMS = ('B', 'D', 'G')
CROSS_ARMS = ('U4', 'F4', 'E4', 'G4', 'G4P')        # merged records' rows on the same attempts
ALL_ARMS = ARMS + CROSS_ARMS
REPLICATES = e.REPLICATES                           # 200 seeded orderings/theorem, E's replay
POLICY = e.POLICY
CANDIDATES = e.CANDIDATES                           # 8 = 4 attempts x 2 blocks
BUDGETS = (16,)
CHARGES = (0.3,)
BOOT_STRATA = e.BOOT
CUE = 'Your previous complete Lean 4 proof failed to compile.'
DIAG_LABEL = e.DIAG_LABEL
INSTRUCTION = 'Provide a new detailed proof plan, then the complete corrected Lean 4 code.'
# The first run's appended text ended at INSTRUCTION, leaving the model free to end its turn: 18 of
# the first 310 blocks (5.8%) emitted EOS as their only token (B 7 / D 6 / G 5), which tripped the
# frozen extraction pilot. E's protocol ends its appended text with the heading and an open fence
# (CANON), i.e. a determinate first token; the plan-first cell needs the same determinate start
# without giving up the plan, so the text ends with a plan heading.
PLAN_HEAD = '\n\n### New Proof Plan\n\n'
PILOT_BLOCKS = 100          # the frozen extraction pilot: the first 100 blocks of a fresh bank
PILOT_BAD_MAX = 5           # >= 95/100 must yield a checkable Lean block
# 213b's frozen cross-checks: the population and the sibling draw must reproduce them exactly.
G4_EXPECTED_POP = dict(attempts=788, theorems=210, minif2f_attempts=246, minif2f_theorems=69,
                       proofnet_attempts=542, proofnet_theorems=141, empty_capture=7,
                       single_theorems=38, blocks=1576)
G4_EXPECTED_MATCH = dict(same_class=522, fallback=266)
G4_POPULATION_DIGEST = '7436f99bafcac2190b47f735bbfb3501c0d487ca876c0f4cfb96d46c1ca55211'
G4_PRIMARY = dict(point_pp=0.38071065989847713, lo_pp=-0.5646350478868621, hi_pp=1.2707289634911252)
NO_CODE_KINDS = ('truncated', 'no_code_block', 'no_theorem', 'search_tactic')
WARN_ATTEMPTS = {('goedel-minif2f', 'imo_1962_p4'),
                 ('goedel-proofnet', 'proofnet_Axler_exercise_7_6'),
                 ('goedel-proofnet', 'proofnet_Rudin_exercise_3_20')}
G4_SIBLING_SHA = {'goedel-minif2f': 'bc674cb099093d376a7572c9f143f021fd1e9d77908e96dcc4928ca7df1d6df5',
                  'goedel-proofnet': '5b80cfe927bbab1430eaba6de0cf81aa7699986eea78bd1559940d4a4b21c34a'}
EXPECTED_BLOCKS = 788 * len(ARMS) * M
# The module that started the diagnostic re-capture (committed at fc04892) and the sha256 of its
# `diagnose` function source: the amendments changed only other phases, so the frozen module's
# diagnose path is the one that produced the captures.
DIAGNOSE_MODULE = 'e8771c237d0e30d66ac5cee5823d1ef38fe209e3fd4f07730d92464ba6787a3b'
DIAGNOSE_FUNCTION = '21296403e208bc02'


# --- frozen inputs --------------------------------------------------------------------------------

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


def freeze_inputs():
    """Every input generation and the reading depend on, by name and sha256 (the module is separate)."""
    out = dict(plan=sha256_file(RECORD / 'PLAN.md'),
               e_sample=sha256_file(E_WORK / 'sample.jsonl'),
               g4_population_digest=G4_POPULATION_DIGEST)
    for bank in BANKS:
        out['%s/sibling_213b' % bank] = G4_SIBLING_SHA[bank]
        run = Path(r1.BANKS[bank]['run'])
        out['%s/protocol.json' % bank] = sha256_file(run / 'protocol.json')
        for phase in ('gen', 'verify'):
            out['%s/%s/%s' % (bank, phase, r1.SPLIT)] = sha256_dir(run / phase / r1.SPLIT)
        out['%s/r1-blocks' % bank] = sha256_file(R1_BLOCKS / ('blocks-%s.jsonl' % bank))
        for name in ('gen-%s.jsonl' % bank, 'verify-%s.jsonl' % bank):
            out['e/' + name] = sha256_file(E_WORK / name)
            out['g4/' + name] = sha256_file(G4_WORK / name)
    # The study's prompts, diagnostics, sibling rule, replay and extraction live in imported
    # modules; pin them too, so a change to one of them cannot move the frozen run silently.
    for name in ('leansignal/studies/e_revision.py', 'leansignal/studies/g4prime.py',
                 'leansignal/studies/reformalise.py', 'leansignal/harness/rollouts.py',
                 'leansignal/harness/lean.py', 'leansignal/harness/engine.py'):
        out['imports/' + name] = sha256_file(REPO / name)
    return out


R1_BLOCKS = e.R1_BLOCKS


def check_freeze(work, phase):
    path = Path(work) / 'freeze.json'
    if not path.exists():
        raise SystemExit('no freeze.json: run the freeze phase first')
    frozen = json.loads(path.read_text())
    now = freeze_inputs()
    changed = sorted(k for k in frozen['inputs'] if frozen['inputs'][k] != now.get(k))
    if changed:
        raise SystemExit('%s: frozen inputs changed after the freeze: %s' % (phase, ', '.join(changed)))
    if sha256_file(Path(work) / 'sample.jsonl') != frozen['sample_sha256']:
        raise SystemExit('%s: sample.jsonl changed after the freeze' % phase)
    for name, want in frozen.get('work_inputs', {}).items():
        path = Path(work) / name
        if not path.exists() or sha256_file(path) != want:
            raise SystemExit('%s: frozen work input changed after the freeze: %s' % (phase, name))
    pop = Path(work) / 'population.json'
    if 'population' in frozen:
        if not pop.exists() or json.loads(pop.read_text())['digest'] != frozen['population']['digest']:
            raise SystemExit('%s: the population changed after the freeze' % phase)


def module_frozen(work):
    path = Path(work) / 'freeze.json'
    if not path.exists():
        return None
    return json.loads(path.read_text())['module'] == sha256_file(Path(__file__).resolve())


def check_frozen_code(work):
    if module_frozen(work) is False:
        raise SystemExit('the module changed after the freeze; re-freeze before generating or verifying')


# --- prompts --------------------------------------------------------------------------------------

def appended_text(arm, diagnostic):
    """The text appended after the attempt prefix, before the model continues.

    B shows only the failure cue; D shows the attempt's own capture; G shows the sibling's. The
    diagnostic sits between the cue and the instruction exactly where E put it."""
    text = '\n\n' + CUE
    if diagnostic:
        text += '\n\n' + DIAG_LABEL + '\n\n' + diagnostic
    return text + '\n\n' + INSTRUCTION + PLAN_HEAD


def no_code(row, theorem_code):
    """Whether a generated row has no checkable proof under the frozen extraction rule.

    The verify phase classifies a row with `full_code` (no_code_block, no_theorem,
    search_tactic, or a length stop); the pilot uses the same rule, so a plan-only
    output that happens to contain a Lean snippet does not pass the gate."""
    return row['finish_reason'] != 'stop' or full_code(theorem_code, row['text'])[0] is None


def pilot_aborted(work):
    """Whether either bank's pilot marker says ABORT (the two GPU jobs share the work folder)."""
    work = Path(work)
    if (work / 'pilot-abort.json').exists():
        return True
    for path in work.glob('pilot-*.json'):
        if path.name == 'pilot-abort.json':
            continue
        try:
            if json.loads(path.read_text()).get('verdict') == 'ABORT':
                return True
        except (OSError, ValueError):
            continue
    return False


def arm_diagnostic(arm, diag_row, sibling_row):
    if arm == 'D':
        return e.diag_text(diag_row)
    if arm == 'G':
        return (sibling_row or {}).get('wrong_diagnostic', '')
    return ''


# --- phases ---------------------------------------------------------------------------------------

def sibling_path(work, bank):
    return Path(work) / ('sibling-%s.jsonl' % bank)


def population_path(work):
    return Path(work) / 'population.json'


def load_population(work):
    return json.loads(population_path(work).read_text())['population']


def siblings_of(work, bank):
    return {(r['theorem'], r['sample']): r for r in read_jsonl(sibling_path(work, bank))}


def prepare(args):
    """Copy E's frozen sample and boundary rows; verify them against 213b's committed hashes (CPU)."""
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    for name in ('sample.jsonl', 'boundary-goedel-minif2f.jsonl', 'boundary-goedel-proofnet.jsonl'):
        if (work / name).exists():
            raise SystemExit('%s exists: the prepared inputs are frozen' % (work / name))
    frozen = json.loads((REPO / 'experiments/213b-g4prime/freeze.json').read_text())['e_work_inputs']
    for name in ('sample.jsonl', 'boundary-goedel-minif2f.jsonl', 'boundary-goedel-proofnet.jsonl'):
        shutil.copyfile(E_WORK / name, work / name)
        if sha256_file(work / name) != frozen[name]:
            raise SystemExit('%s does not reproduce 213b\'s frozen hash' % name)
    print(json.dumps(dict(prepared='sample + boundaries (hashes match 213b)')))


def diagnose(args):
    """Compile every pooled attempt's original final block once; store the diagnostic outside Git."""
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    check_frozen_code(work)
    for bank in (args.banks or BANKS):
        out = work / ('diag-%s.jsonl' % bank)
        done = {(r['theorem'], r['sample']) for r in read_jsonl(out)}
        run, th = r1.bank_theorems(bank)
        todo = []
        for name, samples in sorted(e.pool_attempts(work, bank).items()):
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
                                         bank_kind=vers[s]['kind'], diagnostic='',
                                         diagnostic_class=why, diagnostic_chars=0,
                                         diagnostic_truncated=0))
                    continue
                todo.append((name, s, code, vers[s]))
        print(bank, 'to diagnose %d' % len(todo), flush=True)
        if not todo:
            continue
        with ProcessPoolExecutor(args.workers) as pool:
            for i, ((name, s, code, v), res) in enumerate(
                    zip(todo, pool.map(e._compile, [(c, th[n].get('theorem', n)) for n, _, c, _ in todo],
                                       chunksize=1)), 1):
                diag = e.normalise_diag(res['messages']) if res['kind'] == 'lean_error' else ''
                cls = e.error_class(diag) if diag else res['kind']
                write_line(out, dict(bank=bank, theorem=name, sample=s, code_sha256=sha(code),
                                     kind=res['kind'], passed=res['passed'], rc=res.get('rc'),
                                     cpu=res.get('cpu'), wall=res.get('wall'), bank_kind=v['kind'],
                                     diagnostic_chars=len(diag),
                                     diagnostic_truncated=len(e.truncate_diag(diag)),
                                     diagnostic_class=cls, diagnostic=diag))
                if i % 100 == 0:
                    print('diagnosed %d/%d' % (i, len(todo)), flush=True)


def population_summary(rows, excluded, theorems, counts):
    got = dict(attempts=counts['total']['population_attempts'],
               theorems=counts['total']['population_theorems'],
               minif2f_attempts=counts['goedel-minif2f']['population_attempts'],
               minif2f_theorems=counts['goedel-minif2f']['population_theorems'],
               proofnet_attempts=counts['goedel-proofnet']['population_attempts'],
               proofnet_theorems=counts['goedel-proofnet']['population_theorems'],
               empty_capture=sum(1 for r in excluded if r['reason'] == 'empty_capture'),
               single_theorems=sum(1 for t in theorems if t['nonempty_attempts'] == 1),
               blocks=counts['total']['population_attempts'] * M)
    return got


def populate(args):
    """Rebuild 213b's population and sibling draw from the re-captured diagnostics (CPU)."""
    work = Path(args.work)
    check_frozen_code(work)
    if population_path(work).exists():
        raise SystemExit('%s exists: the population is frozen' % population_path(work))
    for bank in BANKS:
        if sibling_path(work, bank).exists():
            raise SystemExit('%s exists: the sibling draw is frozen' % sibling_path(work, bank))
    sample = read_jsonl(work / 'sample.jsonl')
    diags = {bank: e.diag_of(work, bank) for bank in BANKS}
    rows, excluded, theorems, counts = g4.build_population(sample, diags)
    got = population_summary(rows, excluded, theorems, counts)
    if got != G4_EXPECTED_POP:
        raise SystemExit('population does not reproduce 213b\'s frozen counts:\n got %s\nwant %s'
                         % (json.dumps(got, sort_keys=True), json.dumps(G4_EXPECTED_POP, sort_keys=True)))
    digest = g4.population_digest(rows)
    if digest != G4_POPULATION_DIGEST:
        raise SystemExit('population digest %s != 213b\'s %s' % (digest, G4_POPULATION_DIGEST))
    sibs = {bank: g4.draw_siblings(rows, diags, bank) for bank in BANKS}
    same = sum(1 for bank in BANKS for r in sibs[bank] if r['class_match'])
    match = dict(same_class=same, fallback=sum(len(sibs[b]) for b in BANKS) - same)
    if match != G4_EXPECTED_MATCH:
        raise SystemExit('sibling draw does not reproduce 213b\'s matching counts: %s' % match)
    diffs = {}
    for bank in BANKS:
        out = sibling_path(work, bank)
        for r in sibs[bank]:
            write_line(out, r)
        digest_now = sha256_file(out)
        ref = G4_WORK / ('sibling-%s.jsonl' % bank)
        if not ref.exists():
            raise SystemExit('missing 213b sibling file %s' % ref)
        rows_now = {(r['theorem'], r['sample']): r for r in sibs[bank]}
        rows_ref = {(r['theorem'], r['sample']): r for r in read_jsonl(ref)}
        if set(rows_now) != set(rows_ref):
            raise SystemExit('%s: sibling population differs from 213b' % bank)
        text_diff = [k for k in rows_now if rows_now[k]['wrong_diagnostic'] != rows_ref[k]['wrong_diagnostic']]
        src_diff = [k for k in rows_now if (rows_now[k]['source_sample'], rows_now[k]['source_class'])
                    != (rows_ref[k]['source_sample'], rows_ref[k]['source_class'])]
        diffs[bank] = dict(sha256=digest_now, expected=G4_SIBLING_SHA[bank],
                           rows=len(rows_now), source_mismatches=len(src_diff),
                           text_mismatches=len(text_diff),
                           first_text_mismatch=[list(x) for x in sorted(text_diff)[:5]])
        if src_diff or text_diff or digest_now != G4_SIBLING_SHA[bank]:
            raise SystemExit('%s: the re-captured draw does not reproduce 213b (sources %d, texts %d, '
                             'sha %s vs %s); stop before spending GPU'
                             % (bank, len(src_diff), len(text_diff), digest_now, G4_SIBLING_SHA[bank]))
    doc = dict(analysis='237-plan-revision', design='free-plan diagnostic control on 213b\'s population',
               created=time.strftime('%Y-%m-%dT%H:%M:%S%z'), population=rows, counts=counts,
               exclusions=dict(attempts=excluded, theorems=theorems), digest=digest,
               matching=diffs)
    population_path(work).write_text(json.dumps(doc, indent=1) + '\n')
    (RECORD / 'population.json').write_text(json.dumps(doc, indent=1) + '\n')
    print(json.dumps(dict(counts=counts['total'], matching=diffs), indent=1))


def freeze(args):
    """Write the frozen hashes (record copy, plus the work copy every later phase checks)."""
    work = Path(args.work)
    out = RECORD / 'freeze.json'
    doc = json.loads(population_path(work).read_text())
    frozen = dict(created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                  analysis='237-plan-revision', arms=list(ARMS), m=M,
                  module=sha256_file(Path(__file__).resolve()),
                  diagnose_module=DIAGNOSE_MODULE,
                  diagnose_function=DIAGNOSE_FUNCTION,
                  plan=sha256_file(RECORD / 'PLAN.md'),
                  inputs=freeze_inputs(),
                  work_inputs={name: sha256_file(work / name) for name in
                               ('sample.jsonl', 'boundary-goedel-minif2f.jsonl',
                                'boundary-goedel-proofnet.jsonl', 'diag-goedel-minif2f.jsonl',
                                'diag-goedel-proofnet.jsonl', 'sibling-goedel-minif2f.jsonl',
                                'sibling-goedel-proofnet.jsonl', 'population.json')},
                  sample_sha256=sha256_file(work / 'sample.jsonl'),
                  population=dict(attempts=len(doc['population']), digest=doc['digest'],
                                  counts=doc['counts']['total']),
                  matching=doc['matching'],
                  expected_blocks=EXPECTED_BLOCKS,
                  seeds=dict(generation='p237/<bank>/<theorem>/<sample>/<arm>/<k>',
                             order='p237-order/<bank>/<theorem>',
                             bootstrap='p237-boot/<label>',
                             mde='p237-mde/<a>/<b>'),
                  commands=['python3 -m leansignal.studies.plan_revision prepare --work <work>',
                            'python3 -m leansignal.studies.plan_revision diagnose --work <work> --project <cache> --workers 6',
                            'python3 -m leansignal.studies.plan_revision populate --work <work>',
                            'python3 -m leansignal.studies.plan_revision freeze --work <work>',
                            'python3 -m leansignal.harness.submit ... -- generate --work <work> --model <model> --banks <bank>',
                            'python3 -m leansignal.studies.plan_revision verify --work <work> --project <cache> --workers 6 --follow',
                            'python3 -m leansignal.studies.plan_revision analyse --work <work> --out <record>/analysis.json'],
                  compute=dict(gpu_hours_cap=20, lean_cpu_hours_cap=40, lean_workers=6))
    text = json.dumps(frozen, indent=1) + '\n'
    out.write_text(text)
    (work / 'freeze.json').write_text(text)
    print(str(out), 'written; commit it before generation')


def gen_queue(work, bank):
    """Attempt-major, label-independent order: theorem by seed, attempt by sample, then B k=0,1,
    D k=0,1, G k=0,1."""
    rows = [r for r in load_population(work) if r['bank'] == bank]
    order = []
    for r in rows:
        order.append((seed_of('p237-order', bank, r['theorem']), r['theorem'], r['sample']))
    out = []
    for _, name, s in sorted(order):
        for arm in ARMS:
            for k in range(M):
                out.append((name, s, arm, k))
    return out


def gen_done(work, bank):
    return {(r['arm'], r['theorem'], r['sample'], r['k']): r
            for r in read_jsonl(Path(work) / ('gen-%s.jsonl' % bank))}


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    check_freeze(work, 'generate')
    check_frozen_code(work)
    if pilot_aborted(work):
        raise SystemExit('the extraction pilot aborted this run; amend and re-freeze before generating')
    max_num_seqs = args.max_num_seqs if args.max_num_seqs is not None else r1.MODELS['goedel']['max_num_seqs']
    banks = args.banks or BANKS
    protos = {b: json.loads((Path(r1.BANKS[b]['run']) / 'protocol.json').read_text()) for b in banks}
    gens_proto = {b: p['generation'] for b, p in protos.items()}
    max_len = {g['max_model_len'] for g in gens_proto.values()}
    assert len(max_len) == 1 and all(g['temperature'] == 1.0 and g['top_p'] == 0.95
                                     for g in gens_proto.values())
    max_len = max_len.pop()
    for b in banks:
        rows = [r for r in load_population(work) if r['bank'] == b]
        bnds = load_boundaries(work, b)
        missing_bnd = [(r['theorem'], r['sample']) for r in rows
                       if (r['theorem'], r['sample']) not in bnds]
        if missing_bnd:
            raise SystemExit('%d population attempts have no boundary row: %s'
                             % (len(missing_bnd), missing_bnd[:5]))
        diags, sibs = e.diag_of(work, b), siblings_of(work, b)
        bad = [r for r in rows if not e.diag_text(diags.get((r['theorem'], r['sample'])))
               or not (sibs.get((r['theorem'], r['sample'])) or {}).get('wrong_diagnostic')]
        if bad:
            raise SystemExit('%d population attempts lack an own or sibling diagnostic' % len(bad))
    done = {b: gen_done(work, b) for b in banks}
    bank_ids, diags, sibs, bnds, theorems = {}, {}, {}, {}, {}
    for b in banks:
        run, th = r1.bank_theorems(b)
        theorems[b] = th
        bnds[b] = load_boundaries(work, b)
        diags[b] = e.diag_of(work, b)
        sibs[b] = siblings_of(work, b)
        for name in {n for (n, _) in bnds[b]}:
            for g in read_jsonl(run / 'gen' / r1.SPLIT / (name + '.jsonl')):
                if g['sample'] < NESTED:
                    bank_ids.setdefault((b, name, g['sample']), g)
    todo = []
    for b in banks:
        for name, s, arm, k in gen_queue(work, b):
            if (arm, name, s, k) not in done[b]:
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
            shown = arm_diagnostic(arm, diags[bank].get((name, s)), sibs[bank].get((name, s)))
            add = tok.encode(appended_text(arm, shown), add_special_tokens=False)
            ids = list(pids) + list(g['token_ids'][:b['prefix_tokens']]) + list(add)
            mx = max_len - len(ids)
            rid = '%s|%s|%d|%d|%s|%d' % (bank, name, s, k, arm, time.time_ns())
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                            seed=seed_of('p237', bank, name, s, arm, k)))
            meta[rid] = (bank, name, s, arm, k, len(ids), b['prefix_tokens'], len(add), mx, time.time())
    pre_done = {b: len(gen_done(work, b)) for b in banks}
    counts = collections.Counter()
    piloted = {b: (work / ('pilot-%s.json' % b)).exists() for b in banks}
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            bank, name, s, arm, k, n_in, n_pre, n_add, mx, t0 = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(work / ('gen-%s.jsonl' % bank), dict(
                bank=bank, theorem=name, sample=s, arm=arm, k=k, input_tokens=n_in,
                prefix_tokens=n_pre, appended_tokens=n_add, max_tokens=mx,
                output_tokens=len(c.token_ids), finish_reason=c.finish_reason, text=c.text,
                seed=seed_of('p237', bank, name, s, arm, k),
                wall_seconds_since_enqueue=time.time() - t0))
            stats['finished'] += 1
            stats['output_tokens'] += len(c.token_ids)
            stats['input_tokens'] += n_in
            counts[bank] += 1
            if stats['finished'] % 200 == 0:
                print('done %d  in %d  out %d  %.0fs' % (stats['finished'], stats['input_tokens'],
                      stats['output_tokens'], time.monotonic() - started), flush=True)
        if pilot_aborted(work):
            print('pilot abort marker present; this job stops too', flush=True)
            stats['pilot_abort'] = 1
            break
        for b in banks:
            if not piloted[b] and pre_done[b] + counts[b] >= PILOT_BLOCKS:
                piloted[b] = True
                rows = read_jsonl(work / ('gen-%s.jsonl' % b))[:PILOT_BLOCKS]
                bad = sum(1 for r in rows
                          if no_code(r, theorems[b][r['theorem']]['lean4_code']))
                doc = dict(bank=b, blocks=len(rows), bad=bad,
                           rule='>= 95/100 blocks must yield a checkable Lean block',
                           at=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                           verdict='ABORT' if bad > PILOT_BAD_MAX else 'PASS')
                (work / ('pilot-%s.json' % b)).write_text(json.dumps(doc, indent=1) + '\n')
                stats['pilot_%s_bad' % b] = bad
                stats['pilot_%s_blocks' % b] = len(rows)
                print('pilot %s: %d/%d without a checkable block (bar %d) -> %s'
                      % (b, bad, len(rows), PILOT_BAD_MAX, doc['verdict']), flush=True)
                if bad > PILOT_BAD_MAX:
                    (work / 'pilot-abort.json').write_text(json.dumps(doc, indent=1) + '\n')
                    (work / 'verify-stop').write_text('pilot abort\n')
                    stats['pilot_abort'] = 1
                    break
        if stats.get('pilot_abort'):
            print('pilot abort: the design returns to amendment; no contrast is read', flush=True)
            break
        if time.monotonic() > deadline:
            print('stopping before walltime; the rest resumes next job', flush=True)
            stats['stopped_early'] = 1
            break
        refill()
    rec = dict(stats, model_key='goedel', seconds=time.monotonic() - started,
               gpu=torch.cuda.get_device_name(0), job=os.environ.get('PBS_JOBID'),
               max_num_seqs=max_num_seqs, max_model_len=max_len, banks=banks,
               pending_at_start=pending_at_start, unfinished_at_stop=len(meta),
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-goedel-%d.json' % time.time_ns())).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def verify_pending(work, bank):
    """[(key, code_or_None, reason)] for generated blocks without a verify row."""
    th = r1.bank_theorems(bank)[1]
    vdone = {(r['arm'], r['theorem'], r['sample'], r['k'])
             for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))}
    out = []
    for key, row in gen_done(work, bank).items():
        arm, name, s, k = key
        if key in vdone:
            continue
        if row['finish_reason'] != 'stop':
            out.append((key, None, 'truncated'))
            continue
        code, why = full_code(th[name]['lean4_code'], row['text'])
        if code is None:
            out.append((key, None, why or 'no_code_block'))
        else:
            out.append((key, code, None))
    return out


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    check_freeze(work, 'verify')
    check_frozen_code(work)
    banks = args.banks or BANKS
    caches = {b: r1.bank_cache(b) for b in banks}
    names = {b: r1.bank_theorems(b)[1] for b in banks}
    order = {(b, arm, name, s, k): i for b in banks for i, (name, s, arm, k) in enumerate(gen_queue(work, b))}
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            if (work / 'verify-stop').exists():
                break
            jobs = []
            for b in banks:
                for key, code, why in verify_pending(work, b):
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
                    fresh, pool.map(e._compile, [(c, names[b][n].get('theorem', n)) for b, _, c, n in fresh],
                                    chunksize=1)), 1):
                caches[b][h] = dict(kind=res['kind'], passed=res['passed'], source='p237')
                for j, row in enumerate(waiting.pop((b, h))):
                    extra = dict(res, compiled=True, policy=POLICY) if j == 0 else dict(
                        kind=res['kind'], passed=res['passed'], cached='p237')
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, code_sha256=h, **extra))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            if not args.follow:
                break


def all_generated(work, banks):
    for b in banks:
        want = sum(1 for r in load_population(work) if r['bank'] == b) * len(ARMS) * M
        if len(gen_done(work, b)) < want:
            return False
    return True


# --- analysis -------------------------------------------------------------------------------------

def load_verify(work, bank):
    return {(r['arm'], r['theorem'], r['sample'], r['k']): r
            for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))}


def cross_blocks(work, bank):
    """{(arm, theorem, sample): [(out_tokens, charged_prefix, passed)]} for the merged records'
    arms on the population attempts (E's F4/E4/G4, 213b's G4P, 166's U4). Read-only."""
    pop = {(r['theorem'], r['sample']) for r in load_population(work) if r['bank'] == bank}
    out = {arm: {} for arm in CROSS_ARMS}
    ver_e = load_verify(E_WORK, bank)
    gen_e = {(r['arm'], r['theorem'], r['sample'], r['k']): r
             for r in read_jsonl(E_WORK / ('gen-%s.jsonl' % bank))}
    for (n, s) in pop:
        for arm in ('F4', 'E4', 'G4'):
            rows = []
            for k in range(M):
                g, v = gen_e.get((arm, n, s, k)), ver_e.get((arm, n, s, k))
                if g is None or v is None:
                    rows = []
                    break
                rows.append((g['output_tokens'], g['prefix_tokens'] + g['appended_tokens'],
                             v.get('passed') is True))
            if rows:
                out[arm][(n, s)] = rows
    ver_g = load_verify(G4_WORK, bank)
    gen_g = {(r['arm'], r['theorem'], r['sample'], r['k']): r
             for r in read_jsonl(G4_WORK / ('gen-%s.jsonl' % bank))}
    for (n, s) in pop:
        rows = []
        for k in range(M):
            g, v = gen_g.get(('G4P', n, s, k)), ver_g.get(('G4P', n, s, k))
            if g is None or v is None:
                rows = []
                break
            rows.append((g['output_tokens'], g['prefix_tokens'] + g['appended_tokens'],
                         v.get('passed') is True))
        if rows:
            out['G4P'][(n, s)] = rows
    u4 = {(x['theorem'], x['sample'], x['k']): x
          for x in read_jsonl(R1_BLOCKS / ('blocks-%s.jsonl' % bank))}
    for (n, s) in pop:
        rows = []
        for k in range(M):
            r = u4.get((n, s, k))
            if r is None:
                rows = []
                break
            rows.append((r['output_tokens'], r['prefix_tokens'], r['passed'] is True))
        if rows:
            out['U4'][(n, s)] = rows
    return out


def new_blocks(work, bank):
    """{(arm, theorem, sample): [(out_tokens, charged_prefix, passed)] by k} for B, D and G."""
    bnds = load_boundaries(work, bank)
    ver = load_verify(work, bank)
    out = {arm: collections.defaultdict(dict) for arm in ARMS}
    for row in gen_done(work, bank).values():
        arm, n, s, k = row['arm'], row['theorem'], row['sample'], row['k']
        v = ver.get((arm, n, s, k))
        b = bnds[(n, s)]
        if v is None:
            continue
        out[arm][(n, s)][k] = (row['output_tokens'], b['prefix_tokens'] + row['appended_tokens'],
                               v.get('passed') is True)
    return {arm: {key: [d[k] for k in range(M)] for key, d in out[arm].items() if len(d) == M}
            for arm in ARMS}


def replay(c, y, blocks, pool, rng):
    """(candidate-policy items, token-policy items) of every arm for one ordering.

    166's fresh order; after each failed fresh attempt that is a population attempt a 2-block slot
    opens from a seeded permutation of the population. The candidate policy ends after the pool's
    last block (at most 8 candidates); the token policy keeps the remaining fresh attempts."""
    order = list(rng.permutation(NESTED)) + list(NESTED + rng.permutation(SAMPLES - NESTED))
    sigma = [pool[i] for i in rng.permutation(len(pool))] if pool else []
    kperm = {q: list(rng.permutation(len(blocks['B'][q]))) for q in pool if q in blocks['B']}
    seqs = {arm: [] for arm in ALL_ARMS}
    slot = 0
    for s in order:
        for arm in ALL_ARMS:
            seqs[arm].append((c[s], 0, y[s], False))
        if not y[s] and s in kperm and slot < len(sigma):
            q = sigma[slot]
            slot += 1
            for arm in ALL_ARMS:
                for k in kperm[q]:
                    seqs[arm].append(blocks[arm][q][k] + (True,))
    cand = {}
    for arm, items in seqs.items():
        last = max((i for i, x in enumerate(items) if x[3]), default=-1)
        cand[arm] = items[:last + 1]
    return cand, seqs


def candidate_score(items):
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


def theorem_scores(bank, name, c, y, blocks, pool):
    import numpy as np
    rng = np.random.default_rng(seed_of('p237-replay', bank, name))
    unit = sum(c) / len(c)
    acc = collections.defaultdict(float)
    for _ in range(REPLICATES):
        cand, full = replay(c, y, blocks, pool, rng)
        for arm in ALL_ARMS:
            acc['%s|cand' % arm] += candidate_score(cand[arm])
            for b in BUDGETS:
                for lam in CHARGES:
                    acc['%s|%d|%g' % (arm, b, lam)] += token_score(full[arm], b * unit, lam)
    return {k: v / REPLICATES for k, v in acc.items()}


def boot_reps(blocks, a, b, banks, label):
    """Paired per-candidate pass-rate difference (a - b) in pp and its theorem-clustered
    stratified bootstrap replicates (2,000, the 213b method)."""
    import numpy as np
    groups = collections.defaultdict(list)
    by_bank = {bank: [] for bank in banks}
    for x in blocks:
        if x['bank'] in banks:
            groups[(x['bank'], x['theorem'])].append(int(x[a]) - int(x[b]))
    for (bank, _), ds in groups.items():
        by_bank[bank].append(ds)
    if any(not v for v in by_bank.values()):
        return None, None
    total = sum(len(ds) for ds in groups.values())
    point = 100.0 * sum(sum(ds) for ds in groups.values()) / total
    rng = np.random.default_rng(seed_of('p237-boot', label))
    num, den = np.zeros(BOOT_STRATA), np.zeros(BOOT_STRATA)
    for bank in banks:
        clusters = by_bank[bank]
        counts = np.array([len(c) for c in clusters])
        sums = np.array([sum(c) for c in clusters], dtype=float)
        idx = rng.integers(0, len(clusters), size=(BOOT_STRATA, len(clusters)))
        num += sums[idx].sum(axis=1)
        den += counts[idx].sum(axis=1)
    return point, 100.0 * num / den


def interval(point, reps):
    import numpy as np
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point_pp=float(point), lo_pp=float(lo), hi_pp=float(hi))


def replay_mde(per_bank, a, b):
    """Prospective MDE80 of the theorem-solved replay contrast: theorem-level sign-flip of the paired
    per-theorem scores under H0, 2,000 replicates, 2.802 x null SD."""
    import numpy as np
    ds = np.array([t['%s|cand' % a] - t['%s|cand' % b]
                   for bank in per_bank for t in per_bank[bank].values()], dtype=float)
    if not len(ds):
        return None
    rng = np.random.default_rng(seed_of('p237-mde', a, b))
    null = np.empty(BOOT)
    for i in range(BOOT):
        signs = rng.choice([-1.0, 1.0], size=len(ds))
        null[i] = 100.0 * float((signs * ds).sum()) / len(ds)
    sd = float(np.std(null, ddof=1))
    return dict(reps=BOOT, null_sd_pp=sd, mde80_pp=float(2.802 * sd), n_theorems=int(len(ds)),
                method='theorem-level sign-flip of the paired per-theorem replay scores, 2000 reps; '
                       'prospective MDE80 = 2.802 x null SD (never the observed interval)')


def analyse(args):
    import re
    import numpy as np
    work = Path(args.work)
    check_freeze(work, 'analyse')
    check_frozen_code(work)
    if pilot_aborted(work):
        raise SystemExit('the extraction pilot aborted this run; no contrast is read')
    population = load_population(work)
    doc = json.loads(population_path(work).read_text())
    ver_new = {bank: load_verify(work, bank) for bank in BANKS}
    blocks_new = {bank: new_blocks(work, bank) for bank in BANKS}
    blocks_cross = {bank: cross_blocks(work, bank) for bank in BANKS}

    def unusable(v):
        return v is None or str(v.get('kind')) in NO_CODE_KINDS

    rows, missing_primary = [], []
    for r in population:
        bank, n, s = r['bank'], r['theorem'], r['sample']
        for k in range(M):
            row = dict(bank=bank, theorem=n, sample=s, k=k)
            ok = True
            for arm in ARMS:
                v = ver_new[bank].get((arm, n, s, k))
                if v is None:
                    missing_primary.append([arm, bank, n, s, k])
                    ok = False
                else:
                    row[arm] = v.get('passed') is True
                    row['nocode_' + arm] = unusable(v)
            if ok:
                row['nocode'] = row['nocode_D'] or row['nocode_G']
                rows.append(row)
    cross_rows, missing_cross = [], []
    for row in rows:
        bank, n, s, k = row['bank'], row['theorem'], row['sample'], row['k']
        crow = dict(row)
        ok = True
        for arm in CROSS_ARMS:
            xs = blocks_cross[bank][arm].get((n, s))
            if xs is None or k >= len(xs):
                missing_cross.append([arm, bank, n, s, k])
                ok = False
            else:
                crow[arm] = xs[k][2]
        if ok:
            cross_rows.append(crow)
    coverage = dict(attempts=len(population), blocks_expected=len(population) * M,
                    blocks_primary=len(rows), missing_primary_count=len(missing_primary),
                    blocks_cross=len(cross_rows), missing_cross_count=len(missing_cross),
                    primary_coverage=(len(rows) / (len(population) * M)) if population else 0.0,
                    cross_coverage=(len(cross_rows) / (len(population) * M)) if population else 0.0,
                    missing_primary=missing_primary[:50], missing_cross=missing_cross[:50])
    if missing_primary:
        out = dict(analysis='237-plan-revision', date=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                   status='INCOMPLETE', verdict='INCOMPLETE', coverage=coverage,
                   population=dict(attempts=len(population), digest=doc['digest'],
                                   counts=doc['counts']['total']),
                   exclusions=doc['exclusions'], matching=doc['matching'])
        Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
        print(json.dumps(dict(status='INCOMPLETE', coverage=coverage), indent=1, default=float))
        return
    # --- primary: D - G per-candidate pass rate; the declared sensitivity set
    point_dg, reps_dg = boot_reps(rows, 'D', 'G', BANKS, 'D-G|goedel')
    primary = interval(point_dg, reps_dg)
    primary.update(blocks=len(rows), theorems=len({(r['bank'], r['theorem']) for r in rows}),
                   banks=list(BANKS))
    sens = {}
    clean = [x for x in rows if not x['nocode']]
    if clean:
        p, reps = boot_reps(clean, 'D', 'G', BANKS, 'D-G|no-nocode')
        if p is not None:
            sens['exclude_no_code'] = interval(p, reps)
            sens['exclude_no_code'].update(blocks=len(clean),
                                           scope='attempts where D and G both produced a checkable block')
    nowarn = [x for x in rows if (x['bank'], x['theorem']) not in WARN_ATTEMPTS]
    if nowarn:
        p, reps = boot_reps(nowarn, 'D', 'G', BANKS, 'D-G|no-warning')
        if p is not None:
            sens['exclude_cue_misleading'] = interval(p, reps)
            sens['exclude_cue_misleading'].update(blocks=len(nowarn),
                                                  scope='the cue-misleading warning attempts removed')
    mde = g4.null_mde(rows, 'D', 'G')
    mde['scope'] = ('H0 design quantity computed at analysis time; the pre-generation bound borrowed '
                    'from 213b on the same attempts is 1.38 pp')
    if primary['lo_pp'] > 0:
        verdict = 'DIAGNOSTIC PROVENANCE HELPS (D > G)'
    elif primary['hi_pp'] < 0:
        verdict = 'DIAGNOSTIC PROVENANCE HURTS (D < G)'
    else:
        verdict = 'NO DETECTABLE EFFECT'
    # --- cross-run reference (213b's fixed-plan cell) and the reproduction gate
    fixed, cross_run = None, dict(status='not_read', missing_cross=len(missing_cross))
    if not missing_cross:
        p_eg, r_eg = boot_reps(cross_rows, 'E4', 'G4P', BANKS, 'E4-G4P|goedel')
        fixed = interval(p_eg, r_eg)
        fixed.update(blocks=len(cross_rows),
                     theorems=len({(r['bank'], r['theorem']) for r in cross_rows}))
        # the point estimate is exact on identical rows; the percentile endpoints move with the
        # bootstrap seed, so the gate is on the point and on the expected interval overlapping ours
        reproduced = (abs(fixed['point_pp'] - G4_PRIMARY['point_pp']) < 0.05
                      and fixed['lo_pp'] <= G4_PRIMARY['point_pp'] <= fixed['hi_pp'])
        cross_run = dict(status='read' if reproduced else 'NOT_REPRODUCED', reproduced=reproduced,
                         expected=G4_PRIMARY, got=fixed,
                         note='cross-run reference: 213b\'s fixed-plan cell recomputed on the same '
                              '1,576 blocks; descriptive, never a causal plan-freedom interaction')
    contrasts = {'D-G|goedel': primary}
    for label, banks in (('goedel-minif2f', ('goedel-minif2f',)),
                         ('goedel-proofnet', ('goedel-proofnet',))):
        p, reps = boot_reps(rows, 'D', 'G', banks, 'D-G|%s' % label)
        if p is not None:
            contrasts['D-G|%s' % label] = interval(p, reps)
    if not missing_cross:
        for a, b in (('D', 'B'), ('B', 'G'), ('B', 'D'), ('D', 'F4'), ('B', 'F4'), ('D', 'E4'),
                     ('B', 'U4'), ('E4', 'F4'), ('G4P', 'F4'), ('D', 'G4')):
            p, reps = boot_reps(cross_rows, a, b, BANKS, '%s-%s|goedel' % (a, b))
            if p is not None:
                contrasts['%s-%s|goedel' % (a, b)] = interval(p, reps)
    rates = {}
    for label, banks in (('goedel-minif2f', ('goedel-minif2f',)), ('goedel-proofnet', ('goedel-proofnet',)),
                         ('goedel', tuple(BANKS))):
        selp = [x for x in rows if x['bank'] in banks]
        selc = [x for x in cross_rows if x['bank'] in banks]
        rates[label] = dict(primary={arm: dict(
            blocks=len(selp), passed=sum(1 for x in selp if x[arm]),
            pass_rate=(sum(1 for x in selp if x[arm]) / len(selp)) if selp else None) for arm in ARMS})
        rates[label]['cross'] = {arm: dict(
            blocks=len(selc), passed=sum(1 for x in selc if x[arm]),
            pass_rate=(sum(1 for x in selc if x[arm]) / len(selc)) if selc else None) for arm in CROSS_ARMS}
    # --- theorem-solved replay (pre-declared secondary): only attempts complete for all arms
    per_bank, replay_totals = {}, collections.defaultdict(dict)
    for bank in BANKS:
        bank_rows = r1.bank_rows(bank)
        complete = {(r['theorem'], r['sample']) for r in cross_rows if r['bank'] == bank}
        all_blocks = {arm: {} for arm in ALL_ARMS}
        for arm in ARMS:
            all_blocks[arm] = {q: v for q, v in blocks_new[bank][arm].items() if q in complete}
        for arm in CROSS_ARMS:
            all_blocks[arm] = {q: v for q, v in blocks_cross[bank][arm].items() if q in complete}
        scores = {}
        for name in sorted({n for (n, _) in complete}):
            if name not in bank_rows:
                continue
            att = bank_rows[name]
            c = [att[s][0]['output_tokens'] for s in range(SAMPLES)]
            y = [att[s][1]['passed'] is True for s in range(SAMPLES)]
            # the replay indexes blocks by the sample index s (E's convention): re-key per theorem
            tblocks = {arm: {s: v[(name, s)] for (n, s) in v if n == name} for arm, v in all_blocks.items()}
            pool = sorted(tblocks['B'])
            if not pool or any(s not in tblocks[arm] for arm in ALL_ARMS for s in pool):
                continue
            scores[name] = theorem_scores(bank, name, c, y, tblocks, pool)
        per_bank[bank] = scores
    sub = {bank: per_bank[bank] for bank in BANKS}
    replay = {}
    for a, b in (('D', 'G'), ('D', 'B'), ('B', 'G'), ('D', 'F4'), ('B', 'F4'), ('D', 'E4'),
                 ('B', 'U4'), ('E4', 'F4')):
        try:
            replay['%s-%s|goedel' % (a, b)] = bootstrap(
                sub, '%s|cand' % a, '%s|cand' % b, BANKS, seed_of('p237-boot-replay', a, b))
        except (KeyError, ValueError, ZeroDivisionError):
            pass
    for bank in BANKS:
        try:
            replay['D-G|%s' % bank] = bootstrap(
                {bank: per_bank[bank]}, 'D|cand', 'G|cand', [bank],
                seed_of('p237-boot-replay', bank))
        except (KeyError, ValueError, ZeroDivisionError):
            pass
    replay_mde_dg = replay_mde(per_bank, 'D', 'G')
    if replay.get('D-G|goedel') and replay_mde_dg:
        replay['D-G|goedel']['mde80_pp'] = replay_mde_dg['mde80_pp']
    for bank in BANKS:
        replay_totals[bank]['theorems'] = len(per_bank[bank])
        for arm in ALL_ARMS:
            k = '%s|cand' % arm
            replay_totals[bank][k] = sum(per_bank[bank][n][k] for n in per_bank[bank])
    # --- descriptive: extraction, near copies, diagnostic distance, class agreement
    desc, near, dist, shown = {bank: {} for bank in BANKS}, {bank: {} for bank in BANKS}, {}, {}
    for bank in BANKS:
        bnds = load_boundaries(work, bank)
        gens = gen_done(work, bank)
        bank_rows = r1.bank_rows(bank)
        for arm in ARMS:
            xs = [g for g in gens.values() if g['arm'] == arm]
            vs = [ver_new[bank].get((g['arm'], g['theorem'], g['sample'], g['k'])) for g in xs]
            desc[bank][arm] = dict(
                blocks=len(xs), truncated=sum(1 for g in xs if g['finish_reason'] != 'stop'),
                no_code_block=sum(1 for v in vs if v is not None and str(v.get('kind')) in NO_CODE_KINDS),
                passed=sum(1 for v in vs if v is not None and v.get('passed') is True),
                mean_output_tokens=float(np.mean([g['output_tokens'] for g in xs])) if xs else None,
                mean_appended_tokens=float(np.mean([g['appended_tokens'] for g in xs])) if xs else None)
            sims, plan_share = [], []
            for g in xs:
                name, s = g['theorem'], g['sample']
                if name not in bank_rows:
                    continue
                _, orig = r1.last_block(bank_rows[name][s][0]['text'])
                _, got = r1.last_block(g['text'])
                if orig is None or got is None:
                    continue
                sims.append(r1.similarity(got.group(1), orig.group(1)))
                plan_share.append(got.start(1) / max(1, len(g['text'])))
            near[bank][arm] = dict(measurable=len(sims),
                                   near_copies=sum(1 for x in sims if x >= e.NEAR_COPY),
                                   exact=sum(1 for x in sims if x >= 0.999),
                                   mean_similarity=float(np.mean(sims)) if sims else None,
                                   mean_plan_share=float(np.mean(plan_share)) if plan_share else None)
        diags, sibs = e.diag_of(work, bank), siblings_of(work, bank)
        same, jac = 0, []
        for r in population:
            if r['bank'] != bank:
                continue
            own = e.diag_text(diags.get((r['theorem'], r['sample'])))
            sib = (sibs.get((r['theorem'], r['sample'])) or {}).get('wrong_diagnostic', '')
            if own and own == sib:
                same += 1
            ta = set(re.findall(r'[A-Za-z_][A-Za-z0-9_]{2,}', own))
            tb = set(re.findall(r'[A-Za-z_][A-Za-z0-9_]{2,}', sib))
            if ta or tb:
                jac.append(len(ta & tb) / len(ta | tb))
        dist[bank] = dict(attempts=sum(1 for r in population if r['bank'] == bank),
                          exact_match=same, mean_jaccard=float(np.mean(jac)) if jac else None)
        shown[bank] = collections.Counter()
        for arm in ('D', 'G'):
            for g in gens.values():
                if g['arm'] != arm:
                    continue
                v = ver_new[bank].get((g['arm'], g['theorem'], g['sample'], g['k']))
                if v is None or not v.get('messages'):
                    continue
                actual = e.error_class(e.normalise_diag(v['messages']))
                row = (diags.get((g['theorem'], g['sample'])) if arm == 'D'
                       else sibs.get((g['theorem'], g['sample'])) or {})
                was = row.get('diagnostic_class') if arm == 'D' else row.get('source_class')
                shown[bank][('match' if actual == was else 'differ') + '_' + arm] += 1
    shown = {bank: dict(c) for bank, c in shown.items()}
    # --- compute as used (from the modules' own rows and job records)
    jobs = [json.loads(p.read_text()) for p in sorted(work.glob('generate-goedel-*.json'))]
    cpu = sum(r.get('cpu') or 0.0 for bank in BANKS
              for r in read_jsonl(work / ('verify-%s.jsonl' % bank)))
    out = dict(
        analysis='237-plan-revision', date=time.strftime('%Y-%m-%dT%H:%M:%S%z'), status='DONE',
        verdict=verdict, m=M, arms=list(ARMS), blocks=len(rows),
        population=dict(attempts=len(population), digest=doc['digest'],
                        counts=doc['counts']['total'],
                        exclusions={k: len(v) for k, v in doc['exclusions'].items()}),
        matching=doc['matching'], primary=primary, mde=mde, sensitivity=sens,
        fixed_plan=fixed, cross_run=cross_run,
        hierarchy=dict(primary='D - G per-candidate pass rate (within-run, decides the verdict)',
                       secondary='theorem-solved replay (pre-declared; qualifies the primary only; '
                                  'on disagreement report both and do not headline it)',
                       cross_run='213b fixed-plan cell on the same blocks (descriptive reference)',
                       alpha='one primary contrast; every other contrast is descriptive'),
        reading=dict(
            primary='D - G per-candidate pass rate on the fixed 788 attempts (plan free)',
            interval='theorem-clustered paired bootstrap, stratified by bank, 2,000 reps, 95% percentile',
            rule='HELPS if the 95% interval is entirely above 0; HURTS if entirely below 0; '
                 'otherwise NO DETECTABLE EFFECT (never "no effect")',
            secondary='theorem-solved replay at the 8-candidate policy (E\'s estimand) with its own '
                      'interval and prospective MDE80'),
        contrasts=contrasts, replay=replay, replay_mde=replay_mde_dg,
        replay_totals={k: dict(v) for k, v in replay_totals.items()},
        rates=rates, extraction=desc, near_copy=near, diagnostic_distance=dist,
        shown_class_agreement=shown, coverage=coverage,
        compute=dict(jobs=jobs, lean_cpu_h=round(cpu, 1)),
        freeze=dict(created=json.loads((work / 'freeze.json').read_text())['created'],
                    module_matches_freeze=module_frozen(work),
                    inputs=json.loads((work / 'freeze.json').read_text())['inputs']),
        not_claimed=['Development banks only; no test bank.',
                     'The population is conditional on a theorem having two non-empty captures '
                     '(210 of E\'s 248 pooled theorems); single-capture theorems are outside it.',
                     'The failed final block is never shown; the diagnostic is the only feedback, so '
                     'no claim covers a model that can inspect the failing code.',
                     'The B/D/G task is not E\'s format (a plan heading, no appended code fence); cross-run '
                     'contrasts bundle format, extraction and run, and are descriptive only.',
                     'A null is a null at the stated MDE, not evidence of exact equality.'])
    Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
    print(json.dumps(dict(verdict=verdict, primary=primary, mde=mde, cross_run=cross_run,
                          replay=replay.get('D-G|goedel'), replay_mde=replay_mde_dg,
                          rates=rates['goedel']['primary']), indent=1, default=float))


# --- self-test ------------------------------------------------------------------------------------

def self_test():
    import numpy as np
    # prompts: B is the cue + instruction; D/G differ only by the diagnostic block
    b = appended_text('B', '')
    d = appended_text('D', 'Candidate.lean:1:1: error: unsolved goals')
    g = appended_text('G', 'Candidate.lean:2:2: error: linarith failed')
    assert b == '\n\n' + CUE + '\n\n' + INSTRUCTION + PLAN_HEAD
    assert d == '\n\n' + CUE + '\n\n' + DIAG_LABEL + '\n\n' + 'Candidate.lean:1:1: error: unsolved goals' + '\n\n' + INSTRUCTION + PLAN_HEAD
    assert g == '\n\n' + CUE + '\n\n' + DIAG_LABEL + '\n\n' + 'Candidate.lean:2:2: error: linarith failed' + '\n\n' + INSTRUCTION + PLAN_HEAD
    assert d.replace(DIAG_LABEL + '\n\n' + 'Candidate.lean:1:1: error: unsolved goals' + '\n\n', '') == b
    code = 'theorem t : True := by trivial'
    assert not no_code(dict(finish_reason='stop', text='```lean4\n' + code + '\n```'), code)
    assert no_code(dict(finish_reason='stop', text=''), code)
    assert no_code(dict(finish_reason='length', text='```lean4\nby'), code)
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        assert not pilot_aborted(d)
        Path(d, 'pilot-goedel-minif2f.json').write_text(json.dumps(dict(verdict='PASS')))
        assert not pilot_aborted(d)
        Path(d, 'pilot-goedel-proofnet.json').write_text(json.dumps(dict(verdict='ABORT')))
        assert pilot_aborted(d)
        Path(d, 'pilot-goedel-proofnet.json').unlink()
        assert not pilot_aborted(d)
        Path(d, 'pilot-abort.json').write_text('{}')
        assert pilot_aborted(d)
    assert arm_diagnostic('B', {'diagnostic': 'x'}, {'wrong_diagnostic': 'y'}) == ''
    assert arm_diagnostic('D', {'diagnostic': 'x'}, None) == 'x'
    assert arm_diagnostic('G', None, {'wrong_diagnostic': 'y'}) == 'y'
    # replay: more passes never lowers the candidate score; the 8-candidate cap binds
    rng = np.random.default_rng(7)
    c = [100] * SAMPLES
    y = [False] * SAMPLES
    pool = [0, 1, 2]
    good = {arm: {s: [(10, 0, True), (10, 0, False)] for s in pool} for arm in ALL_ARMS}
    bad = {arm: {s: [(10, 0, False), (10, 0, False)] for s in pool} for arm in ALL_ARMS}
    assert candidate_score(replay(c, y, good, pool, rng)[0]['B']) == 1
    assert candidate_score(replay(c, y, bad, pool, rng)[0]['B']) == 0
    empty = {arm: {} for arm in ALL_ARMS}
    assert replay([100] * SAMPLES, [True] + [False] * (SAMPLES - 1), empty, [], rng)[0]['B'] == []
    # the 8-candidate cap: a pass at candidate 8 is scored, a pass at candidate 9 is not
    assert candidate_score([(1, 0, False, True)] * 7 + [(1, 0, True, True)]) == 1
    assert candidate_score([(1, 0, False, True)] * 8 + [(1, 0, True, True)]) == 0
    # contrasts: a known +50 pp paired difference with tight clusters comes out at +50
    rows = [dict(bank='goedel-minif2f', theorem='t%02d' % i, D=(i % 2 == 0), G=False)
            for i in range(40)]
    point, reps = boot_reps(rows, 'D', 'G', ('goedel-minif2f',), 'self-test')
    assert abs(point - 50.0) < 1e-9
    assert interval(point, reps)['lo_pp'] > 0
    # extraction: the last code block of a plan-then-proof generation is the answer
    from leansignal.harness.rollouts import full_code
    statement = 'theorem t : True := by sorry'
    text = ('Plan: first show True.\n\n```lean4\ntheorem t : True := by\n  trivial\n```\n\n'
            'After the plan, the code:\n\n```lean4\ntheorem t : True := by\n  exact True.intro\n```')
    code, why = full_code(statement, text)
    assert code is not None and why is None and 'exact True.intro' in code
    assert full_code(statement, 'no code here')[0] is None
    # replay MDE: a design quantity, zero when every theorem's paired difference is zero
    mde = replay_mde({'goedel-minif2f': {'a': {'D|cand': 1.0, 'G|cand': 1.0},
                                         'b': {'D|cand': 0.0, 'G|cand': 0.0}}}, 'D', 'G')
    assert mde['mde80_pp'] == 0.0 and mde['n_theorems'] == 2
    # population: one theorem with a single non-empty capture is excluded, two are kept
    sample = [dict(bank='goedel-minif2f', theorem='a', sample=0, pool=True),
              dict(bank='goedel-minif2f', theorem='a', sample=1, pool=True),
              dict(bank='goedel-minif2f', theorem='b', sample=0, pool=True)]
    diags = {'goedel-minif2f': {('a', 0): dict(diagnostic='e1', diagnostic_class='x', kind='lean_error'),
                                ('a', 1): dict(diagnostic='e2', diagnostic_class='x', kind='lean_error'),
                                ('b', 0): dict(diagnostic='e3', diagnostic_class='x', kind='lean_error')},
             'goedel-proofnet': {}}
    pop, excluded, theorems, counts = g4.build_population(sample, diags)
    assert [r['theorem'] for r in pop] == ['a', 'a']
    assert sum(1 for r in excluded if r['reason'] == 'no_sibling_capture') == 1
    assert counts['goedel-minif2f']['population_theorems'] == 1
    print('plan_revision self-test passed')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=['prepare', 'diagnose', 'populate', 'freeze', 'generate', 'verify',
                                     'analyse', 'self-test'])
    p.add_argument('--work', default='work/p237/work')
    p.add_argument('--model', type=Path)
    p.add_argument('--max-seconds', type=float, default=25000.0)
    p.add_argument('--max-num-seqs', type=int, default=None,
                   help='concurrent sequences for the engine; default is the frozen MODELS value')
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--project', type=Path)
    p.add_argument('--banks', nargs='*', choices=list(BANKS))
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--follow', action='store_true')
    p.add_argument('--poll', type=float, default=60)
    p.add_argument('--out')
    a = p.parse_args(argv)
    if a.phase == 'self-test':
        return self_test()
    return {'prepare': prepare, 'diagnose': diagnose, 'populate': populate, 'freeze': freeze,
            'generate': generate, 'verify': verify, 'analyse': analyse}[a.phase](a)


if __name__ == '__main__':
    main()
