#!/usr/bin/env python3
"""337: a held-out test of the failed-check diagnostic (E4 vs G4') on the two test banks.

213b read E4 - G4' on the two development banks: a same-theorem sibling's Lean diagnostic moves the
next final block's pass rate by +0.38 pp (95% -0.56 to +1.27; prospective MDE 1.38 pp) over 210
theorems. This study repeats the frozen fixed-plan recipe on the two test banks, where no diagnostic
outcome has been read:

  ProofNet# test (`145-proofnet-test`, 156 theorems) - generated once under 145, then read by F1
  (176); 335 calls its split open;
  miniF2F test (`002-rollouts-v2-20261114`, 244 theorems) - read for F1's U-Fresh contrast.

Both test banks were read before, but neither for this diagnostic contrast; a positive is a
held-out contrast on previously read banks, not a sealed-bank replication.

The arms are 213b's, one block at a time, with the attempt's reasoning prefix held fixed, plus a
pre-generation amendment (critic finding 2) that makes length identifiable:

  F4    the bare failure cue
  E4    the cue plus the attempt's own truncated Lean diagnostic
  G4P   the cue plus a same-theorem sibling attempt's truncated diagnostic (213b's matching rule)
  FILL  the cue plus a neutral task-irrelevant English message, chosen so that the FULL appended
        prompt has exactly E4's token count (Lean diagnostics tokenize at ~2.5 chars/token, so a
        character-matched filler would be far shorter in tokens; FILL is matched in full-prompt
        tokens, not characters)

M = 2 final blocks per failed cut attempt and arm. The primary is E4 - G4P per-candidate pass rate,
paired by (theorem, sample, k), theorem-clustered stratified bootstrap (2,000 reps, 95% percentile);
HELPS iff the interval is entirely above 0, HURTS iff entirely below, else NO DETECTABLE EFFECT.
The amendment is pre-generation: FILL-F4 (a long neutral message vs the bare cue) and E4-FILL
(the own Lean diagnostic vs a matched-length neutral English message, i.e. a diagnostic-text bundle
including format and relevance, not a pure content effect) are pre-registered secondaries, G4P-FILL
is descriptive and length-mismatched, and E4 - G4P is also reported excluding and within the
near-copy sibling draws (similarity >= 0.9, which includes the exact copies). The primary E4 - G4P
is the content/specificity contrast; the FILL components are dependent by the identity
E4 - F4 = (E4 - FILL) + (FILL - F4).

The bank verify rows save only the last 4,000 characters of Lean's output (`splice.MSG_CAP`), not
the first six messages 213/213b's truncation rule needs. So, exactly as 213 did, the capture is
re-made: one re-compile per pooled attempt's original final block under the 016 policy. No attempt
is re-generated. The capture text and the sibling draws stay outside Git.

Phases (the work folder holds captures, sibling text and generated text; it stays outside Git):
  census    (CPU) the frozen population: the first 4 in-scope failed attempts of every sample
            theorem, the expected exclusions and the supplemental sibling candidates
  boundary  (CPU, study container: tokenizer) token boundary at the final-block heading
  diagnose  (Lean) one re-compile of each pooled/supplemental attempt's final block; full capture
  match     (CPU) the 213b sibling draw and the actual population; population.json
  filler    (CPU, study container: tokenizer) the token-matched neutral filler text per population
            attempt; filler-<bank>.jsonl
  freeze    (CPU) hash the plan, module, bank inputs, population, boundaries, captures, draws and
            filler text; commit freeze.json before any generation
  generate  (GPU) 2 blocks per population attempt for F4, E4, G4P and FILL, resumable
  verify    (Lean) every generated block under the 016 policy, following the generation jobs
  analyse   (CPU) the frozen reading, secondaries and every reported quantity; INCOMPLETE if short
  self-test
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
from leansignal.studies import g4prime as g4
from leansignal.studies import reformalise as r1
from leansignal.studies.reformalise import seed_of, sha, write_line
from leansignal.harness.rollouts import full_code, read_jsonl
from leansignal.harness.lean import ARCHIVE as LEAN_ARCHIVE, ARCHIVE_SHA256, use_project

REPO = Path(__file__).resolve().parents[2]
RECORD = REPO / 'experiments/337-diagnostic-test'
ROOT = 'data'
BANKS = {
    'goedel-proofnet-test': dict(run=ROOT + '/145-proofnet-test', split='test', model='goedel'),
    'goedel-minif2f-test': dict(run=ROOT + '/002-rollouts-v2-20261114', split='test', model='goedel'),
}
NAMES = ['goedel-minif2f-test', 'goedel-proofnet-test']
SHORT = {'goedel-minif2f-test': 'minif2f', 'goedel-proofnet-test': 'proofnet'}
SAMPLES = 16
CUT_ATTEMPTS = 4
M = 2
ARMS = ('F4', 'E4', 'G4P', 'FILL')
PRIMARY_ARMS = ('E4', 'G4P')
SECONDARY_ARMS = ('F4', 'FILL')
# The filler corpus is a fixed, task-irrelevant neutral passage (no Lean/theorem/checker words, no
# fence or heading), kept beside this module and hashed by the freeze. Each attempt's filler is a
# prefix of it, chosen in token space so the FULL appended prompt has the same token count as E4.
FILLER_CORPUS = Path(__file__).with_name('filler_corpus.txt')
FILLER_SUFFIXES = ('', ' ')


def filler_source():
    return FILLER_CORPUS.read_text(encoding='utf-8').strip()

BOOT = 2000
MDE_Z = 2.802
HEAD = e.HEAD
CANON = e.CANON
# Pre-freeze census from the raw test banks (recomputed by `census`, which refuses a mismatch).
EXPECTED = {
    'goedel-minif2f-test': dict(theorems=244, always=76, sample=168, cut=672, cut_passed=308,
                                pool_theorems=132, pool_attempts=364, empty_capture=6,
                                no_sibling_theorems=8, no_sibling_attempts=11,
                                population_theorems=124, population_attempts=351,
                                supplemental_attempts=87, canonical_bad=0),
    'goedel-proofnet-test': dict(theorems=156, always=4, sample=152, cut=608, cut_passed=39,
                                 pool_theorems=149, pool_attempts=569, empty_capture=0,
                                 no_sibling_theorems=0, no_sibling_attempts=0,
                                 population_theorems=149, population_attempts=569,
                                 supplemental_attempts=4, canonical_bad=0),
}
EXPECTED_TOTAL = dict(theorems=400, always=80, sample=320, cut=1280, cut_passed=347,
                      pool_theorems=281, pool_attempts=933, empty_capture=6,
                      no_sibling_theorems=8, no_sibling_attempts=11,
                      population_theorems=273, population_attempts=920,
                      supplemental_attempts=91, canonical_bad=0, blocks=920 * M * len(ARMS))
BLOCKS = 920 * M * len(ARMS)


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


def bank_theorems(bank):
    run = Path(BANKS[bank]['run'])
    return run, {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}


def bank_rows(bank):
    """{theorem: {sample: (gen_row, verify_row)}} for one bank's test split."""
    run, th = bank_theorems(bank)
    out = {}
    for gp in sorted((run / 'gen' / BANKS[bank]['split']).glob('*.jsonl')):
        if th[gp.stem]['split'] != BANKS[bank]['split']:
            raise SystemExit('refusing a non-test theorem: ' + gp.stem)
        gens = {g['sample']: g for g in read_jsonl(gp)}
        ver = {r['sample']: r for r in read_jsonl(run / 'verify' / BANKS[bank]['split'] / gp.name)}
        out[gp.stem] = {s: (gens[s], ver[s]) for s in gens}
    return out


def bank_digests():
    out = {}
    for bank, meta in BANKS.items():
        run = Path(meta['run'])
        out['%s/bank.json' % bank] = sha256_file(run / 'bank.json')
        out['%s/protocol.json' % bank] = sha256_file(run / 'protocol.json')
        out['%s/gen/%s' % (bank, meta['split'])] = sha256_dir(run / 'gen' / meta['split'])
        out['%s/verify/%s' % (bank, meta['split'])] = sha256_dir(run / 'verify' / meta['split'])
    return out


def canonical(g):
    """(in_scope, reason, boundary_char) plus the canonical-heading test 213 froze."""
    ok, why, boundary = r1.scope(g)
    if not ok:
        return False, why, None, False
    ms, last = r1.last_block(g['text'])
    return True, None, boundary, bool(last is not None and g['text'][:last.start(0)].endswith(HEAD))


# --- census: the frozen population, before any new capture -----------------------------------------

def census_counts():
    """Per- theorem/attempt counts of the pool and of the expected 213b population.

    'cut' is the first CUT_ATTEMPTS in-scope attempts among the 16 samples; 'pool' the failed ones.
    The expected population uses the bank's stored messages only to size the diagnose set; the
    actual population is decided by the re-captured diagnostics in `match`."""
    counts, pool, supplemental, empty, no_sibling, expected_population = {}, [], [], [], [], []
    canonical_bad = collections.Counter()
    for bank in NAMES:
        c = collections.Counter()
        for name, att in sorted(bank_rows(bank).items()):
            if len(att) != SAMPLES:
                raise SystemExit('%s/%s has %d samples' % (bank, name, len(att)))
            npass = sum(v['passed'] is True for _, v in att.values())
            c['theorems'] += 1
            if npass == SAMPLES:
                c['always'] += 1
                continue
            c['never' if npass == 0 else 'mixed'] += 1
            c['sample'] += 1
            cut = []
            for s in range(SAMPLES):
                g, v = att[s]
                ok, why, boundary, canon = canonical(g)
                if ok:
                    cut.append((s, g, v, canon))
            c['cut'] += len(cut[:CUT_ATTEMPTS])
            cut = cut[:CUT_ATTEMPTS]
            for s, g, v, canon in cut:
                rows = dict(bank=bank, theorem=name, sample=s,
                            stratum='never' if npass == 0 else 'mixed',
                            passed=v['passed'] is True, pool=v['passed'] is not True,
                            supplemental=False, boundary_char=None, canonical=canon,
                            bank_kind=v['kind'], bank_messages_chars=len(v.get('messages') or ''),
                            bank_code_sha256=v.get('code_sha256'))
                if v['passed'] is not True:
                    if not canon:
                        canonical_bad[bank] += 1
                        c['canonical_bad'] += 1
                    pool.append(rows)
                    c['pool_attempts'] += 1
                else:
                    c['cut_passed'] += 1
            if c.get('pool_attempts', 0) == 0:
                continue
            # expected 213b population, sized from the bank's stored messages
            p = [(s, g, v) for s, g, v, _ in cut if v['passed'] is not True]
            if not p:
                c['pool_theorems'] += 0
                continue
            c['pool_theorems'] += 1
            cand = [(s, g, v) for s in range(SAMPLES) for g, v in [att[s]] if canonical(g)[0]
                    and v['passed'] is not True and v.get('messages')]
            own = [(s, g, v) for s, g, v in p if v.get('messages')]
            c['empty_capture'] += len(p) - len(own)
            if len(cand) < 2:
                c['no_sibling_theorems'] += 1
                c['no_sibling_attempts'] += len(p)
                no_sibling.append(dict(bank=bank, theorem=name, nonempty_attempts=len(cand),
                                       pooled_attempts=len(p)))
                for s, g, v in p:
                    empty.append(dict(bank=bank, theorem=name, sample=s,
                                      reason='no_sibling_capture', kind=v['kind']))
            else:
                c['population_theorems'] += 1
                c['population_attempts'] += len(own)
                for s, g, v in own:
                    expected_population.append(dict(bank=bank, theorem=name, sample=s))
                for s, g, v in p:
                    if not v.get('messages'):
                        empty.append(dict(bank=bank, theorem=name, sample=s,
                                          reason='empty_capture', kind=v['kind']))
                # later failed in-scope attempts that can serve as a sibling when the pool is short
                if len(own) < 2:
                    pool_samples = {s for s, _, _ in p}
                    for s, g, v in cand:
                        if s not in pool_samples:
                            supplemental.append(dict(bank=bank, theorem=name, sample=s,
                                                     stratum='never' if npass == 0 else 'mixed',
                                                     passed=False, pool=False, supplemental=True,
                                                     boundary_char=None, canonical=True,
                                                     bank_kind=v['kind'],
                                                     bank_messages_chars=len(v.get('messages') or ''),
                                                     bank_code_sha256=v.get('code_sha256')))
                            c['supplemental_attempts'] += 1
        counts[bank] = dict(c)
    total = collections.Counter()
    for c in counts.values():
        total.update(c)
    total['blocks'] = total.get('population_attempts', 0) * M * len(ARMS)
    return counts, total, pool, supplemental, empty, no_sibling, dict(canonical_bad), expected_population


def census(args):
    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    out = work / 'sample.jsonl'
    if out.exists():
        raise SystemExit('sample.jsonl exists; the sample is frozen')
    counts, total, pool, supplemental, empty, no_sibling, canonical_bad, expected_population = census_counts()
    for bank in NAMES:
        for k, v in EXPECTED[bank].items():
            if counts[bank].get(k, 0) != v:
                raise SystemExit('census drift %s/%s: %r != frozen %r'
                                 % (bank, k, counts[bank].get(k, 0), v))
    for k, v in EXPECTED_TOTAL.items():
        if total.get(k, 0) != v:
            raise SystemExit('census drift total/%s: %r != frozen %r' % (k, total.get(k, 0), v))
    for r in pool:
        write_line(out, r)
    for r in supplemental:
        write_line(out, r)
    digest = hashlib.sha256('\n'.join(
        '%s/%s/%d' % (r['bank'], r['theorem'], r['sample']) for r in pool).encode()).hexdigest()
    doc = dict(analysis='337-diagnostic-test', created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               banks={b: dict(run=BANKS[b]['run'], split=BANKS[b]['split'], model=BANKS[b]['model'])
                      for b in NAMES},
               counts=dict(counts, total=dict(total)), pool=pool, supplemental=supplemental,
               expected_population=expected_population,
               expected_exclusions=empty, expected_no_sibling=no_sibling,
               canonical_heading=dict(scanned=len(pool), non_canonical=canonical_bad),
               pool_digest=digest, pool_sha256=sha256_file(out),
               bank_inputs=bank_digests())
    (work / 'census.json').write_text(json.dumps(doc, indent=1) + '\n')
    print(json.dumps(dict(counts=counts, total=total, pool_digest=digest,
                          sample_rows=len(pool) + len(supplemental)), indent=1))


# --- boundary ------------------------------------------------------------------------------------

def boundary(args):
    from transformers import AutoTokenizer
    work = Path(args.work)
    check_freeze(work, 'boundary', allow_missing=True)
    work.mkdir(parents=True, exist_ok=True)
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)

    def decode(x):
        return tok.decode(x, skip_special_tokens=True)
    rows = read_jsonl(work / 'sample.jsonl')
    for bank in NAMES:
        out = work / ('boundary-%s.jsonl' % bank)
        if out.exists():
            raise SystemExit(str(out) + ' exists')
        run, th = bank_theorems(bank)
        want = collections.defaultdict(list)
        for r in rows:
            if r['bank'] == bank and r['pool']:
                want[r['theorem']].append(r['sample'])
        c = collections.Counter()
        for name in sorted(want):
            ids_p = tok.apply_chat_template([{'role': 'user', 'content': th[name]['prompt']}],
                                            tokenize=True, add_generation_prompt=True)
            gens = {g['sample']: g for g in read_jsonl(run / 'gen' / BANKS[bank]['split'] /
                                                       (name + '.jsonl'))}
            for s in sorted(want[name]):
                g = gens[s]
                if len(ids_p) != g['prompt_tokens']:
                    raise SystemExit('prompt tokens differ from the bank: %s/%d' % (name, s))
                ms, last = r1.last_block(g['text'])
                if last is None or not g['text'][:last.start(0)].endswith(HEAD):
                    write_line(out, dict(bank=bank, theorem=name, sample=s,
                                         skipped='no_canonical_heading',
                                         prompt_tokens=len(ids_p), output_tokens=g['output_tokens']))
                    c['skipped_no_canonical_heading'] += 1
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


def load_boundaries(work, bank):
    return {(r['theorem'], r['sample']): r
            for r in read_jsonl(Path(work) / ('boundary-%s.jsonl' % bank))}


# --- diagnose: the capture ------------------------------------------------------------------------

def _compile(job):
    """One compile under the 016 policy; the full output is kept for the diagnostic capture."""
    code, name = job
    from leansignal.studies import splice
    return splice.compile_code(code, name)


def diagnose(args):
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    check_freeze(work, 'diagnose', allow_missing=True)
    rows = read_jsonl(work / 'sample.jsonl')
    for bank in NAMES:
        bank_rows_ = bank_rows(bank)
        run, th = bank_theorems(bank)
        out = work / ('diag-%s.jsonl' % bank)
        done = {(r['theorem'], r['sample'], bool(r.get('supplemental')))
                for r in read_jsonl(out)}
        todo = []
        for r in rows:
            if r['bank'] != bank:
                continue
            key = (r['theorem'], r['sample'], r['supplemental'])
            if key in done:
                continue
            g, v = bank_rows_[r['theorem']][r['sample']]
            code, why = full_code(th[r['theorem']]['lean4_code'], g['text'])
            if code is None:
                write_line(out, dict(bank=bank, theorem=r['theorem'], sample=r['sample'],
                                     supplemental=r['supplemental'], kind=why, passed=False,
                                     code_sha256=None, bank_code_sha256=v.get('code_sha256'),
                                     bank_kind=v['kind'], bank_messages_chars=len(v.get('messages') or ''),
                                     bank_first_error=False, diagnostic='', diagnostic_class=why,
                                     diagnostic_chars=0, diagnostic_truncated=0,
                                     bank_code_match=False))
                continue
            todo.append((r, code, v, g, th))
        print(bank, 'to diagnose %d' % len(todo), flush=True)
        if not todo:
            continue
        with ProcessPoolExecutor(args.workers) as pool:
            for i, ((r, code, v, g, thm), res) in enumerate(
                    zip(todo, pool.map(_compile, [(c, t[r['theorem']].get('theorem', r['theorem']))
                                                  for r, c, _, _, t in todo], chunksize=1)), 1):
                diag = e.normalise_diag(res['messages']) if res['kind'] == 'lean_error' else ''
                cls = e.error_class(diag) if diag else res['kind']
                bank_norm = e.normalise_diag(v.get('messages') or '')
                h = sha(code)
                row = dict(bank=bank, theorem=r['theorem'], sample=r['sample'],
                           supplemental=r['supplemental'], code_sha256=h,
                           bank_code_sha256=v.get('code_sha256'),
                           bank_code_match=bool(v.get('code_sha256') == h),
                           kind=res['kind'], passed=res['passed'], rc=res.get('rc'),
                           cpu=res.get('cpu'), wall=res.get('wall'), bank_kind=v['kind'],
                           bank_messages_chars=len(v.get('messages') or ''),
                           bank_first_error=bool(e.first_message(diag) and
                                                 e.first_message(diag) in e.first_message(bank_norm)),
                           diagnostic_chars=len(diag), diagnostic_truncated=len(e.truncate_diag(diag)),
                           diagnostic_class=cls, diagnostic=diag)
                write_line(out, row)
                if not row['bank_code_match'] and v.get('code_sha256'):
                    raise SystemExit('recompiled code differs from the bank row: %s/%d' %
                                     (r['theorem'], r['sample']))
                if i % 100 == 0:
                    print('diagnosed %d/%d' % (i, len(todo)), flush=True)


def diag_of(work, bank):
    return {(r['theorem'], r['sample'], bool(r.get('supplemental'))): r
            for r in read_jsonl(Path(work) / ('diag-%s.jsonl' % bank))}


def own_diag(diags, name, s):
    return diags.get((name, s, False))


def sibling_report(rows):
    """Text-free counts of one bank's frozen sibling draw (213b's report, for the test-bank keys)."""
    import numpy as np
    if not rows:
        return None
    pairs = collections.Counter((r['diagnostic_class'], r['source_class']) for r in rows)
    reuse = collections.Counter((r['theorem'], r['source_sample']) for r in rows)
    sims = [r.get('text_similarity') or 0.0 for r in rows]
    return dict(
        draws=len(rows), class_match=sum(1 for r in rows if r['class_match']),
        fallback=sum(1 for r in rows if not r['class_match']),
        distinct_sources=len(reuse), max_source_reuse=max(reuse.values()),
        class_pairs={'%s>%s' % k: v for k, v in sorted(pairs.items())},
        own_chars=dict(mean=float(np.mean([r['right_chars'] for r in rows])),
                       median=float(np.median([r['right_chars'] for r in rows])),
                       min=min(r['right_chars'] for r in rows),
                       max=max(r['right_chars'] for r in rows)),
        sibling_chars=dict(mean=float(np.mean([r['wrong_chars'] for r in rows])),
                           median=float(np.median([r['wrong_chars'] for r in rows])),
                           min=min(r['wrong_chars'] for r in rows),
                           max=max(r['wrong_chars'] for r in rows)),
        mean_abs_delta=float(np.mean([r['abs_delta'] for r in rows])),
        median_rel_delta=float(np.median([r['rel_delta'] for r in rows])),
        max_rel_delta=float(max(r['rel_delta'] for r in rows)),
        at_cap=sum(1 for r in rows if r['right_chars'] >= e.DIAG_CHARS),
        own_classes=dict(collections.Counter(r['diagnostic_class'] for r in rows)),
        source_earlier=sum(1 for r in rows if r.get('source_delta', 0) < 0),
        source_later=sum(1 for r in rows if r.get('source_delta', 0) > 0),
        same_text=sum(1 for r in rows if r.get('same_text')),
        text_similarity=dict(mean=float(np.mean(sims)), median=float(np.median(sims)),
                             max=float(max(sims)),
                             at_least_0_9=sum(1 for v in sims if v >= 0.9)))


# --- match: 213b's sibling draw and the actual population ------------------------------------------

def match(args):
    work = Path(args.work)
    check_freeze(work, 'match', allow_missing=True)
    census_doc = json.loads((work / 'census.json').read_text())
    population, excluded, excluded_theorems = [], [], []
    matching, captures = {}, {}
    for bank in NAMES:
        diags = diag_of(work, bank)
        rows = [r for r in read_jsonl(work / 'sample.jsonl') if r['bank'] == bank]
        by_theorem = collections.defaultdict(list)
        for r in rows:
            by_theorem[r['theorem']].append(r)
        draws = []
        for n in sorted(by_theorem):
            pool = [r for r in by_theorem[n] if r['pool']]
            nonempty = []
            for r in sorted(by_theorem[n], key=lambda x: (x['sample'], x['supplemental'])):
                d = diags.get((n, r['sample'], r['supplemental']))
                if d and e.diag_text(d):
                    nonempty.append(dict(bank=bank, theorem=n, sample=r['sample'],
                                         cls=d['diagnostic_class'], text=e.diag_text(d),
                                         supplemental=r['supplemental']))
            if len({x['sample'] for x in nonempty}) < 2:
                for r in pool:
                    excluded.append(dict(bank=bank, theorem=n, sample=r['sample'],
                                         reason='no_sibling_capture'))
                excluded_theorems.append(dict(bank=bank, theorem=n,
                                              nonempty_attempts=len(nonempty)))
                continue
            for r in pool:
                d = diags.get((n, r['sample'], False))
                if not (d and e.diag_text(d)):
                    excluded.append(dict(bank=bank, theorem=n, sample=r['sample'],
                                         reason='empty_capture', kind=(d or {}).get('kind')))
                    continue
                population.append(dict(bank=bank, theorem=n, sample=r['sample']))
                own = next(x for x in nonempty if x['sample'] == r['sample'] and not x['supplemental'])
                cand = [x for x in nonempty if x['sample'] != r['sample']]
                src, class_match = g4.choose_sibling(own, cand)
                draws.append(dict(
                    bank=bank, theorem=n, sample=r['sample'], diagnostic_class=own['cls'],
                    shallow=e.class_split(own['cls']) == 'shallow', class_match=class_match,
                    source_theorem=n, source_sample=src['sample'], source_class=src['cls'],
                    right_chars=len(own['text']), wrong_chars=len(src['text']),
                    abs_delta=abs(len(src['text']) - len(own['text'])),
                    rel_delta=abs(len(src['text']) - len(own['text'])) / len(own['text']),
                    source_delta=src['sample'] - r['sample'],
                    same_text=bool(src['text'] == own['text']),
                    text_similarity=float(r1.similarity(src['text'], own['text'])),
                    seed=seed_of('e-g4p-sibling', bank, n, r['sample']),
                    wrong_diagnostic=src['text']))
        for r in draws:
            write_line(work / ('sibling-%s.jsonl' % bank), r)
        matching[bank] = sibling_report(draws)
        ds = [diags[k] for k in diags]
        captures[bank] = dict(
            diagnosed=len(ds), nonempty=sum(1 for d in ds if e.diag_text(d)),
            empty=sum(1 for d in ds if not e.diag_text(d)),
            kinds=dict(collections.Counter(d['kind'] for d in ds)),
            bank_kinds=dict(collections.Counter(d['bank_kind'] for d in ds)),
            bank_first_error=sum(1 for d in ds if d.get('bank_first_error')),
            bank_first_error_denominator=sum(1 for d in ds if d['kind'] == 'lean_error' and
                                             d.get('bank_messages_chars')),
            bank_code_match=sum(1 for d in ds if d.get('bank_code_match')),
            bank_kind_agreement=sum(1 for d in ds if d['bank_kind'] == d['kind']),
            kind_transitions={'%s>%s' % k: v for k, v in sorted(collections.Counter(
                (d['bank_kind'], d['kind']) for d in ds).items())},
            cue_misleading_rc0=sum(1 for d in ds if d['kind'] == 'lean_error' and
                                   d.get('rc') == 0),
            diagnostic_chars=dict(
                mean=(sum(d['diagnostic_chars'] for d in ds) / len(ds)) if ds else None,
                min=min((d['diagnostic_chars'] for d in ds), default=None),
                max=max((d['diagnostic_chars'] for d in ds), default=None)),
            at_cap=sum(1 for d in ds if d['diagnostic_truncated'] >= e.DIAG_CHARS))
    population.sort(key=lambda r: (r['bank'], r['theorem'], r['sample']))
    digest = hashlib.sha256('\n'.join(
        '%s/%s/%d' % (r['bank'], r['theorem'], r['sample']) for r in population).encode()).hexdigest()
    counts = {}
    for bank in NAMES:
        rows = [r for r in population if r['bank'] == bank]
        counts[bank] = dict(population_attempts=len(rows),
                            population_theorems=len({r['theorem'] for r in rows}),
                            pool_attempts=sum(1 for r in read_jsonl(work / 'sample.jsonl')
                                              if r['bank'] == bank and r['pool']),
                            pool_theorems=len({r['theorem'] for r in read_jsonl(work / 'sample.jsonl')
                                               if r['bank'] == bank and r['pool']}),
                            exclusions=sum(1 for r in excluded if r['bank'] == bank),
                            blocks=len(rows) * M * len(ARMS))
    total = collections.Counter()
    for c in counts.values():
        total.update(c)
    expected = {(r['bank'], r['theorem'], r['sample'])
                for r in census_doc.get('expected_population', [])}
    actual = {(r['bank'], r['theorem'], r['sample']) for r in population}
    transitions = dict(expected=len(expected), actual=len(actual),
                       added=[list(x) for x in sorted(actual - expected)],
                       dropped=[list(x) for x in sorted(expected - actual)])
    doc = dict(analysis='337-diagnostic-test', created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               population=population, exclusions=dict(attempts=excluded, theorems=excluded_theorems),
               transitions=transitions,
               counts=dict(counts, total=dict(total)), digest=digest,
               census_sha256=sha256_file(work / 'census.json'),
               census_counts=census_doc['counts'], matching=matching, captures=captures)
    (work / 'population.json').write_text(json.dumps(doc, indent=1) + '\n')
    print(json.dumps(dict(counts=doc['counts'], digest=digest, matching=matching,
                          captures=captures), indent=1, default=float))


def load_population(work):
    doc = json.loads((Path(work) / 'population.json').read_text())
    return doc['population'], doc


def siblings_of(work, bank):
    return {(r['theorem'], r['sample']): r
            for r in read_jsonl(Path(work) / ('sibling-%s.jsonl' % bank))}


def fillers_of(work, bank):
    return {(r['theorem'], r['sample']): r
            for r in read_jsonl(Path(work) / ('filler-%s.jsonl' % bank))}


def filler(args):
    """Materialise the token-matched neutral filler, one row per population attempt (pre-freeze).

    Lean diagnostics tokenize at ~2.5 chars/token, so a character-matched English filler would be
    far shorter in tokens and would not be a length control. The match is made on the FULL appended
    prompt (cue + label + text + heading), not on the isolated body, because BPE merges across the
    label/text/heading boundaries shift counts: for each attempt the source cut c and an optional
    one-character suffix are chosen so `len(tokenize(arm_text('FILL', ..., filler)))` equals
    `len(tokenize(arm_text('E4', ..., diagnostic)))` exactly. A trailing space is enough to hit the
    count values the direct prefix skips. Character length is reported, never claimed. The corpus,
    tokenizer files and realised counts are hashed into filler-meta.json before the freeze; the
    phase refuses once any generated row exists."""
    from transformers import AutoTokenizer
    work = Path(args.work)
    if any(work.glob('gen-*.jsonl')):
        raise SystemExit('filler: generated rows exist; a frozen input cannot change now')
    if (work / 'filler-meta.json').exists():
        raise SystemExit('filler: filler-meta.json exists; the filler is frozen')
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    corpus = filler_source()
    low = corpus.lower()
    for bad in ('lean', 'proof', 'theorem', 'goal', 'compile', 'checker', 'error', 'candidate',
                '`', '#', 'sorry'):
        if bad in low:
            raise SystemExit('filler: corpus contains task/format word %r' % bad)
    source = tok.encode(corpus, add_special_tokens=False)
    # Count of the FULL FILL appended prompt for each source cut and suffix; independent of the
    # attempt (the filler body does not depend on the diagnostic), so it is built once.
    hits = collections.defaultdict(list)
    for suffix in FILLER_SUFFIXES:
        for c in range(1, len(source) + 1):
            fill = tok.decode(source[:c], skip_special_tokens=True,
                              clean_up_tokenization_spaces=False) + suffix
            n = len(tok.encode(e.appended_text('E4', fill), add_special_tokens=False))
            hits[n].append((c, suffix))
    population, _ = load_population(work)
    diags = {bank: diag_of(work, bank) for bank in NAMES}
    sibs = {bank: siblings_of(work, bank) for bank in NAMES}
    meta = dict(model=str(args.model), corpus_sha256=sha256_file(FILLER_CORPUS),
                corpus_tokens=len(source), corpus_chars=len(corpus),
                tokenizer={n: sha256_file(Path(args.model) / n) for n in
                           ('tokenizer.json', 'tokenizer_config.json', 'vocab.json', 'merges.txt',
                            'special_tokens_map.json', 'added_tokens.json')
                           if (Path(args.model) / n).exists()},
                suffixes=list(FILLER_SUFFIXES), banks={})
    for bank in NAMES:
        out = work / ('filler-%s.jsonl' % bank)
        if out.exists():
            raise SystemExit(str(out) + ' exists')
        rows = [r for r in population if r['bank'] == bank]
        c = collections.Counter()
        offsets, seen = [], set()
        targets = []
        for r in rows:
            n, smp = r['theorem'], r['sample']
            d = own_diag(diags[bank], n, smp)
            diag = e.diag_text(d) if d else ''
            if not diag:
                raise SystemExit('filler: empty capture %s/%d' % (n, smp))
            sib = sibs[bank][(n, smp)]['wrong_diagnostic']
            target = len(tok.encode(arm_text('E4', diag, sib), add_special_tokens=False))
            want = len(tok.encode(diag, add_special_tokens=False))
            cands = hits.get(target) or []
            if not cands:
                raise SystemExit('filler: no exact full-prompt match for %s/%d (target %d)'
                                 % (n, smp, target))
            cut, suffix = min(cands, key=lambda x: (abs(x[0] - want), x[1] != ''))
            fill = tok.decode(source[:cut], skip_special_tokens=True,
                              clean_up_tokenization_spaces=False) + suffix
            got = len(tok.encode(arm_text('FILL', diag, sib, fill), add_special_tokens=False))
            if got != target:
                raise SystemExit('filler: realised %d != target %d for %s/%d'
                                 % (got, target, n, smp))
            write_line(out, dict(bank=bank, theorem=n, sample=smp, filler=fill,
                                 appended_tokens=target, diag_tokens=want, chars=len(fill),
                                 cut=cut, suffix=suffix))
            c['rows'] += 1
            targets.append(target)
            offsets.append(cut - want)
            seen.add(fill)
            if suffix:
                c['suffix_space'] += 1
        meta['banks'][bank] = dict(rows=c['rows'], target_min=min(targets),
                                   target_median=int(sorted(targets)[len(targets) // 2]),
                                   target_max=max(targets),
                                   offset_min=min(offsets), offset_max=max(offsets),
                                   offset_zero=offsets.count(0), suffix_space=c['suffix_space'],
                                   distinct_fills=len(seen))
        print(json.dumps(dict(bank=bank, rows=c['rows'], target_min=min(targets),
                              target_max=max(targets), suffix_space=c['suffix_space'],
                              distinct_fills=len(seen))), flush=True)
    (work / 'filler-meta.json').write_text(json.dumps(meta, indent=1) + '\n')
    print('filler-meta.json written')


# --- freeze --------------------------------------------------------------------------------------

def freeze_inputs():
    """Every input generation and the reading depend on, by name and sha256 (the module is separate)."""
    out = dict(plan=sha256_file(RECORD / 'PLAN.md'),
               filler_corpus=sha256_file(FILLER_CORPUS))
    out.update(bank_digests())
    return out


def code_inputs():
    return {str(p.relative_to(REPO)): sha256_file(p) for p in (
        Path(__file__).resolve(),
        REPO / 'leansignal/studies/reformalise.py',
        REPO / 'leansignal/studies/e_revision.py',
        REPO / 'leansignal/studies/g4prime.py',
        REPO / 'leansignal/studies/splice.py',
        REPO / 'leansignal/harness/lean.py',
        REPO / 'leansignal/harness/engine.py',
        REPO / 'leansignal/harness/submit.py',
        REPO / 'leansignal/harness/rollouts.py')}


def freeze(args):
    """Write the frozen hashes (record copy plus the work copy every later phase checks)."""
    work = Path(args.work)
    doc = json.loads((work / 'population.json').read_text())
    census_doc = json.loads((work / 'census.json').read_text())
    sample = read_jsonl(work / 'sample.jsonl')
    for bank in NAMES:
        pool_n = sum(1 for r in sample if r['bank'] == bank and r['pool'])
        if len(load_boundaries(work, bank)) != pool_n:
            raise SystemExit('freeze: boundary rows incomplete for ' + bank)
        diag_n = sum(1 for r in sample if r['bank'] == bank)
        if len(read_jsonl(work / ('diag-%s.jsonl' % bank))) != diag_n:
            raise SystemExit('freeze: diagnose rows incomplete for ' + bank)
        sib_n = sum(1 for r in doc['population'] if r['bank'] == bank)
        if len(read_jsonl(work / ('sibling-%s.jsonl' % bank))) != sib_n:
            raise SystemExit('freeze: sibling draws incomplete for ' + bank)
        if len(read_jsonl(work / ('filler-%s.jsonl' % bank))) != sib_n:
            raise SystemExit('freeze: filler rows incomplete for ' + bank)
    if not (work / 'filler-meta.json').exists():
        raise SystemExit('freeze: filler-meta.json missing; run the filler phase')
    filler_meta = json.loads((work / 'filler-meta.json').read_text())
    if filler_meta.get('corpus_sha256') != sha256_file(FILLER_CORPUS):
        raise SystemExit('freeze: filler corpus changed after the filler phase')
    if not doc['population']:
        raise SystemExit('freeze: the population is empty')
    frozen = dict(
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'), analysis='337-diagnostic-test',
        plan=sha256_file(RECORD / 'PLAN.md'), module=sha256_file(Path(__file__).resolve()),
        code=code_inputs(), inputs=freeze_inputs(),
        sample_sha256=sha256_file(work / 'sample.jsonl'),
        census_sha256=sha256_file(work / 'census.json'),
        population_sha256=sha256_file(work / 'population.json'),
        population_digest=doc['digest'],
        population=dict(attempts=len(doc['population']),
                        counts=dict(doc['counts']['total'],
                                    blocks=len(doc['population']) * M * len(ARMS)),
                                                         records=['%s/%s/%d' % (r['bank'], r['theorem'],
                                                                                r['sample'])
                                                                  for r in doc['population']],
                                                         exclusions=doc['exclusions']),
        boundary_sha256={b: sha256_file(work / ('boundary-%s.jsonl' % b)) for b in NAMES},
        diag_sha256={b: sha256_file(work / ('diag-%s.jsonl' % b)) for b in NAMES},
        sibling_sha256={b: sha256_file(work / ('sibling-%s.jsonl' % b)) for b in NAMES},
        filler_sha256={b: sha256_file(work / ('filler-%s.jsonl' % b)) for b in NAMES},
        filler_meta_sha256=sha256_file(work / 'filler-meta.json'), filler_meta=filler_meta,
        captures=doc['captures'], matching=doc['matching'],
        census_counts=census_doc['counts'],
        transitions=doc.get('transitions'),
        lean=dict(archive=str(LEAN_ARCHIVE), archive_sha256=ARCHIVE_SHA256,
                  policy=e.POLICY,
                  cache=(Path('work/e-337/lean-cache.txt').read_text().strip()
                         if Path('work/e-337/lean-cache.txt').exists() else None)),
        seeds=dict(sibling='e-g4p-sibling/<bank>/<theorem>/<sample>[/<source-theorem>/<source-sample>]',
                   generation='e-337/<bank>/<theorem>/<sample>/<arm>/<k>',
                   order='e-337-order/<bank>/<theorem>',
                   bootstrap='e-337-boot/<label>',
                   mde='e-337-mde/<arm-a>/<arm-b>'),
        matching_rule='213b\'s matching rule on an extended candidate set: same theorem, different '
                      'sample; same pre-declared diagnostic class preferred, else any sibling '
                      '(class_match=false); closest truncated diagnostic character length; ties by '
                      'seed_of(e-g4p-sibling, ...); candidates are the theorem\'s re-captured '
                      'failed in-scope attempts (the scored pool, plus later attempts only for the '
                      '27 theorems whose pool has <2 captures), with a pre-registered '
                      'pool-only/supplemental sensitivity',
        reading='E4 - G4P per-candidate pass rate on the frozen population, 2 blocks per attempt, '
                'paired by (theorem, sample, k), theorem-clustered stratified bootstrap 2,000 reps, '
                '95% percentile; HELPS if the interval is entirely >0, HURTS if entirely <0, else '
                'NO DETECTABLE EFFECT; prospective MDE80 = 2.802 x theorem-level sign-flip null SD; '
                'pre-registered secondaries FILL-F4 (a long neutral message vs the bare cue) and '
                'E4-FILL (own Lean diagnostic vs a matched-length neutral English message: a '
                'diagnostic-text bundle including format and relevance, not pure content), '
                'G4P-FILL descriptive/length-mismatched, and the E4-G4P sensitivity excluding the '
                'similarity>=0.9 sibling draws (which include the exact copies) plus the '
                'near-copy subgroup; the primary E4-G4P is the content/specificity contrast',
        commands=['python3 -m leansignal.studies.test_diagnostic census --work <work>',
                  'python3 -m leansignal.studies.test_diagnostic boundary --work <work> --model <model>',
                  'python3 -m leansignal.studies.test_diagnostic diagnose --work <work> --project <cache> --workers 3',
                  'python3 -m leansignal.studies.test_diagnostic match --work <work>',
                  'python3 -m leansignal.studies.test_diagnostic filler --work <work> --model <model>',
                  'python3 -m leansignal.studies.test_diagnostic freeze --work <work>',
                  'python3 -m leansignal.harness.submit ... -- generate --work <work> --model <model> --bank <bank>',
                  'python3 -m leansignal.studies.test_diagnostic verify --work <work> --project <cache> --workers 3  # after the second generation job',
                  'python3 -m leansignal.studies.test_diagnostic analyse --work <work> --out <record>/analysis.json'],
        compute=dict(gpu_hours_cap=15, lean_cpu_hours_cap=40, lean_wall_hours_cap=12,
                     lean_workers=3, blocks=len(doc['population']) * M * len(ARMS),
                     jobs={'goedel-minif2f-test': dict(walltime_hours=6, max_seconds=19800),
                           'goedel-proofnet-test': dict(walltime_hours=9, max_seconds=30600)}),
        disclosure=dict(
            timeline='the PLAN was drafted before the census; the census and boundary ran before '
                     'the diagnose; the PLAN was edited during the diagnose to record the design '
                     'critic\'s must-fixes (population projection/floor, capture-policy wording, '
                     'sensitivity contrast, denominator, sealed-status correction). The diagnose '
                     'captures were inspected only for pipeline validation (kinds, class names, '
                     'code-hash matches, CPU times); no candidate outcome exists. **Pre-generation '
                     'amendment (2026-11-25, critic finding 2/7):** the fourth FILL arm, the '
                     'token-matched filler phase, the similarity-excluded sensitivity and the '
                     'corrected status line, added before any 337 block existed; the primary is '
                     'unchanged.',
            sealed='ProofNet#-test was read by F1 (176) and 335 calls its split open; both test '
                   'banks were read before. This diagnostic contrast was not.'),
        census_note='census.json and population.json were written before the FILL amendment, so '
                    'their `blocks` fields hold the three-arm projection (5,520); the attempt, '
                    'theorem and exclusion counts are unchanged, and the amendment block budget is '
                    'the computed 7,360 in population.counts.blocks and expected.total.blocks.',
        expected=dict(census=EXPECTED, total=EXPECTED_TOTAL, frozen_blocks=BLOCKS,
                      population_delta=dict(
                          attempts=len(doc['population']) - EXPECTED_TOTAL['population_attempts'],
                          theorems=doc['counts']['total'].get('population_theorems', 0) -
                          EXPECTED_TOTAL['population_theorems'])),
    )
    text = json.dumps(frozen, indent=1) + '\n'
    (RECORD / 'freeze.json').write_text(text)
    (work / 'freeze.json').write_text(text)
    print(str(RECORD / 'freeze.json'), 'written; commit it before any generation')


def check_freeze(work, phase, allow_missing=False):
    """Every later phase refuses after input, sample, capture, draw or population drift."""
    path = Path(work) / 'freeze.json'
    if not path.exists():
        if allow_missing:
            return
        raise SystemExit('no freeze.json: run the freeze phase first')
    frozen = json.loads(path.read_text())
    now = freeze_inputs()
    changed = sorted(k for k in frozen['inputs'] if frozen['inputs'][k] != now.get(k))
    if changed:
        raise SystemExit('%s: frozen inputs changed after the freeze: %s' % (phase, ', '.join(changed)))
    for name, h in frozen['code'].items():
        if sha256_file(REPO / name) != h:
            raise SystemExit('%s: frozen code changed after the freeze: %s' % (phase, name))
    for name, h in (('sample.jsonl', frozen['sample_sha256']),
                    ('census.json', frozen['census_sha256']),
                    ('population.json', frozen['population_sha256'])):
        if sha256_file(Path(work) / name) != h:
            raise SystemExit('%s: %s changed after the freeze' % (phase, name))
    for group in ('boundary_sha256', 'diag_sha256', 'sibling_sha256', 'filler_sha256'):
        for bank, h in frozen[group].items():
            name = '%s-%s.jsonl' % (group.split('_')[0], bank)
            if sha256_file(Path(work) / name) != h:
                raise SystemExit('%s: %s changed after the freeze' % (phase, name))
    if sha256_file(Path(work) / 'filler-meta.json') != frozen['filler_meta_sha256']:
        raise SystemExit('%s: filler-meta.json changed after the freeze' % phase)
    if frozen['module'] != sha256_file(Path(__file__).resolve()):
        raise SystemExit('%s: the module changed after the freeze' % phase)


# --- generation -----------------------------------------------------------------------------------

def gen_done(work, bank):
    return {(r['arm'], r['theorem'], r['sample'], r['k']): r
            for r in read_jsonl(Path(work) / ('gen-%s.jsonl' % bank))}


def generation_order(work, bank):
    """Attempt-complete, label-independent: theorem by seed, attempt by sample, then arms and k."""
    population, _ = load_population(work)
    by_theorem = collections.defaultdict(list)
    for r in population:
        if r['bank'] == bank:
            by_theorem[r['theorem']].append(r['sample'])
    out = []
    for n in sorted(by_theorem, key=lambda x: seed_of('e-337-order', bank, x)):
        for s in sorted(by_theorem[n]):
            for arm in ARMS:
                for k in range(M):
                    out.append((n, s, arm, k))
    return out


def arm_text(arm, diag, sibling, fill=''):
    """The arm's appended prompt text. FILL is the E4 template with the token-matched filler."""
    if arm == 'F4':
        return e.appended_text('F4', '')
    if arm == 'E4':
        return e.appended_text('E4', diag)
    if arm == 'G4P':
        return e.appended_text('E4', sibling)
    return e.appended_text('E4', fill)


def generate(args):
    import importlib.metadata
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    work = Path(args.work)
    check_freeze(work, 'generate')
    population, _ = load_population(work)
    banks = [args.bank] if args.bank else NAMES
    max_num_seqs = (args.max_num_seqs if args.max_num_seqs is not None
                    else r1.MODELS['goedel']['max_num_seqs'])
    protos = {b: json.loads((Path(BANKS[b]['run']) / 'protocol.json').read_text()) for b in banks}
    gens = {b: p['generation'] for b, p in protos.items()}
    max_len = {g['max_model_len'] for g in gens.values()}
    assert len(max_len) == 1, max_len
    assert all(g['temperature'] == 1.0 and g['top_p'] == 0.95 for g in gens.values())
    max_len = max_len.pop()
    bnds = {b: load_boundaries(work, b) for b in banks}
    diags = {b: diag_of(work, b) for b in banks}
    sibs = {b: siblings_of(work, b) for b in banks}
    fills = {b: fillers_of(work, b) for b in banks}
    for b in banks:
        for r in population:
            if r['bank'] != b:
                continue
            if (r['theorem'], r['sample']) not in bnds[b]:
                raise SystemExit('boundary row missing: %s/%d' % (r['theorem'], r['sample']))
            if bnds[b][(r['theorem'], r['sample'])].get('skipped'):
                raise SystemExit('boundary skipped: %s/%d' % (r['theorem'], r['sample']))
            d = own_diag(diags[b], r['theorem'], r['sample'])
            if not (d and e.diag_text(d)):
                raise SystemExit('capture missing: %s/%d' % (r['theorem'], r['sample']))
            if (r['theorem'], r['sample']) not in sibs[b]:
                raise SystemExit('sibling draw missing: %s/%d' % (r['theorem'], r['sample']))
    done = {b: gen_done(work, b) for b in banks}
    todo = []
    for b in banks:
        for n, s, arm, k in generation_order(work, b):
            if (arm, n, s, k) not in done[b]:
                todo.append((b, n, s, arm, k))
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
    gen_rows = {}
    for b in banks:
        run, th = bank_theorems(b)
        for n in {r['theorem'] for r in population if r['bank'] == b}:
            gen_rows[(b, n)] = {g['sample']: g for g in read_jsonl(
                run / 'gen' / BANKS[b]['split'] / (n + '.jsonl'))}

    def prompt_ids(bank, name):
        if (bank, name) not in prompt_cache:
            prompt_cache[(bank, name)] = tok.apply_chat_template(
                [{'role': 'user', 'content': bank_theorems(bank)[1][name]['prompt']}],
                tokenize=True, add_generation_prompt=True)
        return prompt_cache[(bank, name)]

    def refill():
        while todo and len(meta) < args.window:
            bank, name, s, arm, k = todo.pop(0)
            g = gen_rows[(bank, name)][s]
            b = bnds[bank][(name, s)]
            d = own_diag(diags[bank], name, s)
            sib = sibs[bank][(name, s)]
            text = arm_text(arm, e.diag_text(d), sib['wrong_diagnostic'],
                            fills[bank][(name, s)]['filler'])
            pids = prompt_ids(bank, name)
            assert len(pids) == b['prompt_tokens'], (len(pids), b['prompt_tokens'])
            add = tok.encode(text, add_special_tokens=False)
            ids = list(pids) + list(g['token_ids'][:b['prefix_tokens']]) + list(add)
            mx = max_len - len(ids)
            assert mx > 0, (bank, name, s, k, len(ids), max_len)
            rid = '%s|%s|%d|%d|%s|%d' % (bank, name, s, k, arm, time.time_ns())
            core.add_request(rid, {'prompt_token_ids': ids},
                             SamplingParams(temperature=1.0, top_p=0.95, max_tokens=mx,
                                            seed=seed_of('e-337', bank, name, s, arm, k)))
            meta[rid] = (bank, name, s, arm, k, len(ids), b['prefix_tokens'], len(add), mx,
                         time.time(), text)
    refill()
    while core.has_unfinished_requests():
        for o in core.step():
            if not o.finished:
                continue
            bank, name, s, arm, k, n_in, n_pre, n_add, mx, t0, text = meta.pop(o.request_id)
            c = o.outputs[0]
            write_line(work / ('gen-%s.jsonl' % bank), dict(
                bank=bank, theorem=name, sample=s, arm=arm, k=k, input_tokens=n_in,
                prefix_tokens=n_pre, appended_tokens=n_add, max_tokens=mx,
                output_tokens=len(c.token_ids), finish_reason=c.finish_reason, text=c.text,
                appended_text=text, seed=seed_of('e-337', bank, name, s, arm, k),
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
               max_num_seqs=max_num_seqs, max_model_len=max_len, pending_at_start=pending_at_start,
               unfinished_at_stop=len(meta), banks=banks, blocks=len(population) * M * len(ARMS),
               versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers', 'vllm')})
    (work / ('generate-%s-%d.json' % ('-'.join(SHORT[b] for b in banks), time.time_ns()))
     ).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(rec), flush=True)


def bank_texts(work, bank):
    population, _ = load_population(work)
    run = Path(BANKS[bank]['run'])
    out = {}
    for n in {r['theorem'] for r in population if r['bank'] == bank}:
        for g in read_jsonl(run / 'gen' / BANKS[bank]['split'] / (n + '.jsonl')):
            out[(n, g['sample'])] = g['text']
    return out


def verify_pending(work, bank, texts):
    th = bank_theorems(bank)[1]
    bnds = load_boundaries(work, bank)
    diags, sibs = diag_of(work, bank), siblings_of(work, bank)
    fills = fillers_of(work, bank)
    vdone = {(r['arm'], r['theorem'], r['sample'], r['k'])
             for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))}
    out = []
    for key, row in sorted(gen_done(work, bank).items()):
        arm, name, s, k = key
        if key in vdone:
            continue
        g = {'text': texts[(name, s)]}
        b = bnds[(name, s)]
        d = own_diag(diags, name, s)
        text = arm_text(arm, e.diag_text(d), sibs[(name, s)]['wrong_diagnostic'],
                        fills[(name, s)]['filler'])
        prefix = r1.prefix_of(b, g['text'])
        whole = prefix + text + row['text']
        bound = len(prefix) + len(text)
        nb = e.candidate_block(whole, bound)
        if row['finish_reason'] != 'stop':
            out.append((key, None, 'truncated'))
        elif nb is None:
            out.append((key, None, 'no_code_block'))
        else:
            code, why = full_code(th[name]['lean4_code'], '```lean4\n' + nb + '\n```')
            out.append((key, code, why))
    return out


def bank_cache(bank):
    """Test-bank verdicts under the 016 policy by code hash (identical code is not recompiled)."""
    run = Path(BANKS[bank]['run'])
    cache = {}
    for p in (run / 'verify' / BANKS[bank]['split']).glob('*.jsonl'):
        for r in read_jsonl(p):
            if 'code_sha256' in r and r.get('policy') == r1.POLICY and \
                    r.get('kind') in ('verified', 'lean_error', 'cpu_limit') and 'passed' in r:
                cache.setdefault(r['code_sha256'], dict(kind=r['kind'],
                                                        passed=r['passed'] is True, source='bank'))
    return cache


def all_generated(work, banks):
    population, _ = load_population(work)
    for bank in banks:
        want = M * len(ARMS) * sum(1 for r in population if r['bank'] == bank)
        if len(gen_done(work, bank)) < want:
            return False
    return True


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    check_freeze(work, 'verify')
    banks = [args.bank] if args.bank else NAMES
    caches = {b: bank_cache(b) for b in banks}
    for b in banks:
        for r in read_jsonl(work / ('diag-%s.jsonl' % b)):
            if r.get('code_sha256') and r.get('kind') in ('verified', 'lean_error', 'cpu_limit', 'silence'):
                caches[b].setdefault(r['code_sha256'], dict(kind=r['kind'],
                                                            passed=r['passed'] is True, source='diag'))
        for r in read_jsonl(work / ('verify-%s.jsonl' % b)):
            if r.get('code_sha256') and r.get('kind') in ('verified', 'lean_error', 'cpu_limit', 'silence'):
                caches[b].setdefault(r['code_sha256'], dict(kind=r['kind'],
                                                            passed=r['passed'] is True, source='e337'))
    names = {b: bank_theorems(b)[1] for b in banks}
    texts = {b: bank_texts(work, b) for b in banks}
    order = {(b, n, s, arm, k): i for b in banks
             for i, (n, s, arm, k) in enumerate(generation_order(work, b))}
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
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, code_sha256=h,
                                                                    kind=c['kind'],
                                                                    passed=c['passed'],
                                                                    cached=c['source']))
                    continue
                if (b, h) not in waiting:
                    fresh.append((b, h, code, key[1]))
                waiting[(b, h)].append(row)
            print('batch: %d to compile, %d rows  %.0fs' % (len(fresh), len(jobs),
                  time.monotonic() - t0), flush=True)
            for i, ((b, h, _, name), res) in enumerate(zip(
                    fresh, pool.map(_compile, [(c, names[b][n].get('theorem', n))
                                               for b, _, c, n in fresh], chunksize=1)), 1):
                caches[b][h] = dict(kind=res['kind'], passed=res['passed'], source='e337')
                for j, row in enumerate(waiting.pop((b, h))):
                    extra = dict(res, compiled=True, policy=e.POLICY) if j == 0 else dict(
                        kind=res['kind'], passed=res['passed'], cached='e337')
                    write_line(work / ('verify-%s.jsonl' % b), dict(row, code_sha256=h, **extra))
                if i % 100 == 0:
                    print('compiled %d/%d  %.0fs' % (i, len(fresh), time.monotonic() - t0), flush=True)
            cpu_used = sum(r.get('cpu') or 0 for b in banks
                           for r in read_jsonl(work / ('verify-%s.jsonl' % b)) if r.get('compiled'))
            if cpu_used > 40 * 3600 or time.monotonic() - t0 > 12 * 3600:
                (work / 'verify-stop').write_text(json.dumps(dict(
                    reason='frozen Lean cap', cpu_seconds=cpu_used,
                    wall_seconds=time.monotonic() - t0)) + '\n')
                print('frozen Lean cap reached; verify-stop written', cpu_used, flush=True)
                break
            if not args.follow:
                break


# --- analysis ------------------------------------------------------------------------------------

def contrast(blocks, a, b, banks, label):
    """Paired per-candidate pass-rate difference (a - b) in pp, theorem-clustered by bank.

    Theorems are resampled with replacement inside each bank; every selected theorem contributes all
    its blocks, so a theorem's within-cluster correlation is carried into the interval."""
    import numpy as np
    sel = [x for x in blocks if x['bank'] in banks and a in x and b in x]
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
    rng = np.random.default_rng(seed_of('e-337-boot', label))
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
                theorems=len(groups), banks=list(banks), seed=seed_of('e-337-boot', label))


def rate_ci(blocks, arm, banks, label):
    import numpy as np
    sel = [x for x in blocks if x['bank'] in banks and arm in x]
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
    rng = np.random.default_rng(seed_of('e-337-boot', label))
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


def null_mde(blocks, a='E4', b='G4P', banks=None):
    """Prospective MDE under H0: theorem-level sign-flip of the paired per-block differences.

    MDE80 = 2.802 x SD of the pooled difference over 2,000 sign-flip replicates of this fixed
    population. A design quantity, never the observed interval's half-width."""
    import numpy as np
    groups = collections.defaultdict(list)
    for x in blocks:
        if banks is not None and x['bank'] not in banks:
            continue
        if a not in x or b not in x:
            continue
        groups[(x['bank'], x['theorem'])].append(int(x[a]) - int(x[b]))
    if not groups:
        return None
    totals = np.array([sum(v) for v in groups.values()], dtype=float)
    counts = np.array([len(v) for v in groups.values()], dtype=float)
    rng = np.random.default_rng(seed_of('e-337-mde', a, b))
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
        for arm in ('E4', 'G4P'):
            classes[cls][arm + '_blocks'] += 1
            classes[cls][arm + '_passed'] += int(b[arm])
            split[e.class_split(cls)][arm + '_blocks'] += 1
            split[e.class_split(cls)][arm + '_passed'] += int(b[arm])
    out = {}
    for cls, c in sorted(classes.items()):
        out[cls] = dict(split=e.class_split(cls),
                        E4=dict(blocks=c['E4_blocks'], passed=c['E4_passed'],
                                pass_rate=c['E4_passed'] / c['E4_blocks']),
                        G4P=dict(blocks=c['G4P_blocks'], passed=c['G4P_passed'],
                                 pass_rate=c['G4P_passed'] / c['G4P_blocks']),
                        E4_minus_G4P_pp=100.0 * (c['E4_passed'] / c['E4_blocks'] -
                                                 c['G4P_passed'] / c['G4P_blocks']))
    split_out = {}
    for sp in ('shallow', 'semantic'):
        cc = collections.Counter()
        for b in blocks:
            if e.class_split(b['own_class']) != sp:
                continue
            for arm in ('E4', 'G4P'):
                cc[arm + '_blocks'] += 1
                cc[arm + '_passed'] += int(b[arm])
        if cc['E4_blocks']:
            split_out[sp] = dict(
                E4=dict(blocks=cc['E4_blocks'], passed=cc['E4_passed'],
                        pass_rate=cc['E4_passed'] / cc['E4_blocks']),
                G4P=dict(blocks=cc['G4P_blocks'], passed=cc['G4P_passed'],
                         pass_rate=cc['G4P_passed'] / cc['G4P_blocks']),
                E4_minus_G4P_pp=100.0 * (cc['E4_passed'] / cc['E4_blocks'] -
                                         cc['G4P_passed'] / cc['G4P_blocks']))
    return dict(classes=out, split=split_out)


def compute_report(work, banks):
    gen, ver, diag = [], [], []
    for bank in banks:
        gen += list(gen_done(work, bank).values())
        ver += read_jsonl(Path(work) / ('verify-%s.jsonl' % bank))
        diag += read_jsonl(Path(work) / ('diag-%s.jsonl' % bank))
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
        diagnose=dict(rows=len(diag), compiled=sum(1 for r in diag if r.get('code_sha256')),
                      cpu_seconds=sum(r.get('cpu') or 0 for r in diag),
                      wall_seconds=sum(r.get('wall') or 0 for r in diag),
                      nonempty=sum(1 for r in diag if e.diag_text(r))),
        storage_bytes=sum(files.values()), files=files,
        unavailable=['GPU utilisation', 'PBS queue wait', 'Lean slot wait', 'per-worker CPU',
                     'agent tokens'],
        note='GPU seconds are the generation records; the PBS allocation requests are 6 h '
             '(miniF2F) and 9 h (ProofNet#). Lean CPU/wall sum the compiled rows printed by the '
             'harness.')


def analyse(args):
    work = Path(args.work)
    check_freeze(work, 'analyse')
    population, doc = load_population(work)
    diags = {bank: diag_of(work, bank) for bank in NAMES}
    sibs = {bank: siblings_of(work, bank) for bank in NAMES}
    fills = {bank: fillers_of(work, bank) for bank in NAMES}
    bnds = {bank: load_boundaries(work, bank) for bank in NAMES}
    gens = {bank: {(r['arm'], r['theorem'], r['sample'], r['k']): r
                   for r in read_jsonl(work / ('gen-%s.jsonl' % bank))} for bank in NAMES}
    ver = {}
    for bank in NAMES:
        for r in read_jsonl(work / ('verify-%s.jsonl' % bank)):
            ver[(r['arm'], r['theorem'], r['sample'], r['k'])] = r
    texts, orig = {}, {}
    for bank in NAMES:
        run = Path(BANKS[bank]['run'])
        for n in {r['theorem'] for r in population if r['bank'] == bank}:
            for g in read_jsonl(run / 'gen' / BANKS[bank]['split'] / (n + '.jsonl')):
                texts[(bank, n, g['sample'])] = g['text']
                orig[(bank, n, g['sample'])] = r1.last_block(g['text'])[1]
    sample = read_jsonl(work / 'sample.jsonl')
    pool_sets = {bank: {(r['theorem'], r['sample']) for r in sample
                        if r['bank'] == bank and r['pool']} for bank in NAMES}
    prompt_bad = []
    for bank in NAMES:
        for (arm, n, s, k), row in gens[bank].items():
            d, sib = own_diag(diags[bank], n, s), sibs[bank].get((n, s))
            if not d or not sib:
                continue
            want = arm_text(arm, e.diag_text(d), sib['wrong_diagnostic'],
                            fills[bank][(n, s)]['filler'])
            if row.get('appended_text') != want:
                prompt_bad.append([arm, bank, n, s, k])
    blocks, missing, cases = [], [], []
    missing_primary = []
    for r in population:
        bank, n, s = r['bank'], r['theorem'], r['sample']
        d = own_diag(diags[bank], n, s)
        sib = sibs[bank].get((n, s))
        for k in range(M):
            row = dict(bank=bank, theorem=n, sample=s, k=k)
            have = {}
            for arm in ARMS:
                v = ver.get((arm, n, s, k))
                if v is None:
                    missing.append([arm, bank, n, s, k])
                    have[arm] = False
                else:
                    row[arm] = v.get('passed') is True
                    row['%s_kind' % arm] = v.get('kind')
                    have[arm] = True
            if not (all(have[a] for a in PRIMARY_ARMS) and d and sib):
                missing_primary.append([bank, n, s, k])
                continue
            row['own_class'] = d['diagnostic_class']
            row['source_class'] = sib['source_class']
            row['class_match'] = sib['class_match']
            row['source_sample'] = sib['source_sample']
            row['pool_sibling'] = (n, sib['source_sample']) in pool_sets[bank]
            row['sib_near'] = bool(sib.get('same_text') or
                                   (sib.get('text_similarity') or 0.0) >= 0.9)
            row['have'] = have
            blocks.append(row)
            prefix = r1.prefix_of(bnds[bank][(n, s)], texts[(bank, n, s)])
            sim, missing_block = {}, {}
            for arm in ARMS:
                if not have[arm]:
                    sim[arm], missing_block[arm] = None, None
                    continue
                grow = gens[bank].get((arm, n, s, k))
                kind = ver[(arm, n, s, k)].get('kind')
                if kind in ('truncated', 'no_code_block'):
                    sim[arm], missing_block[arm] = None, None
                    continue
                text = arm_text(arm, e.diag_text(d), sib['wrong_diagnostic'],
                                fills[bank][(n, s)]['filler'])
                nb = e.candidate_block(prefix + text + grow['text'], len(prefix) + len(text))
                sim[arm] = r1.similarity(nb, orig[(bank, n, s)].group(1)) if nb is not None else None
                missing_block[arm] = nb is None
            cases.append(dict(bank=bank, theorem=n, sample=s, k=k,
                              own_class=d['diagnostic_class'], source_class=sib['source_class'],
                              class_match=sib['class_match'],
                              passes={a: (int(row[a]) if a in row else None) for a in ARMS},
                              kinds={a: row.get('%s_kind' % a) for a in ARMS},
                              sim=sim, missing_block=missing_block))
    with open(work / 'analysis-cases.jsonl', 'w') as f:
        for c in cases:
            f.write(json.dumps(c) + '\n')
    population_theorems = len({(r['bank'], r['theorem']) for r in population})
    floor = (0.95 * EXPECTED_TOTAL['population_attempts'],
             0.95 * EXPECTED_TOTAL['population_theorems'])
    per_bank_nonempty = all(any(r['bank'] == b for r in population) for b in NAMES)
    floor_ok = (len(population) >= floor[0] and population_theorems >= floor[1] and
                per_bank_nonempty)
    prompt_bad_primary = [p for p in prompt_bad if p[0] in PRIMARY_ARMS]
    prompt_bad_secondary = [p for p in prompt_bad if p[0] in SECONDARY_ARMS]
    missing_primary_n = sum(1 for x in missing if x[0] in PRIMARY_ARMS)
    missing_secondary_n = sum(1 for x in missing if x[0] in SECONDARY_ARMS)
    # Realised token-length match of FILL: the full appended prompt of every generated FILL row
    # must have exactly E4's appended-token count for the same (bank, theorem, sample, k).
    e_tok = {(b, n, s, k): g['appended_tokens'] for b in NAMES for (a, n, s, k), g in
             gens[b].items() if a == 'E4'}
    f_tok = {(b, n, s, k): g['appended_tokens'] for b in NAMES for (a, n, s, k), g in
             gens[b].items() if a == 'FILL'}
    pairs = sorted(set(e_tok) & set(f_tok))
    deltas = [f_tok[x] - e_tok[x] for x in pairs]
    fill_len = dict(pairs=len(pairs), expected_pairs=len(population) * M,
                    exact=sum(1 for dd in deltas if dd == 0),
                    mismatch_count=sum(1 for dd in deltas if dd != 0),
                    mismatches=[list(x) + [e_tok[x], f_tok[x]] for x in pairs
                                if f_tok[x] != e_tok[x]][:20],
                    max_abs_delta=(max((abs(dd) for dd in deltas), default=None)),
                    mean_appended_tokens_e4=(sum(e_tok.values()) / len(e_tok) if e_tok else None),
                    mean_appended_tokens_fill=(sum(f_tok.values()) / len(f_tok) if f_tok else None),
                    length_match_ok=(len(pairs) == len(population) * M and
                                     all(dd == 0 for dd in deltas)),
                    note='FILL is token-matched on the full appended prompt (cue+label+text+'
                         'heading), not on the isolated body; a mismatch makes the FILL '
                         'secondaries INCOMPLETE, never the primary.')
    secondary_ok = (not missing_secondary_n and not prompt_bad_secondary and
                    fill_len['length_match_ok'])
    incomplete_primary = bool(missing_primary_n) or bool(prompt_bad_primary) or not floor_ok
    coverage = dict(attempts=len(population), attempts_expected=EXPECTED_TOTAL['population_attempts'],
                    theorems=population_theorems, theorems_expected=EXPECTED_TOTAL['population_theorems'],
                    floor_ok=floor_ok, blocks_expected=len(population) * M,
                    blocks_complete=len(blocks), missing=missing[:100],
                    missing_count=len(missing), missing_primary=missing_primary_n,
                    missing_secondary=missing_secondary_n,
                    missing_primary_keys=missing_primary[:100],
                    missing_primary_key_count=len(missing_primary),
                    prompt_bad=prompt_bad[:100], prompt_bad_count=len(prompt_bad),
                    prompt_bad_primary=len(prompt_bad_primary),
                    prompt_bad_secondary=len(prompt_bad_secondary),
                    attempt_coverage=(len(blocks) / (len(population) * M)) if population else 0.0,
                    secondary_ok=secondary_ok)
    boundary_stats = {}
    for bank in NAMES:
        br = read_jsonl(work / ('boundary-%s.jsonl' % bank))
        boundary_stats[bank] = dict(rows=len(br), skipped=sum(1 for r in br if 'skipped' in r),
                                    exact=sum(1 for r in br if r.get('exact')),
                                    decode_matches_text=sum(1 for r in br
                                                            if r.get('decode_matches_text')))
    rates = {}
    for name, banks in ((None, NAMES),) + tuple((b, [b]) for b in NAMES):
        label = 'goedel' if name is None else name
        rates[label] = {arm: rate_ci(blocks, arm, banks, '%s|%s' % (label, arm))
                        if blocks else None for arm in ARMS}
    incomplete = incomplete_primary
    out = dict(analysis='337-diagnostic-test', date=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               status='DONE' if not incomplete else 'INCOMPLETE',
               boundary=boundary_stats,
               population=dict(attempts=len(population), counts=doc['counts'],
                               digest=doc['digest']),
               exclusions=doc['exclusions'], matching=doc['matching'], captures=doc['captures'],
               coverage=coverage, rates=rates, compute=compute_report(work, NAMES),
               freeze=dict(created=json.loads((work / 'freeze.json').read_text())['created'],
                           module_matches_freeze=True,
                           inputs=json.loads((work / 'freeze.json').read_text())['inputs']))
    if incomplete:
        out['verdict'] = 'INCOMPLETE'
        reasons = []
        if missing_primary_n:
            reasons.append('%d missing E4/G4P rows over %d paired attempts'
                           % (missing_primary_n, len(missing_primary)))
        if prompt_bad_primary:
            reasons.append('%d E4/G4P prompt/arm mismatches' % len(prompt_bad_primary))
        if not floor_ok:
            reasons.append('population floor: %d attempts / %d theorems (need >=%d / >=%d); '
                           'both banks non-empty=%s'
                           % (len(population), population_theorems, floor[0], floor[1],
                              per_bank_nonempty))
        out['not_claimed'] = ['INCOMPLETE (%s): no verdict is claimed.' % '; '.join(reasons)]
        Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
        print(json.dumps(dict(status='INCOMPLETE', coverage=coverage), indent=1, default=float))
        return
    primary = contrast(blocks, 'E4', 'G4P', NAMES, 'E4-G4P|goedel')
    mde = null_mde(blocks, 'E4', 'G4P')
    mdes = {bank: null_mde(blocks, 'E4', 'G4P', banks=[bank]) for bank in NAMES}
    if primary['lo_pp'] > 0:
        verdict = 'DIAGNOSTIC HELPS (E4 > G4P)'
    elif primary['hi_pp'] < 0:
        verdict = 'DIAGNOSTIC HURTS (E4 < G4P)'
    else:
        verdict = 'NO DETECTABLE EFFECT'
    contrasts = {'E4-G4P|goedel': primary}
    for bank in NAMES:
        for a, b in (('E4', 'G4P'), ('E4', 'F4'), ('G4P', 'F4'), ('E4', 'FILL'),
                     ('FILL', 'F4'), ('G4P', 'FILL')):
            key = '%s-%s|%s' % (a, b, bank)
            contrasts[key] = contrast(blocks, a, b, [bank], key)
    for a, b in (('E4', 'F4'), ('G4P', 'F4'), ('E4', 'FILL'), ('FILL', 'F4'),
                 ('G4P', 'FILL')):
        key = '%s-%s|goedel' % (a, b)
        contrasts[key] = contrast(blocks, a, b, NAMES, key)
    # Pre-registered secondaries for the length decomposition (never the headline): a long
    # content-free message vs the cue (FILL-F4) and the diagnostic vs a matched-length filler
    # (E4-FILL); G4P-FILL is descriptive. Same estimator and MDE rule as the primary.
    mde_fill = ({label: null_mde(blocks, a, b) for label, (a, b) in
                 (('E4-FILL', ('E4', 'FILL')), ('FILL-F4', ('FILL', 'F4')))}
                if secondary_ok else None)
    same = [b for b in blocks if b['class_match']]
    fallback = [b for b in blocks if not b['class_match']]
    contrasts['E4-G4P|same_class'] = contrast(same, 'E4', 'G4P', NAMES, 'E4-G4P|same_class')
    contrasts['E4-G4P|fallback'] = contrast(fallback, 'E4', 'G4P', NAMES, 'E4-G4P|fallback')
    pool_only = [b for b in blocks if b['pool_sibling']]
    supplemental = [b for b in blocks if not b['pool_sibling']]
    contrasts['E4-G4P|pool_only'] = contrast(pool_only, 'E4', 'G4P', NAMES, 'E4-G4P|pool_only')
    contrasts['E4-G4P|supplemental'] = contrast(supplemental, 'E4', 'G4P', NAMES,
                                               'E4-G4P|supplemental')
    near_excluded = [b for b in blocks if not b['sib_near']]
    near_copy = [b for b in blocks if b['sib_near']]
    contrasts['E4-G4P|similarity_excluded'] = contrast(near_excluded, 'E4', 'G4P', NAMES,
                                                       'E4-G4P|similarity_excluded')
    contrasts['E4-G4P|near_copy'] = contrast(near_copy, 'E4', 'G4P', NAMES,
                                            'E4-G4P|near_copy')
    near_banks = dict(collections.Counter(b['bank'] for b in near_copy))
    near_class = dict(collections.Counter('same_class' if b['class_match'] else 'fallback'
                                         for b in near_copy))
    sensitivity = dict(
        pool_only=dict(attempts=len({(b['bank'], b['theorem'], b['sample']) for b in pool_only}),
                       theorems=len({(b['bank'], b['theorem']) for b in pool_only}),
                       contrast=contrasts['E4-G4P|pool_only']),
        supplemental=dict(attempts=len({(b['bank'], b['theorem'], b['sample']) for b in supplemental}),
                          theorems=len({(b['bank'], b['theorem']) for b in supplemental}),
                          contrast=contrasts['E4-G4P|supplemental']),
        similarity_excluded=dict(
            dropped_blocks=len(near_copy),
            dropped_attempts=len({(b['bank'], b['theorem'], b['sample']) for b in near_copy}),
            dropped_theorems=len({(b['bank'], b['theorem']) for b in near_copy}),
            dropped_by_bank=near_banks, dropped_by_class=near_class,
            remaining_blocks=len(near_excluded),
            remaining_attempts=len({(b['bank'], b['theorem'], b['sample']) for b in near_excluded}),
            remaining_theorems=len({(b['bank'], b['theorem']) for b in near_excluded}),
            rule='own and sibling truncated diagnostic texts have similarity >= 0.9 '
                 '(which includes the exact copies)',
            estimand='a treatment-defined subpopulation, not a bias correction; never the primary',
            contrast=contrasts['E4-G4P|similarity_excluded']),
        near_copy=dict(blocks=len(near_copy),
                       attempts=len({(b['bank'], b['theorem'], b['sample']) for b in near_copy}),
                       theorems=len({(b['bank'], b['theorem']) for b in near_copy}),
                       by_bank=near_banks, by_class=near_class,
                       contrast=contrasts['E4-G4P|near_copy']))
    near = {}
    for bank in NAMES:
        for arm in ARMS:
            xs = [c for c in cases if c['bank'] == bank]
            usable = [c for c in xs if c['kinds'][arm] not in (None, 'truncated', 'no_code_block')]
            sims = [c['sim'][arm] for c in usable]
            near['%s|%s' % (bank, arm)] = dict(
                blocks=len(usable),
                near_copies=sum(1 for v in sims if v is not None and v >= r1.NEAR_COPY),
                exact_copies=sum(1 for v in sims if v == 1.0),
                no_new_block=sum(1 for c in usable if c['missing_block'][arm]),
                truncated=sum(1 for c in xs if c['kinds'][arm] == 'truncated'),
                no_code_block=sum(1 for c in xs if c['kinds'][arm] == 'no_code_block'),
                passed=sum(1 for c in xs if c['passes'][arm]))
    out.update(verdict=verdict, primary=primary, mde=mde, mde_per_bank=mdes,
               secondary_status=('DONE' if secondary_ok else 'INCOMPLETE'),
               mde_secondaries=mde_fill, filler_length=fill_len,
               sensitivity=sensitivity,
               population_theorems=population_theorems,
               reading=dict(primary='E4 - G4P per-candidate pass rate on the frozen population',
                            point_pp=primary['point_pp'], lo_pp=primary['lo_pp'],
                            hi_pp=primary['hi_pp'],
                            interval='theorem-clustered paired bootstrap, stratified by bank, '
                                     '2000 reps, 95% percentile',
                            rule='HELPS iff the interval is entirely above 0; HURTS iff entirely '
                                 'below 0; otherwise NO DETECTABLE EFFECT (never "no effect")',
                            mde80_pp=mde['mde80_pp'],
                            mde_label='prospective, theorem-level sign-flip null on this '
                                      'population; not the observed interval',
                            secondaries='FILL-F4 (a long neutral message vs the bare cue: '
                                        'length/presence), E4-FILL (the own Lean diagnostic vs a '
                                        'matched-length neutral English message: a diagnostic-text '
                                        'bundle including format and relevance, not a pure '
                                        'content effect; read only while '
                                        'filler_length.length_match_ok), G4P-FILL (length-'
                                        'mismatched, descriptive); E4-G4P is also reported '
                                        'excluding and within the similarity>=0.9 sibling draws. '
                                        'The primary E4-G4P is the content/specificity contrast; '
                                        'the FILL components are dependent by the identity '
                                        'E4-F4 = (E4-FILL) + (FILL-F4)'),
               contrasts=contrasts, class_tables=class_tables(blocks), near_copies=near,
               not_claimed=['No number enters paper/ or the abstract from this run without a '
                            'separate decision; record and talk only.',
                            'ProofNet#-test was generated once under 145 but its outcomes were '
                            'read by F1 (176) and its split is open (335); miniF2F-test was read '
                            'before too. Both test banks have been read; this diagnostic contrast '
                            'has not. A positive is a held-out contrast on previously read banks, '
                            'not a sealed-bank replication.',
                            'This is a fresh four-arm generation (F4, E4, G4P, FILL with e-337 '
                            'seeds), not a re-analysis of 213b blocks; there is no G4 foreign arm, '
                            'so 213b\'s E4 - G4 and G4P - G4 decomposition is not replicated. FILL '
                            'is a neutral task-irrelevant English message matched on the full '
                            'appended prompt token count, not a natural diagnostic: E4 - FILL mixes '
                            'the diagnostic text with Lean-vs-English format and relevance, and '
                            'FILL - F4 measures the filler own effect. The two components are '
                            'dependent by the identity E4 - F4 = (E4 - FILL) + (FILL - F4); they '
                            'are not independent evidence, and the primary E4 - G4P remains the '
                            'content/specificity contrast.',
                            'This tests the message channel at a fixed prefix and one final block, '
                            'not multi-turn repair or the planning channel.'])
    Path(args.out).write_text(json.dumps(out, indent=1, default=float) + '\n')
    print(json.dumps(dict(verdict=verdict, primary=primary, mde=mde), indent=1, default=float))


# --- self-test -----------------------------------------------------------------------------------

def self_test():
    # 213b's appended templates, exactly
    d = 'Candidate.lean:1:1: error: boom'
    assert e.appended_text('F4', '') == '\n\n' + e.CUE + CANON
    assert e.appended_text('E4', d) == '\n\n' + e.CUE + '\n\n' + e.DIAG_LABEL + '\n\n' + d + CANON
    assert arm_text('F4', d, d) == e.appended_text('F4', '')
    assert arm_text('E4', d, 'sib') == e.appended_text('E4', d)
    assert arm_text('G4P', d, 'sib') == e.appended_text('E4', 'sib')
    # FILL uses the E4 template with its own token-matched filler, never the diagnostic or sibling
    assert arm_text('FILL', d, 'sib', 'a filler') == e.appended_text('E4', 'a filler')
    assert arm_text('FILL', d, 'sib', 'a filler') != arm_text('E4', d, 'sib')
    assert len(ARMS) == 4 and BLOCKS == 920 * M * 4
    assert set(PRIMARY_ARMS) | set(SECONDARY_ARMS) == set(ARMS)
    # the filler corpus is task-irrelevant and the FILL arm ignores the diagnostic and sibling text
    corpus = filler_source().lower()
    assert len(corpus.split()) > 500
    for bad in ('lean', 'proof', 'theorem', 'goal', 'compile', 'checker', 'error', 'candidate'):
        assert bad not in corpus, bad
    assert arm_text('FILL', d, 'sib', 'neutral text') == e.appended_text('E4', 'neutral text')
    # the capture truncation, 213's rule
    msgs = '\n'.join('Candidate.lean:%d:1: error: e%d' % (i, i) for i in range(8))
    tr = e.truncate_diag(e.normalise_diag(msgs))
    assert tr.count('error:') == 6 and len(tr) <= e.DIAG_CHARS, tr
    assert e.error_class('Candidate.lean:1:1: error: unsolved goals') == 'unsolved_goals'
    assert e.class_split('unsolved_goals') == 'semantic'
    # 213b's sibling rule: same class first, then closest truncated length, deterministic tie-break
    own = dict(bank='b', theorem='t', sample=0, cls='unsolved_goals', text='x' * 50)
    cand = [dict(bank='b', theorem='t', sample=1, cls='type_mismatch', text='x' * 51),
            dict(bank='b', theorem='t', sample=2, cls='unsolved_goals', text='x' * 70)]
    src, match = g4.choose_sibling(own, cand)
    assert match and src['sample'] == 2
    src2, match2 = g4.choose_sibling(own, cand[:1])
    assert not match2 and src2['sample'] == 1
    # a paired contrast and MDE on a toy population: E4 always passes, G4P never
    blocks = [dict(bank='goedel-minif2f-test', theorem='t%d' % i, sample=0, k=0, E4=True, G4P=False)
              for i in range(5)]
    c = contrast(blocks, 'E4', 'G4P', ['goedel-minif2f-test'], 'toy')
    assert abs(c['point_pp'] - 100.0) < 1e-9 and c['lo_pp'] > 0, c
    fill_blocks = [dict(bank='goedel-minif2f-test', theorem='t%d' % i, sample=0, k=0,
                        E4=True, FILL=True, F4=False) for i in range(5)]
    cf = contrast(fill_blocks, 'E4', 'FILL', ['goedel-minif2f-test'], 'toy_fill')
    assert cf['point_pp'] == 0.0 and cf['lo_pp'] <= 0 <= cf['hi_pp'], cf
    m = null_mde(blocks, 'E4', 'G4P')
    assert m['mde80_pp'] > 0
    # block extraction is anchored at the appended fence, never a prefix fence
    text = 'plan\n```lean4\nold\n```\n\n' + e.CUE + CANON + 'theorem t : True := by trivial\n```\n'
    nb = e.candidate_block(text, len('plan\n```lean4\nold\n```\n\n') + len(e.CUE + CANON))
    assert nb == 'theorem t : True := by trivial', nb
    # seeds are deterministic and distinct per arm/k
    assert seed_of('e-337', 'b', 't', 0, 'E4', 0) == seed_of('e-337', 'b', 't', 0, 'E4', 0)
    assert seed_of('e-337', 'b', 't', 0, 'E4', 0) != seed_of('e-337', 'b', 't', 0, 'G4P', 0)
    print('test_diagnostic self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    for name in ('census', 'boundary', 'diagnose', 'match', 'filler', 'freeze', 'generate',
                 'verify', 'analyse', 'check-freeze'):
        s = sub.add_parser(name)
        s.add_argument('--work', required=True)
        s.add_argument('--model', default='models/Goedel-LM__Goedel-Prover-V2-8B')
        s.add_argument('--project')
        s.add_argument('--workers', type=int, default=3)
        s.add_argument('--follow', action='store_true')
        s.add_argument('--poll', type=float, default=60)
        s.add_argument('--bank', choices=NAMES)
        s.add_argument('--out')
        s.add_argument('--max-seconds', type=float, default=16200)
        s.add_argument('--max-num-seqs', type=int, default=None,
                       help='engine concurrency; default is the frozen value (18). The GPU cluster\'s KV '
                            'cache holds 184,448 tokens, so a 40,960-token engine fits 4')
        s.add_argument('--window', type=int, default=18)
    s = sub.add_parser('self-test')
    a = p.parse_args()
    if a.phase == 'self-test':
        return self_test()
    if a.phase == 'check-freeze':
        return check_freeze(a.work, 'check-freeze')
    fn = dict(census=census, boundary=boundary, diagnose=diagnose, match=match, filler=filler,
              freeze=freeze, generate=generate, verify=verify, analyse=analyse)[a.phase]
    if a.phase in ('boundary', 'filler', 'generate'):
        assert a.model
    if a.phase in ('diagnose', 'verify'):
        assert a.project, '--project <staged Lean cache> is required'
    if a.phase == 'analyse':
        assert a.out, '--out <record>/analysis.json is required'
    return fn(a)


if __name__ == '__main__':
    main()
