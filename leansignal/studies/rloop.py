#!/usr/bin/env python3
"""319 (E5, R-loop): in a repair loop, does the failed check's text change the next whole proof?

E (213) holds the reasoning prefix fixed and re-draws one final block, never showing the failed
code. 237 frees the plan but still hides the failed block. This experiment tests the unobserved
cell next to both: the model sees the previous proof's Lean code and, in the Own arm, the
compiler's text about it, rewrites the whole proof up to K = 3 rounds, stop-on-pass. Iterative
loop, frozen in experiments/319-rloop/PLAN.md: round r+1 shows round r's extracted `full_code`
(statement restored) and round r's truncated diagnostic. Arms: Own (code + own text), Proof
(code), Cue (neither), Filler (code + a neutral passage token-matched to Own's appended prompt:
the prompt-length control), Sibling (code + a
same-theorem sibling's capture, 788 subset only) and Foreign (code + another theorem's capture).
Co-primaries on Own vs Proof, 826 attempts, each at two-sided alpha = 0.025: (A) the token-charged
solve-within-budget contrast (lambda = 0.3, 3 units, F2's convention) and (B) the call-matched
solve-within-3 mechanism contrast.

Phases (the work folder holds model text and diagnostics; they stay outside Git):
  prepare   (CPU) copy 237's frozen sample, captures and sibling draw; verify every hash
  populate  (CPU) the 826 population (with per-attempt code hashes), the 788-subset check, the
            Foreign draw, the per-bank token units and the pilot subset; write population.json
  freeze    (CPU) hash the module, plan, inputs, draws and population; --out writes a reduced
            cell's freeze beside the record's full-design freeze.json
  check-freeze (CPU) re-hash the work folder's own freeze (module and every input)
  generate  (GPU) one block per (attempt, arm, round); --pilot for the 100-attempt gate;
            --arms and --shard select a reduced cell by arm and by attempt
  verify    (Lean) every generated block under the 016 policy, capturing each block's truncated
            diagnostic in the same compile (dedup by code hash across the whole run)
  analyse   (CPU) the frozen reading over the first --rounds rounds; --pilot reports the pilot
            gates, not the contrasts
  self-test

No diagnostics are re-captured here: the own captures are 237's frozen re-capture. The 826
digest is computed by populate; 213b's 7436f99b digest (the 788 subset) must reproduce exactly.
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
from leansignal.studies.reformalise import (seed_of, sha, write_line, BOOT, NEAR_COPY)
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import use_project

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/319-rloop'
P237_WORK = Path('work/p237/work')     # 237's frozen sample, captures and sibling draw
BANKS = list(e.BANKS)
ARMS = ('Own', 'Proof', 'Cue', 'Filler', 'Sibling', 'Foreign')
POP_ARMS = ARMS                                     # every arm runs on its declared population
SIBLING_SUBSET_ONLY = ('Sibling',)
ROUNDS = 3                                          # K = 3 rounds, stop-on-pass
LAMBDA = 0.3
BUDGET_UNITS = 3
CUE = 'Your previous complete Lean 4 proof failed to compile.'
INSTRUCTION = 'Provide a new detailed proof plan, then the complete corrected Lean 4 code.'
# Ends at a plan heading, not the instruction: 237's first run emitted empty completions (18/310,
# arm-symmetric) when its text stopped at the instruction and its extraction pilot fired; E's CANON
# (heading + open fence) has 0/4,998. The plan-first cell needs the same determinate first token.
PLAN_HEAD = '\n\n### New Proof Plan\n\n'
SHOWN_LABEL = 'Your previous complete proof attempt was:'
DIAG_LABEL = e.DIAG_LABEL
FILLER_LABEL = 'Notes:'
# The neutral task-irrelevant passage 337 froze for the same control (no Lean, proof, goal,
# compiler or checker words). Unlike a character cut of a short paragraph it is long enough to
# match a truncated Lean diagnostic in tokens, which is the unit BPE actually varies.
FILLER_CORPUS = Path(__file__).with_name('filler_corpus.txt')
FILLER_SUFFIXES = ('', ' ')
# 213b's frozen cross-checks: the 788 subset must reproduce them exactly.
G4_EXPECTED_POP = dict(attempts=788, theorems=210, minif2f_attempts=246, minif2f_theorems=69,
                       proofnet_attempts=542, proofnet_theorems=141, empty_capture=7,
                       single_theorems=38, blocks=1576)
G4_POPULATION_DIGEST = '7436f99bafcac2190b47f735bbfb3501c0d487ca876c0f4cfb96d46c1ca55211'
G4_SIBLING_SHA = {'goedel-minif2f': 'bc674cb099093d376a7572c9f143f021fd1e9d77908e96dcc4928ca7df1d6df5',
                  'goedel-proofnet': '5b80cfe927bbab1430eaba6de0cf81aa7699986eea78bd1559940d4a4b21c34a'}
# 237's committed freeze.json work_inputs (the provenance chain for the captures used here).
P237_HASHES = {
    'sample.jsonl': 'ca511705f0df7174465fa385e20650e61973f0b1de68d2ce1aa3a7b58ace39be',
    'diag-goedel-minif2f.jsonl': '41d90aa6e306a3dd4ddd876a9de50a7d795ba53ca48a30e42f15794aa3f6578d',
    'diag-goedel-proofnet.jsonl': '8c3a682e55af7da2a4a36f9a0faa3a845a444980c77974b248e5c251961cffba',
    'sibling-goedel-minif2f.jsonl': 'bc674cb099093d376a7572c9f143f021fd1e9d77908e96dcc4928ca7df1d6df5',
    'sibling-goedel-proofnet.jsonl': '5b80cfe927bbab1430eaba6de0cf81aa7699986eea78bd1559940d4a4b21c34a',
}
EXPECTED_POP = dict(attempts=826, theorems=248, minif2f_attempts=278, minif2f_theorems=101,
                    proofnet_attempts=548, proofnet_theorems=147, empty_capture=7)
PILOT_N = 100
NO_CODE_KINDS = ('truncated', 'no_code_block', 'no_theorem', 'search_tactic', 'prompt_too_long')
GOAL_CLASS = 'unsolved_goals'


# --- option parsing -------------------------------------------------------------------------------

def parse_arms(spec):
    """The arms a phase runs, from a comma list or repeated flags, in the frozen ARMS order.

    The paid submitter refuses commas in an argv entry, so a submitted job repeats the flag
    (`--arms Own --arms Proof --arms Filler`); the direct form is `--arms Own,Proof,Filler`.
    """
    if spec is None:
        return ARMS
    if isinstance(spec, str):
        spec = [spec]
    names = {name.strip() for item in spec for name in item.split(',') if name.strip()}
    unknown = sorted(names - set(ARMS))
    if unknown:
        raise ValueError('unknown arm(s): %s; choose from %s' % (', '.join(unknown), ', '.join(ARMS)))
    if not names:
        raise ValueError('--arms needs at least one of %s' % ', '.join(ARMS))
    return tuple(arm for arm in ARMS if arm in names)


def parse_shard(spec):
    """The (k, n) shard from 'k/n'; the round's attempts are split by attempt index mod n."""
    if spec is None:
        return None
    k, sep, n = spec.partition('/')
    if not (sep and k.isdigit() and n.isdigit()):
        raise ValueError('--shard is K/N with 0 <= K < N, e.g. 2/4')
    k, n = int(k), int(n)
    if n < 1 or k >= n:
        raise ValueError('--shard is K/N with 0 <= K < N, e.g. 2/4')
    return k, n


def round_window(n):
    """The first n rounds of a reading or follow window (1 <= n <= ROUNDS)."""
    if not 1 <= n <= ROUNDS:
        raise SystemExit('rounds must be within 1..%d' % ROUNDS)
    return n


def arms_of(args):
    try:
        return parse_arms(args.arms)
    except ValueError as exc:
        raise SystemExit(str(exc))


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
    """Every input the population, draws and reading depend on, by name and sha256."""
    out = dict(plan=sha256_file(RECORD / 'PLAN.md'),
               g4_population_digest=G4_POPULATION_DIGEST,
               filler_corpus=sha256_file(FILLER_CORPUS))
    for bank in BANKS:
        out['%s/sibling_213b' % bank] = G4_SIBLING_SHA[bank]
        run = Path(r1.BANKS[bank]['run'])
        out['%s/protocol.json' % bank] = sha256_file(run / 'protocol.json')
        for phase in ('gen', 'verify'):
            out['%s/%s/%s' % (bank, phase, r1.SPLIT)] = sha256_dir(run / phase / r1.SPLIT)
        out['%s/r1-blocks' % bank] = sha256_file(e.R1_BLOCKS / ('blocks-%s.jsonl' % bank))
    for name, want in P237_HASHES.items():
        out['p237/' + name] = want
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

def appended_text(arm, shown_code, shown_text):
    """The text appended after the bank prompt, byte-exact per arm and round.

    Cue appends only the failure cue and the instruction (identical to 237's B string).
    Every other arm appends the shown code; Own/Filler/Sibling/Foreign also append shown text
    (Own: the own diagnostic under the compiler's label; Filler: the token-matched neutral
    passage under its own label; Sibling/Foreign: the frozen provenance capture under the
    compiler's label, as E's G4 did). Every arm ends with PLAN_HEAD, so the model has a
    determinate first token to write the new plan under; the proof follows its own heading, as in
    E's CANON.
    """
    if arm == 'Cue':
        return '\n\n' + CUE + '\n\n' + INSTRUCTION + PLAN_HEAD
    text = ('\n\n' + CUE + '\n\n' + SHOWN_LABEL + '\n\n```lean4\n' + shown_code + '\n```\n\n')
    if arm == 'Filler':
        text += FILLER_LABEL + '\n\n' + shown_text + '\n\n'
    elif shown_text:
        text += DIAG_LABEL + '\n\n' + shown_text + '\n\n'
    return text + INSTRUCTION + PLAN_HEAD


def filler_source():
    return FILLER_CORPUS.read_text(encoding='utf-8').strip()


def filler_prefix(tok, source_tokens, cut, suffix=''):
    return tok.decode(source_tokens[:cut], skip_special_tokens=True,
                      clean_up_tokenization_spaces=False) + suffix


def filler_for(tok, shown_code, own_text, source_tokens):
    """The neutral passage cut so the Filler prompt has the Own prompt's token count.

    The match is on the FULL appended text (labels and heading included), not on the isolated
    body: BPE merges across the label/text/tail boundaries shift counts, and Lean text is about
    2.5 chars/token against English at about 4.6, so a character-matched filler is far shorter in
    tokens and is not a length control (the rule 337's FILL arm documents). The cut is a prefix
    of the corpus in token space, plus one-character suffixes for the count values a direct prefix
    skips. Returns (filler_body, residual_tokens) with residual = Filler appended-prompt tokens
    minus Own's; residual 0 is an exact match, and the analysis reports the realised difference.
    """
    target = len(tok.encode(appended_text('Own', shown_code, own_text), add_special_tokens=False))

    def count(cut, suffix=''):
        body = filler_prefix(tok, source_tokens, cut, suffix)
        return len(tok.encode(appended_text('Filler', shown_code, body), add_special_tokens=False))

    lo, hi = 0, len(source_tokens)
    if count(hi) <= target:
        best = hi
    else:
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if count(mid) <= target:
                lo = mid
            else:
                hi = mid - 1
        best = lo
    # Exact-count scan around the boundary: a prefix can step over the target when the tail
    # merges, and the one-character suffixes reach the skipped values (337's rule).
    best_hit = None
    for cut in range(max(0, best - 4), min(len(source_tokens), best + 6) + 1):
        for suffix in FILLER_SUFFIXES:
            n = count(cut, suffix)
            cand = (abs(n - target), cut, suffix, n)
            if best_hit is None or cand < best_hit:
                best_hit = cand
    _dist, cut, suffix, n = best_hit
    return filler_prefix(tok, source_tokens, cut, suffix), n - target


def cell_text(arm, shown_code, shown_text, own_text, tok, source_tokens):
    """The appended text for one cell and its Filler token residual (0 for every other arm).

    `own_text` is the text the Own arm shows at this cell; `shown_text` is what this arm shows
    (Sibling/Foreign are frozen, Proof/Cue are empty). The Own arm must take `shown_text`, not
    the original attempt's capture: in round r > 0 the plan shows round r-1's diagnostic.
    """
    if arm == 'Filler':
        body, delta = filler_for(tok, shown_code, own_text, source_tokens)
        return appended_text('Filler', shown_code, body), delta
    return appended_text(arm, shown_code, shown_text), 0


# --- population -------------------------------------------------------------------------------

def population_path(work):
    return Path(work) / 'population.json'


def load_population(work):
    return json.loads(population_path(work).read_text())['population']


def siblings_of(work, bank):
    return {(r['theorem'], r['sample']): r
            for r in read_jsonl(Path(work) / ('sibling-%s.jsonl' % bank))}


def foreigns_of(work, bank):
    return {(r['theorem'], r['sample']): r
            for r in read_jsonl(Path(work) / ('foreign-%s.jsonl' % bank))}


def bank_gen_row(bank, name, sample):
    run, th = r1.bank_theorems(bank)
    for r in read_jsonl(run / 'gen' / r1.SPLIT / (name + '.jsonl')):
        if r['sample'] == sample:
            return r
    raise SystemExit('bank gen row missing: %s/%s/%d' % (bank, name, sample))


def original_code(bank, name, sample, th=None):
    """The attempt's code as round 0 shows it: full_code with the statement restored."""
    if th is None:
        _, th = r1.bank_theorems(bank)
    row = bank_gen_row(bank, name, sample)
    code, why = full_code(th[name]['lean4_code'], row['text'])
    if code is None:
        raise SystemExit('cannot reconstruct %s/%s/%d (%s)' % (bank, name, sample, why))
    return code


def bank_units():
    """Per-bank mean fresh output tokens (F2's unit, per bank), from the banks' stored gen rows."""
    out = {}
    for bank in BANKS:
        run, _ = r1.bank_theorems(bank)
        total, count = 0, 0
        for p in sorted((run / 'gen' / r1.SPLIT).glob('*.jsonl')):
            for r in read_jsonl(p):
                total += r['output_tokens']
                count += 1
        if not count:
            raise SystemExit('%s: no gen rows for the unit' % bank)
        out[bank] = dict(mean_output_tokens=total / count, rows=count)
    return out


def prepare(args):
    """Copy 237's frozen sample, captures and sibling draw; verify every hash (CPU)."""
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    for name in P237_HASHES:
        if (work / name).exists():
            raise SystemExit('%s exists: the prepared inputs are frozen' % (work / name))
    for name, want in P237_HASHES.items():
        shutil.copyfile(P237_WORK / name, work / name)
        if sha256_file(work / name) != want:
            raise SystemExit('%s does not reproduce the frozen hash' % name)
    print(json.dumps(dict(prepared='sample + captures + siblings (hashes match 237 freeze)')))


def draw_foreign(rows, diags, bank):
    """E's wrong-diagnostic rule on the 826 pool: same bank, different theorem, class-preferring,
    closest truncated length, seeded tie-break. Computed from the frozen captures (CPU)."""
    pool = []
    for r in rows:
        if r['bank'] != bank:
            continue
        row = diags[bank].get((r['theorem'], r['sample']))
        if row is not None and e.diag_text(row):
            pool.append((r['theorem'], r['sample'], e.diag_text(row), e.error_class(e.diag_text(row))))
    out = []
    for th, s, text, cls in pool:
        own = dict(theorem=th, sample=s, text=text, cls=cls)
        candidates = [dict(theorem=t, sample=sm, text=tx, cls=c) for (t, sm, tx, c) in pool
                      if t != th]
        best, match = None, False
        for prefer in (True, False):
            cands = [c for c in candidates if (c['cls'] == cls) == prefer] if prefer else candidates
            if prefer and not cands:
                continue
            for c in sorted(cands, key=lambda c: (abs(len(c['text']) - len(text)),
                                                  seed_of('rloop-foreign', bank, th, s,
                                                          c['theorem'], c['sample']))):
                best, match = c, (c['cls'] == cls)
                break
            if prefer and best is not None:
                break
        if best is None:
            raise SystemExit('no foreign diagnostic for %s/%s/%d' % (bank, th, s))
        out.append(dict(bank=bank, theorem=th, sample=s, diagnostic_class=cls,
                        class_match=match, source_theorem=best['theorem'],
                        source_sample=best['sample'], source_class=best['cls'],
                        right_chars=len(text), wrong_chars=len(best['text']),
                        abs_delta=abs(len(best['text']) - len(text)),
                        seed=seed_of('rloop-foreign', bank, th, s),
                        wrong_diagnostic=best['text']))
    return out


def populate(args):
    """The 826 population, the 788-subset check, Foreign draw, units and pilot (CPU)."""
    work = Path(args.work)
    check_frozen_code(work)
    if population_path(work).exists():
        raise SystemExit('%s exists: the population is frozen' % population_path(work))
    for bank in BANKS:
        if (work / ('foreign-%s.jsonl' % bank)).exists():
            raise SystemExit('%s exists: the foreign draw is frozen' % (work / ('foreign-%s.jsonl' % bank)))
    sample = read_jsonl(work / 'sample.jsonl')
    diags = {bank: e.diag_of(work, bank) for bank in BANKS}
    # the 788 subset (213b's), reproduced exactly as the control
    rows788, excluded, theorems, counts788 = g4.build_population(sample, diags)
    got788 = dict(attempts=counts788['total']['population_attempts'],
                  theorems=counts788['total']['population_theorems'],
                  minif2f_attempts=counts788['goedel-minif2f']['population_attempts'],
                  minif2f_theorems=counts788['goedel-minif2f']['population_theorems'],
                  proofnet_attempts=counts788['goedel-proofnet']['population_attempts'],
                  proofnet_theorems=counts788['goedel-proofnet']['population_theorems'],
                  empty_capture=sum(1 for r in excluded if r['reason'] == 'empty_capture'),
                  single_theorems=sum(1 for t in theorems if t['nonempty_attempts'] == 1),
                  blocks=counts788['total']['population_attempts'] * 2)
    if got788 != G4_EXPECTED_POP:
        raise SystemExit('788 subset does not reproduce 213b\'s frozen counts:\n got %s\nwant %s'
                         % (json.dumps(got788, sort_keys=True), json.dumps(G4_EXPECTED_POP, sort_keys=True)))
    if g4.population_digest(rows788) != G4_POPULATION_DIGEST:
        raise SystemExit('788 subset digest does not reproduce 213b\'s')
    # the 826: every pooled attempt with a non-empty capture (incl. single-capture theorems)
    rows, empty = [], []
    for bank in BANKS:
        pool = collections.defaultdict(list)
        for r in sample:
            if r['bank'] == bank and r['pool']:
                pool[r['theorem']].append(r['sample'])
        for name, samples in sorted(pool.items()):
            for s in sorted(samples):
                if e.diag_text(diags[bank].get((name, s))):
                    rows.append(dict(bank=bank, theorem=name, sample=s))
                else:
                    empty.append(dict(bank=bank, theorem=name, sample=s,
                                      kind=(diags[bank].get((name, s)) or {}).get('kind')))
    per_bank = {b: dict(attempts=sum(1 for r in rows if r['bank'] == b),
                        theorems=len({r['theorem'] for r in rows if r['bank'] == b}))
                for b in BANKS}
    got = dict(attempts=len(rows), theorems=len({(r['bank'], r['theorem']) for r in rows}),
               minif2f_attempts=per_bank['goedel-minif2f']['attempts'],
               minif2f_theorems=per_bank['goedel-minif2f']['theorems'],
               proofnet_attempts=per_bank['goedel-proofnet']['attempts'],
               proofnet_theorems=per_bank['goedel-proofnet']['theorems'],
               empty_capture=len(empty))
    if got != EXPECTED_POP:
        raise SystemExit('population does not match the frozen counts:\n got %s\nwant %s'
                         % (json.dumps(got, sort_keys=True), json.dumps(EXPECTED_POP, sort_keys=True)))
    digest = g4.population_digest(rows)
    # per-attempt code hashes: reconstruct round 0's shown code and check it against the capture's
    theos = {b: r1.bank_theorems(b)[1] for b in BANKS}
    with_code = []
    for r in rows:
        code = original_code(r['bank'], r['theorem'], r['sample'], theos[r['bank']])
        h = sha(code)
        cap = diags[r['bank']][(r['theorem'], r['sample'])]['code_sha256']
        if h != cap:
            raise SystemExit('reconstructed code does not match the captured hash for %s/%s/%d'
                             % (r['bank'], r['theorem'], r['sample']))
        with_code.append(dict(r, code_sha256=h))
    # Foreign draw
    matching = {}
    for bank in BANKS:
        draws = draw_foreign(rows, diags, bank)
        for r in draws:
            write_line(work / ('foreign-%s.jsonl' % bank), r)
        same = sum(1 for r in draws if r['class_match'])
        matching[bank] = dict(rows=len(draws), same_class=same, fallback=len(draws) - same,
                              sha256=sha256_file(work / ('foreign-%s.jsonl' % bank)))
    units = bank_units()
    for bank in BANKS:
        units[bank]['sha256_gen_dir'] = sha256_dir(Path(r1.BANKS[bank]['run']) / 'gen' / r1.SPLIT)
    pilot = sorted(rows, key=lambda r: seed_of('rloop-pilot', r['bank'], r['theorem'], r['sample']))[:PILOT_N]
    doc = dict(analysis='319-rloop',
               design='proof-visible repair loop: does the failed check text change the next whole proof',
               created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               population=with_code, digest=digest,
               counts=dict(total=got, per_bank=per_bank),
               subset788=dict(attempts=len(rows788), digest=G4_POPULATION_DIGEST,
                              counts=got788),
               exclusions=dict(attempts=empty, note='the 7 empty-capture attempts; 38 '
                                                   'single-capture attempts stay in the 826'),
               matching=matching, units=units,
               pilot=[dict(bank=r['bank'], theorem=r['theorem'], sample=r['sample']) for r in pilot])
    population_path(work).write_text(json.dumps(doc, indent=1) + '\n')
    (RECORD / 'population.json').write_text(json.dumps(doc, indent=1) + '\n')
    print(json.dumps(dict(digest=digest, counts=got, matching=matching, units=units,
                          pilot_banks=collections.Counter(r['bank'] for r in pilot)), indent=1))


def freeze(args):
    """Write the frozen hashes (record copy, plus the work copy every later phase checks).

    `--out` writes a reduced cell's freeze beside the record's full-design freeze.json; the
    work folder always keeps its own freeze.json, which is what `check_freeze` reads.
    """
    work = Path(args.work)
    out = Path(args.out) if args.out else RECORD / 'freeze.json'
    doc = json.loads(population_path(work).read_text())
    frozen = dict(created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                  analysis='319-rloop', arms=list(ARMS), rounds=ROUNDS,
                  lambda_=LAMBDA, budget_units=BUDGET_UNITS,
                  module=sha256_file(Path(__file__).resolve()),
                  plan=sha256_file(RECORD / 'PLAN.md'),
                  inputs=freeze_inputs(),
                  work_inputs={name: sha256_file(work / name) for name in
                               ('sample.jsonl', 'diag-goedel-minif2f.jsonl',
                                'diag-goedel-proofnet.jsonl', 'sibling-goedel-minif2f.jsonl',
                                'sibling-goedel-proofnet.jsonl', 'foreign-goedel-minif2f.jsonl',
                                'foreign-goedel-proofnet.jsonl', 'population.json')},
                  sample_sha256=sha256_file(work / 'sample.jsonl'),
                  population=dict(attempts=len(doc['population']), digest=doc['digest'],
                                  counts=doc['counts']['total'],
                                  subset788=doc['subset788']),
                  matching=doc['matching'], units=doc['units'],
                  pilot='100 seeded attempts, pilot-* files, outside the primary',
                  expected_round1_blocks=4918, expected_max_blocks=14754,
                  seeds=dict(generation='rloop/<bank>/<theorem>/<sample>/<arm>/<round>',
                             order='rloop-order/<bank>/<theorem>',
                             pilot='rloop-pilot/<bank>/<theorem>/<sample>',
                             foreign='rloop-foreign/<bank>/<theorem>/<sample>/<src>',
                             bootstrap='rloop-boot/<label>',
                             mde='rloop-mde/<a>/<b>'),
                  commands=['python3 -m leansignal.studies.rloop prepare --work <work>',
                            'python3 -m leansignal.studies.rloop populate --work <work>',
                            'python3 -m leansignal.studies.rloop freeze --work <work>',
                            'python3 -m leansignal.studies.rloop generate --work <work> --round 0 --pilot',
                            'python3 -m leansignal.harness.submit ... --module leansignal.studies.rloop -- generate --work <work> --round <r> --banks <bank>',
                            'python3 -m leansignal.studies.rloop verify --work <work> --project <cache> --workers 6 --follow',
                            'python3 -m leansignal.studies.rloop analyse --work <work> --out <record>/analysis.json'],
                  compute=dict(gpu_hours_cap=30, lean_cpu_hours_cap=45, lean_workers=6))
    text = json.dumps(frozen, indent=1) + '\n'
    out.write_text(text)
    (work / 'freeze.json').write_text(text)
    print(str(out), 'written; commit it before generation')


def check_frozen(args):
    """Re-hash the work folder's own freeze: the module and every frozen input."""
    work = Path(args.work)
    check_freeze(work, 'check-freeze')
    check_frozen_code(work)
    print('check-freeze: module and frozen inputs match')


# --- generation ---------------------------------------------------------------------------------

def row_file(work, prefix, bank, pilot):
    return work / ('%s%s-%s.jsonl' % ('pilot-' if pilot else '', prefix, bank))


def gen_done(work, bank, pilot):
    return {(r['arm'], r['theorem'], r['sample'], r['round']): r
            for r in read_jsonl(row_file(work, 'gen', bank, pilot))}


def load_verify(work, bank, pilot):
    return {(r['arm'], r['theorem'], r['sample'], r['round']): r
            for r in read_jsonl(row_file(work, 'verify', bank, pilot))}


def load_codes(work, bank):
    return {(r['arm'], r['theorem'], r['sample'], r['round']): r['code']
            for r in read_jsonl(work / ('code-%s.jsonl' % bank))}


def attempt_order(rows, bank):
    """The bank's attempts in the frozen round order: `rloop-order` seed, then sample."""
    return sorted(((r['theorem'], r['sample']) for r in rows),
                  key=lambda a: (seed_of('rloop-order', bank, a[0]), a[1]))


def shard_attempts(rows, bank, shard):
    """The bank's attempts this shard runs: frozen order, index mod n == k (None: all)."""
    order = attempt_order(rows, bank)
    if shard is None:
        return order
    k, n = shard
    return [attempt for i, attempt in enumerate(order) if i % n == k]


def round_cells(rows, bank, arms, subset788, shard=None):
    """Round-0 cells [(theorem, sample, arm)] for these arms and this attempt shard, in the
    frozen round order. Sibling runs only where a same-theorem sibling capture exists (the 788)."""
    cells = [(theorem, sample, arm)
             for theorem, sample in shard_attempts(rows, bank, shard)
             for arm in arms
             if arm not in SIBLING_SUBSET_ONLY or (theorem, sample) in subset788]
    return sorted(cells, key=lambda c: (seed_of('rloop-order', bank, c[0]), c[1],
                                        ARMS.index(c[2])))


def scheduled_cells(work, bank, round_no, pilot=False, arms=ARMS, shard=None):
    """[(theorem, sample, arm)] to run this round, for these arms and this attempt shard.
    Round 0: every selected arm/population cell (pilot: the 100 pilot attempts). Round r > 0:
    cells whose previous round verified without passing and with a checkable block
    (no-code/truncated cells terminate)."""
    pop = load_population(work)
    rows = [r for r in pop if r['bank'] == bank]
    if round_no == 0 and pilot:
        pilot_keys = {(r['bank'], r['theorem'], r['sample'])
                      for r in json.loads(population_path(work).read_text())['pilot']}
        rows = [r for r in rows if (bank, r['theorem'], r['sample']) in pilot_keys]
    if round_no == 0:
        # The 788 subset is exactly the sibling files' keys (populate verified the digest).
        subset788 = {(r['theorem'], r['sample']) for r in read_jsonl(work / ('sibling-%s.jsonl' % bank))}
        return round_cells(rows, bank, arms, subset788, shard)
    ver = load_verify(work, bank, pilot)
    cells = []
    for (theorem, sample, arm) in scheduled_cells(work, bank, 0, pilot, arms, shard):
        prev = ver.get((arm, theorem, sample, round_no - 1))
        if prev is None or prev.get('passed') is True:
            continue
        if str(prev.get('kind')) in NO_CODE_KINDS:
            continue
        cells.append((theorem, sample, arm))
    return cells


def shown_context(work, bank, theorem, sample, arm, round_no, diags, sibs, frgs,
                  codes=None, ver=None, gens=None):
    """(shown_code, shown_text, own_text). Round 0: the original attempt. Round r > 0: the
    previous round's extracted full_code and diagnostic (verify rows). `own_text` is the text the
    Own arm shows at this cell, so the Filler arm can be matched to it. Cue shows nothing.
    Sibling/Foreign text is frozen at round 0 at every round. If a code row is missing (a verify
    interrupted mid-batch), the code is reconstructed from the previous round's generated text."""
    if arm == 'Cue':
        return None, '', ''
    if round_no == 0:
        code = original_code(bank, theorem, sample)
        own_diag = e.diag_text(diags[bank].get((theorem, sample)))
        if arm == 'Own':
            return code, own_diag, own_diag
        if arm == 'Sibling':
            return code, (sibs[bank].get((theorem, sample)) or {}).get('wrong_diagnostic', ''), own_diag
        if arm == 'Foreign':
            return code, (frgs[bank].get((theorem, sample)) or {}).get('wrong_diagnostic', ''), own_diag
        return code, '', own_diag
    if codes is None:
        codes = load_codes(work, bank)
    if ver is None:
        ver = load_verify(work, bank, False)
    code = codes.get((arm, theorem, sample, round_no - 1))
    prev = ver.get((arm, theorem, sample, round_no - 1)) or {}
    prev_diag = prev.get('diagnostic') or ''
    if code is None:
        if gens is None:
            gens = gen_done(work, bank, False)
        grow = gens.get((arm, theorem, sample, round_no - 1))
        if grow is not None:
            _, th = r1.bank_theorems(bank)
            code, _why = full_code(th[theorem]['lean4_code'], grow['text'])
    if arm == 'Own':
        return code, prev_diag, prev_diag
    if arm == 'Sibling':
        return code, (sibs[bank].get((theorem, sample)) or {}).get('wrong_diagnostic', ''), prev_diag
    if arm == 'Foreign':
        return code, (frgs[bank].get((theorem, sample)) or {}).get('wrong_diagnostic', ''), prev_diag
    return code, '', prev_diag


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    check_freeze(work, 'generate')
    check_frozen_code(work)
    if args.round < 0 or args.round >= ROUNDS:
        raise SystemExit('round must be 0..%d' % (ROUNDS - 1))
    if args.pilot and args.round != 0:
        raise SystemExit('the pilot is round 0 only (outside the primary); use --round 0 --pilot')
    arms = arms_of(args)
    shard = args.shard
    max_num_seqs = (args.max_num_seqs if args.max_num_seqs is not None
                    else r1.MODELS['goedel']['max_num_seqs'])
    banks = args.banks or BANKS
    protos = {b: json.loads((Path(r1.BANKS[b]['run']) / 'protocol.json').read_text()) for b in banks}
    gens_proto = {b: p['generation'] for b, p in protos.items()}
    max_len = {g['max_model_len'] for g in gens_proto.values()}
    assert len(max_len) == 1 and all(g['temperature'] == 1.0 and g['top_p'] == 0.95
                                     for g in gens_proto.values())
    max_len = max_len.pop()
    diags = {b: e.diag_of(work, b) for b in banks}
    sibs = {b: siblings_of(work, b) for b in banks}
    frgs = {b: foreigns_of(work, b) for b in banks}
    codes = {b: (load_codes(work, b) if args.round > 0 else {}) for b in banks}
    vers = {b: (load_verify(work, b, False) if args.round > 0 else {}) for b in banks}
    gens = {b: (gen_done(work, b, False) if args.round > 0 else {}) for b in banks}
    todo = []
    for b in banks:
        done = gen_done(work, b, args.pilot)
        for (theorem, sample, arm) in scheduled_cells(work, b, args.round, args.pilot, arms, shard):
            if (arm, theorem, sample, args.round) in done:
                continue
            todo.append((b, theorem, sample, arm))
    print('pending %d blocks (round %d%s, arms %s%s)'
          % (len(todo), args.round, ', pilot' if args.pilot else '', ','.join(arms),
             '' if shard is None else ', shard %d/%d' % shard), flush=True)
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
    source_tokens = None

    def prompt_ids(bank, name):
        if (bank, name) not in prompt_cache:
            run, th = r1.bank_theorems(bank)
            prompt_cache[(bank, name)] = tok.apply_chat_template(
                [{'role': 'user', 'content': th[name]['prompt']}], tokenize=True,
                add_generation_prompt=True)
        return prompt_cache[(bank, name)]

    def refill():
        nonlocal source_tokens
        while todo and len(meta) < args.window:
            bank, name, s, arm = todo.pop(0)
            shown_code, shown_text, own_text = shown_context(
                work, bank, name, s, arm, args.round, diags, sibs, frgs,
                codes.get(bank), vers.get(bank), gens.get(bank))
            if arm != 'Cue' and shown_code is None:
                raise SystemExit('no shown code for %s/%s/%d/%s round %d'
                                 % (bank, name, s, arm, args.round))
            pids = prompt_ids(bank, name)
            if arm == 'Filler' and source_tokens is None:
                source_tokens = tok.encode(filler_source(), add_special_tokens=False)
            text, filler_delta = cell_text(arm, shown_code, shown_text, own_text, tok,
                                           source_tokens)
            add = tok.encode(text, add_special_tokens=False)
            ids = list(pids) + list(add)
            if len(ids) >= max_len:
                write_line(row_file(work, 'gen', bank, args.pilot), dict(
                    bank=bank, theorem=name, sample=s, arm=arm, round=args.round,
                    input_tokens=len(ids), output_tokens=0, finish_reason='prompt_too_long',
                    text='', shown_code=shown_code or '',
                    shown_sha256=sha(shown_code) if shown_code else '',
                    shown_text_sha256=sha(shown_text) if shown_text else '',
                    filler_token_delta=filler_delta,
                    seed=seed_of('rloop', bank, name, s, arm, args.round),
                    wall_seconds_since_enqueue=0.0))
                stats['finished'] += 1
                stats['prompt_too_long'] += 1
                continue
            mx = max_len - len(ids)
            rid = '%s|%s|%d|%d|%s|%d' % (bank, name, s, args.round, arm, time.time_ns())
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                            seed=seed_of('rloop', bank, name, s, arm, args.round)))
            meta[rid] = (bank, name, s, arm, len(ids), shown_code or '', shown_text,
                         filler_delta, mx, time.time())
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            (bank, name, s, arm, n_in, shown_code, shown_text, filler_delta, mx,
             t0) = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(row_file(work, 'gen', bank, args.pilot), dict(
                bank=bank, theorem=name, sample=s, arm=arm, round=args.round,
                input_tokens=n_in, output_tokens=len(c.token_ids),
                finish_reason=c.finish_reason, text=c.text,
                shown_code=shown_code,
                shown_sha256=sha(shown_code) if shown_code else '',
                shown_text_sha256=sha(shown_text) if shown_text else '',
                filler_token_delta=filler_delta,
                seed=seed_of('rloop', bank, name, s, arm, args.round),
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
               max_num_seqs=max_num_seqs, max_model_len=max_len, banks=banks,
               arms=list(arms), shard=shard, round=args.round, pilot=bool(args.pilot),
               pending_at_start=pending_at_start, unfinished_at_stop=len(meta),
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-goedel-%d.json' % time.time_ns())).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


# --- verification ---------------------------------------------------------------------------------

def verify_pending(work, bank, pilot):
    """[(key, code_or_None, reason)] for generated blocks without a verify row."""
    th = r1.bank_theorems(bank)[1]
    vdone = {(r['arm'], r['theorem'], r['sample'], r['round'])
             for r in read_jsonl(row_file(work, 'verify', bank, pilot))}
    out = []
    for key, row in gen_done(work, bank, pilot).items():
        arm, name, s, rnd = key
        if key in vdone:
            continue
        if row['finish_reason'] != 'stop':
            out.append((key, None, 'prompt_too_long' if row['finish_reason'] == 'prompt_too_long'
                        else 'truncated'))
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
    arms = arms_of(args)
    shard = args.shard
    rounds = round_window(args.rounds)
    names = {b: r1.bank_theorems(b)[1] for b in banks}
    order = {}
    for b in banks:
        for rnd in range(rounds):
            for (t, s, a) in scheduled_cells(work, b, rnd, args.pilot, arms, shard):
                order[(b, a, t, s, rnd)] = len(order)
    # dedup by code hash across the whole run: (kind, passed, diagnostic, class)
    cache = {}
    for b in banks:
        for row in read_jsonl(row_file(work, 'verify', b, args.pilot)):
            if row.get('code_sha256') and row['code_sha256'] not in cache:
                cache[row['code_sha256']] = dict(kind=row['kind'], passed=row.get('passed') is True,
                                                 diagnostic=row.get('diagnostic') or '',
                                                 diagnostic_class=row.get('diagnostic_class') or '')
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        while True:
            jobs = []
            for b in banks:
                for key, code, why in verify_pending(work, b, args.pilot):
                    jobs.append((order.get((b,) + key, 1 << 30), b, key, code, why))
            jobs.sort()
            if not jobs:
                if not args.follow or (work / 'verify-stop').exists() or all_generated(
                        work, banks, args.pilot, arms, shard, rounds):
                    break
                time.sleep(args.poll)
                continue
            fresh, waiting = [], collections.defaultdict(list)
            for _, b, key, code, why in jobs:
                row = dict(arm=key[0], theorem=key[1], sample=key[2], round=key[3])
                if code is None:
                    write_line(row_file(work, 'verify', b, args.pilot),
                               dict(row, kind=why, passed=False, code_sha256='',
                                    diagnostic='', diagnostic_class=why))
                    continue
                h = sha(code)
                if h in cache:
                    c = cache[h]
                    write_line(row_file(work, 'verify', b, args.pilot),
                               dict({k: v for k, v in row.items() if k != 'code'}, code_sha256=h, kind=c['kind'], passed=c['passed'],
                                    diagnostic=c['diagnostic'],
                                    diagnostic_class=c['diagnostic_class'], cached='rloop'))
                    if not args.pilot:
                        write_line(work / ('code-%s.jsonl' % b), dict(row, code=code))
                    continue
                if (b, h) not in waiting:
                    fresh.append((b, h, code, key[1]))
                waiting[(b, h)].append(dict(row, code=code))
            print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs), time.monotonic() - t0),
                  flush=True)
            for i, ((b, h, _, name), res) in enumerate(zip(
                    fresh, pool.map(e._compile, [(c, names[b][n].get('theorem', n)) for b, _, c, n in fresh],
                                    chunksize=1)), 1):
                diag = e.truncate_diag(e.normalise_diag(res['messages'])) if res['kind'] == 'lean_error' else ''
                cls = e.error_class(diag) if diag else res['kind']
                cache[h] = dict(kind=res['kind'], passed=res['passed'], diagnostic=diag,
                                diagnostic_class=cls)
                for j, row in enumerate(waiting.pop((b, h))):
                    extra = dict(res, compiled=True, policy=e.POLICY) if j == 0 else dict(
                        kind=res['kind'], passed=res['passed'], cached='rloop')
                    write_line(row_file(work, 'verify', b, args.pilot),
                               dict({k: v for k, v in row.items() if k != 'code'}, code_sha256=h, diagnostic=diag, diagnostic_class=cls, **extra))
                    if not args.pilot:
                        write_line(work / ('code-%s.jsonl' % b), dict(
                            arm=row['arm'], theorem=row['theorem'], sample=row['sample'],
                            round=row['round'], code=row['code']))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            if not args.follow:
                break


def all_generated(work, banks, pilot=False, arms=ARMS, shard=None, rounds=ROUNDS):
    for b in banks:
        for rnd in range(rounds):
            want = len(scheduled_cells(work, b, rnd, pilot, arms, shard))
            got = sum(1 for k in gen_done(work, b, pilot) if k[3] == rnd)
            if got < want:
                return False
    return True


# --- analysis -------------------------------------------------------------------------------------

def tokens_of(text):
    return set(str(text).split())


def jaccard(a, b):
    A, B = tokens_of(a), tokens_of(b)
    if not A and not B:
        return 1.0
    if not A or not B:
        return 0.0
    return len(A & B) / len(A | B)


def boot_reps_attempts(rows, a, b, banks, label, level=97.5):
    """Paired per-attempt binary difference (a - b) in pp, theorem-clustered stratified bootstrap.
    Generic version for the per-attempt outcomes. Returns (point, reps)."""
    import numpy as np
    groups = collections.defaultdict(list)
    by_bank = {bank: [] for bank in banks}
    for x in rows:
        if x['bank'] in banks:
            groups[(x['bank'], x['theorem'])].append(int(x[a]) - int(x[b]))
    for (bank, _), ds in groups.items():
        by_bank[bank].append(ds)
    if any(not v for v in by_bank.values()):
        return None, None
    total = sum(len(ds) for ds in groups.values())
    point = 100.0 * sum(sum(ds) for ds in groups.values()) / total
    rng = np.random.default_rng(seed_of('rloop-boot', label))
    num = np.zeros(BOOT)
    den = np.zeros(BOOT)
    for bank in banks:
        clusters = by_bank[bank]
        counts = np.array([len(c) for c in clusters])
        sums = np.array([sum(c) for c in clusters], dtype=float)
        idx = rng.integers(0, len(clusters), size=(BOOT, len(clusters)))
        num += sums[idx].sum(axis=1)
        den += counts[idx].sum(axis=1)
    return point, 100.0 * num / den


def interval(point, reps, level=95.0):
    import numpy as np
    lo_pct, hi_pct = (100 - level) / 2, 100 - (100 - level) / 2
    lo, hi = np.percentile(reps, [lo_pct, hi_pct])
    return dict(point_pp=float(point), lo_pp=float(lo), hi_pp=float(hi), level=level)


def verdict(iv, bar=1.0):
    if iv['lo_pp'] > 0 and iv['point_pp'] >= bar:
        return 'HELPS'
    if iv['hi_pp'] < 0 and iv['point_pp'] <= -bar:
        return 'HURTS'
    return 'NO DETECTABLE EFFECT'


def budget_solved(cell_rounds, lam, unit):
    """Solved within budget: cumulative (g + lam*p) <= budget at the passing round. cell_rounds is
    [(passed, g, p)] in round order."""
    total = 0.0
    budget = BUDGET_UNITS * unit
    for passed, g, p in cell_rounds:
        total += g + lam * p
        if total > budget * (1 + 1e-9):
            return False
        if passed:
            return True
    return False


def goal_state_class(diag_text):
    if not diag_text:
        return 'none'
    first = e.error_class(diag_text)
    has_goal = 'unsolved goals' in diag_text
    if first == GOAL_CLASS:
        return 'goal_state'
    if has_goal:
        return 'both'
    return 'error_only'


def load_cells(work, bank, pilot):
    gens = gen_done(work, bank, pilot)
    vers = load_verify(work, bank, pilot)
    cells = collections.defaultdict(dict)
    for (arm, name, s, rnd), row in gens.items():
        cells[(name, s, arm)][rnd] = (row, None)
    for (arm, name, s, rnd), row in vers.items():
        gen, _ = cells[(name, s, arm)].get(rnd, (None, None))
        cells[(name, s, arm)][rnd] = (gen, row)
    return gens, vers, cells


def cell_trajectory(cells, key, rounds=ROUNDS):
    traj = []
    for rnd in range(rounds):
        gen, ver = cells.get(key, {}).get(rnd, (None, None))
        if gen is None and ver is None:
            break
        traj.append((ver.get('passed') is True if ver else False,
                     gen.get('output_tokens', 0) if gen else 0,
                     gen.get('input_tokens', 0) if gen else 0,
                     (ver or {}).get('kind', 'missing')))
    return traj


def analyse(args):
    work = Path(args.work)
    check_freeze(work, 'analyse')
    check_frozen_code(work)
    doc = json.loads(population_path(work).read_text())
    population = doc['population']
    units = {b: doc['units'][b]['mean_output_tokens'] for b in BANKS}
    if args.pilot:
        return pilot_report(work, doc)
    rounds = round_window(args.rounds)
    arms = arms_of(args)
    if 'Own' not in arms or 'Proof' not in arms:
        raise SystemExit('the Own - Proof reading needs both arms in --arms')
    # coverage: every scheduled cell of the first N rounds generated and verified
    missing_gen, missing_ver = [], []
    scheduled_total, generated_total = 0, 0
    cells_all = {}
    gens_all, vers_all = {}, {}
    for bank in BANKS:
        gens, vers, cells = load_cells(work, bank, False)
        gens = {key: row for key, row in gens.items() if key[0] in arms}
        gens_all[bank], vers_all[bank], cells_all[bank] = gens, vers, cells
        for rnd in range(rounds):
            want = scheduled_cells(work, bank, rnd, False, arms)
            got = {(t, s, a) for (a, t, s, r) in gens if r == rnd}
            scheduled_total += len(want)
            generated_total += sum(1 for cell in want if cell in got)
            for cell in want:
                if cell not in got:
                    missing_gen.append([bank, list(cell)])
            for (arm, t, s, r) in gens:
                if r == rnd and (arm, t, s, r) not in vers:
                    missing_ver.append([bank, [arm, t, s, r]])
    coverage = dict(rounds=rounds, arms=list(arms), scheduled_blocks=scheduled_total,
                    generated_blocks=generated_total, missing_generate=len(missing_gen),
                    missing_generate_rows=missing_gen[:50], missing_verify=len(missing_ver),
                    missing_verify_rows=missing_ver[:50])
    base = dict(analysis='319-rloop', date=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                population=dict(attempts=len(population), digest=doc['digest'],
                                counts=doc['counts']['total'], units=units),
                coverage=coverage)
    if missing_gen or missing_ver:
        base.update(status='INCOMPLETE', verdict='INCOMPLETE')
        Path(args.out).write_text(json.dumps(base, indent=1, default=float) + '\n')
        print(json.dumps(dict(status='INCOMPLETE', coverage=coverage), indent=1, default=float))
        return
    # per-cell outcomes
    diags = {b: e.diag_of(work, b) for b in BANKS}
    sibs = {b: siblings_of(work, b) for b in BANKS}
    frgs = {b: foreigns_of(work, b) for b in BANKS}
    subset788 = {b: set(siblings_of(work, b).keys()) for b in BANKS}
    attempt_rows = []
    for r in population:
        bank, name, s = r['bank'], r['theorem'], r['sample']
        row = dict(bank=bank, theorem=name, sample=s, in788=(name, s) in subset788[bank],
                   goal_class=goal_state_class(e.diag_text(diags[bank].get((name, s)))))
        for arm in arms:
            traj = cell_trajectory(cells_all[bank], (name, s, arm), rounds)
            if not traj:
                row[arm] = None
                row[arm + '_sol3'] = False
                row[arm + '_solb'] = False
                row[arm + '_nrounds'] = 0
                continue
            unit = units[bank]
            row[arm] = True if any(p for (p, _, _, _) in traj) else False
            row[arm + '_sol3'] = row[arm]
            row[arm + '_solb'] = budget_solved([(p, g, p_) for (p, g, p_, _) in traj], LAMBDA, unit)
            row[arm + '_nrounds'] = len(traj)
            row[arm + '_rounds'] = [(p, g, p_, k) for (p, g, p_, k) in traj]
        attempt_rows.append(row)
    # siblings/foreigns Jaccard + length descriptives (frozen texts)
    jacc = collections.defaultdict(list)
    for bank in BANKS:
        for (name, s), srow in sibs[bank].items():
            own = e.diag_text(diags[bank][(name, s)])
            jacc['sibling'].append(jaccard(own, srow.get('wrong_diagnostic', '')))
        for (name, s), frow in frgs[bank].items():
            own = e.diag_text(diags[bank][(name, s)])
            jacc['foreign'].append(jaccard(own, frow.get('wrong_diagnostic', '')))
    # co-primaries: Own vs Proof, 826 attempts, 97.5% intervals
    coprim = {}
    for label, fields in (('A_token_charged', 'solb'), ('B_mechanism', 'sol3')):
        rows = [dict(r, Own=r['Own_' + fields], Proof=r['Proof_' + fields]) for r in attempt_rows]
        point, reps = boot_reps_attempts(rows, 'Own', 'Proof', BANKS, label)
        iv = interval(point, reps, 97.5)
        iv.update(attempts=len(rows), theorems=len({(r['bank'], r['theorem']) for r in rows}))
        coprim[label] = dict(interval=iv, verdict=verdict(iv))
        mde = g4.null_mde(rows, 'Own', 'Proof')
        coprim[label]['mde_signflip'] = dict(mde80_pp=mde['mde80_pp'], null_sd_pp=mde['null_sd_pp'],
                                             method=mde['method'])
        disc = sum(1 for r in rows if r['Own'] != r['Proof']) / len(rows)
        q = disc / 2
        coprim[label]['discordance'] = dict(q=q, closed_form_mde80_pp=float(2.802 * 100 * (2 * q / len(rows)) ** 0.5))
    # goal-state scoping at 95%
    goal_sens = {}
    for cls in ('error_only', 'goal_state', 'both'):
        rows = [dict(r, Own=r['Own_sol3'], Proof=r['Proof_sol3']) for r in attempt_rows
                if r['goal_class'] == cls]
        if rows:
            point, reps = boot_reps_attempts(rows, 'Own', 'Proof', BANKS, 'goal|' + cls)
            if point is not None:
                goal_sens[cls] = dict(interval=interval(point, reps, 95.0), attempts=len(rows))
    # secondaries at 95%: per-round pass rates and paired contrasts
    round_rates, contrasts = {}, {}

    for rnd in range(rounds):
        rates = {}
        for arm in arms:
            vals = []
            for row in attempt_rows:
                if arm in SIBLING_SUBSET_ONLY and not row['in788']:
                    continue
                traj = row.get(arm + '_rounds') or []
                if len(traj) > rnd:
                    vals.append(bool(traj[rnd][0]))
            if vals:
                rates[arm] = dict(n=len(vals), pass_rate=round(sum(vals) / len(vals), 6))
        round_rates['round_' + str(rnd)] = rates
    pairs = [('Own_sol3', 'Cue_sol3'), ('Own_sol3', 'Filler_sol3'), ('Own_sol3', 'Foreign_sol3'),
             ('Sibling_sol3', 'Foreign_sol3'), ('Own_sol3', 'Proof_sol3')]
    pairs = [(a, b) for (a, b) in pairs
             if a.replace('_sol3', '') in arms and b.replace('_sol3', '') in arms]
    for a, b in pairs:
        ra, rb = a.replace('_sol3', ''), b.replace('_sol3', '')
        rows = []
        for r in attempt_rows:
            if a == 'Sibling_sol3' and not r['in788']:
                continue
            if b == 'Sibling_sol3' and not r['in788']:
                continue
            rows.append(dict(r, A=r[a], B=r[b]))
        if rows:
            point, reps = boot_reps_attempts(rows, 'A', 'B', BANKS, '%s-%s|goedel' % (ra, rb))
            if point is not None:
                contrasts['%s-%s|goedel' % (ra, rb)] = dict(
                    interval=interval(point, reps, 95.0), attempts=len(rows),
                    theorems=len({(r['bank'], r['theorem']) for r in rows}))
    if 'Own' in arms and 'Sibling' in arms:
        rows788 = [dict(r, A=r['Own_sol3'], B=r['Sibling_sol3']) for r in attempt_rows if r['in788']]
        if rows788:
            point, reps = boot_reps_attempts(rows788, 'A', 'B', BANKS, 'Own-Sibling|788')
            contrasts['Own-Sibling|788'] = dict(interval=interval(point, reps, 95.0),
                                                attempts=len(rows788),
                                                theorems=len({(r['bank'], r['theorem']) for r in rows788}))
    # per-block format descriptives: truncation/no-code/near-copy/exact-copy/plan-share/class-match
    fmt = collections.defaultdict(collections.Counter)
    th_all = {b: r1.bank_theorems(b)[1] for b in BANKS}
    from leansignal.studies.reformalise import similarity as simfn
    for bank in BANKS:
        for key, grow in gens_all[bank].items():
            arm, name, s, rnd = key
            v = vers_all[bank].get(key) or {}
            kind = v.get('kind', 'missing')
            fmt[arm]['blocks'] += 1
            if kind in NO_CODE_KINDS:
                fmt[arm]['no_checkable'] += 1
            if grow.get('finish_reason') != 'stop':
                fmt[arm]['truncated_gen'] += 1
            if v.get('code_sha256'):
                fmt[arm]['compiled'] += 1
            shown = grow.get('shown_code') or ''
            text = grow.get('text') or ''
            if shown and text:
                code, _why = full_code(th_all[bank][name]['lean4_code'], text)
                if code is not None:
                    if code == shown:
                        fmt[arm]['exact_copy'] += 1
                    if simfn(shown, code) >= NEAR_COPY:
                        fmt[arm]['near_copy'] += 1
                    sel = text.rfind('```lean4')
                    if sel > 0:
                        fmt[arm]['plan_chars'] += sel
                        fmt[arm]['total_chars'] += len(text)
    fmt_out = {}
    for arm, c in fmt.items():
        n = c['blocks']
        fmt_out[arm] = dict(blocks=n,
                            no_checkable_rate=round(c['no_checkable'] / n, 6) if n else 0.0,
                            truncated_rate=round(c['truncated_gen'] / n, 6) if n else 0.0,
                            near_copy_rate=round(c['near_copy'] / (n or 1), 6),
                            exact_copy_rate=round(c['exact_copy'] / (n or 1), 6),
                            plan_share_chars=round(c['plan_chars'] / c['total_chars'], 6)
                            if c['total_chars'] else 0.0)
    # realised prompt tokens: the Filler's length control is only valid if its prompt is matched
    # to the Own arm's, so the realised Own-Filler input-token difference is reported beside it
    tok_by_arm = collections.defaultdict(list)
    for bank in BANKS:
        for key, grow in gens_all[bank].items():
            tok_by_arm[key[0]].append(grow.get('input_tokens', 0))
    token_match = dict(by_arm={arm: dict(cells=len(v), mean_input_tokens=round(sum(v) / len(v), 2))
                               for arm, v in tok_by_arm.items() if v})
    deltas, exact = [], 0
    for bank in BANKS:
        for (arm, name, s, rnd), grow in gens_all[bank].items():
            if arm != 'Filler' or rnd != 0:
                continue
            own = gens_all[bank].get(('Own', name, s, 0))
            if own is not None:
                d = grow.get('input_tokens', 0) - own.get('input_tokens', 0)
                deltas.append(d)
                exact += abs(d) == 0
    if deltas:
        token_match['own_minus_filler_round0'] = dict(
            cells=len(deltas), exact=exact,
            mean_input_tokens=round(sum(deltas) / len(deltas), 2),
            max_abs=int(max(abs(d) for d in deltas)))
    # Pre-declared scope rule for the content claim (PLAN.md, paper decision): the token-matched
    # Filler is the length control, so no "the Lean diagnostic's content" sentence is written
    # unless Own - Filler is positive at 95%; otherwise the sentence names the bundle.
    f_iv = (contrasts.get('Own-Filler|goedel') or {}).get('interval') or {}
    if f_iv.get('point_pp', 0) >= 1.0 and f_iv.get('lo_pp', 0) > 0:
        content_scope = 'content_licensed'
    elif f_iv.get('point_pp', 0) <= -1.0 and f_iv.get('hi_pp', 0) < 0:
        content_scope = 'content_harmful'
    else:
        content_scope = 'bundle_only'
    out = dict(base, status='COMPLETE',
               coprimaries=coprim, goal_state_sensitivity=goal_sens,
               round_pass_rates=round_rates, contrasts_95=contrasts,
               format_descriptives=fmt_out, token_match=token_match,
               content_scope=content_scope,
               jaccard={k: dict(n=len(v), mean=round(sum(v) / len(v), 6) if v else 0.0)
                        for k, v in jacc.items()},
               matching=doc['matching'],
               lambdas={str(l): 'solve-within-3-units in analysis only for lambda 0.3'
                              for l in [LAMBDA]},
               note=('Co-primaries at 97.5% (two-sided alpha 0.025 each). Scoping rules: '
                     '(1) if a co-primary is positive pooled but its error-only 95% interval '
                     'includes 0 while its goal-state interval excludes 0, the record sentence is '
                     'scoped to goal-state diagnostics (see goal_state_sensitivity); (2) the '
                     'Filler is the token-matched length control, so no "the Lean diagnostic '
                     'content" sentence is written unless the 95% Own-Filler contrast is positive '
                     '(content_scope).'),
               paper=('Record/talk only; no abstract edit (go/no-go 2026-11-26 12:00 SGT, '
                      '237 holds both GPU slots); pre-written sentences in PLAN.md.'))
    Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
    print(json.dumps(dict(status='COMPLETE',
                          coprimaries={k: v['interval']['point_pp'] for k, v in coprim.items()},
                          verdicts={k: v['verdict'] for k, v in coprim.items()}), indent=1))


def pilot_report(work, doc):
    import numpy as np
    rows = []
    gens_all, vers_all = {}, {}
    for bank in BANKS:
        gens, vers, _cells = load_cells(work, bank, True)
        gens_all[bank], vers_all[bank] = gens, vers
    all_gen, all_ver = [], []
    for bank in BANKS:
        all_gen += list(gens_all[bank].values())
        all_ver += list(vers_all[bank].values())
    if not all_gen:
        raise SystemExit('no pilot rows: run generate --pilot first')
    extracted = sum(1 for v in all_ver if str(v.get('kind')) not in NO_CODE_KINDS)
    no_code = sum(1 for v in all_ver if str(v.get('kind')) in NO_CODE_KINDS)
    prompts = [g['input_tokens'] for g in all_gen]
    passes = sum(1 for v in all_ver if v.get('passed') is True)
    cells = collections.defaultdict(dict)
    for bank in BANKS:
        for (arm, name, s, _r), v in vers_all[bank].items():
            cells[(bank, name, s, arm)] = v.get('passed') is True
    own, proof = [], []
    keys = sorted({(b, n, s) for (b, n, s, _a) in cells})
    for (b, n, s) in keys:
        if (b, n, s, 'Own') in cells and (b, n, s, 'Proof') in cells:
            own.append(cells[(b, n, s, 'Own')])
            proof.append(cells[(b, n, s, 'Proof')])
    disc = np.mean([a != b for a, b in zip(own, proof)]) if own else 0.0
    q = float(disc) / 2
    n = len(own) or 1
    mde80 = float(2.802 * 100 * (2 * q / 826) ** 0.5)
    report = dict(analysis='319-rloop', phase='pilot', date=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                  pilot_attempts=len(doc['pilot']), generated_blocks=len(all_gen),
                  verified_rows=len(all_ver),
                  extraction_rate=round(extracted / len(all_gen), 6) if all_gen else 0.0,
                  no_code_blocks=no_code,
                  max_prompt_tokens=max(prompts) if prompts else 0,
                  pilot_pass_rate=round(passes / len(all_ver), 6) if all_ver else 0.0,
                  paired_attempts=n,
                  discordance_q=q,
                  prospective_mde80_pp_at_826=mde80,
                  gates=dict(extraction_at_least_95=len(all_gen) > 0 and extracted / len(all_gen) >= 0.95,
                             prompts_under_context=all(p <= 40960 for p in prompts),
                             postponed_for_low_pass=(passes / len(all_ver) < 0.01 if all_ver else False)),
                  note=('Pilot rows are outside the primary; the ten-row manual read is recorded '
                        'in dev_log.md after the run. Format-gate failure stops the line.'))
    out = RECORD / 'pilot-report.json'
    out.write_text(json.dumps(report, indent=1, default=float) + '\n')
    print(json.dumps(report, indent=1, default=float))


def self_test():
    # prompts: Cue is the bare cue + instruction; Own/Proof differ only by the diagnostic block.
    # All arms end with the plan heading (237's determinacy fix), never at the instruction alone.
    cue = appended_text('Cue', 'ignored', 'ignored')
    assert cue == '\n\n' + CUE + '\n\n' + INSTRUCTION + PLAN_HEAD
    own = appended_text('Own', 'CODE', 'DIAG')
    proof = appended_text('Proof', 'CODE', '')
    assert own == ('\n\n' + CUE + '\n\n' + SHOWN_LABEL + '\n\n```lean4\nCODE\n```\n\n'
                   + DIAG_LABEL + '\n\nDIAG\n\n' + INSTRUCTION + PLAN_HEAD)
    assert proof == ('\n\n' + CUE + '\n\n' + SHOWN_LABEL + '\n\n```lean4\nCODE\n```\n\n'
                     + INSTRUCTION + PLAN_HEAD)
    assert own.replace(DIAG_LABEL + '\n\nDIAG\n\n', '') == proof
    for arm in ARMS:
        text = appended_text(arm, 'CODE', 'TEXT')
        assert text.endswith(PLAN_HEAD) and not text.endswith(INSTRUCTION), arm
        assert text.rstrip('\n').split('\n')[-1] == '### New Proof Plan', arm
    # prompts: the Own arm shows the text of the round being repaired, never the original
    # attempt's capture in round > 0 (the pre-amendment code passed the round-0 capture).
    codes = {('Own', 't', 0, 0): 'PREVCODE'}
    ver = {('Own', 't', 0, 0): dict(passed=False, kind='lean_error', diagnostic='PREVDIAG')}
    assert shown_context(None, 'goedel-minif2f', 't', 0, 'Own', 1, {}, {}, {},
                         codes=codes, ver=ver) == ('PREVCODE', 'PREVDIAG', 'PREVDIAG')
    assert shown_context(None, 'goedel-minif2f', 't', 0, 'Cue', 0, {}, {}, {}) == (None, '', '')
    # filler: token-matched to the appended Own prompt (characters are not the unit), and the
    # Filler body goes under its own label while Sibling/Foreign keep their own shown text.
    class _CharTok:
        def encode(self, text, add_special_tokens=False):
            return list(text)

        def decode(self, ids, skip_special_tokens=True, clean_up_tokenization_spaces=False):
            return ''.join(ids)

    tok = _CharTok()
    src = tok.encode(('The quiet valley lay under a pale morning sky and the river moved '
                      'between smooth grey stones while a heron waited at the edge. '), add_special_tokens=False)
    body, delta = filler_for(tok, 'CODE', 'D' * 80, src)
    own_n = len(tok.encode(appended_text('Own', 'CODE', 'D' * 80), add_special_tokens=False))
    fill_n = len(tok.encode(appended_text('Filler', 'CODE', body), add_special_tokens=False))
    assert fill_n == own_n and delta == 0, (own_n, fill_n, delta)
    fill_text, fill_delta = cell_text('Filler', 'CODE', '', 'D' * 80, tok, src)
    assert FILLER_LABEL + '\n\n' + body in fill_text and fill_delta == 0
    own_text, own_delta = cell_text('Own', 'CODE', 'ROUND-ONE', 'ROUND-ZERO', tok, src)
    assert 'ROUND-ONE' in own_text and 'ROUND-ZERO' not in own_text and own_delta == 0
    sib_text, _ = cell_text('Sibling', 'CODE', 'SIB', 'ROUND-ZERO', tok, src)
    assert 'SIB' in sib_text and 'ROUND-ZERO' not in sib_text
    assert cell_text('Proof', 'CODE', '', 'ROUND-ZERO', tok, src)[0].count(DIAG_LABEL) == 0
    # budget walk: a pass inside the budget solves; a pass beyond it does not
    unit = 1000.0  # budget = 3 * unit = 3000
    assert budget_solved([(True, 500, 500)], 0.3, unit) is True
    assert budget_solved([(False, 2000, 2000), (True, 10, 10)], 0.3, unit) is True
    assert budget_solved([(False, 2000, 2000), (True, 2000, 2000)], 0.3, unit) is False
    assert budget_solved([(False, 100, 100), (True, 100, 100)], 0.3, unit) is True
    # closed-form MDE: q = 0 -> 0; q = 0.235 at N = 826 -> ~6.7 pp
    assert 6.5 < 2.802 * 100 * (2 * 0.235 / 826) ** 0.5 < 6.9
    # goal-state classification: error-only vs goal-state vs both
    assert goal_state_class('Candidate.lean:1:1: error: linarith failed') == 'error_only'
    assert goal_state_class('Candidate.lean:1:1: error: unsolved goals') == 'goal_state'
    assert goal_state_class('Candidate.lean:1:1: error: linarith failed\n'
                            'Candidate.lean:2:2: error: unsolved goals') == 'both'
    assert goal_state_class('') == 'none'
    # intervals: a tight +50 pp difference excludes zero at the 97.5% level too
    rows = [dict(bank='goedel-minif2f', theorem='t%02d' % i, Own=(i % 2 == 0), Proof=False)
            for i in range(40)]
    point, reps = boot_reps_attempts(rows, 'Own', 'Proof', ('goedel-minif2f',), 'self-test')
    assert abs(point - 50.0) < 1e-9
    assert interval(point, reps, 97.5)['lo_pp'] > 0
    # population: one theorem with a single non-empty capture is a 788-exclusion, two are kept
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
    # reduced cell: the arm set keeps ARMS order; the shard splits BY ATTEMPT in the frozen
    # rloop-order with every selected arm of a taken attempt in the same shard; the reading
    # window stops a trajectory after N rounds.
    assert parse_arms(None) == ARMS
    assert parse_arms(['Own,Proof']) == ('Own', 'Proof')
    assert parse_arms(['Filler', 'Own', 'Own']) == ('Own', 'Filler')
    assert parse_shard(None) is None and parse_shard('2/4') == (2, 4) and parse_shard('0/1') == (0, 1)
    assert parse_arms(['Own,Cue']) == ('Own', 'Cue')
    for bad in (['Bogus'], ['Own,Bogus'], []):
        try:
            parse_arms(bad)
            raise AssertionError('bad arms accepted: %r' % (bad,))
        except ValueError:
            pass
    for bad in ('4/4', '1', '/4', 'a/4'):
        try:
            parse_shard(bad)
            raise AssertionError('bad shard accepted: %r' % bad)
        except ValueError:
            pass
    attempts = [dict(bank='goedel-minif2f', theorem='t%d' % i, sample=0) for i in range(8)]
    three = ('Own', 'Proof', 'Filler')
    full = round_cells(attempts, 'goedel-minif2f', three, set())
    assert len(full) == 8 * 3 and {c[2] for c in full} == set(three)
    shards = [round_cells(attempts, 'goedel-minif2f', three, set(), (k, 2)) for k in (0, 1)]
    assert len(shards[0]) == len(shards[1]) == 4 * 3
    assert set(shards[0]) | set(shards[1]) == set(full)
    assert not set(shards[0]) & set(shards[1])
    order = attempt_order(attempts, 'goedel-minif2f')
    assert {(c[0], c[1]) for c in shards[0]} == {a for i, a in enumerate(order) if i % 2 == 0}
    for cells in shards:
        for attempt in {(c[0], c[1]) for c in cells}:
            assert {c[2] for c in cells if (c[0], c[1]) == attempt} == set(three)
    key = ('t', 0, 'Own')
    cells = {key: {0: (dict(output_tokens=10, input_tokens=20),
                       dict(passed=False, kind='lean_error')),
                   1: (dict(output_tokens=10, input_tokens=20), dict(passed=True, kind='ok'))}}
    assert [r[0] for r in cell_trajectory(cells, key, 1)] == [False]
    assert [r[0] for r in cell_trajectory(cells, key, 3)] == [False, True]
    assert round_window(1) == 1 and round_window(ROUNDS) == ROUNDS
    for bad in (0, ROUNDS + 1):
        try:
            round_window(bad)
            raise AssertionError('bad rounds accepted: %d' % bad)
        except SystemExit:
            pass
    print('rloop self-test passed')


def build_parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=['prepare', 'populate', 'freeze', 'check-freeze', 'generate',
                                     'verify', 'analyse', 'self-test'])
    p.add_argument('--work', default='work/p319/work')
    p.add_argument('--model', type=Path,
                   default=Path('models/Goedel-LM__Goedel-Prover-V2-8B'),
                   help='Goedel-ProVer-V2-8B local copy; the queued PBS args rely on this default')
    p.add_argument('--max-seconds', type=float, default=25000.0)
    p.add_argument('--max-num-seqs', type=int, default=None,
                   help='engine concurrency; default is the frozen value (18). The GPU cluster\'s KV cache '
                        'holds 184,448 tokens, so a 40,960-token engine fits 4')
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--round', type=int, default=0)
    p.add_argument('--pilot', action='store_true')
    p.add_argument('--arms', action='append', metavar='A,B,...',
                   help='generate/verify/analyse: restrict the round to these arms, comma '
                        'separated and reported in ARMS order; the paid submitter refuses commas '
                        'in an argv entry, so repeat the flag there (--arms Own --arms Proof '
                        '--arms Filler); default: every arm')
    p.add_argument('--shard', type=parse_shard, metavar='K/N',
                   help='generate/verify: one shard of the round, split BY ATTEMPT; attempts are '
                        'sorted by the frozen order sha256("rloop-order/<bank>/<theorem>") then '
                        'sample, within each bank, and the attempt at 0-based index i runs here '
                        'iff i mod N == K, with every selected arm of a taken attempt in the same '
                        'shard; default: every attempt')
    p.add_argument('--rounds', type=int, default=ROUNDS,
                   help='analyse/verify: the first N rounds of the coverage, the per-cell reading '
                        'and the verify follow window (default %d)' % ROUNDS)
    p.add_argument('--project', type=Path)
    p.add_argument('--banks', nargs='*', choices=list(BANKS))
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--follow', action='store_true')
    p.add_argument('--poll', type=float, default=60)
    p.add_argument('--out')
    return p


def main(argv=None):
    a = build_parser().parse_args(argv)
    if a.phase == 'self-test':
        return self_test()
    return {'prepare': prepare, 'populate': populate, 'freeze': freeze,
            'check-freeze': check_frozen, 'generate': generate, 'verify': verify,
            'analyse': analyse}[a.phase](a)


if __name__ == '__main__':
    main()
