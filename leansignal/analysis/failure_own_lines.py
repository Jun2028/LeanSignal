#!/usr/bin/env python3
"""390: the refused line against its own proof's accepted same-command lines.

The 386 map compares a failed attempt's line at Lean's first printed error with a *passing*
attempt's line at the same relative position. The two lines are usually different tactics in
different proofs, so the gap mixes the failure with the choice of line. 386i held the first
word fixed but still compared two attempts. This read holds the attempt too: for a target line,
the reference set is the *same attempt*'s earlier lines that wrote the same first word and have a
line length within 2 tokens. Every reference is accepted by Lean by construction: it precedes the
first printed error, or the whole passing proof checked.

Statistic. For a target line, `delta` = mean per-token log-probability over the first-word tokens
(the 386i word window; a token straddling the word's start or end is in it) minus the same mean
over the reference lines. Two pre-registered tests, both negative under a mark, both on refused tactic steps:
  1. within-attempt contrast (primary) on every aligned failed attempt that has one: the case
     against the attempt's own latest reference within +-2% of its position (the 386 plant band)
     taken as a pseudo-target, D2 = delta(case) - delta(pseudo), where the pseudo's own delta
     uses its own reference set;
  2. plant-controlled difference-in-differences (secondary) on the pairs whose failed line and
     whose plant's aligned line both have a usable reference set: D = delta(failure) -
     delta(plant).
Each is tested with a 95% theorem-clustered bootstrap (2,000 replicates, seed 390); the line
window, the class cells and the never-solved cell are descriptive.

Population: the four miniF2F banks of 359/365 through 386g's frozen derivation
(`failure_within_attempt.derive_bank`), mirrored here so the line grid and its words are read in
the same pass; `failure_within_attempt.verify_derivation` proves the mirror against the frozen
386 pair map before the read. The population phase reads no signal value: it opens each saved
array only for its length, because an attempt without a complete array cannot be read.

Commands:
  population --out P                 population, words and reference sets; no signal value read
  freeze --out F                     hash this module, the plan, the banks' inputs and the population
  read --population P --freeze F --out O   the frozen read
  check --record R --population P --freeze F   re-run into a temp folder and compare
  self-test                          word window, reference rules, delta and bootstrap checks
CPU only; no GPU, Lean or model call. Token spend by the reading agent is unmetered on this
host: unavailable, not zero.
"""
import argparse
import collections
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import error_localisation as E  # noqa: E402
from leansignal.analysis import failure_within_attempt as W  # noqa: E402
from leansignal.analysis.failure_map import (BAND, SIBS, align, bank_inputs,  # noqa: E402
                                              cell_stats, family_of, key, line_records)
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes  # noqa: E402
from leansignal.harness.rollouts import full_code, read_jsonl  # noqa: E402

BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test',
         'goedel-minif2f', 'deepseek-minif2f')
POS_BAND = BAND              # +-2% relative position, the 386 plant band
LEN_TOL = 2                  # whole-line token tolerance of the length match
BOOT, SEED = 2000, 390
WINDOWS = ('word', 'line')
PRIMARY = 'within_pseudo_word'
PAIRS = Path('work/leansignal-386/data-printed/pairs.json')
POP = Path('work/leansignal-390/population.json')
MAP = ROOT / 'experiments' / '386-failure-map' / 'map.json'
PLAN = ROOT / 'experiments' / '390-own-lines' / 'PLAN.md'
RECORD = ROOT / 'experiments' / '390-own-lines'
RESULT = RECORD / 'analysis.json'
CONVENTION = 'printed'
DEFINITION = (
    'The refused line\'s mean per-token log-probability over its first-word tokens, minus the '
    'same mean over the earlier lines of the same attempt that wrote the same first word and have '
    'a line length within 2 tokens. Reference lines are accepted by Lean by construction (they '
    'precede the first printed error, or the whole passing proof checked). A negative delta means '
    'the refused line is less likely than the attempt\'s own accepted same-command lines. '
    'Descriptive; the two pre-registered tests are the within-attempt pseudo-target contrast and '
    'the plant-controlled difference-in-differences, both on refused tactic steps, both negative '
    'under a mark.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def word_run(text):
    """(i, j) byte range of the line's first whitespace-delimited run, or None."""
    raw = text.encode()
    i = 0
    while i < len(raw) and raw[i] in b' \t':
        i += 1
    j = i
    while j < len(raw) and raw[j] not in b' \t':
        j += 1
    return None if j <= i else (i, j)


def word_offsets(pieces, text):
    """(i0, i1) offsets inside `pieces` of the tokens overlapping the line's first word.

    `pieces` are the line's own saved token bytes; the last one can run past the line (a token
    can carry the newline), so only the word's byte range is read. A token that straddles the
    word's start or end is part of the word: the 386i window."""
    run = word_run(text)
    if run is None:
        return None
    i, j = run
    starts, off = [], 0
    for p in pieces:
        starts.append(off)
        off += len(p)
    inside = [k for k, p in enumerate(pieces) if starts[k] < j and starts[k] + len(p) > i]
    return (inside[0], inside[-1] + 1) if inside else None


def layout_of(g, tb):
    """(grid, words) of one attempt: the 386 line grid and each line's word window."""
    grid = line_records(g, tb)
    if not grid:
        return None, None
    pieces = [tb.get(t) for t in g['token_ids']]
    if any(p is None for p in pieces):
        return None, None
    return grid, [word_offsets(pieces[b:en], text) for (_r, _b, b, en, text) in grid]


def targets_of_attempt(name, sample, grid, words, line, n, cls, population, role):
    """One target dict for a line plus its reference sets inside the same attempt."""
    if grid is None or words is None or line is None or not (0 <= line < len(grid)):
        return None
    _raw, b, st, en, text = grid[line]
    rel = b / n
    if words[line] is None:
        return dict(role=role, name=name, sample=sample, population=population, cls=cls,
                    line=line, rel=rel, n=n, span=[st, en], word=None, word_span=None,
                    n_tokens=en - st, refs=[], pseudo=None, ineligible='no-word')
    run = word_run(text)
    word = text.encode()[run[0]:run[1]]

    def references(target_line, target_len, near=None):
        out = []
        for j in range(target_line):
            if words[j] is None:
                continue
            _rj, bj, stj, enj, tj = grid[j]
            if tj.encode()[word_run(tj)[0]:word_run(tj)[1]] != word:
                continue
            if abs((enj - stj) - target_len) > LEN_TOL:
                continue
            if near is not None and abs(bj / n - near) > POS_BAND:
                continue
            out.append(dict(line=j, rel=bj / n, span=[stj, enj],
                            word_span=[stj + words[j][0], stj + words[j][1]],
                            n_tokens=enj - stj))
        return out

    refs = references(line, en - st)
    pseudo = None
    near = [r for r in refs if abs(r['rel'] - rel) <= POS_BAND]
    if near:
        last = near[-1]
        own = references(last['line'], last['n_tokens'])
        if own:
            pseudo = dict(last, refs=own)
    return dict(role=role, name=name, sample=sample, population=population, cls=cls,
                line=line, rel=rel, n=n, span=[st, en], word=word.decode(errors='replace'),
                word_span=[st + words[line][0], st + words[line][1]], n_tokens=en - st,
                refs=refs, pseudo=pseudo)


def collect_bank(bank):
    """The 386g derivation plus, per target, its word window and reference sets.

    Mirrors `failure_within_attempt.derive_bank` stem for stem; that module's
    `verify_derivation` proves the mirror against the frozen pair map after this has run."""
    cfg = E.BANKS[bank]
    run, split = Path(cfg['run']), cfg['split']
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict, gens = {}, {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            gens[(p.stem, str(g['sample']))] = g
    tb = token_bytes(TOKENIZERS[family_of(bank)])
    okf = W.arrays_ok(bank)
    passed, outcomes = collections.defaultdict(list), {}
    for (name, s), g in gens.items():
        v = verdict.get((name, s))
        if v is None:
            raise SystemExit('no verifier row for %s/%s' % (name, s))
        if g['finish_reason'] != 'stop':
            continue
        code, _ = full_code(names[name]['lean4_code'], g['text'])
        if code is None or v.get('code_sha256') != E.sha_text(code):
            continue
        outcomes[(name, s)] = (g, code, v)
        if v.get('passed'):
            passed[name].append(s)
    rows, y, lines, sizes, targets, messages = [], collections.Counter(), {}, {}, [], {}
    layouts = {}

    def layout(name, sample):
        k = key(name, sample)
        if k not in layouts:
            layouts[k] = layout_of(gens[(name, sample)], tb)
        return layouts[k]

    for (name, s), (g, code, v) in sorted(outcomes.items()):
        if v.get('passed'):
            continue
        y['failed'] += 1
        g2 = dict(g, _messages=v.get('messages') or '')
        got, reason = align(g2, code, tb)
        if got is None:
            y[reason] += 1
            continue
        n = len(g['token_ids'])
        if okf(name, s) != n:
            y['failure_no_arrays'] += 1
            continue
        rel = got['rel']
        msgs = v.get('messages') or ''
        messages[(name, str(s))] = msgs
        cls = W.class_in(msgs, CONVENTION)
        grid, words = layout(name, s)
        sibs = []
        for s2 in sorted(passed.get(name, []), key=int):
            gp = gens.get((name, s2))
            if gp is None or gp['finish_reason'] != 'stop':
                continue
            if okf(name, s2) != len(gp['token_ids']):
                continue
            grid2 = line_records(gp, tb)
            if not grid2:
                continue
            n2 = len(gp['token_ids'])
            j = min(range(len(grid2)), key=lambda k: abs(grid2[k][1] / n2 - rel))
            b2 = grid2[j][1]
            if abs(b2 / n2 - rel) > BAND:
                continue
            sibs.append(dict(sample=str(s2), n=n2, target=b2, line=j, rel=b2 / n2,
                             prompt_tokens=int(gp['prompt_tokens'])))
            if len(sibs) >= SIBS:
                break
        population = 'in-map' if sibs else ('band' if passed.get(name) else 'never-solved')
        t = targets_of_attempt(name, str(s), grid, words, got['line'], n, cls, population,
                               'failure')
        if t is not None:
            targets.append(t)
        for sib in sibs:
            grid2, words2 = layout(name, sib['sample'])
            p = targets_of_attempt(name, sib['sample'], grid2, words2, sib['line'], sib['n'],
                                   None, 'in-map', 'plant')
            if p is not None:
                p['pair_sample'] = str(s)
                targets.append(p)
        if not sibs:
            y['no_sibling'] += 1
            continue
        row = dict(name=name, sample=str(s), n=n, prompt_tokens=int(g['prompt_tokens']),
                   target=got['target'], line=got['line'], rel=rel,
                   span=[got['grid'][got['line']][2], got['grid'][got['line']][3]],
                   sibs=sibs)
        rows.append(row)
        y['ok'] += 1
        for name2, sample2, grid2, n2, ptok2 in (
                [(name, str(s), got['grid'], n, int(g['prompt_tokens']))] +
                [(name, x['sample'], layout(name, x['sample'])[0], x['n'], x['prompt_tokens'])
                 for x in sibs]):
            k2 = key(name2, sample2)
            if k2 not in lines:
                lines[k2] = [[int(b), int(st), int(en)] for _, b, st, en, _ in grid2]
            if k2 not in sizes:
                sizes[k2] = [int(ptok2), int(n2)]
    y['unique_samples'] = len(lines)
    return dict(rows=rows, yield_=dict(y), lines=lines, sizes=sizes, targets=targets,
                messages=messages)


def build():
    """Every bank's derivation, guarded against the frozen pair map, and all targets."""
    derived, targets, messages = {}, [], {}
    for bank in BANKS:
        d = collect_bank(bank)
        derived[bank] = d
        messages[bank] = d.pop('messages')
        for t in d.pop('targets'):
            t['bank'] = bank
            targets.append(t)
    W.verify_derivation(derived, messages, PAIRS, MAP)
    return derived, targets


def counts_of(targets):
    """Eligibility and population counts; no signal value is read."""
    c = collections.Counter()
    for t in targets:
        c['%s_targets' % t['role']] += 1
        c['%s_with_refs' % t['role']] += 1 if t['refs'] else 0
        c['%s_no_word' % t['role']] += 1 if t.get('ineligible') else 0
        if t['pseudo']:
            c['%s_with_pseudo' % t['role']] += 1
        if t['role'] == 'failure':
            c['pop_%s' % t['population']] += 1
            if t['refs']:
                c['pop_%s_with_refs' % t['population']] += 1
                c['cls_%s_with_refs' % t['cls']] += 1
            if t['pseudo']:
                c['pop_%s_with_pseudo' % t['population']] += 1
                c['cls_%s_with_pseudo' % t['cls']] += 1
    return {k: int(v) for k, v in sorted(c.items())}


def write_population(path):
    derived, targets = build()
    doc = dict(definition=DEFINITION, pos_band=POS_BAND, len_tol=LEN_TOL,
               class_convention=CONVENTION, banks=list(BANKS), sibs=SIBS,
               counts=counts_of(targets),
               yields={b: derived[b]['yield_'] for b in BANKS},
               targets=sorted(targets, key=lambda t: (t['bank'], t['role'], t['name'],
                                                      t['sample'], t['line'])))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w') as fh:
        json.dump(doc, fh, sort_keys=True, separators=(',', ':'))
    print(json.dumps(doc['counts'], indent=1, sort_keys=True))
    return doc


def load_population(path):
    doc = json.loads(Path(path).read_text())
    if doc.get('pos_band') != POS_BAND or doc.get('len_tol') != LEN_TOL or \
            doc.get('class_convention') != CONVENTION:
        raise SystemExit('population file is not this module\'s frozen population')
    return doc


# --- the read ---------------------------------------------------------------

def span_mean(arr, span):
    lo, hi = int(span[0]), int(span[1])
    if hi <= lo or hi > len(arr):
        return None
    v = float(np.mean(arr[lo:hi]))
    return v if np.isfinite(v) else None


def delta_of(target, arr, window):
    """delta, the target mean, the references' mean and their count, or None."""
    if window == 'word':
        if target.get('word_span') is None or not target.get('refs'):
            return None
        tv = span_mean(arr, target['word_span'])
        vals = [span_mean(arr, r['word_span']) for r in target['refs']]
    else:
        tv = span_mean(arr, target['span'])
        vals = [span_mean(arr, r['span']) for r in target['refs']]
    if tv is None or not vals or any(v is None for v in vals):
        return None
    return tv - float(np.mean(vals)), tv, float(np.mean(vals)), len(vals)


def read_targets(targets):
    """target key -> the four window readings of one target."""
    cache, vals = {}, {}
    for t in targets:
        ck = (t['bank'], t['name'], t['sample'])
        if ck not in cache:
            path = Path(E.BANKS[t['bank']]['features']) / \
                ('%s.%s.npz' % (t['name'], t['sample']))
            cache[ck] = np.load(path)['logprob'] if path.exists() else None
        arr = cache[ck]
        if arr is None:
            continue
        row = {}
        for window in WINDOWS:
            d = delta_of(t, arr, window)
            if d is not None:
                row[window], row[window + '_mean'], row[window + '_ref'], \
                    row[window + '_nref'] = d
            p = t.get('pseudo')
            if p and p.get('word_span') is not None and p.get('refs'):
                dp = delta_of(dict(span=p['span'], word_span=p['word_span'], refs=p['refs']),
                              arr, window)
                if dp is not None:
                    row['pseudo_' + window] = dp[0]
                    row['pseudo_' + window + '_mean'] = dp[1]
        vals[target_id(t)] = row
    return vals


def target_id(t):
    return (t['bank'], t['role'], t['name'], t['sample'], t.get('pair_sample'), t['line'],
            t['population'], t['cls'])


def cell(cell_map, rng):
    """Theorem-clustered mean and interval, with the 80% minimum detectable effect beside it."""
    st = cell_stats(cell_map, rng)
    if st is not None:
        st['mde80'] = 2.8 * (st['hi'] - st['lo']) / 3.92
    return st


def read_doc(population, targets):
    vals = read_targets(targets)
    rng = np.random.default_rng(SEED)
    plants = collections.defaultdict(list)
    for t in targets:
        if t['role'] == 'plant':
            plants[(t['bank'], t['name'], t['pair_sample'])].append(t)
    out = dict(counts=population['counts'], tests={}, cells={}, vocabulary=dict(
        windows=list(WINDOWS), primary=PRIMARY, boot=BOOT, seed=SEED, pos_band=POS_BAND,
        len_tol=LEN_TOL, definition=DEFINITION))
    for window in WINDOWS:
        # secondary: plant-controlled difference-in-differences
        diff, comp = collections.defaultdict(list), collections.defaultdict(
            lambda: collections.defaultdict(list))
        by_class, n_pairs = collections.defaultdict(lambda: collections.defaultdict(list)), 0
        for t in targets:
            if t['role'] != 'failure' or not t['refs']:
                continue
            r = vals.get(target_id(t)) or {}
            if r.get(window) is None:
                continue
            for p in plants.get((t['bank'], t['name'], t['sample']), []):
                rp = vals.get(target_id(p)) or {}
                if rp.get(window) is None:
                    continue
                d = r[window] - rp[window]
                diff[t['name']].append(d)
                comp['failure'][t['name']].append(r[window])
                comp['plant'][t['name']].append(rp[window])
                by_class[t['cls']][t['name']].append(d)
                n_pairs += 1
        out['tests']['plant_did_' + window] = dict(
            n_pairs=n_pairs, difference=cell(diff, rng),
            failure=cell(comp['failure'], rng), plant=cell(comp['plant'], rng),
            by_class={c: cell(v, rng) for c, v in sorted(by_class.items())})
        # primary: within-attempt pseudo-target
        diff, comp = collections.defaultdict(list), collections.defaultdict(
            lambda: collections.defaultdict(list))
        by_pop, by_class = collections.defaultdict(lambda: collections.defaultdict(list)), \
            collections.defaultdict(lambda: collections.defaultdict(list))
        for t in targets:
            if t['role'] != 'failure' or not t['pseudo']:
                continue
            r = vals.get(target_id(t)) or {}
            if r.get(window) is None or r.get('pseudo_' + window) is None:
                continue
            d = r[window] - r['pseudo_' + window]
            diff[t['name']].append(d)
            comp['case'][t['name']].append(r[window])
            comp['pseudo'][t['name']].append(r['pseudo_' + window])
            by_pop[t['population']][t['name']].append(d)
            by_class[t['cls']][t['name']].append(d)
        raw = collections.defaultdict(list)
        for t in targets:
            if t['role'] != 'failure' or not t['pseudo']:
                continue
            r = vals.get(target_id(t)) or {}
            if r.get(window + '_mean') is None or r.get('pseudo_' + window + '_mean') is None:
                continue
            raw[t['name']].append(r[window + '_mean'] - r['pseudo_' + window + '_mean'])
        out['tests']['within_pseudo_' + window] = dict(
            difference=cell(diff, rng), matched_difference=cell(raw, rng),
            case=cell(comp['case'], rng), pseudo=cell(comp['pseudo'], rng),
            by_population={p: cell(v, rng) for p, v in sorted(by_pop.items())},
            by_class={c: cell(v, rng) for c, v in sorted(by_class.items())})
        # descriptive: delta by role, population and class
        cells = collections.defaultdict(lambda: collections.defaultdict(list))
        for t in targets:
            if not t['refs']:
                continue
            r = vals.get(target_id(t)) or {}
            if r.get(window) is None:
                continue
            cls = t['cls'] or 'none'
            for k in ((t['role'], t['population'], cls),
                      (t['role'], t['population'], 'all'),
                      (t['role'], 'all', 'all')):
                cells['%s|%s|%s' % k][t['name']].append(r[window])
        out['cells']['delta_' + window] = {
            k: cell(v, rng) for k, v in sorted(cells.items())}
    return doc_clean(out)


def doc_clean(doc):
    """JSON-safe, deterministic."""
    def walk(x):
        if isinstance(x, dict):
            return {str(k): walk(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [walk(v) for v in x]
        if isinstance(x, (np.floating, np.integer)):
            return x.item()
        return x
    return walk(doc)


def run(population_path, freeze_path, out):
    population = load_population(population_path)
    check_freeze(freeze_path, population_path)
    doc = read_doc(population, population['targets'])
    with open(out, 'w') as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write('\n')
    for name in ('plant_did_word', 'plant_did_line', 'within_pseudo_word',
                 'within_pseudo_line'):
        st = doc['tests'][name]['difference']
        if st:
            print('%-20s %+.3f  [%+.3f, %+.3f]  n=%d thms=%d'
                  % (name, st['mean'], st['lo'], st['hi'], st['n_attempts'], st['n_theorems']))
        else:
            print('%-20s no usable rows' % name)
    return doc


# --- freeze -----------------------------------------------------------------

def freeze_doc(population_path):
    banks = {}
    for bank in BANKS:
        h, n = hashlib.sha256(), 0
        for p in bank_inputs(bank):
            h.update(p.name.encode() + b':' + sha_file(p).encode() + b'\n')
            n += 1
        banks[bank] = dict(files=n, digest=h.hexdigest())
    return dict(plan=PLAN.relative_to(ROOT).as_posix(), plan_sha=sha_file(PLAN),
                analysis_module='leansignal/analysis/failure_own_lines.py',
                module_sha=sha_file(Path(__file__).resolve()),
                pairs=str(PAIRS), pairs_sha256=json.loads(PAIRS.read_text())['pairs_sha256'],
                map=MAP.relative_to(ROOT).as_posix(), map_sha=sha_file(MAP),
                population=str(Path(population_path).resolve()),
                population_sha=sha_file(population_path),
                pos_band=POS_BAND, len_tol=LEN_TOL, boot=BOOT, seed=SEED, banks=banks)


def write_freeze(path, population_path):
    doc = freeze_doc(population_path)
    with open(path, 'w') as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write('\n')
    print('freeze', json.dumps({k: doc[k] for k in ('plan_sha', 'module_sha',
                                                   'population_sha', 'pairs_sha256')}, indent=1))
    return doc


def check_freeze(path, population_path):
    want = json.loads(Path(path).read_text())
    got = freeze_doc(population_path)
    for k in ('plan_sha', 'module_sha', 'population_sha', 'pairs_sha256', 'map_sha',
              'pos_band', 'len_tol', 'boot', 'seed', 'banks'):
        if want.get(k) != got.get(k):
            raise SystemExit('%s changed since the freeze' % k)
    return want


# --- self-test --------------------------------------------------------------

def self_test():
    assert word_offsets([b'  ', b'rw', b' [h]'], '  rw [h]') == (1, 2)
    assert word_offsets([b'  r', b'w', b' [h]'], '  rw [h]') == (0, 2)
    assert word_offsets([b'   '], '   ') is None
    assert word_run('omega),') == (0, 7)
    text = ['theorem t : True := by', '  have h : True := by', '    trivial', '  rw [h]',
            '  exact h']
    grid, off = [], 1
    for i, line in enumerate(text):
        st = off
        off += len(line) + 1
        grid.append((i, st - 1, st, off - 1, line))
    words = [word_offsets([line.encode()], line) for line in text]
    t = targets_of_attempt('thm', '0', grid, words, 3, 200, 'tactic-failed', 'in-map',
                           'failure')
    assert t['refs'] == []           # 'rw' has no earlier occurrence
    assert t['pseudo'] is None
    t = targets_of_attempt('thm', '0', grid, words[:1] + [None] + words[2:], 1, 200, 'tactic-failed',
                           'in-map', 'failure')
    assert t['ineligible'] == 'no-word'
    g2 = [(0, 5, 6, 7, ' x'), (1, 40, 41, 42, ' x'), (2, 41, 42, 43, ' x')]
    w2 = [word_offsets([b' x'], ' x')] * 3
    t = targets_of_attempt('thm', '0', g2, w2, 2, 200, 'tactic-failed', 'never-solved',
                           'failure')
    assert [r['line'] for r in t['refs']] == [0, 1]   # the reference set has no position band
    assert t['pseudo']['line'] == 1 and [r['line'] for r in t['pseudo']['refs']] == [0]
    g3 = [(0, 40, 41, 42, ' x'), (1, 41, 42, 43, ' x'), (2, 42, 43, 44, ' x'),
          (3, 43, 44, 45, ' x')]
    w3 = [word_offsets([b' x'], ' x')] * 4
    t = targets_of_attempt('thm', '0', g3, w3, 3, 200, 'tactic-failed', 'in-map', 'failure')
    assert [r['line'] for r in t['refs']] == [0, 1, 2]
    assert t['pseudo']['line'] == 2 and [r['line'] for r in t['pseudo']['refs']] == [0, 1]
    arr = np.zeros(60)
    arr[44:45] = -2.0       # the refused word is less likely than its own references
    arr[41:42] = arr[42:43] = arr[43:44] = -0.5
    d = delta_of(t, arr, 'word')
    assert abs((d[0]) - (-1.5)) < 1e-12 and d[3] == 3
    dp = delta_of(dict(span=t['pseudo']['span'], word_span=t['pseudo']['word_span'],
                       refs=t['pseudo']['refs']), arr, 'word')
    assert abs(dp[0] - 0.0) < 1e-12
    d = delta_of(t, arr, 'line')
    assert abs(d[0] - (-1.5)) < 1e-12
    rng = np.random.default_rng(SEED)
    st = cell({'a': [-1.0, -0.8], 'b': [-0.6]}, rng)
    assert st['n_attempts'] == 3 and st['n_theorems'] == 2 and st['mean'] < -0.5
    print('self-test ok')


def main():
    p = argparse.ArgumentParser(prog='failure_own_lines', description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('population')
    q.add_argument('--out', default=str(POP))
    q = sub.add_parser('freeze')
    q.add_argument('--out', default=str(RECORD / 'freeze.json'))
    q.add_argument('--population', default=str(POP))
    q = sub.add_parser('read')
    q.add_argument('--population', default=str(POP))
    q.add_argument('--freeze', default=str(RECORD / 'freeze.json'))
    q.add_argument('--out', default=str(RESULT))
    q = sub.add_parser('check')
    q.add_argument('--population', default=str(POP))
    q.add_argument('--freeze', default=str(RECORD / 'freeze.json'))
    q.add_argument('--record', default=str(RESULT))
    sub.add_parser('self-test')
    a = p.parse_args()
    if a.cmd == 'self-test':
        return self_test()
    if a.cmd == 'population':
        return write_population(a.out)
    if a.cmd == 'freeze':
        return write_freeze(a.out, a.population)
    if a.cmd == 'read':
        return run(a.population, a.freeze, a.out)
    if a.cmd == 'check':
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'analysis.json'
            run(a.population, a.freeze, out)
            if out.read_text() != Path(a.record).read_text():
                raise SystemExit('the re-run does not reproduce the record byte for byte')
            print('check ok')


if __name__ == '__main__':
    main()
