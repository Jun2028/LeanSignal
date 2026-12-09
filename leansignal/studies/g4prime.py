#!/usr/bin/env python3
"""213b (G4'): the within-theorem wrong-diagnostic arm for E (213).

E (213) holds one failed attempt's prefix fixed and compares the attempt's **own** Lean diagnostic
(E4) with **another theorem's** diagnostic (G4). The 2026-11-24 critic named the confound: the G4
text is foreign, so it also changes target coherence, source leakage and format. G4' is the missing
control: E's exact G4 prompt template, but the diagnostic is a **sibling attempt of the same
theorem** (different sample), preferably of the same pre-declared error class. E4 - G4' therefore
isolates correctness/specificity from foreignness.

The population is the 788 pooled attempts whose own capture is non-empty and that have at least one
sibling attempt of the same theorem with a non-empty capture (210 theorems; 246 miniF2F / 69,
542 ProofNet# / 141; 2 blocks each = 1,576 blocks). The 7 empty-capture attempts and the 38
single-capture theorems are excluded and listed; nothing is silently shrunk.

Phases (the work folder holds generated text and diagnostics; they stay outside Git):
  populate  (CPU) the fixed population, the sibling draw (one row per attempt), population.json
  freeze    (CPU) hash E's freeze inputs, E's read-only work rows, the population and the draw;
                  commit freeze.json before generation
  generate  (GPU) 2 blocks per attempt with E's exact G4 template and the sibling diagnostic
  verify    (Lean) every generated block under the 016 policy, following the generation job
  analyse   (CPU) the frozen reading: E4 - G4' per-candidate pass rate, secondaries, exclusions
  self-test

Reading (frozen in PLAN.md): E4 - G4' per-candidate pass rate on the fixed 788 attempts, paired by
(theorem, sample, k), theorem-clustered stratified bootstrap (2,000 reps, 95% percentile); the
prospective MDE is a theorem-level sign-flip null simulation, never the observed interval's
half-width. Null branch: NO DETECTABLE EFFECT, never "no effect".
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import time

from leansignal.studies import e_revision as e
from leansignal.studies import reformalise as r1
from leansignal.studies.reformalise import load_boundaries, prefix_of, seed_of, sha, write_line
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import use_project

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/213b-g4prime'
E_WORK = Path('work/e/work')          # E's frozen work folder, read-only
BANKS = list(e.BANKS)
ARM = 'G4P'
M = e.M
BOOT = e.BOOT                                      # 2,000, the frozen bootstrap size
R1 = r1.BOOT
EXPECTED = dict(attempts=788, theorems=210, minif2f_attempts=246, minif2f_theorems=69,
                proofnet_attempts=542, proofnet_theorems=141, same_class=522, fallback=266,
                empty_capture=7, single_theorems=38, blocks=1576)
ARMS = ('F4', 'E4', 'G4', ARM)
CLASS_MATCH = True
MDE_Z = 1.959963984540054 + 0.8416212335729143     # two-sided 5% + 80% power = 2.802
LINE = re.compile(r'(?m)^(?:/\S*/)?Candidate\.lean:\d+:\d+: ')


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


# --- population and sibling draw (CPU; no outcomes) ----------------------------------------------

def build_population(sample_rows, diags):
    """(population rows, excluded attempts, excluded theorems, counts) from E's sample and diag rows.

    Population: every pooled attempt whose own truncated capture is non-empty and whose theorem has
    at least two such attempts. The excluded attempts are listed individually; a theorem with fewer
    than two non-empty captures is excluded as a theorem and every one of its pooled attempts is
    listed with its reason (`empty_capture` or `no_sibling_capture`)."""
    rows, excluded, theorems = [], [], []
    counts = {}
    for bank in BANKS:
        pool = collections.defaultdict(list)
        for r in sample_rows:
            if r['bank'] == bank and r['pool']:
                pool[r['theorem']].append(r['sample'])
        nonempty = {}
        for n, ss in sorted(pool.items()):
            nonempty[n] = sorted(s for s in ss if e.diag_text(diags[bank].get((n, s))))
            for s in sorted(ss):
                own = diags[bank].get((n, s)) or {}
                if not e.diag_text(own):
                    excluded.append(dict(bank=bank, theorem=n, sample=s,
                                         reason='empty_capture', kind=own.get('kind')))
            if len(nonempty[n]) < 2:
                for s in nonempty[n]:
                    excluded.append(dict(bank=bank, theorem=n, sample=s,
                                         reason='no_sibling_capture',
                                         kind=diags[bank][(n, s)].get('kind')))
                theorems.append(dict(bank=bank, theorem=n, nonempty_attempts=len(nonempty[n]),
                                     pooled_attempts=len(ss)))
            else:
                for s in nonempty[n]:
                    rows.append(dict(bank=bank, theorem=n, sample=s))
        counts[bank] = dict(
            pooled_attempts=sum(len(v) for v in pool.values()), pooled_theorems=len(pool),
            nonempty_attempts=sum(len(v) for v in nonempty.values()),
            population_attempts=sum(len(v) for v in nonempty.values() if len(v) >= 2),
            population_theorems=sum(1 for v in nonempty.values() if len(v) >= 2),
            pool_size=dict(collections.Counter(len(v) for v in nonempty.values() if len(v) >= 2)))
    counts['total'] = dict(
        pooled_attempts=sum(v['pooled_attempts'] for b, v in counts.items() if b in BANKS),
        pooled_theorems=sum(v['pooled_theorems'] for b, v in counts.items() if b in BANKS),
        population_attempts=len(rows),
        population_theorems=sum(v['population_theorems'] for b, v in counts.items() if b in BANKS),
        blocks=len(rows) * M,
        excluded_attempts=len(excluded), excluded_theorems=len(theorems))
    return rows, excluded, theorems, counts


def population_digest(rows):
    """One sha256 over the canonical population lines, independent of JSON formatting."""
    return hashlib.sha256('\n'.join('%s/%s/%d' % (r['bank'], r['theorem'], r['sample'])
                                    for r in rows).encode()).hexdigest()


def choose_sibling(own, candidates):
    """The frozen matching rule for one attempt: same theorem, different sample, same class first.

    `own` and `candidates` are dicts with bank/theorem/sample/text/cls. Returns (candidate,
    class_match). Closest truncated length wins; the seed breaks ties."""
    same = [c for c in candidates if c['cls'] == own['cls']]
    match = bool(same)
    pool = same if same else candidates
    if not pool:
        raise SystemExit('no sibling diagnostic available for %s/%s/%d'
                         % (own['bank'], own['theorem'], own['sample']))
    pool = sorted(pool, key=lambda c: (
        abs(len(c['text']) - len(own['text'])),
        seed_of('e-g4p-sibling', own['bank'], own['theorem'], own['sample'],
                own['theorem'], c['sample'])))
    return pool[0], match


def draw_siblings(rows, diags, bank):
    """One row per in-scope attempt, mirroring E's `wrong-<bank>.jsonl` fields.

    `source_theorem == theorem` by construction; `source_sample != sample`. The full diagnostic
    text stays outside Git."""
    by_theorem = collections.defaultdict(list)
    for r in rows:
        if r['bank'] != bank:
            continue
        own = diags[bank][(r['theorem'], r['sample'])]
        by_theorem[r['theorem']].append(dict(
            bank=bank, theorem=r['theorem'], sample=r['sample'],
            text=e.diag_text(own), cls=own['diagnostic_class']))
    out = []
    for n in sorted(by_theorem):
        attempts = by_theorem[n]
        for own in attempts:
            cand = [c for c in attempts if c['sample'] != own['sample']]
            src, match = choose_sibling(own, cand)
            out.append(dict(
                bank=bank, theorem=n, sample=own['sample'], diagnostic_class=own['cls'],
                shallow=e.class_split(own['cls']) == 'shallow', class_match=match,
                source_theorem=n, source_sample=src['sample'], source_class=src['cls'],
                right_chars=len(own['text']), wrong_chars=len(src['text']),
                abs_delta=abs(len(src['text']) - len(own['text'])),
                rel_delta=abs(len(src['text']) - len(own['text'])) / len(own['text']),
                seed=seed_of('e-g4p-sibling', bank, n, own['sample']),
                wrong_diagnostic=src['text']))
    return out


def sibling_report(rows):
    """Small, text-free counts of the frozen draw."""
    import numpy as np
    out = {}
    for name, sel in (('goedel-minif2f', [r for r in rows if r['bank'] == 'goedel-minif2f']),
                      ('goedel-proofnet', [r for r in rows if r['bank'] == 'goedel-proofnet']),
                      ('goedel', rows)):
        if not sel:
            out[name] = None
            continue
        pairs = collections.Counter((r['diagnostic_class'], r['source_class']) for r in sel)
        reuse = collections.Counter((r['theorem'], r['source_sample']) for r in sel)
        out[name] = dict(
            draws=len(sel), class_match=sum(1 for r in sel if r['class_match']),
            fallback=sum(1 for r in sel if not r['class_match']),
            distinct_sources=len(reuse), max_source_reuse=max(reuse.values()),
            class_pairs={'%s>%s' % k: v for k, v in sorted(pairs.items())},
            own_chars=dict(mean=float(np.mean([r['right_chars'] for r in sel])),
                           median=float(np.median([r['right_chars'] for r in sel])),
                           min=min(r['right_chars'] for r in sel),
                           max=max(r['right_chars'] for r in sel)),
            sibling_chars=dict(mean=float(np.mean([r['wrong_chars'] for r in sel])),
                               median=float(np.median([r['wrong_chars'] for r in sel])),
                               min=min(r['wrong_chars'] for r in sel),
                               max=max(r['wrong_chars'] for r in sel)),
            mean_abs_delta=float(np.mean([r['abs_delta'] for r in sel])),
            median_rel_delta=float(np.median([r['rel_delta'] for r in sel])),
            max_rel_delta=float(max(r['rel_delta'] for r in sel)),
            at_cap=sum(1 for r in sel if r['right_chars'] >= e.DIAG_CHARS),
            own_classes=dict(collections.Counter(r['diagnostic_class'] for r in sel)))
    return out


def population_paths(work):
    return Path(work) / 'population.json'


def load_population(work):
    doc = json.loads(population_paths(work).read_text())
    return doc['population']


def sibling_path(work, bank):
    return Path(work) / ('sibling-%s.jsonl' % bank)


def siblings_of(work, bank):
    return {(r['theorem'], r['sample']): r for r in read_jsonl(sibling_path(work, bank))}


# --- phases --------------------------------------------------------------------------------------

def populate(args):
    """Write the fixed population and the one sibling draw; refuse to overwrite either (CPU)."""
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    for bank in BANKS:
        if sibling_path(work, bank).exists():
            raise SystemExit('%s exists: the sibling draw is frozen' % sibling_path(work, bank))
    if population_paths(work).exists():
        raise SystemExit('%s exists: the population is frozen' % population_paths(work))
    sample = read_jsonl(E_WORK / 'sample.jsonl')
    diags = {bank: e.diag_of(E_WORK, bank) for bank in BANKS}
    rows, excluded, theorems, counts = build_population(sample, diags)
    sibs = {bank: draw_siblings(rows, diags, bank) for bank in BANKS}
    same = sum(1 for bank in BANKS for r in sibs[bank] if r['class_match'])
    got = dict(attempts=counts['total']['population_attempts'],
               theorems=counts['total']['population_theorems'],
               minif2f_attempts=counts['goedel-minif2f']['population_attempts'],
               minif2f_theorems=counts['goedel-minif2f']['population_theorems'],
               proofnet_attempts=counts['goedel-proofnet']['population_attempts'],
               proofnet_theorems=counts['goedel-proofnet']['population_theorems'],
               same_class=same, fallback=sum(len(v) for v in sibs.values()) - same,
               empty_capture=sum(1 for r in excluded if r['reason'] == 'empty_capture'),
               single_theorems=sum(1 for t in theorems if t['nonempty_attempts'] == 1),
               blocks=counts['total']['blocks'])
    if got != EXPECTED:
        raise SystemExit('population does not reproduce the frozen counts: %s' % got)
    doc = dict(analysis='213b-g4prime', design='within-theorem G4-prime arm for E (213)',
               created=time.strftime('%Y-%m-%dT%H:%M:%S%z'), population=rows, counts=counts,
               exclusions=dict(attempts=excluded, theorems=theorems),
               digest=population_digest(rows))
    population_paths(work).write_text(json.dumps(doc, indent=1) + '\n')
    for bank in BANKS:
        for r in sibs[bank]:
            write_line(sibling_path(work, bank), r)
    print(json.dumps(dict(counts=counts, expected=EXPECTED, matching=sibling_report(
        [r for bank in BANKS for r in sibs[bank]])), indent=1))


def e_work_inputs():
    """E's read-only rows this experiment reads, by sha256."""
    out = {'sample.jsonl': sha256_file(E_WORK / 'sample.jsonl'),
           'freeze.json': sha256_file(E_WORK / 'freeze.json')}
    for bank in BANKS:
        for prefix in ('boundary', 'diag', 'gen', 'verify'):
            p = E_WORK / ('%s-%s.jsonl' % (prefix, bank))
            out[p.name] = sha256_file(p)
    return out


def freeze(args):
    """Hash E's frozen inputs, E's work rows, the population and the draw; write freeze.json (CPU).

    Re-running before any G4' block exists is allowed (it only rewrites hashes); once a generation
    row exists the freeze refuses to move."""
    work = Path(args.work)
    if not population_paths(work).exists():
        raise SystemExit('no population.json: run populate first')
    for bank in BANKS:
        if not sibling_path(work, bank).exists():
            raise SystemExit('no %s: run populate first' % sibling_path(work, bank))
    for bank in BANKS:
        if read_jsonl(work / ('gen-%s.jsonl' % bank)):
            raise SystemExit('G4P blocks already generated: the freeze must precede generation')
    e_freeze = json.loads((E_WORK / 'freeze.json').read_text())
    now_e = e.freeze_inputs()
    changed = sorted(k for k in e_freeze['inputs'] if now_e.get(k) != e_freeze['inputs'][k])
    if changed:
        raise SystemExit('E frozen inputs changed since E froze: %s' % ', '.join(changed))
    base = REPO / 'leansignal/studies/e_revision.py'
    base_hash = sha256_file(base)
    if base_hash != e_freeze['module'] or base_hash != e_freeze['code'].get(
            'leansignal/studies/e_revision.py'):
        raise SystemExit('e_revision.py does not match E\'s freeze')
    plan_hash = sha256_file(RECORD / 'PLAN.md')
    doc = json.loads(population_paths(work).read_text())
    frozen = dict(
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'), analysis='213b-g4prime', arm=ARM, m=M,
        blocks=len(doc['population']) * M,
        module=sha256_file(Path(__file__).resolve()), plan=plan_hash, base_module=base_hash,
        e_freeze=sha256_file(E_WORK / 'freeze.json'), e_freeze_module=e_freeze['module'],
        e_freeze_inputs=e_freeze['inputs'], e_work_inputs=e_work_inputs(),
        population_sha256=sha256_file(population_paths(work)), population_digest=doc['digest'],
        population=dict(attempts=len(doc['population']), counts=doc['counts']['total']),
        sibling_sha256={bank: sha256_file(sibling_path(work, bank)) for bank in BANKS},
        seeds=dict(sibling='e-g4p-sibling/<bank>/<theorem>/<sample>[/<source-theorem>/<source-sample>]',
                   generation='e-g4p/<bank>/<theorem>/<sample>/G4P/<k>',
                   order='e-g4p-order/<bank>/<theorem>',
                   bootstrap='e-g4p-boot/<label>', mde='e-g4p-mde/<arm-a>/<arm-b>'),
        matching='same theorem, different sample; same pre-declared diagnostic class preferred '
                 '(522), else any sibling (266, class_match=false); closest truncated diagnostic '
                 'character length; ties by seed_of(e-g4p-sibling, ...); text outside Git',
        reading='E4-G4P per-candidate pass rate, fixed 788 attempts x 2 blocks, paired by '
                '(theorem,sample,k), theorem-clustered stratified bootstrap 2,000 reps, 95% '
                'percentile; HELPS if the interval is entirely >0, HURTS if entirely <0, else '
                'NO DETECTABLE EFFECT; prospective MDE80 = 2.802 x theorem-level sign-flip null SD',
        commands=['python3 -m leansignal.studies.g4prime populate --work <work>',
                  'python3 -m leansignal.studies.g4prime freeze --work <work>',
                  'python3 -m leansignal.harness.submit ... -- generate --work <work> --model <model>',
                  'python3 -m leansignal.studies.g4prime verify --work <work> --project <cache> '
                  '--workers 2 --follow --poll 60',
                  'python3 -m leansignal.studies.g4prime analyse --work <work> --out <record>/analysis.json'],
        compute=dict(gpu_hours_cap=5, lean_cpu_hours_cap=20, lean_wall_hours_cap=6, lean_workers=2,
                     generation_blocks=len(doc['population']) * M, walltime_hours=4,
                     max_seconds=12000))
    text = json.dumps(frozen, indent=1) + '\n'
    (RECORD / 'freeze.json').write_text(text)
    (work / 'freeze.json').write_text(text)
    print(str(RECORD / 'freeze.json'), 'written; commit it before generation')


def check_freeze(work, phase):
    """Refuse to generate, verify or analyse if any frozen hash moved."""
    path = Path(work) / 'freeze.json'
    if not path.exists():
        raise SystemExit('%s: no freeze.json: run populate and freeze first' % phase)
    frozen = json.loads(path.read_text())
    problems = []

    def need(name, ok):
        if not ok:
            problems.append(name)
    need('module', sha256_file(Path(__file__).resolve()) == frozen['module'])
    need('PLAN', sha256_file(RECORD / 'PLAN.md') == frozen['plan'])
    need('e_revision.py', sha256_file(REPO / 'leansignal/studies/e_revision.py') == frozen['base_module'])
    need('E freeze', sha256_file(E_WORK / 'freeze.json') == frozen['e_freeze'])
    need('E frozen inputs', e.freeze_inputs() == frozen['e_freeze_inputs'])
    now = e_work_inputs()
    for name, h in frozen['e_work_inputs'].items():
        need('E work row ' + name, now.get(name) == h)
    pop = population_paths(work)
    need('population.json', pop.exists() and sha256_file(pop) == frozen['population_sha256'])
    if pop.exists():
        need('population digest', json.loads(pop.read_text())['digest'] == frozen['population_digest'])
    for bank in BANKS:
        p = sibling_path(work, bank)
        need('sibling-%s.jsonl' % bank, p.exists() and sha256_file(p) == frozen['sibling_sha256'][bank])
    if problems:
        raise SystemExit('%s: frozen inputs changed after the freeze: %s' % (phase, ', '.join(problems)))


def reduced_inputs_check(work):
    """E's rows must be text-free and still carry every field G4' reads.

    The 2026-11-24 reduction removed model text and compiler messages from E's work folder after
    this experiment froze. The reading uses E's verdicts (`passed`, `kind`), its pre-declared
    diagnostic classes, its token counts and its boundary prefixes, none of which moved; this check
    proves that on the current rows and refuses if the row counts or those fields changed."""
    expected = {'goedel-minif2f': dict(gen=1692, verify=1692, diag=282, boundary=282),
                'goedel-proofnet': dict(gen=3306, verify=3306, diag=551, boundary=551)}
    counts, problems = {}, []
    for bank in BANKS:
        gen = read_jsonl(E_WORK / ('gen-%s.jsonl' % bank))
        ver = read_jsonl(E_WORK / ('verify-%s.jsonl' % bank))
        diag = read_jsonl(E_WORK / ('diag-%s.jsonl' % bank))
        bnd = read_jsonl(E_WORK / ('boundary-%s.jsonl' % bank))
        counts[bank] = dict(gen=len(gen), verify=len(ver), diag=len(diag), boundary=len(bnd))
        if counts[bank] != expected[bank]:
            problems.append('%s: row counts %s' % (bank, counts[bank]))
        if any('text' in r for r in gen) or any('messages' in r for r in ver):
            problems.append('%s: text or messages reappeared' % bank)
        if any('output_tokens' not in r or 'finish_reason' not in r for r in gen):
            problems.append('%s: gen rows missing output_tokens/finish_reason' % bank)
        if any('passed' not in r or 'kind' not in r for r in ver):
            problems.append('%s: verify rows missing passed/kind' % bank)
        if any(not r.get('diagnostic_class') for r in diag):
            problems.append('%s: diag rows missing diagnostic_class' % bank)
        if any('prefix_tokens' not in r for r in bnd):
            problems.append('%s: boundary rows missing prefix_tokens' % bank)
    return dict(counts=counts, problems=problems)


def amend(args):
    """Re-pin E's work-row hashes after the text-free reduction; every other frozen item must match.

    This is the documented amendment in AMENDMENT.md: data format only. Population, matching,
    prompts, gates and reading are unchanged, and no G4' reading may exist yet."""
    work = Path(args.work)
    frozen = json.loads((work / 'freeze.json').read_text())
    problems = []
    if (RECORD / 'analysis.json').exists():
        problems.append('analysis.json already exists: the amendment must precede the reading')
    if e.freeze_inputs() != frozen['e_freeze_inputs']:
        problems.append("E's frozen bank inputs changed")
    if sha256_file(E_WORK / 'freeze.json') != frozen['e_freeze']:
        problems.append("E's freeze.json changed")
    if sha256_file(E_WORK / 'sample.jsonl') != frozen['e_work_inputs']['sample.jsonl']:
        problems.append("E's sample.jsonl changed")
    if sha256_file(REPO / 'leansignal/studies/e_revision.py') != frozen['base_module']:
        problems.append("E's module changed")
    pop = population_paths(work)
    if not pop.exists() or sha256_file(pop) != frozen['population_sha256']:
        problems.append('population.json changed')
    for bank in BANKS:
        p = sibling_path(work, bank)
        if not p.exists() or sha256_file(p) != frozen['sibling_sha256'][bank]:
            problems.append('sibling-%s.jsonl changed' % bank)
    check = reduced_inputs_check(work)
    problems += check['problems']
    if problems:
        raise SystemExit('amend refused: ' + '; '.join(problems))
    now = e_work_inputs()
    changed = sorted(k for k, v in frozen['e_work_inputs'].items() if now.get(k) != v)
    if not changed:
        print(json.dumps(dict(unchanged=True, counts=check['counts']), indent=1))
        return
    amendment = dict(
        date=time.strftime('%Y-%m-%dT%H:%M:%S%z'), file='AMENDMENT.md',
        reason='E work rows were reduced to text-free form after this experiment froze; the '
               'reduction removed model text and compiler messages only',
        changed=changed, pre_reduction=frozen['e_work_inputs'], current=now,
        integrity_check=check['counts'],
        design_changes='none: population, matching, prompts, gates and reading are unchanged; '
                       'the analysis reads only the retained verdict, class, token and boundary fields')
    frozen['pre_reduction_e_work_inputs'] = frozen['e_work_inputs']
    frozen['e_work_inputs'] = now
    frozen['module'] = sha256_file(Path(__file__).resolve())
    frozen['plan'] = sha256_file(RECORD / 'PLAN.md')
    frozen['amendment'] = amendment
    text = json.dumps(frozen, indent=1) + '\n'
    (RECORD / 'freeze.json').write_text(text)
    (work / 'freeze.json').write_text(text)
    print(json.dumps(amendment, indent=1))


def gen_done(work, bank):
    return {(r['theorem'], r['sample'], r['k']): r
            for r in read_jsonl(Path(work) / ('gen-%s.jsonl' % bank))}


def gen_rows(work, bank):
    return list(gen_done(work, bank).values())


def generation_order(rows, bank):
    """Attempt-complete, label-independent order: theorem by seed, attempt by sample, k = 0, 1."""
    by_theorem = collections.defaultdict(list)
    for r in rows:
        if r['bank'] == bank:
            by_theorem[r['theorem']].append(r['sample'])
    out = []
    for n in sorted(by_theorem, key=lambda x: seed_of('e-g4p-order', bank, x)):
        for s in sorted(by_theorem[n]):
            for k in range(M):
                out.append((n, s, k))
    return out


def bank_attempts(bank, rows):
    """{(theorem, sample): (bank gen row, saved token ids text, boundary row, prompt text)}."""
    run, th = r1.bank_theorems(bank)
    wanted = collections.defaultdict(set)
    for r in rows:
        if r['bank'] == bank:
            wanted[r['theorem']].add(r['sample'])
    out = {}
    for n in sorted(wanted):
        gens = {}
        for g in read_jsonl(run / 'gen' / r1.SPLIT / (n + '.jsonl')):
            gens.setdefault(g['sample'], g)
        for s in sorted(wanted[n]):
            out[(n, s)] = (gens[s], th[n])
    return out


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    check_freeze(work, 'generate')
    rows = load_population(work)
    max_num_seqs = r1.MODELS['goedel']['max_num_seqs']
    protos = {b: json.loads((Path(r1.BANKS[b]['run']) / 'protocol.json').read_text()) for b in BANKS}
    generations = {b: p['generation'] for b, p in protos.items()}
    max_len = {g['max_model_len'] for g in generations.values()}
    assert len(max_len) == 1, max_len
    assert all(g['temperature'] == 1.0 and g['top_p'] == 0.95 for g in generations.values())
    max_len = max_len.pop()
    done = {bank: gen_done(work, bank) for bank in BANKS}
    todo = []
    for bank in BANKS:
        for n, s, k in generation_order(rows, bank):
            if (n, s, k) not in done[bank]:
                todo.append((bank, n, s, k))
    print('pending %d blocks' % len(todo), flush=True)
    if not todo:
        return
    engine = generation_engine(args.model, max_len, max_num_seqs)
    tok = engine.get_tokenizer()
    core = engine.llm_engine
    prompts, bounds, siblings = {}, {}, {}
    for bank in BANKS:
        bounds[bank] = load_boundaries(E_WORK, bank)
        siblings[bank] = siblings_of(work, bank)
    data = {bank: bank_attempts(bank, rows) for bank in BANKS}
    started = time.monotonic()
    deadline = started + args.max_seconds
    meta, stats = {}, collections.Counter()
    pending_at_start = len(todo)
    theorem_prompts = {}
    for bank in BANKS:
        _, th = r1.bank_theorems(bank)
        for (n, s) in data[bank]:
            if (bank, n) not in theorem_prompts:
                theorem_prompts[(bank, n)] = tok.apply_chat_template(
                    [{'role': 'user', 'content': th[n]['prompt']}], tokenize=True,
                    add_generation_prompt=True)

    def refill():
        while todo and len(meta) < args.window:
            bank, name, s, k = todo.pop(0)
            g = data[bank][(name, s)][0]
            b = bounds[bank][(name, s)]
            sib = siblings[bank][(name, s)]
            pids = theorem_prompts[(bank, name)]
            assert len(pids) == b['prompt_tokens'], (len(pids), b['prompt_tokens'])
            add = tok.encode(e.appended_text('G4', sib['wrong_diagnostic']), add_special_tokens=False)
            ids = list(pids) + list(g['token_ids'][:b['prefix_tokens']]) + list(add)
            mx = max_len - len(ids)
            assert mx > 0, (bank, name, s, k, len(ids), max_len)
            rid = '%s|%s|%d|%d|G4P|%d' % (bank, name, s, k, time.time_ns())
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                            seed=seed_of('e-g4p', bank, name, s, ARM, k)))
            meta[rid] = (bank, name, s, k, len(ids), b['prefix_tokens'], len(add), mx, time.time())
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            bank, name, s, k, n_in, n_pre, n_add, mx, t0 = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(work / ('gen-%s.jsonl' % bank), dict(
                bank=bank, theorem=name, sample=s, arm=ARM, k=k, input_tokens=n_in,
                prefix_tokens=n_pre, appended_tokens=n_add, max_tokens=mx,
                output_tokens=len(c.token_ids), finish_reason=c.finish_reason, text=c.text,
                shared=False, seed=seed_of('e-g4p', bank, name, s, ARM, k),
                wall_seconds_since_enqueue=time.time() - t0))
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
    rec = dict(stats, model_key='goedel', seconds=time.monotonic() - started,
               gpu=torch.cuda.get_device_name(0), job=os.environ.get('PBS_JOBID'),
               max_num_seqs=max_num_seqs, max_model_len=max_len, arm=ARM,
               pending_at_start=pending_at_start, unfinished_at_stop=len(meta),
               blocks=len(rows) * M,
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-goedel-%d.json' % time.time_ns())).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def bank_texts(bank, rows):
    """{(theorem, sample): the bank attempt's generated text} for the population, read once."""
    run = Path(r1.BANKS[bank]['run'])
    out = {}
    wanted = collections.defaultdict(set)
    for r in rows:
        if r['bank'] == bank:
            wanted[r['theorem']].add(r['sample'])
    for n in sorted(wanted):
        for g in read_jsonl(run / 'gen' / r1.SPLIT / (n + '.jsonl')):
            if g['sample'] in wanted[n]:
                out[(n, g['sample'])] = g['text']
    return out


def verify_pending(work, bank, texts, boundaries, siblings):
    """[(key, code_or_None, reason)] for generated blocks without a verify row."""
    th = r1.bank_theorems(bank)[1]
    vdone = {(r['theorem'], r['sample'], r['k'])
             for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))}
    out = []
    for key, row in sorted(gen_done(work, bank).items()):
        name, s, k = key
        if key in vdone:
            continue
        b = boundaries[(name, s)]
        sib = siblings[(name, s)]
        app = e.appended_text('G4', sib['wrong_diagnostic'])
        prefix = prefix_of(b, texts[(name, s)])
        whole = prefix + app + row['text']
        nb = e.candidate_block(whole, len(prefix) + len(app))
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
    rows = load_population(work)
    banks = BANKS
    caches = {b: r1.bank_cache(b) for b in banks}
    for b in banks:
        for r in read_jsonl(E_WORK / ('verify-%s.jsonl' % b)):
            if r.get('code_sha256') and r.get('kind') in ('verified', 'lean_error', 'cpu_limit',
                                                          'silence') and 'passed' in r:
                caches[b].setdefault(r['code_sha256'], dict(kind=r['kind'],
                                                            passed=r['passed'] is True, source='e'))
        for r in read_jsonl(work / ('verify-%s.jsonl' % b)):
            if r.get('code_sha256') and r.get('kind') in ('verified', 'lean_error', 'cpu_limit',
                                                          'silence') and 'passed' in r:
                caches[b].setdefault(r['code_sha256'], dict(kind=r['kind'],
                                                            passed=r['passed'] is True, source='g4p'))
    names = {b: r1.bank_theorems(b)[1] for b in banks}
    texts = {b: bank_texts(b, rows) for b in banks}
    boundaries = {b: load_boundaries(E_WORK, b) for b in banks}
    siblings = {b: siblings_of(work, b) for b in banks}
    order = {(b, n, s, k): i for b in banks for i, (n, s, k) in enumerate(generation_order(rows, b))}
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            jobs = []
            for b in banks:
                for key, code, why in verify_pending(work, b, texts[b], boundaries[b], siblings[b]):
                    jobs.append((order.get((b,) + key, 1 << 30), b, key, code, why))
            jobs.sort()
            if not jobs:
                if not args.follow or (work / 'verify-stop').exists() or all_generated(work):
                    break
                time.sleep(args.poll)
                continue
            fresh, waiting = [], collections.defaultdict(list)
            for _, b, key, code, why in jobs:
                row = dict(arm=ARM, theorem=key[0], sample=key[1], k=key[2])
                if code is None:
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, kind=why, passed=False))
                    continue
                h = sha(code)
                if h in caches[b]:
                    c = caches[b][h]
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, code_sha256=h,
                                                                    kind=c['kind'],
                                                                    passed=c['passed'],
                                                                    cached=c['source']))
                    continue
                if (b, h) not in waiting:
                    fresh.append((b, h, code, key[0]))
                waiting[(b, h)].append(row)
            print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs),
                  time.monotonic() - t0), flush=True)
            for i, ((b, h, _, name), res) in enumerate(zip(
                    fresh, pool.map(e._compile, [(c, names[b][n].get('theorem', n))
                                                 for b, _, c, n in fresh], chunksize=1)), 1):
                caches[b][h] = dict(kind=res['kind'], passed=res['passed'], source='g4p')
                for j, row in enumerate(waiting.pop((b, h))):
                    extra = dict(res, compiled=True, policy=e.POLICY) if j == 0 else dict(
                        kind=res['kind'], passed=res['passed'], cached='g4p')
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, code_sha256=h, **extra))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            if not args.follow:
                break


def all_generated(work):
    rows = load_population(work)
    expected = collections.Counter(r['bank'] for r in rows)
    for bank in BANKS:
        if len(gen_done(work, bank)) < M * expected[bank]:
            return False
    return True


# --- analysis ------------------------------------------------------------------------------------

def load_verify(work, bank):
    return {(r['arm'], r['theorem'], r['sample'], r['k']):
            r for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))}


def rate_of(blocks, arm, banks=None):
    sel = [b for b in blocks if banks is None or b['bank'] in banks]
    passed = sum(1 for b in sel if b[arm])
    return dict(blocks=len(sel), passed=passed, pass_rate=(passed / len(sel)) if sel else None)


def rate_table(blocks):
    out = {}
    for name, banks in (('goedel-minif2f', ('goedel-minif2f',)),
                        ('goedel-proofnet', ('goedel-proofnet',)),
                        ('goedel', tuple(BANKS))):
        out[name] = {arm: rate_of(blocks, arm, banks) for arm in ARMS}
    return out


def contrast(blocks, a, b, banks, label):
    """Paired per-candidate pass-rate difference (a - b) in pp, theorem-clustered by bank.

    Theorems are resampled with replacement inside each bank; every selected theorem contributes all
    its blocks, so a theorem's within-cluster correlation is carried into the interval."""
    import numpy as np
    sel = [x for x in blocks if x['bank'] in banks]
    groups = collections.defaultdict(list)
    for x in sel:
        groups[(x['bank'], x['theorem'])].append(int(x[a]) - int(x[b]))
    if not groups:
        return None
    by_bank = {bank: [] for bank in banks}
    for (bank, _), ds in groups.items():
        by_bank[bank].append(ds)
    if any(not v for v in by_bank.values()):
        return None
    total = sum(len(ds) for ds in groups.values())
    point = 100.0 * sum(sum(ds) for ds in groups.values()) / total
    rng = np.random.default_rng(seed_of('e-g4p-boot', label))
    num, den = np.zeros(BOOT), np.zeros(BOOT)
    for bank in banks:
        clusters = by_bank[bank]
        counts = np.array([len(c) for c in clusters])
        sums = np.array([sum(c) for c in clusters], dtype=float)
        idx = rng.integers(0, len(clusters), size=(BOOT, len(clusters)))
        num += sums[idx].sum(axis=1)
        den += counts[idx].sum(axis=1)
    reps = 100.0 * num / den
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point_pp=float(point), lo_pp=float(lo), hi_pp=float(hi), blocks=int(total),
                theorems=len(groups), banks=list(banks), seed=seed_of('e-g4p-boot', label))


def rate_ci(blocks, arm, banks, label):
    """One-arm rate (pp) with the same theorem-clustered stratified bootstrap (descriptive)."""
    import numpy as np
    sel = [x for x in blocks if x['bank'] in banks]
    groups = collections.defaultdict(list)
    for x in sel:
        groups[(x['bank'], x['theorem'])].append(int(x[arm]))
    if not groups:
        return None
    by_bank = {bank: [] for bank in banks}
    for (bank, _), ys in groups.items():
        by_bank[bank].append(ys)
    if any(not v for v in by_bank.values()):
        return None
    point = 100.0 * sum(sum(ys) for ys in groups.values()) / sum(len(ys) for ys in groups.values())
    rng = np.random.default_rng(seed_of('e-g4p-boot', label))
    num, den = np.zeros(BOOT), np.zeros(BOOT)
    for bank in banks:
        clusters = by_bank[bank]
        counts = np.array([len(c) for c in clusters])
        sums = np.array([sum(c) for c in clusters], dtype=float)
        idx = rng.integers(0, len(clusters), size=(BOOT, len(clusters)))
        num += sums[idx].sum(axis=1)
        den += counts[idx].sum(axis=1)
    reps = 100.0 * num / den
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return dict(point_pp=float(point), lo_pp=float(lo), hi_pp=float(hi),
                blocks=len(sel), theorems=len(groups), banks=list(banks))


def null_mde(blocks, a='E4', b=ARM):
    """Prospective MDE under H0: theorem-level sign-flip of the paired per-block differences.

    T = 2.802 x SD of the pooled difference over 2,000 sign-flip replicates of this fixed
    population. A design quantity, never the observed interval's half-width."""
    import numpy as np
    groups = collections.defaultdict(list)
    for x in blocks:
        groups[(x['bank'], x['theorem'])].append(int(x[a]) - int(x[b]))
    totals = np.array([sum(v) for v in groups.values()], dtype=float)
    counts = np.array([len(v) for v in groups.values()], dtype=float)
    rng = np.random.default_rng(seed_of('e-g4p-mde', a, b))
    null = np.empty(BOOT)
    for i in range(BOOT):
        signs = rng.choice([-1.0, 1.0], size=len(totals))
        null[i] = 100.0 * float((signs * totals).sum()) / counts.sum()
    sd = float(np.std(null, ddof=1))
    return dict(reps=BOOT, null_sd_pp=sd, mde80_pp=float(MDE_Z * sd),
                method='theorem-level sign-flip of the paired per-block differences, 2000 '
                       'replicates; prospective MDE80 = 2.802 x null SD (not the observed interval)')


def class_tables(blocks):
    classes = collections.defaultdict(lambda: collections.Counter())
    split = collections.defaultdict(lambda: collections.Counter())
    for b in blocks:
        cls = b['own_class']
        for arm in ('E4', ARM):
            classes[cls][arm + '_blocks'] += 1
            classes[cls][arm + '_passed'] += int(b[arm])
            split[cls][arm + '_blocks'] += 1
            split[cls][arm + '_passed'] += int(b[arm])
    out = {}
    for cls, c in sorted(classes.items()):
        out[cls] = {
            'split': e.class_split(cls),
            'E4': dict(blocks=c['E4_blocks'], passed=c['E4_passed'],
                       pass_rate=c['E4_passed'] / c['E4_blocks']),
            ARM: dict(blocks=c[ARM + '_blocks'], passed=c[ARM + '_passed'],
                      pass_rate=c[ARM + '_passed'] / c[ARM + '_blocks']),
            'E4_minus_G4P_pp': 100.0 * (c['E4_passed'] / c['E4_blocks'] - c[ARM + '_passed'] / c[ARM + '_blocks'])}
    split_out = {}
    for sp in ('shallow', 'semantic'):
        cc = collections.Counter()
        for b in blocks:
            if e.class_split(b['own_class']) != sp:
                continue
            for arm in ('E4', ARM):
                cc[arm + '_blocks'] += 1
                cc[arm + '_passed'] += int(b[arm])
        if cc['E4_blocks']:
            split_out[sp] = {
                'E4': dict(blocks=cc['E4_blocks'], passed=cc['E4_passed'],
                           pass_rate=cc['E4_passed'] / cc['E4_blocks']),
                ARM: dict(blocks=cc[ARM + '_blocks'], passed=cc[ARM + '_passed'],
                          pass_rate=cc[ARM + '_passed'] / cc[ARM + '_blocks']),
                'E4_minus_G4P_pp': 100.0 * (cc['E4_passed'] / cc['E4_blocks'] -
                                            cc[ARM + '_passed'] / cc[ARM + '_blocks'])}
    return dict(classes=out, split=split_out)


def stripped(message):
    """Verify rows keep the raw compile path; E's class regex expects it normalised."""
    return LINE.sub('', message or '')


def recurrence(blocks, diags, siblings, ver_e, ver_g):
    """Descriptive: after a failed revision, did the diagnostic's cited class go away?

    Unit = a verified revision row with kind lean_error and a computable class. The cited class is
    the attempt's own class for E4 and the sibling's class for G4' (the text the prompt showed).
    The contrast runs only on blocks where both revisions failed and are computable, and only if
    >=95% of failed revisions are computable in each arm; no gate, no second verdict."""
    rows = {'E4': [], ARM: []}
    failed = {'E4': 0, ARM: 0}
    for b in blocks:
        own = diags[b['bank']][(b['theorem'], b['sample'])]['diagnostic_class']
        cited = {'E4': own, ARM: siblings[b['bank']][(b['theorem'], b['sample'])]['source_class']}
        for arm, ver in (('E4', ver_e), (ARM, ver_g)):
            r = ver[b['bank']].get((arm, b['theorem'], b['sample'], b['k']))
            if r is None or r.get('kind') != 'lean_error':
                continue
            failed[arm] += 1
            if not r.get('messages'):
                continue
            new = e.error_class(stripped(r['messages']))
            rows[arm].append(dict(bank=b['bank'], theorem=b['theorem'], sample=b['sample'],
                                  k=b['k'], recurs=(new == cited[arm]),
                                  recurs_own=(new == own), new_class=new,
                                  cited_class=cited[arm], own_class=own))
    out = {'computability': {}, 'rates': {}, 'contrast': None}
    for arm in ('E4', ARM):
        rs = rows[arm]
        out['computability'][arm] = dict(failed=failed[arm], computable=len(rs),
                                         share=(len(rs) / failed[arm]) if failed[arm] else None)
        out['rates'][arm] = dict(
            rows=len(rs), recurs=sum(1 for r in rs if r['recurs']) / len(rs) if rs else None,
            recurs_own=sum(1 for r in rs if r['recurs_own']) / len(rs) if rs else None,
            per_bank={bank: dict(rows=len([r for r in rs if r['bank'] == bank]),
                                 recurs=(sum(1 for r in rs if r['bank'] == bank and r['recurs']) /
                                         len([r for r in rs if r['bank'] == bank]))
                                 if any(r['bank'] == bank for r in rs) else None)
                      for bank in BANKS})
    shares = [out['computability'][arm]['share'] for arm in ('E4', ARM)]
    if not all(s is not None and s >= 0.95 for s in shares):
        out['unavailable'] = ('E4 verify rows carry no `messages` after the 2026-11-24 text-free '
                              'reduction of E\'s work folder (AMENDMENT.md); the paired recurrence '
                              'contrast is not computable, and G4P rows alone are not a contrast')
    if all(s is not None and s >= 0.95 for s in shares):
        left = {(r['bank'], r['theorem'], r['sample'], r['k']): r for r in rows['E4']}
        right = {(r['bank'], r['theorem'], r['sample'], r['k']): r for r in rows[ARM]}
        both = [dict(bank=key[0], theorem=key[1], sample=key[2], k=key[3],
                     E4R=left[key]['recurs'], G4PR=right[key]['recurs'])
                for key in sorted(left.keys() & right.keys())]
        if both:
            out['contrast'] = contrast(both, 'E4R', 'G4PR', BANKS, 'recur-E4-G4P')
            out['contrast']['paired_blocks'] = len(both)
    return out


def compute_report(work):
    """Compute actually used by the two G4' phases (from the modules' own records)."""
    gen, ver = [], []
    for bank in BANKS:
        gen += gen_rows(work, bank)
        ver += read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))
    jobs = [json.loads(p.read_text()) for p in sorted(Path(work).glob('generate-*.json'))]
    files = {}
    for p in sorted(Path(work).glob('*')):
        if p.is_file() and p.suffix in ('.json', '.jsonl'):
            files[p.name] = p.stat().st_size
    return dict(
        generation=dict(blocks=len(gen), output_tokens=sum(r['output_tokens'] for r in gen),
                        input_tokens=sum(r['input_tokens'] for r in gen),
                        appended_tokens=sum(r['appended_tokens'] for r in gen),
                        truncated=sum(1 for r in gen if r['finish_reason'] != 'stop'),
                        jobs=jobs),
        verification=dict(rows=len(ver), compiled=sum(1 for r in ver if r.get('compiled')),
                          rows_with_messages=sum(1 for r in ver if r.get('messages')),
                          cpu_seconds=sum(r.get('cpu') or 0 for r in ver if r.get('compiled')),
                          wall_seconds=sum(r.get('wall') or 0 for r in ver if r.get('compiled')),
                          kinds=dict(collections.Counter(r['kind'] for r in ver))),
        storage_bytes=sum(files.values()), files=files,
        unavailable=['GPU utilisation', 'PBS queue wait', 'Lean slot wait', 'per-worker CPU'],
        note='GPU walltime is the generation record seconds; the PBS allocation request was 4 h. '
             'Lean CPU/wall sum the compiled rows printed by the harness (unique code hashes).')


def analyse(args):
    work = Path(args.work)
    check_freeze(work, 'analyse')
    population = load_population(work)
    doc = json.loads(population_paths(work).read_text())
    diags = {bank: e.diag_of(E_WORK, bank) for bank in BANKS}
    siblings = {bank: siblings_of(work, bank) for bank in BANKS}
    ver_e = {bank: load_verify(E_WORK, bank) for bank in BANKS}
    ver_g = {bank: load_verify(work, bank) for bank in BANKS}
    blocks, missing = [], []
    for r in population:
        bank, n, s = r['bank'], r['theorem'], r['sample']
        for k in range(M):
            row = dict(bank=bank, theorem=n, sample=s, k=k)
            ok = True
            for arm in ('F4', 'E4', 'G4'):
                v = ver_e[bank].get((arm, n, s, k))
                if v is None:
                    missing.append([arm, bank, n, s, k])
                    ok = False
                else:
                    row[arm] = v.get('passed') is True
            v = ver_g[bank].get((ARM, n, s, k))
            if v is None:
                missing.append([ARM, bank, n, s, k])
                ok = False
            else:
                row[ARM] = v.get('passed') is True
            if ok:
                row['own_class'] = diags[bank][(n, s)]['diagnostic_class']
                row['source_class'] = siblings[bank][(n, s)]['source_class']
                row['class_match'] = siblings[bank][(n, s)]['class_match']
                row['source_sample'] = siblings[bank][(n, s)]['source_sample']
                blocks.append(row)
    coverage = dict(attempts=len(population), blocks_expected=len(population) * M,
                    blocks_complete=len(blocks), missing=missing[:100], missing_count=len(missing),
                    attempt_coverage=(len(blocks) / (len(population) * M)) if population else 0.0)
    if missing:
        out = dict(analysis='213b-g4prime', date=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                   status='INCOMPLETE', verdict='INCOMPLETE', coverage=coverage,
                   population=dict(attempts=len(population), counts=doc['counts']['total'],
                                   digest=doc['digest']),
                   exclusions=doc['exclusions'], matching=sibling_report(
                       [r for bank in BANKS for r in siblings[bank].values()]),
                   compute=compute_report(work),
                   freeze=dict(created=json.loads((work / 'freeze.json').read_text())['created'],
                               module_matches_freeze=True,
                               amendment=json.loads((work / 'freeze.json').read_text()).get(
                                   'amendment')))
        Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
        print(json.dumps(dict(status='INCOMPLETE', coverage=coverage), indent=1, default=float))
        return
    rates = rate_table(blocks)
    primary = contrast(blocks, 'E4', ARM, BANKS, 'E4-G4P|goedel')
    mde = null_mde(blocks, 'E4', ARM)
    if primary['lo_pp'] > 0:
        verdict = 'DIAGNOSTIC HELPS (E4 > G4P)'
    elif primary['hi_pp'] < 0:
        verdict = 'DIAGNOSTIC HURTS (E4 < G4P)'
    else:
        verdict = 'NO DETECTABLE EFFECT'
    contrasts = {'E4-G4P|goedel': primary}
    for label, banks in (('goedel-minif2f', ('goedel-minif2f',)),
                         ('goedel-proofnet', ('goedel-proofnet',))):
        for a, b in (('E4', ARM), ('E4', 'G4'), (ARM, 'F4'), ('E4', 'F4'), (ARM, 'G4')):
            key = '%s-%s|%s' % (a, b, label)
            contrasts[key] = contrast(blocks, a, b, banks, key)
    for a, b in (('E4', 'G4'), (ARM, 'F4'), ('E4', 'F4'), (ARM, 'G4')):
        key = '%s-%s|goedel' % (a, b)
        contrasts[key] = contrast(blocks, a, b, BANKS, key)
    same = [b for b in blocks if b['class_match']]
    fallback = [b for b in blocks if not b['class_match']]
    contrasts['E4-G4P|same_class'] = contrast(same, 'E4', ARM, BANKS, 'E4-G4P|same_class')
    contrasts['E4-G4P|fallback'] = contrast(fallback, 'E4', ARM, BANKS, 'E4-G4P|fallback')
    out = dict(
        analysis='213b-g4prime', date=time.strftime('%Y-%m-%dT%H:%M:%S%z'), status='DONE',
        verdict=verdict, arm=ARM, m=M, blocks=len(blocks),
        theorems=doc['counts']['total']['population_theorems'],  # unique theorems, not attempts
        primary=primary, mde=mde,
        reading=dict(primary='E4 - G4P per-candidate pass rate on the fixed 788 attempts',
                     point_pp=primary['point_pp'], lo_pp=primary['lo_pp'], hi_pp=primary['hi_pp'],
                     interval='theorem-clustered paired bootstrap, stratified by bank, 2000 reps, '
                              '95% percentile',
                     rule='HELPS if the 95% interval is entirely above 0; HURTS if entirely '
                          'below 0; otherwise NO DETECTABLE EFFECT (never "no effect")',
                     mde80_pp=mde['mde80_pp'], mde_label='prospective, sign-flip null on this '
                                                          'population; not the observed interval'),
        rates=rates, contrasts=contrasts, class_tables=class_tables(blocks),
        recurrence=recurrence(blocks, diags, siblings, ver_e, ver_g),
        matching=sibling_report([r for bank in BANKS for r in siblings[bank].values()]),
        population=dict(attempts=len(population), counts=doc['counts']['total'], digest=doc['digest']),
        coverage=coverage, exclusions=doc['exclusions'], compute=compute_report(work),
        freeze=dict(created=json.loads((work / 'freeze.json').read_text())['created'],
                    module_matches_freeze=True,
                    inputs=json.loads((work / 'freeze.json').read_text())['e_work_inputs'],
                    amendment=json.loads((work / 'freeze.json').read_text()).get('amendment')),
        not_claimed=['This is not a paper sentence; the number goes to the abstract only after '
                     'review.', 'Development banks only; no test bank.', 'The population is '
                     'conditional on a theorem having two pooled attempts with a non-empty '
                     'diagnostic (210 of E\'s 248 pooled theorems).'])
    Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
    print(json.dumps(dict(verdict=verdict, primary=primary, mde=mde, rates=rates),
                     indent=1, default=float))


# --- self-test -----------------------------------------------------------------------------------

def self_test():
    import numpy as np
    # prompt: exactly E's G4 template
    sib = 'Candidate.lean:3:1: error: unsolved goals'
    assert e.appended_text('G4', sib).startswith('\n\n' + e.CUE + '\n\n' + e.DIAG_LABEL + '\n\n')
    assert e.appended_text('G4', sib).endswith(e.CANON)
    # matching: same class first, closest length, seeded tie-break
    own = dict(bank=BANKS[0], theorem='t', sample=0, text='x' * 100, cls='unsolved_goals')
    cands = [dict(sample=1, text='y' * 90, cls='unsolved_goals'),
             dict(sample=2, text='z' * 102, cls='unsolved_goals'),
             dict(sample=3, text='w' * 100, cls='type_mismatch')]
    src, match = choose_sibling(own, cands)
    assert match and src['sample'] == 2 and src['cls'] == 'unsolved_goals'
    cands2 = [dict(sample=1, text='y' * 90, cls='type_mismatch'),
              dict(sample=2, text='z' * 120, cls='unsolved_goals')]
    src, match = choose_sibling(own, cands2)
    assert match and src['sample'] == 2
    src, match = choose_sibling(own, [c for c in cands2 if c['cls'] != own['cls']])
    assert not match
    # population: two non-empty attempts stay; one non-empty theorem and one empty are excluded
    sample = [dict(bank=BANKS[0], theorem='a', sample=0, pool=True),
              dict(bank=BANKS[0], theorem='a', sample=1, pool=True),
              dict(bank=BANKS[0], theorem='b', sample=0, pool=True),
              dict(bank=BANKS[0], theorem='c', sample=0, pool=True)]
    diag = {(BANKS[0], 'a', 0): dict(kind='lean_error', diagnostic='Candidate.lean:1:1: error: x',
                                     diagnostic_class='other'),
            (BANKS[0], 'a', 1): dict(kind='lean_error', diagnostic='Candidate.lean:1:1: error: y',
                                     diagnostic_class='other'),
            (BANKS[0], 'b', 0): dict(kind='lean_error', diagnostic='Candidate.lean:1:1: error: z',
                                     diagnostic_class='other'),
            (BANKS[0], 'c', 0): dict(kind='cpu_limit', diagnostic='', diagnostic_class='cpu_limit')}
    d = {bank: {(n, s): diag[(bank, n, s)] for (b, n, s) in diag if b == bank} for bank in BANKS}
    rows, excl, thms, counts = build_population(sample, d)
    assert [(r['theorem'], r['sample']) for r in rows] == [('a', 0), ('a', 1)]
    assert counts['total']['excluded_attempts'] == 2 and counts['total']['excluded_theorems'] == 2
    assert population_digest(rows) == population_digest(list(rows))
    # order: attempt-complete
    assert generation_order(rows, BANKS[0]) == [('a', 0, 0), ('a', 0, 1), ('a', 1, 0), ('a', 1, 1)]
    # candidate extraction anchored at the appended fence
    pref = 'reasoning with a block\n```lean4\nby simp\n``'
    whole = pref + e.appended_text('G4', sib) + 'theorem t : True := by\n  trivial\n```'
    assert e.candidate_block(whole, len(pref) + len(e.appended_text('G4', sib))) == \
        'theorem t : True := by\n  trivial'
    # bootstrap and MDE on synthetic paired blocks
    blocks = []
    for n in range(20):
        for k in range(2):
            blocks.append(dict(bank=BANKS[0], theorem='t%d' % n, sample=0, k=k,
                               E4=(n % 2 == 0), G4P=False))
    c = contrast(blocks, 'E4', ARM, tuple(BANKS[:1]), 'self-test')
    assert c['point_pp'] > 0 and c['lo_pp'] <= c['point_pp'] <= c['hi_pp']
    m = null_mde(blocks, 'E4', ARM)
    assert m['mde80_pp'] > 0 and m['null_sd_pp'] > 0
    assert stripped('/tmp/ls-abc/Candidate.lean:3:1: error: unsolved goals') == 'error: unsolved goals'
    assert e.error_class(stripped('/tmp/ls-abc/Candidate.lean:3:1: error: unsolved goals')) == \
        'unsolved_goals'
    print('g4prime self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['populate', 'freeze', 'amend', 'generate', 'verify',
                                    'analyse', 'self-test'])
    p.add_argument('--work', default='work/e-g4p/work')
    p.add_argument('--model', type=Path)
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--project', type=Path)
    p.add_argument('--workers', type=int, default=2)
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
