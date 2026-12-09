#!/usr/bin/env python3
"""386i: does the mark at the refused line survive when both attempts choose the same word?

386e split the line Lean names into its first whitespace-delimited word (the tactic the prover
chooses) and the tokens after it, and found the failure-minus-plant gap concentrated on the word.
Its plan names its own limit: on most pairs the failure's word and its plant's word are
**different** tactics, so the gap mixes the confidence of the choice with the identity of the
word chosen. This read removes that ambiguity where the data allow it: on the failures whose
matched passing plant wrote the *same* first word (identical token ids), the two words are the
same token sequence, and the failure-minus-plant gap measures the context, not which word was
chosen.

Statistic: for every failed attempt of the corrected (first-printed) 386 pair map, the mean
per-token signal over the tokens of the line's first word, minus the same mean over the plants
that wrote the same first word. The complement (failures whose plants all wrote a different
word) and the pooled read over all plants are computed beside it. Windows: `word` and `rest`;
signals: `logprob`, `logprob_norm` (the 363 token-rarity control), `entropy`, `mass_above`.
Cells are per bank and pooled, with a 95% theorem-clustered bootstrap (2,000 replicates, seed
386). The class of the line is the first printed header (360/379 convention).

Descriptive and exploratory: no threshold, usability bar, decision rule or verdict, and no
sample is added, dropped or selected on a signal value. The same-word subset is selected on a
covariate (word identity), not on a signal; its yield is reported and the complement is always
shown.

Commands:
  run --table T --pairs P --record R [--meta M]    the read; writes same-word.csv, matched.csv,
                                                  words.csv, observations.json
  check --table T --pairs P --record R [--meta M]  re-run into a temporary folder and compare
  self-test                                       word split, matching, statistic checks

Requires Python 3.9+, numpy and the study container's tokenizers; CPU only, no GPU, Lean, model
or API call.
"""
import argparse
import collections
import csv
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import error_localisation as E  # noqa: E402
from leansignal.analysis.failure_class_gap import class_of_printed  # noqa: E402
from leansignal.analysis.failure_map import pairs_digest  # noqa: E402
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes  # noqa: E402
from leansignal.analysis.trace_token_control import token_means  # noqa: E402
from leansignal.harness.rollouts import read_jsonl  # noqa: E402

WORK = Path('work/leansignal-386-printed')
TABLE = WORK / 'token-table.csv'
META = WORK / 'token-table-meta.json'
PAIRS = Path('work/leansignal-380/data/pairs.json')
RECORD = ROOT / 'experiments' / '386i-same-word'

SIGNALS = ('logprob', 'logprob_norm', 'entropy', 'mass_above')
WINDOWS = ('word', 'rest')
SUBSETS = ('same_word', 'diff_word', 'all')
CLASSES = ('tactic-failed', 'unsolved-goals', 'all')
BOOT, SEED = 2000, 386
MIN_WORD = 10
POPULATION = dict(failures=1969, plants=3579, instances=5548)
PROVER = {'goedel-minif2f': 'Goedel-ProVer-V2-8B',
          'goedel-minif2f-test': 'Goedel-ProVer-V2-8B',
          'deepseek-minif2f': 'DeepSeek-ProVer-V2-7B',
          'deepseek-minif2f-test': 'DeepSeek-ProVer-V2-7B'}
SPLIT = {'goedel-minif2f': 'valid', 'deepseek-minif2f': 'valid',
         'goedel-minif2f-test': 'test', 'deepseek-minif2f-test': 'test'}
BANKS = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')
COLUMNS = ['bank', 'prover', 'split', 'cls', 'subset', 'window', 'signal', 'n_failures',
           'n_theorems', 'n_plants', 'failure_mean', 'plant_mean', 'gap', 'lo', 'hi']
YIELD_COLUMNS = ['bank', 'cls', 'n_failures', 'n_same_word', 'n_diff_word', 'n_same_line']
WORD_COLUMNS = ['bank', 'cls', 'first_word', 'subset', 'n_failures', 'n_theorems',
                'gap', 'lo', 'hi']
DEFINITION = (
    'For every failed attempt of the corrected 386 pair map (first-printed alignment), the '
    'mean per-token signal over the tokens of the line\'s first whitespace-delimited word, minus '
    'the same mean on those matched plants that wrote the same first word (identical token ids); '
    '`same_word` is that control, `diff_word` the failures whose plants all wrote a different '
    'word, and `all` every failure against the mean of all its plants. The `rest` window is the '
    'line\'s remaining tokens. Averaged over failures with a 95% theorem-clustered bootstrap '
    '(2,000 replicates, seed 386), per bank and first-printed error class. Descriptive; no '
    'threshold, bar or verdict.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


# --- inputs ------------------------------------------------------------------------------

def load_table(path):
    """instance key -> {'span': (target, line_tokens, rank), 'rows': {offset: token + signals}}.

    Every line row must place its token at `target + 1 + offset` and every instance must carry
    the full 0..line_tokens-1 offset range, so a row from a neighbouring line cannot be read as
    this line's token."""
    out = collections.defaultdict(dict)
    with open(path, newline='') as fh:
        for r in csv.DictReader(fh):
            if r['region'] != 'line':
                continue
            k = (r['bank'], r['theorem'], r['sample'], r['role'], r['pair_sample'])
            d = out[k]
            span = (int(r['target_token']), int(r['line_tokens']), int(r['target_line']))
            if 'span' in d and d['span'] != span:
                raise SystemExit('instance %r has two line spans %r and %r'
                                 % (k, d['span'], span))
            d['span'] = span
            off = int(r['offset'])
            if int(r['token_index']) != span[0] + 1 + off:
                raise SystemExit('instance %r offset %d is not on its own line' % (k, off))
            d.setdefault('rows', {})[off] = dict(
                token=int(r['token_index']),
                **{f: float(r[f]) for f in ('logprob', 'entropy', 'mass_above')})
    for k, d in out.items():
        if set(d.get('rows', {})) != set(range(d['span'][1])):
            raise SystemExit('instance %r does not carry its full line span' % (k,))
    return dict(out)


def split_word(pieces):
    """(word offsets, rest offsets) of a line from its token byte pieces.

    The word is the first whitespace-delimited run, without the leading indentation; a token
    that straddles the word's end is part of the word. Everything else on the line is rest."""
    text = b''.join(pieces)
    i = 0
    while i < len(text) and chr(text[i]).isspace():
        i += 1
    j = i
    while j < len(text) and not chr(text[j]).isspace():
        j += 1
    starts, ends, off = [], [], 0
    for p in pieces:
        starts.append(off)
        off += len(p)
        ends.append(off)
    word = [o for o in range(len(pieces)) if starts[o] < j and ends[o] > i]
    rest = [o for o in range(len(pieces)) if o not in word]
    return word, rest


def load_instances(spec, table):
    """instance key -> (window values, word token ids, word text, line text).

    The line text is rebuilt from the saved token ids and must equal the raw block's rank-th
    non-empty line; the two paths must agree before the instance is used."""
    vals, word_ids, word_text, line_text = {}, {}, {}, {}
    for bank in spec['banks']:
        cfg = E.BANKS[bank]
        run, split = Path(cfg['run']), cfg['split']
        v = spec['banks'][bank]
        need = {(f['name'], str(f['sample'])) for f in v['failures']}
        need |= {(f['name'], str(s['sample'])) for f in v['failures'] for s in f['sibs']}
        gens = {}
        for p in sorted((run / 'gen' / split).glob('*.jsonl')):
            for g in read_jsonl(p):
                if (p.stem, str(g['sample'])) in need:
                    gens[(p.stem, str(g['sample']))] = g
        missing = need - set(gens)
        if missing:
            raise SystemExit('%d attempts have no generation row (first: %s)'
                             % (len(missing), sorted(missing)[:3]))
        tb = token_bytes(TOKENIZERS['deepseek' if bank.startswith('deepseek') else 'goedel'])
        mu = token_means(bank)[0]
        for (b, thm, sample, role, pair), d in sorted(table.items()):
            if b != bank:
                continue
            g = gens[(thm, sample)]
            ids = np.asarray(g['token_ids'])
            start, n, rank = d['span'][0] + 1, d['span'][1], d['span'][2]
            if start + n > len(ids):
                raise SystemExit('line span %d..%d is past the saved output' % (start, start + n))
            pieces = [tb.get(int(t)) for t in ids[start:start + n]]
            if any(p is None for p in pieces):
                raise SystemExit('line token has no tokenizer bytes')
            text = b''.join(pieces).decode('utf-8', 'replace')
            rb = E.raw_block(g['text'])
            if rb is None:
                raise SystemExit('no raw block for %s %s %s' % (bank, thm, sample))
            grid = [x for i, x in enumerate(rb[1].split('\n')) if i and x.strip()]
            if not (0 <= rank < len(grid)) or grid[rank].strip() != text.strip():
                raise SystemExit('line text mismatch for %s %s %s %s (rank %d)'
                                 % (bank, thm, sample, role, rank))
            word, rest = split_word(pieces)
            rows = d['rows']
            out = {}
            for fam in SIGNALS:
                if fam == 'logprob_norm':
                    raw = [rows[o]['logprob'] - mu[int(ids[rows[o]['token']])] for o in range(n)]
                else:
                    raw = [rows[o][fam] for o in range(n)]
                out[fam] = dict(word=float(np.mean([raw[o] for o in word])) if word else None,
                                rest=float(np.mean([raw[o] for o in rest])) if rest else None)
            k = (bank, thm, sample, role, pair)
            vals[k] = out
            word_ids[k] = tuple(int(ids[rows[o]['token']]) for o in word)
            first = text.split()[0].strip('():,') if text.split() else ''
            word_text[k] = first
            line_text[k] = text.strip()
    return vals, word_ids, word_text, line_text


# --- statistic ---------------------------------------------------------------------------

def ci(per_thm):
    """Row-weighted mean paired gap and its 95% theorem-clustered bootstrap interval."""
    thms = sorted(per_thm)
    sums = np.array([sum(f - q for f, q in per_thm[t]) for t in thms])
    counts = np.array([len(per_thm[t]) for t in thms])
    mean = float(sums.sum() / counts.sum())
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(thms), (BOOT, len(thms)))
    reps = sums[idx].sum(1) / counts[idx].sum(1)
    return mean, float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5)), \
        int(counts.sum()), len(thms)


def key_of(bank, f, role, sample=None):
    return (bank, f['name'], str(sample if sample is not None else f['sample']), role,
            str(f['sample']))


def subset_of(bank, f, word_ids):
    """'same_word' when a plant wrote the same first-word token ids, else 'diff_word'."""
    fk = key_of(bank, f, 'failure')
    fw = word_ids.get(fk)
    if fw is None:
        return None
    if not fw:
        raise SystemExit('instance %r has an empty first word' % (fk,))
    for s in f['sibs']:
        if word_ids.get(key_of(bank, f, 'sibling', s['sample'])) == fw:
            return 'same_word'
    return 'diff_word'


def plants_of(bank, f, vals, word_ids, subset, window, fam):
    """The plant values the subset averages: same-word plants only, or all plants."""
    fk = key_of(bank, f, 'failure')
    pv = []
    for s in f['sibs']:
        pk = key_of(bank, f, 'sibling', s['sample'])
        if pk not in vals or vals[pk][fam][window] is None:
            continue
        if subset == 'same_word' and word_ids.get(pk) != word_ids.get(fk):
            continue
        pv.append(vals[pk][fam][window])
    return pv


def cells(spec, labels, vals, word_ids, want_cls, window, fam, subset):
    """bank -> theorem -> [(failure value, mean plant value)] for one cell, and plants used."""
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    used = collections.Counter()
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            fk = key_of(bank, f, 'failure')
            if fk not in labels or (want_cls != 'all' and labels[fk] != want_cls):
                continue
            if subset in ('same_word', 'diff_word') and subset_of(bank, f, word_ids) != subset:
                continue
            fv = vals.get(fk, {}).get(fam, {}).get(window)
            if fv is None:
                continue
            pv = plants_of(bank, f, vals, word_ids, subset, window, fam)
            if not pv:
                continue
            out[bank][f['name']].append((fv, float(np.mean(pv))))
            used[bank] += len(pv)
    return out, used


def row(bank, cls, subset, window, fam, per, n_plants):
    mean, lo, hi, nf, nt = ci(per)
    fails = [f for t in per for f, _ in per[t]]
    pls = [p for t in per for _, p in per[t]]
    return dict(bank=bank, prover=PROVER.get(bank, 'both'), split=SPLIT.get(bank, 'both'),
                cls=cls, subset=subset, window=window, signal=fam, n_failures=nf,
                n_theorems=nt, n_plants=n_plants, failure_mean=round(float(np.mean(fails)), 6),
                plant_mean=round(float(np.mean(pls)), 6), gap=round(mean, 6), lo=round(lo, 6),
                hi=round(hi, 6))


def pooled(cs):
    """Merge per-bank cells, clustering by (bank, theorem): the two provers share theorems."""
    out = collections.defaultdict(list)
    for bank, thms in cs.items():
        for t, pairs_ in thms.items():
            out[(bank, t)].extend(pairs_)
    return out


def contrast(per_a, per_b):
    """same_word minus diff_word gap, 95% theorem-clustered; the subsets are disjoint."""
    keys = sorted(set(per_a) | set(per_b))
    sa = np.array([sum(f - p for f, p in per_a.get(k, ())) for k in keys], dtype=float)
    ca = np.array([len(per_a.get(k, ())) for k in keys], dtype=float)
    sb = np.array([sum(f - p for f, p in per_b.get(k, ())) for k in keys], dtype=float)
    cb = np.array([len(per_b.get(k, ())) for k in keys], dtype=float)
    mean = float(sa.sum() / ca.sum() - sb.sum() / cb.sum())
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(keys), (BOOT, len(keys)))
    ma = sa[idx].sum(1) / np.maximum(ca[idx].sum(1), 1)
    mb = sb[idx].sum(1) / np.maximum(cb[idx].sum(1), 1)
    ok = (ca[idx].sum(1) > 0) & (cb[idx].sum(1) > 0)
    reps = (ma - mb)[ok]
    return mean, float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))


def read_cells(spec, labels, vals, word_ids):
    rows = []
    for cls in CLASSES:
        for window in WINDOWS:
            for fam in SIGNALS:
                cs = {s: cells(spec, labels, vals, word_ids, cls, window, fam, s)
                      for s in SUBSETS}
                for bank in BANKS + ('pooled',):
                    for subset in SUBSETS:
                        per = cs[subset][0].get(bank) if bank != 'pooled' else pooled(cs[subset][0])
                        if not per or len(per) < 2:
                            continue
                        used = cs[subset][1].get(bank, 0) if bank != 'pooled' \
                            else sum(cs[subset][1].values())
                        rows.append(row(bank, cls, subset, window, fam, per, used))
                    a = cs['same_word'][0].get(bank) if bank != 'pooled' else pooled(cs['same_word'][0])
                    b = cs['diff_word'][0].get(bank) if bank != 'pooled' else pooled(cs['diff_word'][0])
                    if a and b and len(a) >= 2 and len(b) >= 2:
                        mean, lo, hi = contrast(a, b)
                        rows.append(dict(
                            bank=bank, prover=PROVER.get(bank, 'both'),
                            split=SPLIT.get(bank, 'both'), cls=cls, subset='same_minus_diff',
                            window=window, signal=fam,
                            n_failures=sum(len(x) for x in a.values()) + sum(len(x) for x in b.values()),
                            n_theorems='', n_plants='', failure_mean='', plant_mean='',
                            gap=round(mean, 6), lo=round(lo, 6), hi=round(hi, 6)))
    order = {'same_word': 0, 'diff_word': 1, 'all': 2, 'same_minus_diff': 3}
    win = {'word': 0, 'rest': 1}
    rows.sort(key=lambda r: (r['bank'], r['cls'], order[r['subset']], win[r['window']],
                             r['signal']))
    return rows


def read_words(spec, labels, vals, word_ids, word_text):
    """Per first word (>= MIN_WORD failures in a bank or pooled): gap for each subset."""
    out = []
    for cls in ('tactic-failed', 'all'):
        by_subset = {}
        for subset in SUBSETS:
            groups = collections.defaultdict(lambda: collections.defaultdict(list))
            for bank in BANKS:
                for f in spec['banks'][bank]['failures']:
                    fk = key_of(bank, f, 'failure')
                    if fk not in labels or (cls != 'all' and labels[fk] != cls):
                        continue
                    if subset != 'all' and subset_of(bank, f, word_ids) != subset:
                        continue
                    fv = vals[fk]['logprob']['word']
                    pv = plants_of(bank, f, vals, word_ids, subset, 'word', 'logprob')
                    if fv is None or not pv:
                        continue
                    groups[(bank, word_text[fk])][(bank, f['name'])].append(
                        (fv, float(np.mean(pv))))
            by_subset[subset] = groups
        words = sorted({w for (_b, w) in by_subset['all']})
        for word in words:
            for bank in BANKS + ('pooled',):
                for subset in SUBSETS:
                    per = collections.defaultdict(list)
                    for (b, w), thms in by_subset[subset].items():
                        if w != word or (bank != 'pooled' and b != bank):
                            continue
                        for t, xs in thms.items():
                            per[(b, t)].extend(xs)
                    nf = sum(len(x) for x in per.values())
                    if nf < MIN_WORD or len(per) < 2:
                        continue
                    mean, lo, hi, _nf, nt = ci(per)
                    out.append(dict(bank=bank, cls=cls, first_word=word, subset=subset,
                                    n_failures=nf, n_theorems=nt, gap=round(mean, 6),
                                    lo=round(lo, 6), hi=round(hi, 6)))
    order = {'same_word': 0, 'diff_word': 1, 'all': 2}
    out.sort(key=lambda r: (r['bank'], r['cls'], -r['n_failures'], r['first_word'],
                            order[r['subset']]))
    return out


def yield_rows(spec, labels, word_ids, line_text):
    rows = []
    for bank in BANKS:
        for cls in CLASSES:
            n = same = diff = same_line = 0
            for f in spec['banks'][bank]['failures']:
                fk = key_of(bank, f, 'failure')
                if fk not in labels or (cls != 'all' and labels[fk] != cls):
                    continue
                n += 1
                if subset_of(bank, f, word_ids) == 'same_word':
                    same += 1
                else:
                    diff += 1
                if any(line_text.get(key_of(bank, f, 'sibling', s['sample'])) == line_text.get(fk)
                       for s in f['sibs']):
                    same_line += 1
            rows.append(dict(bank=bank, cls=cls, n_failures=n, n_same_word=same,
                             n_diff_word=diff, n_same_line=same_line))
    return rows


# --- run / check -------------------------------------------------------------------------

def labels_of(spec, table):
    labels = {}
    for bank, v in spec['banks'].items():
        cfg = E.BANKS[bank]
        run, split = Path(cfg['run']), cfg['split']
        msgs = {}
        for p in sorted((run / 'verify' / split).glob('*.jsonl')):
            for r in read_jsonl(p):
                msgs[(p.stem, str(r['sample']))] = r.get('messages') or ''
        for f in v['failures']:
            k = key_of(bank, f, 'failure')
            if k in table:
                labels[k] = class_of_printed(msgs.get((f['name'], str(f['sample']))) or '')
    return labels


def load_inputs(table_path, pairs_path, meta_path):
    meta = json.loads(Path(meta_path).read_text())
    if sha_file(table_path) != meta['sha256']:
        raise SystemExit('token table sha256 does not match its meta')
    spec = json.loads(Path(pairs_path).read_text())
    if pairs_digest(spec) != meta['pairs_sha256']:
        raise SystemExit('pairs content does not match the table meta pairs digest')
    counts = dict(failures=0, plants=0, instances=0)
    for v in spec['banks'].values():
        counts['failures'] += len(v['failures'])
        counts['plants'] += sum(len(f['sibs']) for f in v['failures'])
    counts['instances'] = counts['failures'] + counts['plants']
    for k, want in POPULATION.items():
        if counts[k] != want:
            raise SystemExit('pairs population %s=%d, expected %d' % (k, counts[k], want))
    table = load_table(table_path)
    if len(table) != POPULATION['instances']:
        raise SystemExit('%d role instances, expected %d'
                         % (len(table), POPULATION['instances']))
    return spec, table, meta


def write_read(spec, table, meta, record, table_path=TABLE, pairs_path=PAIRS):
    vals, word_ids, word_text, line_text = load_instances(spec, table)
    labels = labels_of(spec, table)
    rows = read_cells(spec, labels, vals, word_ids)
    yields = yield_rows(spec, labels, word_ids, line_text)
    words = read_words(spec, labels, vals, word_ids, word_text)
    record = Path(record)
    record.mkdir(parents=True, exist_ok=True)
    for name, cols, rows_ in (('same-word.csv', COLUMNS, rows),
                              ('matched.csv', YIELD_COLUMNS, yields),
                              ('words.csv', WORD_COLUMNS, words)):
        with open(record / name, 'w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(rows_)
    doc = dict(definition=DEFINITION, population=POPULATION, banks=list(BANKS),
               signals=list(SIGNALS), windows=list(WINDOWS), subsets=list(SUBSETS),
               classes=list(CLASSES), boot=BOOT, seed=SEED, min_word=MIN_WORD,
               cells=len(rows), word_cells=len(words),
               table_sha256=meta['sha256'], pairs_sha256=meta['pairs_sha256'],
               table=str(table_path), pairs=str(pairs_path),
               same_word=sum(r['n_same_word'] for r in yields if r['cls'] == 'all'))
    (record / 'observations.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    return len(rows), len(yields), len(words)


def run(table_path, pairs_path, record, meta_path=META):
    spec, table, meta = load_inputs(table_path, pairs_path, meta_path)
    n, y, w = write_read(spec, table, meta, record, table_path, pairs_path)
    print('wrote %d cells, %d yield rows and %d word cells to %s' % (n, y, w, record))


def check(table_path, pairs_path, record, meta_path=META):
    record = Path(record)
    with tempfile.TemporaryDirectory() as tmp:
        run(table_path, pairs_path, tmp, meta_path)
        bad = [name for name in ('same-word.csv', 'matched.csv', 'words.csv',
                                 'observations.json')
               if Path(tmp, name).read_bytes() != (record / name).read_bytes()]
        if bad:
            raise SystemExit('the frozen read does not reproduce: %s' % ', '.join(bad))
    print('386i check ok: the committed read reproduces from its frozen inputs')


# --- self-test ---------------------------------------------------------------------------

def self_test():
    # leading spaces are not part of the word; a straddling token belongs to it
    assert split_word([b'  ', b'rw', b' [h]']) == ([1], [0, 2])
    assert split_word([b'  rw', b' [h]']) == ([0], [1])
    assert split_word([b'nlinarith']) == ([0], [])
    # an all-indentation line has an empty word
    assert split_word([b'   ']) == ([], [0])

    # same-word matching is on token ids, not text
    words = {
        ('b', 't', '0', 'failure', '0'): (5, 6),
        ('b', 't', '1', 'sibling', '0'): (5, 6),
        ('b', 't', '2', 'sibling', '0'): (7,),
    }
    f = dict(name='t', sample='0', sibs=[dict(sample='1'), dict(sample='2')])
    assert key_of('b', f, 'failure') == ('b', 't', '0', 'failure', '0')
    assert subset_of('b', f, words) == 'same_word'
    words[('b', 't', '1', 'sibling', '0')] = (7,)
    assert subset_of('b', f, words) == 'diff_word'
    # an empty first word is a hard error, not a silent diff_word count
    words[('b', 't', '0', 'failure', '0')] = ()
    try:
        subset_of('b', f, words)
    except SystemExit:
        pass
    else:
        raise AssertionError('empty first word did not raise SystemExit')

    # the paired statistic: row-weighted, clustered over theorems
    good = {'thm1': [(-0.5, 0.0), (-0.3, 0.0)], 'thm2': [(-0.4, 0.0)]}
    mean, lo, hi, nf, nt = ci(good)
    assert abs(mean + 0.4) < 1e-12 and nf == 3 and nt == 2
    assert lo <= mean <= hi

    # plants_of restricts to the same-word plants only
    vals = {('b', 't', '0', 'failure', '0'): {'logprob': {'word': -1.0}},
            ('b', 't', '1', 'sibling', '0'): {'logprob': {'word': -0.5}},
            ('b', 't', '2', 'sibling', '0'): {'logprob': {'word': -9.0}}}
    pv = plants_of('b', dict(f, sibs=[dict(sample='1'), dict(sample='2')]), vals,
                   {('b', 't', '0', 'failure', '0'): (5,),
                    ('b', 't', '1', 'sibling', '0'): (5,),
                    ('b', 't', '2', 'sibling', '0'): (7,)},
                   'same_word', 'word', 'logprob')
    assert pv == [-0.5], pv
    print('failure_same_word self-test ok')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='phase', required=True)
    for name in ('run', 'check'):
        p = sub.add_parser(name)
        p.add_argument('--table', default=str(TABLE))
        p.add_argument('--pairs', default=str(PAIRS))
        p.add_argument('--meta', default=str(META))
        p.add_argument('--record', default=str(RECORD))
    sub.add_parser('self-test')
    a = ap.parse_args()
    if a.phase == 'run':
        run(a.table, a.pairs, a.record, a.meta)
    elif a.phase == 'check':
        check(a.table, a.pairs, a.record, a.meta)
    else:
        self_test()


if __name__ == '__main__':
    main()
