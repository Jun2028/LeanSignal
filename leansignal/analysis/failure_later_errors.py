#!/usr/bin/env python3
"""386p: does the probability dip repeat at Lean's later error lines?

The 386 map and 390 read the model's per-token probability at the *first* error Lean prints.
This read asks what happens at the later errors of the same failed attempt: when Lean's messages
report more than one error line, is the same dip there too, or only at the first? It needs no
passing sibling, so it also reaches the never-solved majority the paired map cannot read.

Population: the four 144 banks' loaded failed attempts whose saved messages are untruncated and
report at least two *error sites* in the proof body (sites are built in print order: each header
joins the first site holding a header within 2 code lines of it, so a site's lines need not be
adjacent in the source; a site's line and class are its first-printed header's), each site aligned
to a non-empty token span of a complete saved `logprob` array. A site's `delta` is the mean per-token
log-probability over its first-word tokens minus the mean of the same over the attempt's earlier
lines that wrote the same first word, have a whole-line length within 2 tokens and that Lean
reported no error at (the 390 rule minus its "before the first error" guarantee, which cannot
hold for later lines). A positional control is the latest such reference within +-2% of the
site's position that has a reference set of its own (390's pseudo-target); when no in-band
reference has one, the nearest reference is used and the site is flagged. `D` = delta minus the control's own
delta.

Primary population: attempts whose first error site is a refused tactic step (`tactic-failed`,
the class the map's step mark and 390's primary read) and that have at least one later refused
tactic step. The pre-registered tests are the paired within-attempt contrast (first site's delta
minus the mean of the later sites', negative when the first is more marked), the later-site cell
against 0, and the position-corrected versions of both, with the accepted control lines' own
deltas reported beside them. The word window is primary and the line window repeats both (the
390 convention); the decision rule is in `experiments/386p-later-errors/PLAN.md`, written before
any weight is read. Descriptive by construction: no usability bar, no AUROC, no threshold.

Commands:
  population --out P                     sites, words, reference sets and controls; reads no value
  freeze --out F --population P          hash this module, the plan, the banks, the arrays, P
  read --population P --freeze F --out O the frozen read
  check --record R --population P --freeze F   re-run into a temp folder and compare
  self-test
CPU only; no GPU, Lean, generation or model call.
"""
import argparse
import collections
import difflib
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import error_localisation as E  # noqa: E402
from leansignal.analysis.failure_class_gap import class_of_text  # noqa: E402
from leansignal.analysis.failure_map import (error_raw_line, family_of,  # noqa: E402
                                             line_records, load_len, sha_file)
from leansignal.analysis.failure_own_lines import (cell, delta_of, word_offsets,  # noqa: E402
                                                   word_run)
from leansignal.analysis.lemma_extract import theorem_header_end  # noqa: E402
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes  # noqa: E402
from leansignal.harness.rollouts import full_code, read_jsonl  # noqa: E402

BANKS = ('goedel-minif2f-test', 'deepseek-minif2f-test', 'goedel-minif2f', 'deepseek-minif2f')
POS_BAND = 0.02             # +-2% relative position, the 386 plant band (390's pseudo)
LEN_TOL = 2                 # whole-line token tolerance of the length match
SITE_GAP = 3                # a distinct error site starts at least 3 code lines from another
BOOT, SEED = 2000, 3861
WINDOWS = ('word', 'line')
PRIMARY = 'tactic-failed'
KS = ('1', '2', '3+')
CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'parse', 'other')
POP = Path('work/leansignal-386p/population.json')
PLAN = ROOT / 'experiments' / '386p-later-errors' / 'PLAN.md'
AMENDMENT = ROOT / 'experiments' / '386p-later-errors' / 'AMENDMENT.md'
RECORD = ROOT / 'experiments' / '386p-later-errors'
RESULT = RECORD / 'analysis.json'
CONVENTION = 'printed'
ERR = re.compile(r'Candidate\.lean:(\d+):(\d+): error: ([^\n]*)')
DEFINITION = (
    'The prover\'s own per-token log-probability at each distinct error line Lean reports in a '
    'failed attempt: delta = the mean over the line\'s first-word tokens minus the mean of the '
    'same over the earlier lines of the same attempt that wrote the same first word, have a '
    'whole-line length within 2 tokens and that Lean reported no error at. A negative delta means '
    'the error line is less likely than the attempt\'s own accepted same-command lines. The '
    'positional control is the latest reference within +-2% of the site\'s position that has a '
    'reference set of its own (390\'s pseudo-target), falling back to the nearest reference; D = '
    'delta minus the control\'s own delta. Primary population: attempts whose first error site is '
    'a refused tactic step and that have a later refused tactic step; the paired within-attempt '
    'contrast (first minus the mean of the later sites) and the later-site cell against 0 are the '
    'pre-registered tests, the word window primary and the line window secondary. Descriptive: no '
    'threshold, usability bar or AUROC.')


def k_of(index):
    """Site-order bucket for the k cells: 1st, 2nd, 3rd and later (print order)."""
    return KS[0] if index == 1 else (KS[1] if index == 2 else KS[2])


def raw_code_map(code, g):
    """Raw-block line index -> code line index for the lines difflib matches, as `error_raw_line`
    matches them (normalised lines, in order). A reference line with no match is displayed by its
    raw index instead of silently showing the wrong code line."""
    rb = E.raw_block(g['text'])
    if rb is None:
        return {}
    cl = [' '.join(x.split()) for x in code.split('\n')]
    rl = [' '.join(x.split()) for x in rb[1].split('\n')]
    out = {}
    for a, b, k in difflib.SequenceMatcher(a=cl, b=rl, autojunk=False).get_matching_blocks():
        for i in range(k):
            out[b + i] = a + i
    return out


def first_word(text):
    """The line's first whitespace-delimited word, cut on the byte range `word_run` returns.

    `word_run` encodes the line, so slicing the `str` by its offsets is wrong for a non-ASCII
    first word (Lean's `·`, a binder): the slice takes the wrong characters and no reference line
    can ever match it."""
    run = word_run(text)
    return None if run is None else text.encode()[run[0]:run[1]].decode()


def in_body(line, col, first_body, col0):
    return line > first_body or (line == first_body and col > col0)


def error_sites(code, messages):
    """([site, ...], None) in print order, or (None, reason).

    Sites are the print-order first-fit: headers are visited in the order Lean printed them and each
    joins the first existing site holding a header within `SITE_GAP - 1` code lines of it, so a
    site's lines need not be adjacent in the source (the plan's "maximal cluster" wording also
    permits a source-connected partition; `experiments/386p-later-errors/source_partition.py`
    repeats the read under it). A site's line and class are its first-printed header's. The first
    site's line is exactly
    `error_localisation.first_error_line`, which the caller asserts. An attempt whose first
    printed header is outside the proof body is refused: the map's first error is not readable
    there and re-anchoring on a later header would change the comparison.
    """
    end = theorem_header_end(code)
    if end is None:
        return None, 'no_header'
    lines = code.split('\n')
    first_body = code.count('\n', 0, end) + 1
    col0 = end - (code.rfind('\n', 0, end) + 1)
    heads = [(int(a), int(b), c) for a, b, c in ERR.findall(messages)]
    if not heads:
        return None, 'no_error'
    if heads[0][0] > len(lines) or not in_body(heads[0][0], heads[0][1], first_body, col0):
        return None, 'first_outside_body'
    body = [h for h in heads
            if 1 <= h[0] <= len(lines) and in_body(h[0], h[1], first_body, col0)]
    sites = []
    for line, col, text in body:
        for s in sites:
            if min(abs(line - x) for x in s['lines']) < SITE_GAP:
                s['lines'].append(line)
                s['n_headers'] += 1
                break
        else:
            sites.append(dict(line=line, lines=[line], n_headers=1, msg=text))
    for s in sites:
        s['cls'] = class_of_text(s['msg'])
    return sites, None


def indent_parents(lines):
    """Parent code line (0-based) of every non-empty line, by Lean's layout indentation."""
    ind = [len(x) - len(x.lstrip(' \t')) for x in lines]
    par, stack = [None] * len(lines), []
    for i, text in enumerate(lines):
        if not text.strip():
            continue
        while stack and ind[stack[-1]] >= ind[i]:
            stack.pop()
        par[i] = stack[-1] if stack else None
        stack.append(i)
    return par


def ancestors(par, i):
    out = []
    while par[i] is not None:
        i = par[i]
        out.append(i)
    return out


def classify_cascades(sites, par, body_from):
    """Per site: how it relates to the earlier error lines (inspected, never assumed).

    `encloses` - the site is the `unsolved goals` summary of a block that contains an earlier error
    line; `inside` - the site lies in a block whose header Lean flagged; `same-block` - the site and
    an earlier error line share an innermost block below the declaration's `:= by` line (sharing the
    proof's top level is not a cascade: every body line does); `independent` otherwise. "An earlier
    error line" is every header of every earlier site (a site is a cluster), not only the earlier
    site's first-printed line. The three first kinds are cascades of an earlier error and are
    reported apart.
    """
    for i, s in enumerate(sites):
        mine = set(ancestors(par, s['line'] - 1))
        kinds = set()
        for prev in sites[:i]:
            # a site is a cluster of headers: every one of them is an earlier error line
            for line in prev.get('lines') or [prev['line']]:
                theirs = set(ancestors(par, line - 1))
                if line - 1 in mine:
                    kinds.add('inside')
                if s['cls'] == 'unsolved-goals' and s['line'] - 1 in theirs:
                    kinds.add('encloses')
                p = par[s['line'] - 1]
                if p is not None and p == par[line - 1] and p + 1 > body_from:
                    kinds.add('same-block')
        s['cascade'] = ';'.join(sorted(kinds)) if kinds else 'independent'


def place_site(site, grid, index, words, n):
    """The site with its line geometry, or (None, reason) if it cannot be aligned.

    The plan admits an attempt only if every site maps to a grid line and to a non-empty token
    span inside the arrays with a cuttable first word; each failure is counted by reason so the
    record can say what left."""
    k = index.get(site.get('raw_line'))
    if k is None:
        return None, 'no_grid_line'
    _raw, b, st, en, text = grid[k]
    word = first_word(text)
    if not (0 <= st < en <= n) or words[k] is None or word is None:
        return None, 'no_span'      # no token window: an empty span or no cuttable first word
    return dict(site, grid=k, rel=b / n, n_tokens=en - st, span=[st, en], text=text,
                word=word), None


def refs_of(grid, words, target, length, word, flagged, n, drop=None):
    """Earlier unflagged lines of the attempt with the same first word and length within 2.

    `drop` counts the otherwise-matching lines the rejected-line rule removes, so the record can
    say how much of the reference set it takes out."""
    out = []
    for j in range(target):
        if words[j] is None:
            continue
        _rj, bj, stj, enj, tj = grid[j]
        run = word_run(tj)
        if tj.encode()[run[0]:run[1]] != word:
            continue
        if abs((enj - stj) - length) > LEN_TOL:
            continue
        if _rj in flagged:
            if drop is not None:
                drop['flagged'] = drop.get('flagged', 0) + 1
            continue
        out.append(dict(j=j, raw=_rj, rel=bj / n, span=[stj, enj],
                        word_span=[stj + words[j][0], stj + words[j][1]], n_tokens=enj - stj))
    return out


def admit_sites(sites, grid, index, words, n):
    """(placed sites, reasons, admitted). The plan admits an attempt only when admitted is True."""
    keep, reasons = aligned_sites(sites, grid, index, words, n)
    return keep, reasons, not reasons


def aligned_sites(sites, grid, index, words, n):
    """The placed sites and the reasons any failed to place.

    The plan admits an attempt only when this returns no reasons; `collect_bank` then drops the
    attempt and counts each reason, so a single unaligned site cannot be silently discarded."""
    keep, reasons = [], collections.Counter()
    for site in sites:
        placed, why = place_site(site, grid, index, words, n)
        if placed is None:
            reasons[why] += 1
        else:
            keep.append(placed)
    return keep, reasons


def own_refs_of(grid, words, cand, flagged, n):
    """The reference set of a candidate control line, or []."""
    run = word_run(grid[cand['j']][4])
    return refs_of(grid, words, cand['j'], cand['n_tokens'],
                   grid[cand['j']][4].encode()[run[0]:run[1]], flagged, n)


def pseudo_of(grid, words, site, refs, flagged, n):
    """The positional control (390's pseudo-target) plus `band`, or (None, None).

    The control is the latest reference within +-2% of the site's position that has a reference
    set of its own. When none in the band has one, the nearest reference is used instead and `band`
    is False: the tightest available within-attempt reference, never a line from another attempt.
    """
    near = sorted((r for r in refs if abs(r['rel'] - site['rel']) <= POS_BAND),
                  key=lambda r: r['rel'])
    for cand in reversed(near):
        own = own_refs_of(grid, words, cand, flagged, n)
        if own:
            return dict(cand, refs=own), True
    for cand in sorted(refs, key=lambda r: abs(r['rel'] - site['rel'])):
        own = own_refs_of(grid, words, cand, flagged, n)
        if own:
            return dict(cand, refs=own), False
    return None, None


def collect_bank(bank):
    """Every eligible attempt of one bank with its error sites, references and controls."""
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
    y = collections.Counter()
    attempts = []
    for (name, s), g in sorted(gens.items()):
        v = verdict.get((name, s))
        if v is None:
            raise SystemExit('no verifier row for %s/%s' % (name, s))
        if g['finish_reason'] != 'stop':
            continue
        code, _ = full_code(names[name]['lean4_code'], g['text'])
        if code is None or v.get('code_sha256') != E.sha_text(code):
            continue
        if v.get('passed'):
            continue
        y['failed'] += 1
        msgs = v.get('messages') or ''
        if len(msgs) >= 3990:
            y['truncated'] += 1
            continue
        sites, why = error_sites(code, msgs)
        if sites is None:
            y[why] += 1
            continue
        if len(sites) < 2:
            y['one_site'] += 1
            continue
        grid = line_records(g, tb)
        if grid is None:
            y['no_line_grid'] += 1
            continue
        n = len(g['token_ids'])
        if load_len(cfg['features'], name, s) != n:
            y['no_or_short_arrays'] += 1
            continue
        pieces = [tb.get(t) for t in g['token_ids']]
        if any(p is None for p in pieces):
            y['no_token_bytes'] += 1
            continue
        words = [word_offsets(pieces[st:en], text) for (_r, _b, st, en, text) in grid]
        index = {rec[0]: k for k, rec in enumerate(grid)}
        flagged = {error_raw_line(g, code, int(a)) for a, _b, _c in ERR.findall(msgs)}
        for site in sites:
            site['raw_line'] = error_raw_line(g, code, site['line'])
        keep, reasons, admitted = admit_sites(sites, grid, index, words, n)
        if not admitted:
            for why, count in reasons.items():
                y['site_' + why + '_attempts'] += 1
                y['site_' + why + '_sites'] += count
            continue
        if keep[0]['line'] != E.first_error_line(code, msgs):
            raise SystemExit('the first site is not the map\'s first error line for %s/%s'
                             % (name, s))
        par = indent_parents(code.split('\n'))
        classify_cascades(keep, par, code.count('\n', 0, theorem_header_end(code)) + 1)
        to_code = raw_code_map(code, g)
        for i, site in enumerate(keep, 1):
            site['k'] = i
            site['kcell'] = k_of(i)
            site['word_span'] = [site['span'][0] + words[site['grid']][0],
                                 site['span'][0] + words[site['grid']][1]]
            drop = {}
            site['refs'] = refs_of(grid, words, site['grid'], site['n_tokens'],
                                   site['word'].encode(), flagged, n, drop)
            site['n_dropped'] = drop.get('flagged', 0)
            for r in site['refs']:
                r['cline'] = to_code.get(r['raw'])
            site['pseudo'], site['band'] = pseudo_of(grid, words, site, site['refs'], flagged, n)
            site.pop('lines', None)
        attempts.append(dict(bank=bank, name=name, sample=str(s), n=n,
                             prompt_tokens=int(g['prompt_tokens']),
                             cls_first=keep[0]['cls'], sites=keep))
        y['ok'] += 1
        y['sites'] += len(keep)
        y['later_sites'] += len(keep) - 1
    return attempts, {k: int(v) for k, v in sorted(y.items())}


def build():
    attempts, yields = [], {}
    for bank in BANKS:
        a, y = collect_bank(bank)
        attempts.extend(a)
        yields[bank] = y
    return attempts, yields


def counts_of(attempts, yields):
    """Eligibility and cell counts; the population phase reads no signal value."""
    c = collections.Counter()
    for y in yields.values():
        for k, v in y.items():
            c[k] += v
    for a in attempts:
        first, later = a['sites'][0], a['sites'][1:]
        c['attempts'] += 1
        c['first_' + first['cls']] += 1
        for s in later:
            c['later_' + s['cls']] += 1
            kinds = s['cascade'].split(';')
            c['later_independent'] += 1 if kinds[0] == 'independent' else 0
            for kind in kinds:
                if kind != 'independent':
                    c['later_by_' + kind] += 1
            c['later_multi_relation'] += 1 if len(kinds) > 1 else 0
        for s in a['sites']:
            c['site_' + s['kcell']] += 1
            c['site_refs_' + s['kcell']] += 1 if s['refs'] else 0
            c['site_pseudo_' + s['kcell']] += 1 if s['pseudo'] else 0
            c['site_band_' + s['kcell']] += 1 if s['pseudo'] and s['band'] else 0
            c['ref_dropped_flagged'] += s['n_dropped']
        if first['cls'] == PRIMARY:
            c['primary_attempts'] += 1
            prim_later = [s for s in later if s['cls'] == PRIMARY]
            if prim_later:
                c['primary_with_later'] += 1
            c['primary_later_sites'] += len(prim_later)
            c['primary_later_refs'] += sum(1 for s in prim_later if s['refs'])
            c['primary_later_pseudo'] += sum(1 for s in prim_later if s['pseudo'])
            c['primary_first_refs'] += 1 if first['refs'] else 0
            c['primary_first_pseudo'] += 1 if first['pseudo'] else 0
            c['primary_later_cascades'] += sum(1 for s in prim_later
                                               if s['cascade'] != 'independent')
            if prim_later and first['refs']:
                c['primary_first_refs_with_later'] += 1
            if prim_later and first['pseudo']:
                c['primary_first_pseudo_with_later'] += 1
            if first['refs'] and any(s['refs'] for s in prim_later):
                c['primary_paired'] += 1
            if first['pseudo'] and any(s['pseudo'] for s in prim_later):
                c['primary_paired_pseudo'] += 1
    return {k: int(v) for k, v in sorted(c.items())}


def write_population(path):
    attempts, yields = build()
    doc = dict(definition=DEFINITION, pos_band=POS_BAND, len_tol=LEN_TOL, site_gap=SITE_GAP,
               class_convention=CONVENTION, primary_class=PRIMARY, banks=list(BANKS),
               seed=SEED, boot=BOOT, counts=counts_of(attempts, yields), yields=yields,
               attempts=attempts)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w') as fh:
        json.dump(doc, fh, sort_keys=True, separators=(',', ':'))
    print(json.dumps(doc['counts'], indent=1, sort_keys=True))
    return doc


def load_population(path):
    doc = json.loads(Path(path).read_text())
    if doc.get('pos_band') != POS_BAND or doc.get('len_tol') != LEN_TOL or \
            doc.get('site_gap') != SITE_GAP or doc.get('class_convention') != CONVENTION or \
            doc.get('primary_class') != PRIMARY:
        raise SystemExit('population file is not this module\'s frozen population')
    return doc


# --- the read ---------------------------------------------------------------

def stat(cell_map, rng):
    """Theorem-clustered mean and 95% interval plus the 80% minimum detectable effect."""
    st = cell(cell_map, rng)
    if st is None:
        return None
    return dict(n=st['n_attempts'], n_theorems=st['n_theorems'], mean=st['mean'],
                lo=st['lo'], hi=st['hi'], mde80=st['mde80'])


def key_of(a):
    """Cluster key: one theorem in one bank (attempts of that theorem in that bank)."""
    return '%s/%s' % (a['bank'], a['name'])


def read_sites(attempts):
    """(bank, theorem, sample, k) -> the word and line readings of one site."""
    vals, cache = {}, {}
    for a in attempts:
        ck = (a['bank'], a['name'], a['sample'])
        if ck not in cache:
            path = Path(E.BANKS[a['bank']]['features']) / ('%s.%s.npz' % (a['name'], a['sample']))
            cache[ck] = np.load(path)['logprob'] if path.exists() else None
        arr = cache[ck]
        if arr is None or len(arr) != a['n']:
            continue
        for s in a['sites']:
            row = {}
            for w in WINDOWS:
                d = delta_of(s, arr, w)
                if d is not None:
                    row[w], row[w + '_mean'], row[w + '_ref'], row[w + '_nref'] = d
                if s.get('pseudo') and w in row:
                    dc = delta_of(dict(span=s['pseudo']['span'],
                                       word_span=s['pseudo']['word_span'],
                                       refs=s['pseudo']['refs']), arr, w)
                    if dc is not None:
                        row['pseudo_' + w] = dc[0]
                        row['pseudo_' + w + '_mean'] = dc[1]
                        row['D_' + w] = row[w] - dc[0]
            vals[(a['bank'], a['name'], a['sample'], s['k'])] = row
    return vals


def primary_sites(a):
    """The attempt's refused steps when it is in the primary population (first site one, and a
    later one exists), else None."""
    if a['cls_first'] != PRIMARY:
        return None
    sites = [s for s in a['sites'] if s['cls'] == PRIMARY]
    return sites if len(sites) >= 2 else None


def site_rows(attempts, vals, window, primary_only):
    """(attempt, site, reading) for the sites that carry this window's delta."""
    for a in attempts:
        sites = primary_sites(a) if primary_only else a['sites']
        if not sites:
            continue
        for s in sites:
            r = vals.get((a['bank'], a['name'], a['sample'], s['k'])) or {}
            if r.get(window) is not None:
                yield a, s, r


def read_doc(population, attempts):
    vals = read_sites(attempts)
    rng = np.random.default_rng(SEED)
    out = dict(counts=population['counts'], yields=population['yields'],
               vocabulary=dict(windows=list(WINDOWS), primary_class=PRIMARY, ks=list(KS),
                               classes=list(CLASSES), boot=BOOT, seed=SEED, pos_band=POS_BAND,
                               len_tol=LEN_TOL, site_gap=SITE_GAP, definition=DEFINITION),
               tests={}, cells={})
    for w in WINDOWS:
        first, later, paired, first_D, later_D, paired_D, ctrl, later_ind, paired_ind = \
            (collections.defaultdict(list) for _ in range(9))
        ctrl_primary, ctrl_k = collections.defaultdict(list), \
            collections.defaultdict(lambda: collections.defaultdict(list))
        n_later = 0
        for a in attempts:
            if a['cls_first'] != PRIMARY:
                continue
            sites = primary_sites(a)
            if not sites:           # the plan's primary population: a later refused step exists
                continue
            key = key_of(a)
            rows = [(s, vals.get((a['bank'], a['name'], a['sample'], s['k'])) or {})
                    for s in sites]
            head = rows[0][1]
            if head.get(w) is not None:
                first[key].append(head[w])
                if head.get('pseudo_' + w) is not None:
                    ctrl_primary[key].append(head['pseudo_' + w])
            if head.get('D_' + w) is not None:
                first_D[key].append(head['D_' + w])
            rest = rows[1:]
            for _s, r in rest:
                if r.get(w) is not None:
                    later[key].append(r[w])
                    n_later += 1
                    if r.get('pseudo_' + w) is not None:
                        ctrl_primary[key].append(r['pseudo_' + w])
                if r.get('D_' + w) is not None:
                    later_D[key].append(r['D_' + w])
            lw = [r[w] for _s, r in rest if r.get(w) is not None]
            if head.get(w) is not None and lw:
                paired[key].append(head[w] - float(np.mean(lw)))
            lw_ind = [r[w] for s_, r in rest if r.get(w) is not None
                      and s_['cascade'] == 'independent']
            if head.get(w) is not None and lw_ind:
                paired_ind[key].append(head[w] - float(np.mean(lw_ind)))
            for v in lw_ind:
                later_ind[key].append(v)
            ld = [r['D_' + w] for _s, r in rest if r.get('D_' + w) is not None]
            if head.get('D_' + w) is not None and ld:
                paired_D[key].append(head['D_' + w] - float(np.mean(ld)))
        for a, s, r in site_rows(attempts, vals, w, False):
            if r.get('pseudo_' + w) is not None:
                ctrl[key_of(a)].append(r['pseudo_' + w])
        for a, s, r in site_rows(attempts, vals, w, True):
            if r.get('pseudo_' + w) is not None:
                ctrl_k[s['kcell']][key_of(a)].append(r['pseudo_' + w])
        tests = out['tests']
        tests['paired_' + w] = dict(difference=stat(paired, rng), first=stat(first, rng),
                                    later=stat(later, rng), n_later_sites=n_later)
        tests['later_' + w] = stat(later, rng)
        tests['first_' + w] = stat(first, rng)
        tests['paired_pseudo_' + w] = dict(difference=stat(paired_D, rng),
                                           first=stat(first_D, rng), later=stat(later_D, rng))
        tests['later_pseudo_' + w] = stat(later_D, rng)
        tests['first_pseudo_' + w] = stat(first_D, rng)
        # one draw per cell: the paired tests' components are the same cells as the named ones
        if tests['first_' + w] is not None:
            tests['paired_' + w]['first'] = tests['first_' + w]
        if tests['later_' + w] is not None:
            tests['paired_' + w]['later'] = tests['later_' + w]
        if tests['first_pseudo_' + w] is not None:
            tests['paired_pseudo_' + w]['first'] = tests['first_pseudo_' + w]
        if tests['later_pseudo_' + w] is not None:
            tests['paired_pseudo_' + w]['later'] = tests['later_pseudo_' + w]
        per_attempt = collections.defaultdict(list)
        for a in attempts:
            sites = primary_sites(a)
            if not sites:
                continue
            vals_a = [(vals.get((a['bank'], a['name'], a['sample'], s['k'])) or {}).get(w)
                      for s in sites[1:]]
            vals_a = [v for v in vals_a if v is not None]
            if vals_a:
                per_attempt[key_of(a)].append(float(np.mean(vals_a)))
        tests['later_per_attempt_' + w] = stat(per_attempt, rng)
        tests['later_independent_' + w] = stat(later_ind, rng)
        tests['paired_independent_' + w] = dict(difference=stat(paired_ind, rng),
                                                later=stat(later_ind, rng))
        if tests['later_independent_' + w] is not None:
            tests['paired_independent_' + w]['later'] = tests['later_independent_' + w]
        tests['control_' + w] = stat(ctrl_primary, rng)
        tests['control_all_' + w] = stat(ctrl, rng)
        cells = out['cells']
        kcls = collections.defaultdict(lambda: collections.defaultdict(list))
        for a, s, r in site_rows(attempts, vals, w, False):
            kcls[s['kcell'] + '|all'][key_of(a)].append(r[w])
            kcls[s['kcell'] + '|' + s['cls']][key_of(a)].append(r[w])
            kcls['all|all'][key_of(a)].append(r[w])
        cells['delta_' + w] = {k: stat(v, rng) for k, v in sorted(kcls.items())}
        kp = collections.defaultdict(lambda: collections.defaultdict(list))
        for a, s, r in site_rows(attempts, vals, w, True):
            kp[s['kcell']][key_of(a)].append(r[w])
            kp['all'][key_of(a)].append(r[w])
        cells['delta_primary_' + w] = {k: stat(v, rng) for k, v in sorted(kp.items())}
        # descriptive: the same deltas ordered by refused-step index (the k cells are site index)
        ref_k = collections.defaultdict(lambda: collections.defaultdict(list))
        for a in attempts:
            sites = primary_sites(a)
            if not sites:
                continue
            for j, s in enumerate(sites, 1):
                r = vals.get((a['bank'], a['name'], a['sample'], s['k'])) or {}
                if r.get(w) is not None:
                    ref_k[k_of(j)][key_of(a)].append(r[w])
        cells['delta_refused_' + w] = {k: stat(v, rng) for k, v in sorted(ref_k.items())}
        if tests['first_' + w] is not None:      # refused-step 1 is the F cell: one draw
            cells['delta_refused_' + w]['1'] = tests['first_' + w]
        # the 1st k cell is the F cell's population: report one draw, not two
        if tests['first_' + w] is not None:
            cells['delta_primary_' + w]['1'] = tests['first_' + w]
        cells['control_k_primary_' + w] = {k: stat(v, rng) for k, v in sorted(ctrl_k.items())}
        bank = collections.defaultdict(lambda: collections.defaultdict(list))
        for a, s, r in site_rows(attempts, vals, w, True):
            bank[a['bank'] + '|' + s['kcell']][key_of(a)].append(r[w])
        cells['bank_' + w] = {k: stat(v, rng) for k, v in sorted(bank.items())}
        casc = collections.defaultdict(lambda: collections.defaultdict(list))
        for a, s, r in site_rows(attempts, vals, w, False):
            if s['k'] == 1:
                continue
            kind = 'cascade' if s['cascade'] != 'independent' else 'independent'
            casc[kind][key_of(a)].append(r[w])
        cells['cascade_' + w] = {k: stat(v, rng) for k, v in sorted(casc.items())}
    out['outcome'] = decide(out['tests'], 'word')
    out['outcome_line'] = decide(out['tests'], 'line')
    out['examples'] = examples(attempts, vals)
    return doc_clean(out)


def decide(tests, window):
    """The pre-registered decision rule (PLAN.md), applied to one window's primary cells."""
    f, l = tests['first_' + window], tests['later_' + window]
    p = tests['paired_' + window]['difference']
    ld = tests['later_pseudo_' + window]
    if f is None or l is None or p is None:
        return dict(label='not resolved', reason='no usable primary cells')
    marked_f, marked_l = f['hi'] < 0, l['hi'] < 0
    equal, below = p['lo'] <= 0 <= p['hi'], p['hi'] < 0
    zero_l = l['lo'] <= 0 <= l['hi']
    if ld is not None and ld['lo'] > 0 and marked_l:
        return dict(label='not resolved',
                    reason='the position-corrected later cell lies above 0')
    if marked_l and equal:
        return dict(label='all-error-lines',
                    reason='later sites marked and no resolvable first-vs-later gap')
    if below and marked_f and zero_l:
        return dict(label='first-only',
                    reason='first below later and the later sites unmarked')
    if not marked_f:
        return dict(label='not resolved',
                    reason='no dip at the first error line in this population')
    if marked_l and below:
        return dict(label='not resolved', reason='both marked, first below later')
    if equal:
        return dict(label='not resolved', reason='equal but no resolvable dip at the later lines')
    if not marked_l:
        return dict(label='not resolved', reason='the later sites are not below 0')
    return dict(label='not resolved', reason='the paired interval lies above 0')


def examples(attempts, vals):
    """One worked attempt per prover for the record's exhibit.

    Display rule, no table depends on it: the first attempt in bank/theorem/sample order with at
    least three sites that all carry a word delta and a positional control and at least one site
    whose word delta exceeds 0.02 nats in size. The size condition only keeps a saturated proof out
    of the exhibit (where every delta reads 0 to float32 and shows a reader nothing); a second pass
    with the condition dropped keeps an exhibit available even if no such attempt exists. The
    reference and control lines are printed as code lines, the same convention as `line`.
    """
    order = sorted(attempts, key=lambda a: (a['bank'], a['name'], a['sample']))

    def pick(prover, floor):
        for a in order:
            if family_of(a['bank']) != prover or a['cls_first'] != PRIMARY or \
                    len(a['sites']) < 3:
                continue
            rows = [vals.get((a['bank'], a['name'], a['sample'], s['k'])) or {}
                    for s in a['sites']]
            if not all(r.get('word') is not None and r.get('pseudo_word') is not None
                       for r in rows):
                continue
            if max(abs(r['word']) for r in rows) < floor:
                continue
            return a, rows
        return None, None

    out = []
    for prover in ('goedel', 'deepseek'):
        a, rows = pick(prover, 0.02)
        if a is None:
            a, rows = pick(prover, 0.0)
        if a is None:
            continue
        sites = []
        for s, r in zip(a['sites'], rows):
            sites.append(dict(
                k=s['k'], line=s['line'], cls=s['cls'], word=s['word'],
                text=s['text'][:120], msg=s['msg'][:200],
                refs=[x['cline'] + 1 if x['cline'] is not None
                      else 'raw %d' % (x['raw'] + 1) for x in s['refs']],
                ctrl=None if not s['pseudo'] else
                (s['pseudo']['cline'] + 1 if s['pseudo']['cline'] is not None
                 else 'raw %d' % (s['pseudo']['raw'] + 1)),
                band=s['band'], cascade=s['cascade'],
                word_mean=round(r['word_mean'], 4), word_ref=round(r['word_ref'], 4),
                delta_word=round(r['word'], 4),
                delta_line=None if r.get('line') is None else round(r['line'], 4),
                ctrl_delta=round(r['pseudo_word'], 4)))
        out.append(dict(bank=a['bank'], name=a['name'], sample=a['sample'], n=a['n'],
                        sites=sites))
    return out


def doc_clean(doc):
    def walk(x):
        if isinstance(x, dict):
            return {str(k): walk(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [walk(v) for v in x]
        if isinstance(x, (np.floating, np.integer)):
            return x.item()
        if isinstance(x, np.bool_):
            return bool(x)
        return x
    return walk(doc)


def run(population_path, freeze_path, out):
    population = load_population(population_path)
    check_freeze(freeze_path, population_path)
    doc = read_doc(population, population['attempts'])
    with open(out, 'w') as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write('\n')
    for name in ('first_word', 'later_word', 'later_pseudo_word'):
        st = doc['tests'][name]
        print('%-18s %s' % (name, 'no usable rows' if st is None else
                            '%+.3f [%+.3f, %+.3f] n=%d thms=%d'
                            % (st['mean'], st['lo'], st['hi'], st['n'], st['n_theorems'])))
    p = doc['tests']['paired_word']['difference']
    print('paired             %s' % ('no usable rows' if p is None else
                                     '%+.3f [%+.3f, %+.3f] n=%d thms=%d'
                                     % (p['mean'], p['lo'], p['hi'], p['n'], p['n_theorems'])))
    print('outcome', doc['outcome']['label'], '-', doc['outcome']['reason'])
    print('outcome (line window)', doc['outcome_line']['label'], '-',
          doc['outcome_line']['reason'])
    return doc


# --- freeze -----------------------------------------------------------------

def population_keys(population):
    return sorted({(a['bank'], a['name'], a['sample']) for a in population['attempts']})


def arrays_digest(population):
    h = hashlib.sha256()
    for bank, name, sample in population_keys(population):
        path = Path(E.BANKS[bank]['features']) / ('%s.%s.npz' % (name, sample))
        h.update(('%s|%s#%s:' % (bank, name, sample)).encode() + sha_file(path).encode())
    return h.hexdigest()


def freeze_doc(population_path):
    population = json.loads(Path(population_path).read_text())
    banks = {}
    for bank in BANKS:
        cfg = E.BANKS[bank]
        run, split = Path(cfg['run']), cfg['split']
        files = sorted((run / 'gen' / split).glob('*.jsonl')) + \
            sorted((run / 'verify' / split).glob('*.jsonl')) + [run / 'bank.json']
        h = hashlib.sha256()
        for p in files:
            h.update(p.name.encode() + b':' + sha_file(p).encode() + b'\n')
        banks[bank] = dict(files=len(files), digest=h.hexdigest())
    return dict(plan=PLAN.relative_to(ROOT).as_posix(), plan_sha=sha_file(PLAN),
                amendment=AMENDMENT.relative_to(ROOT).as_posix(),
                amendment_sha=sha_file(AMENDMENT),
                analysis_module='leansignal/analysis/failure_later_errors.py',
                module_sha=sha_file(Path(__file__).resolve()),
                population=str(Path(population_path).resolve()),
                population_sha=sha_file(population_path),
                arrays=dict(attempts=len(population_keys(population)),
                            digest=arrays_digest(population)),
                pos_band=POS_BAND, len_tol=LEN_TOL, site_gap=SITE_GAP,
                class_convention=CONVENTION, primary_class=PRIMARY, boot=BOOT, seed=SEED,
                banks=banks)


def write_freeze(path, population_path):
    doc = freeze_doc(population_path)
    with open(path, 'w') as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
        fh.write('\n')
    print('freeze', json.dumps({k: doc[k] for k in ('plan_sha', 'module_sha', 'population_sha',
                                                   'arrays')}, indent=1))
    return doc


def check_freeze(path, population_path):
    want = json.loads(Path(path).read_text())
    got = freeze_doc(population_path)
    for k in ('plan_sha', 'amendment_sha', 'module_sha', 'population_sha', 'arrays', 'pos_band',
              'len_tol',
              'site_gap', 'class_convention', 'primary_class', 'boot', 'seed', 'banks'):
        if want.get(k) != got.get(k):
            raise SystemExit('%s changed since the freeze' % k)
    return want


# --- self-test --------------------------------------------------------------

def _fixture_attempt(tmp, body, messages):
    """A one-theorem synthetic bank under `tmp`; returns the paths and the code the module restores.

    Only the self-test builds one: it drives `collect_bank` end to end (bank.json, gen, verify,
    features, a one-byte-per-token tokenizer) so the every-site admission decision is exercised at
    its call site, not only in a helper."""
    run = tmp / 'run'
    (run / 'gen' / 'test').mkdir(parents=True)
    (run / 'verify' / 'test').mkdir(parents=True)
    (tmp / 'feat').mkdir()
    lean = 'theorem t : True := by\n  sorry\n'
    (run / 'bank.json').write_text(json.dumps({'theorems': [{'name': 'thm', 'lean4_code': lean}]}))
    text = '```lean4\ntheorem t : True := by\n' + body + '```'
    code, _ = full_code(lean, text)
    tokens = list(text.encode())
    gen = dict(sample=0, text=text, token_ids=tokens, output_tokens=len(tokens),
               prompt_tokens=10, finish_reason='stop')
    ver = dict(sample=0, passed=False, messages=messages, code_sha256=E.sha_text(code))
    (run / 'gen' / 'test' / 'thm.jsonl').write_text(json.dumps(gen) + '\n')
    (run / 'verify' / 'test' / 'thm.jsonl').write_text(json.dumps(ver) + '\n')
    np.savez(tmp / 'feat' / 'thm.0.npz', logprob=np.zeros(len(tokens)))
    return dict(run=str(run), features=str(tmp / 'feat'), split='test'), code


def self_test():
    # sites: a cluster is a maximal run of headers within 2 code lines; the first printed names it
    code = ('theorem t : True := by\n'          # 1 header
            '  have h : (1 : Nat) = 2 := by\n'  # 2 summary
            '    norm_num\n'                    # 3
            '    rw [h]\n'                      # 4
            '    norm_num\n'                    # 5
            '    omega\n'                       # 6 inner error
            '  trivial\n'                       # 7
            '  exact True.intro\n'              # 8
            '  have g : (1 : Nat) = 3 := by\n'  # 9 summary
            '    norm_num\n'                    # 10
            '    rw [h]\n'                      # 11
            '    norm_num\n'                    # 12
            '    omega\n'                       # 13 inner error
            '  trivial\n')                      # 14
    msgs = ('Candidate.lean:13:5: error: omega failed\n'
            'Candidate.lean:9:28: error: unsolved goals\n'
            'Candidate.lean:6:5: error: omega failed\n'
            'Candidate.lean:2:28: error: unsolved goals\n')
    sites, why = error_sites(code, msgs)
    assert why is None
    assert [s['line'] for s in sites] == [13, 9, 6, 2]
    assert [s['n_headers'] for s in sites] == [1, 1, 1, 1]
    assert sites[0]['line'] == E.first_error_line(code, msgs) == 13
    par = indent_parents(code.split('\n'))
    classify_cascades(sites, par, 1)
    assert [s['cascade'] for s in sites] == ['independent', 'encloses', 'independent',
                                             'encloses']
    # headers at one code line cluster into one site
    site_one, _ = error_sites(code, 'Candidate.lean:6:5: error: a\n'
                                    'Candidate.lean:6:9: error: b\n'
                                    'Candidate.lean:13:5: error: c\n')
    assert [s['line'] for s in site_one] == [6, 13] and site_one[0]['n_headers'] == 2
    # a header error printed first is refused, never silently re-anchored
    hdr = 'theorem t : True := by\n  trivial\n'
    assert error_sites(hdr, 'Candidate.lean:1:3: error: invalid\n'
                            'Candidate.lean:2:3: error: e') [1] == 'first_outside_body'
    assert error_sites(hdr, 'nonsense')[1] == 'no_error'
    assert len(error_sites('theorem t : 1 = 1 := by\n  rfl\n',
                           'Candidate.lean:2:1: error: e')[0]) == 1
    # the first word is cut on the byte range: a non-ASCII word (Lean's `·`) must survive
    assert first_word('  rw [h]') == 'rw'
    assert first_word('        · nlinarith [sq_nonneg x]') == '·'
    assert first_word('   ') is None
    bullet = '        · nlinarith x'.encode()
    i, j = word_run('        · nlinarith x')
    assert bullet[i:j].decode() == '·' and '        · nlinarith x'[i:j] != '·'
    # references: earlier, same first word, length within 2, and never a refused line
    grid = [(0, 0, 1, 3, ' rw [h]'), (1, 20, 21, 23, ' rw [g]'), (2, 40, 41, 43, ' rw [k]'),
            (3, 60, 61, 64, ' omega')]
    words = [word_offsets([grid[i][4].encode()], grid[i][4]) for i in range(len(grid))]
    refs = refs_of(grid, words, 2, 2, b'rw', set(), 100)
    assert [r['j'] for r in refs] == [0, 1]
    assert [r['j'] for r in refs_of(grid, words, 2, 2, b'rw', {0}, 100)] == [1]
    assert refs_of(grid, words, 2, 5, b'rw', set(), 100) == []
    site = dict(rel=0.21, span=[41, 43], word_span=[41, 43])
    ctrl, band = pseudo_of(grid, words, site, refs, set(), 100)
    assert band and ctrl['j'] == 1                        # within +-2% of 0.21
    far = dict(rel=0.95, span=[61, 64], word_span=[61, 62])
    ctrl2, band2 = pseudo_of(grid, words, far, refs, set(), 100)
    assert ctrl2 is not None and not band2 and ctrl2['j'] == 1
    assert pseudo_of(grid, words, far, [], set(), 100) == (None, None)
    # the control skips an in-band candidate without its own reference set, then the nearest
    g2 = [(0, 0, 1, 9, ' x rrrrr'), (1, 20, 21, 29, ' x rrrrr'),
          (2, 21, 22, 34, ' x rrrrrrrrr'), (3, 40, 41, 51, ' x rrrrrrr')]
    w2 = [word_offsets([g2[i][4].encode()], g2[i][4]) for i in range(len(g2))]
    refs2 = refs_of(g2, w2, 3, 10, b'x', set(), 100)
    assert [r['j'] for r in refs2] == [0, 1, 2]
    near = dict(rel=0.21, span=[41, 51], word_span=[41, 51])
    c3, b3 = pseudo_of(g2, w2, near, refs2, set(), 100)
    assert b3 and c3['j'] == 1        # j2 is in band but has no pair of its own; j1 does
    far2 = dict(rel=0.95, span=[41, 51], word_span=[41, 51])
    c4, b4 = pseudo_of(g2, w2, far2, refs2, set(), 100)
    assert not b4 and c4['j'] == 1    # nearest with a reference set, not the nearest outright
    # the inclusion rule: a site with no grid line, no span or no word removes its attempt
    g3 = [(0, 0, 1, 3, ' rw [h]'), (1, 20, 21, 23, ' rw [g]'), (2, 30, 31, 32, '   '),
          (3, 40, 41, 41, ' x')]
    w3 = [word_offsets([g3[i][4].encode()], g3[i][4]) for i in range(len(g3))]
    idx3 = {0: 0, 1: 1, 2: 2, 3: 3}
    assert place_site(dict(line=1, raw_line=9), g3, idx3, w3, 100)[1] == 'no_grid_line'
    assert place_site(dict(line=1, raw_line=3), g3, idx3, w3, 100)[1] == 'no_span'
    assert place_site(dict(line=1, raw_line=2), g3, idx3, w3, 100)[1] == 'no_span'
    placed, why = place_site(dict(line=2, raw_line=0), g3, idx3, w3, 100)
    assert why is None and placed['grid'] == 0 and placed['span'] == [1, 3]
    assert placed['word'] == 'rw'
    # the primary population predicate and the every-site inclusion rule (rounds 1 and 2)
    tf = dict(cls=PRIMARY)
    other = dict(cls='unsolved-goals')
    for first, rest, want in (
            (tf, [], None),                       # one refused step only: not the primary population
            (tf, [tf, tf], 3),                    # first + two later: in, with three refused steps
            (other, [tf, tf], None),              # first site not a refused step: out
            (tf, [other], None),                  # no later refused step: out
            (tf, [other, tf], 2)):                # the later refused step, not the later summary
        sites = [dict(first)] + [dict(s) for s in rest]
        got = primary_sites(dict(cls_first=first['cls'], sites=sites))
        assert (None if got is None else len(got)) == want, (first['cls'], rest)
    keep, reasons, admitted = admit_sites([dict(line=1, raw_line=0), dict(line=2, raw_line=1)],
                                          g3, idx3, w3, 100)
    assert len(keep) == 2 and not reasons and admitted
    keep, reasons, admitted = admit_sites([dict(line=1, raw_line=0), dict(line=2, raw_line=9)],
                                          g3, idx3, w3, 100)
    assert len(keep) == 1 and reasons == {'no_grid_line': 1} and not admitted  # attempt leaves
    # the admission decision at its call site: collect_bank drops the whole attempt on one bad site
    ns, saved_banks, saved_tb = globals(), dict(E.BANKS), globals()['token_bytes']
    tb = {i: bytes([i]) for i in range(256)}
    try:
        ns['token_bytes'] = lambda _path: tb
        with tempfile.TemporaryDirectory() as tmp:
            cfg, _code = _fixture_attempt(Path(tmp), '  trivial\n  trivial\n  trivial\n'
                                                      '  \u00b7 nlinarith\n  trivial\n'
                                                      '  trivial\n  trivial\n',
                                          'Candidate.lean:2:3: error: a\n'
                                          'Candidate.lean:5:3: error: b\n')
            E.BANKS['fixture'] = cfg
            attempts, y = collect_bank('fixture')
            assert len(attempts) == 1 and len(attempts[0]['sites']) == 2, y
            # the non-ASCII first word is cut on its bytes at the site construction, not in the helper
            assert [s['word'] for s in attempts[0]['sites']] == ['trivial', '\u00b7']
        with tempfile.TemporaryDirectory() as tmp:
            cfg, _code = _fixture_attempt(Path(tmp), '  trivial\n  trivial\n  trivial\n  trivial\n'
                                                      ' \n  trivial\n',
                                          'Candidate.lean:2:3: error: a\n'
                                          'Candidate.lean:6:3: error: b\n')
            E.BANKS['fixture'] = cfg
            attempts, y = collect_bank('fixture')
            assert not attempts and y['site_no_grid_line_attempts'] == 1, y
        with tempfile.TemporaryDirectory() as tmp:
            # three sites, two aligned and one on a blank line: the attempt must leave, though it
            # still has two aligned sites (the old "drop the site, keep the attempt" rule kept it)
            cfg, _code = _fixture_attempt(Path(tmp), '  trivial\n' * 7 + ' \n  trivial\n',
                                          'Candidate.lean:2:3: error: a\n'
                                          'Candidate.lean:5:3: error: b\n'
                                          'Candidate.lean:9:3: error: c\n')
            E.BANKS['fixture'] = cfg
            attempts, y = collect_bank('fixture')
            assert not attempts and y['site_no_grid_line_attempts'] == 1, y
    finally:
        E.BANKS.clear()
        E.BANKS.update(saved_banks)
        ns['token_bytes'] = saved_tb
    # the raw-block -> code-line map the worked examples print
    fake = dict(text='```lean4\ntheorem t : True := by\n  rfl\n```')
    assert raw_code_map('theorem t : True := by\n  rfl\n', fake) == {0: 0, 1: 1}
    # cascade classification: summary, inside, same block, independent
    summary_par = indent_parents(['theorem t : True := by', '  have a : True := by',
                                  '    have c : True := by', '      trivial', '  trivial'])
    s = [dict(line=4, cls='tactic-failed'), dict(line=2, cls='unsolved-goals')]
    classify_cascades(s, summary_par, 1)
    assert s[0]['cascade'] == 'independent' and s[1]['cascade'] == 'encloses'
    s = [dict(line=4, cls='tactic-failed'), dict(line=2, cls='other')]
    classify_cascades(s, summary_par, 1)
    assert s[1]['cascade'] == 'independent'   # only the `unsolved goals` summary encloses
    inside_par = indent_parents(['theorem t : True := by', '  have a : True := by',
                                 '    trivial', '    exact True.intro', '  trivial'])
    s = [dict(line=2, cls='tactic-failed'), dict(line=4, cls='other')]
    classify_cascades(s, inside_par, 1)
    assert s[1]['cascade'] == 'inside'        # only when the flagged header prints first
    s = [dict(line=3, cls='tactic-failed'), dict(line=4, cls='tactic-failed')]
    classify_cascades(s, inside_par, 1)
    assert s[1]['cascade'] == 'same-block'
    # an earlier SITE may hold several error lines; the later site's block test uses all of them
    s = [dict(line=3, cls='tactic-failed', lines=[3, 4]), dict(line=5, cls='other', lines=[5])]
    classify_cascades(s, indent_parents(['theorem t : True := by', '  have a : True := by',
                                         '    trivial', '    have c : True := by',
                                         '      trivial', '  trivial']), 1)
    # line 3 (the site's first header) does not enclose line 5, but its second header line 4 does
    assert s[1]['cascade'] == 'inside'
    apart_par = indent_parents(['theorem t : True := by', '  have a : True := by', '    trivial',
                                '  have b : True := by', '    trivial', '  exact True.intro'])
    s = [dict(line=3, cls='tactic-failed'), dict(line=5, cls='tactic-failed')]
    classify_cascades(s, apart_par, 1)
    assert s[1]['cascade'] == 'independent'
    # delta: dip present, no dip, empty reference
    t = dict(span=[41, 43], word_span=[41, 43],
             refs=[dict(span=[1, 3], word_span=[1, 3]), dict(span=[21, 23], word_span=[21, 23])])
    arr = np.zeros(60)
    arr[41:43] = -2.0
    arr[1:3] = arr[21:23] = -0.5
    assert abs(delta_of(t, arr, 'word')[0] + 1.5) < 1e-12
    assert abs(delta_of(t, np.zeros(60), 'word')[0]) < 1e-12
    assert delta_of(dict(t, refs=[]), arr, 'word') is None
    assert [k_of(i) for i in (1, 2, 3, 7)] == ['1', '2', '3+', '3+']
    # stat: theorem clusters, never attempts across theorems
    rng = np.random.default_rng(SEED)
    st = stat({'a': [-1.0, -0.8], 'b': [-0.6]}, rng)
    assert st['n'] == 3 and st['n_theorems'] == 2 and st['mean'] < -0.5 and st['mde80'] > 0
    assert stat({}, np.random.default_rng(SEED)) is None
    # the decision rule's branches
    def cells(f, l, p, ld=None):
        return dict(first_word=f, later_word=l, paired_word=dict(difference=p),
                    later_pseudo_word=ld)
    tight = lambda m: dict(mean=m, lo=m - 0.03, hi=m + 0.03, n=10, n_theorems=5, mde80=0.03)
    assert decide(cells(tight(-0.20), tight(-0.18), tight(0.0)), 'word')['label'] == \
        'all-error-lines'
    assert decide(cells(tight(-0.20), tight(0.02), tight(-0.22)), 'word')['label'] == 'first-only'
    assert decide(cells(tight(-0.20), tight(-0.18), tight(-0.20)), 'word')['label'] == \
        'not resolved'
    assert decide(cells(tight(0.01), tight(0.02), tight(0.0)), 'word')['label'] == 'not resolved'
    assert decide(cells(tight(-0.20), tight(-0.20), tight(0.0), tight(0.05)), 'word')['label'] \
        == 'not resolved'
    # L entirely above 0 is not "L's interval includes 0": the plan's first-only branch is not taken
    above = dict(mean=0.05, lo=0.02, hi=0.08, n=10, n_theorems=5, mde80=0.06)
    assert decide(cells(tight(-0.20), above, tight(-0.22), above), 'word') == \
        dict(label='not resolved', reason='the later sites are not below 0')
    print('self-test ok')


def main():
    p = argparse.ArgumentParser(prog='failure_later_errors', description=__doc__,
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
