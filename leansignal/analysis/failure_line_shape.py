#!/usr/bin/env python3
"""386d: is the map's dip about the line, and is it local to it?

386 aligned the saved token signals on the line Lean rejects and reported the failure-minus-plant
gap pooled over every failed attempt. A pooled mean hides *which* line Lean named, and a
failure-minus-plant difference can be a whole-attempt confidence difference rather than a
deviation at that line. This read asks the line's own two questions on the same frozen table.

1. **Which lines carry the dip?** The same class of Lean error can point at a line that opens a
   tactic block (`... := by`, `<;>`, `·`) or at a refuted tactic line (`rw ...`, `nlinarith`), and
   the tokens after the two kinds differ. Every targeting line is labelled by its shape and its
   first word, and each failure is compared with its own matched plants. The same-shape and
   same-word controls keep a plant only when its line carries the failure line's label, the
   narrower comparison the pooled plant mix cannot make.
2. **Is the dip local to the line?** The 20 tokens before the line give each attempt its own local
   baseline: a gap already present before the line is an attempt-level confidence difference, not
   a local deviation.

Statistic: for every failing attempt of the frozen 386 pair map, the paired gap
`value(failure) - mean(value(plants))` in one window (the before mean, the line mean, or the +3
token), averaged over failures, with a 95% theorem-clustered bootstrap (2,000 replicates, seed 386).
Classes are read from the header at the line the map aligns on, in 360's six-class
vocabulary; the map itself decides that header (earliest source position for the withdrawn
map, first printed for the corrected map). The read is exploratory and descriptive: no
threshold, usability bar, decision rule or verdict, and no sample is added, dropped or
selected on a signal value.

Commands:
  run --table T [--pairs P] --record R   the read; writes shape.csv and shape.json
  check --record R [--pairs P]           verify the written read against its frozen inputs
  --self-test                            class, line-text, pairing and bootstrap checks

The table is the frozen 386 token table (sha256 in its own `token-table-meta.json`, whose
pairs digest names the map); the population is that map's failures and plants. Requires
Python 3.9+, numpy and the study container's tokenizers; CPU only, no GPU, Lean or model call.
"""
import argparse
import collections
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import error_localisation as E  # noqa: E402
from leansignal.analysis.failure_class_gap import class_in, map_of, population_of  # noqa: E402
from leansignal.analysis.failure_map import pairs_digest  # noqa: E402
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes  # noqa: E402
from leansignal.harness.rollouts import read_jsonl  # noqa: E402

TABLE = Path('work/leansignal-386-printed/token-table.csv')
PAIRS = Path('work/leansignal-380/data/pairs.json')
RECORD = ROOT / 'experiments' / '386d-line-shape'

FAMS = ('logprob', 'entropy', 'mass_above')
WINDOWS = ('before', 'line', 'after3')
CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'parse', 'other')
BOOT, SEED = 2000, 386
PROVER = {'goedel-minif2f': 'Goedel-ProVer-V2-8B',
          'goedel-minif2f-test': 'Goedel-ProVer-V2-8B',
          'deepseek-minif2f': 'DeepSeek-ProVer-V2-7B',
          'deepseek-minif2f-test': 'DeepSeek-ProVer-V2-7B'}
BANKS = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')
LEVELS = (('class', 'all'), ('class_shape', 'all'), ('class_shape', 'same_shape'),
          ('class_word', 'all'), ('class_word', 'same_word'))
COLUMNS = ['level', 'control', 'bank', 'signal', 'window', 'cls', 'label', 'n_failures',
           'n_theorems', 'n_plants', 'gap', 'lo', 'hi']
DEFINITION = (
    'Paired failure-minus-matched-plants gap of the 386 token signals at the line Lean names: the '
    'mean over the 20 tokens before the line, the line mean, or the raw +3 token, averaged over '
    'failures with a 95% theorem-clustered bootstrap (2,000 replicates, seed 386). Failure lines '
    'are labelled by their class (the header at the aligned line under the map\'s convention), '
    'block-opening shape and first word; the same-shape and same-word controls keep only plants '
    'carrying the failure line\'s label. Descriptive; no threshold, bar or verdict.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def shape_word(text):
    """(block-opening shape, first word) of a targeting line.

    A block opener ends with `by`, `<;>` or `·`, so the next content token starts a new tactic
    block; a flat line's next content token continues the same script."""
    st = (text or '').strip()
    if not st:
        return 'flat', ''
    words = st.split()
    return ('block' if words[-1] in ('by', '<;>', '·') else 'flat'), words[0].strip('():,')


def load_table(path):
    """instance key -> line span, guard rank and window values.

    `target_token` and `line_tokens` are base fields, but the map's line_boundary rows override
    `line_tokens` with a neighbouring line's length. Reading the last row of an instance silently
    reads a different line's token span and mislabels every line's shape; only the
    before/line/after rows carry the target line's own length, and they must agree."""
    out = collections.defaultdict(dict)
    with open(path, newline='') as fh:
        for r in csv.DictReader(fh):
            k = (r['bank'], r['theorem'], r['sample'], r['role'], r['pair_sample'])
            d = out[k]
            if r['region'] in ('before', 'line', 'after'):
                span = (int(r['target_token']), int(r['line_tokens']), int(r['target_line']))
                if 'span' in d and d['span'] != span:
                    raise SystemExit('instance %r has inconsistent line spans %r and %r'
                                     % (k, d['span'], span))
                d['span'] = span
            for fam in FAMS:
                if r[fam] == '':
                    continue
                key = r['region'] if r['region'] == 'line' else r['region'] + r['offset']
                d.setdefault('w', {}).setdefault(fam, {}).setdefault(key, []).append(float(r[fam]))
    if any('span' not in d for d in out.values()):
        raise SystemExit('some role instances have no line rows')
    return out


def window_value(d, fam, window):
    w = d.get('w', {}).get(fam, {})
    if window == 'line':
        xs = w.get('line') or []
    elif window == 'before':
        xs = [x for k, v in w.items() if k.startswith('before') for x in v]
    elif window == 'after3':
        xs = w.get('after3') or []
    else:
        raise ValueError(window)
    if not xs:
        return None
    return float(np.mean(xs)) if window != 'after3' else float(xs[0])


def load_labels(spec, table, convention):
    """role instance -> class, shape, word and window values, from each bank's own inputs."""
    labels = {}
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
        msgs = {}
        for p in sorted((run / 'verify' / split).glob('*.jsonl')):
            for r in read_jsonl(p):
                msgs[(p.stem, str(r['sample']))] = r.get('messages') or ''
        tb = token_bytes(TOKENIZERS['deepseek' if bank.startswith('deepseek') else 'goedel'])
        for (b, thm, sample, role, pair), d in table.items():
            if b != bank:
                continue
            g = gens.get((thm, sample))
            if g is None:
                continue
            target, line_tokens, rank = d['span']
            ids = np.asarray(g['token_ids'])
            text = b''.join(tb[int(i)] for i in
                            ids[target + 1:target + 1 + line_tokens]).decode('utf-8', 'replace')
            # independent path to the same text: the raw block's rank-th non-empty line. Both
            # must agree before any label is used, which is how a wrong span is caught.
            rb = E.raw_block(g['text'])
            if rb is None:
                raise SystemExit('no raw block for %s %s %s' % (bank, thm, sample))
            grid = [x for i, x in enumerate(rb[1].split('\n')) if i and x.strip()]
            if not (0 <= rank < len(grid)) or grid[rank].strip() != text.strip():
                raise SystemExit('line text mismatch for %s %s %s %s (rank %d)'
                                 % (bank, thm, sample, role, rank))
            shape, word = shape_word(text)
            labels[(bank, thm, sample, role, pair)] = dict(
                cls=class_in(msgs.get((thm, sample)) or '', convention),
                shape=shape, word=word,
                vals={fam: {w: window_value(d, fam, w) for w in WINDOWS} for fam in FAMS})
    return labels


def label_of(fl, level):
    if level == 'class':
        return (fl['cls'],)
    if level == 'class_shape':
        return (fl['cls'], fl['shape'])
    return (fl['cls'], fl['word'])


def paired_cells(spec, labels, level, control, window, fam):
    """(bank, label) -> theorem -> paired differences; and plants used per cell."""
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    used = collections.Counter()
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            name, sample = f['name'], str(f['sample'])
            fk = (bank, name, sample, 'failure', sample)
            fl = labels.get(fk)
            if fl is None:
                continue
            fv = fl['vals'][fam][window]
            if fv is None:
                continue
            plants = []
            for s in f['sibs']:
                pl = labels.get((bank, name, str(s['sample']), 'sibling', sample))
                if pl is None or pl['vals'][fam][window] is None:
                    continue
                if control == 'same_shape' and pl['shape'] != fl['shape']:
                    continue
                if control == 'same_word' and pl['word'] != fl['word']:
                    continue
                plants.append(pl['vals'][fam][window])
            if not plants:
                continue
            label = label_of(fl, level)
            cells[(bank, label)][name].append(fv - float(np.mean(plants)))
            used[(bank, label)] += len(plants)
    return cells, used


def cells_to_rows(cells, used, rng):
    rows = []
    for (bank, label), per in sorted(cells.items()):
        thms = sorted(per)
        flat = [x for t in thms for x in per[t]]
        if not flat:
            continue
        reps = []
        for _ in range(BOOT):
            idx = rng.integers(0, len(thms), len(thms))
            reps.append(np.mean([x for i in idx for x in per[thms[i]]]))
        lo, hi = np.percentile(reps, [2.5, 97.5]) if reps else (float('nan'), float('nan'))
        rows.append(dict(cls=label[0], label='|'.join(label), bank=bank,
                         n_failures=len(flat), n_theorems=len(thms),
                         n_plants=used[(bank, label)], gap=float(np.mean(flat)),
                         lo=float(lo), hi=float(hi)))
    return rows


def verify_pairs(spec, pairs_sha256, population):
    """Refuse unless the loaded pairs recompute to the frozen digest and population.

    The digest is recomputed from the loaded content, never copied from a stored
    field, so a tampered pairs file is refused even when its counts still match."""
    if pairs_digest(spec) != pairs_sha256:
        raise SystemExit('pairs digest does not match the meta pairs_sha256')
    counts = dict(failures=0, plants=0, unique_attempts=0)
    for v in spec['banks'].values():
        counts['failures'] += len(v['failures'])
        counts['plants'] += sum(len(f['sibs']) for f in v['failures'])
        counts['unique_attempts'] += len(v['lines'])
    for k, v in population.items():
        if counts[k] != v:
            raise SystemExit('pairs population %s=%d, expected the frozen %d'
                             % (k, counts[k], v))


def run(table_path, pairs_path, record):
    meta = json.loads((Path(table_path).parent / 'token-table-meta.json').read_text())
    if sha_file(table_path) != meta['sha256']:
        raise SystemExit('token table does not match its own meta sha256')
    rule = map_of(meta)
    spec = json.loads(Path(pairs_path).read_text())
    verify_pairs(spec, meta['pairs_sha256'], population_of(meta))
    table = load_table(table_path)
    if len(table) != rule['failures'] + rule['plants']:
        raise SystemExit('%d role instances, expected %d'
                         % (len(table), rule['failures'] + rule['plants']))
    labels = load_labels(spec, table, rule['class_convention'])
    print('labelled %d role instances' % len(labels), flush=True)
    record = Path(record)
    record.mkdir(parents=True, exist_ok=True)
    rows = []
    for level, control in LEVELS:
        for window in WINDOWS:
            for fam in FAMS:
                cells, used = paired_cells(spec, labels, level, control, window, fam)
                for r in cells_to_rows(cells, used, np.random.default_rng(SEED)):
                    r.update(level=level, control=control, window=window, signal=fam)
                    rows.append(r)
    rows.sort(key=lambda r: (r['level'], r['control'], r['signal'], r['window'], r['bank'],
                             r['label']))
    with open(record / 'shape.csv', 'w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    doc = dict(definition=DEFINITION, population=population_of(meta), table_sha256=meta['sha256'],
               pairs_sha256=meta['pairs_sha256'], cells=len(rows),
               provenance=dict(table=str(table_path), boot=BOOT, seed=SEED))
    (record / 'shape.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print('wrote %d cells to %s' % (len(rows), record))


def self_test():
    assert class_in('Candidate.lean:3:7: error: unknown identifier \'foo\'', 'printed') == \
        'unknown-name'
    assert class_in('Candidate.lean:3:7: error: type mismatch', 'printed') == 'type-mismatch'
    assert class_in('Candidate.lean:3:7: error: unsolved goals\n⊢ False', 'printed') == \
        'unsolved-goals'
    # a summary printed before a body error is the aligned header under the first-printed rule
    two = ('Candidate.lean:14:23: error: application type mismatch\n'
           'Candidate.lean:12:21: error: unsolved goals')
    assert class_in(two, 'printed') == 'type-mismatch'
    assert class_in(two, 'earliest') == 'unsolved-goals'
    assert class_in('', 'printed') == 'other'
    assert shape_word('  rw [h]') == ('flat', 'rw')
    assert shape_word('  have h : x = 1 := by\n') == ('block', 'have')
    assert shape_word('  simp <;>') == ('block', 'simp')
    assert shape_word('') == ('flat', '')
    # a byte tokenizer: the line's own bytes are the tokens after the newline boundary
    text = '```lean4\ntheorem t : 1 = 1 := by\n  rw [one_eq_one]\n```'
    ids, tb = [], {}
    for i, ch in enumerate(text):
        ids.append(i)
        tb[i] = ch.encode()
    g = dict(text=text, token_ids=ids)
    rb = E.raw_block(g['text'])
    grid = [x for i, x in enumerate(rb[1].split('\n')) if i and x.strip()]
    assert grid[0].strip() == 'rw [one_eq_one]'
    # line_tokens is the count after the boundary token; the raw rank is the same line
    start = text.rindex('\n', 0, text.index('rw'))   # the newline before the line is the boundary
    span = b''.join(tb[i] for i in ids[start + 1:start + 1 + len(grid[0])])
    assert span.decode() == grid[0]
    # pairing: a constant failure shift gives that gap; unequal plant counts are averaged per
    # failure, not pooled across failures
    cells = {('b', ('c',)): {'t1': [0.5, 0.5], 't2': [0.5]}}
    used = collections.Counter({('b', ('c',)): 3})
    rows = cells_to_rows(cells, used, np.random.default_rng(0))
    assert abs(rows[0]['gap'] - 0.5) < 1e-12 and rows[0]['n_failures'] == 3
    assert rows[0]['lo'] <= rows[0]['gap'] <= rows[0]['hi'] and rows[0]['n_theorems'] == 2
    # one plant per failure makes the paired mean equal the unpaired mean; unequal counts do not
    two = {('b', ('c',)): {'t1': [1.0], 't2': [0.0]}}
    used2 = collections.Counter({('b', ('c',)): 2})
    assert abs(cells_to_rows(two, used2, np.random.default_rng(0))[0]['gap'] - 0.5) < 1e-12
    # pairs guard: a tampered pairs file with the same counts is refused, and a short
    # population is refused even when its digest is recomputed to match
    spec = {'banks': {'b': {'failures': [{'sibs': ['p']}], 'lines': {'a': [1]}, 'sizes': {}}}}
    expect = dict(failures=1, plants=1, unique_attempts=1)
    verify_pairs(spec, pairs_digest(spec), expect)
    tampered = {'banks': {'b': {'failures': [{'sibs': ['q']}], 'lines': {'a': [1]},
                                          'sizes': {}}}}
    try:
        verify_pairs(tampered, pairs_digest(spec), expect)
    except SystemExit:
        pass
    else:
        raise AssertionError('tampered pairs were not refused')
    short = {'banks': {'b': {'failures': [{'sibs': ['p']}], 'lines': {}, 'sizes': {}}}}
    try:
        verify_pairs(short, pairs_digest(short), expect)
    except SystemExit:
        pass
    else:
        raise AssertionError('short pairs population was not refused')
    print('failure_line_shape self-test passed')


def check(record, pairs_path):
    record = Path(record)
    doc = json.loads((record / 'shape.json').read_text())
    table = doc['provenance']['table']
    if sha_file(table) != doc['table_sha256']:
        raise SystemExit('the token table changed since the read')
    meta = json.loads((Path(table).parent / 'token-table-meta.json').read_text())
    population = population_of(meta)
    if doc['population'] != population:
        raise SystemExit('the recorded population is not the frozen population of its table')
    if doc['pairs_sha256'] != meta['pairs_sha256']:
        raise SystemExit('the recorded pairs digest is not the table\'s own map')
    verify_pairs(json.loads(Path(pairs_path).read_text()), doc['pairs_sha256'], population)
    rows = list(csv.DictReader(open(record / 'shape.csv', newline='')))
    if len(rows) != doc['cells']:
        raise SystemExit('shape.csv has %d rows, shape.json %d cells'
                         % (len(rows), doc['cells']))
    for r in rows:
        if r['cls'] not in CLASSES or (r['level'], r['control']) not in LEVELS \
                or r['signal'] not in FAMS or r['window'] not in WINDOWS:
            raise SystemExit('unknown class or level in the table: %s/%s/%s/%s/%s'
                             % (r['level'], r['control'], r['signal'], r['window'], r['cls']))
    head = [r for r in rows if r['level'] == 'class' and r['control'] == 'all'
            and r['window'] == 'line' and r['signal'] == 'logprob']
    if sum(int(r['n_failures']) for r in head) != population['failures'] \
            or sum(int(r['n_plants']) for r in head) != population['plants']:
        raise SystemExit('the class/all line counts do not add to the frozen population')
    print('386d check ok: %d cells, %d failures over %d banks'
          % (len(rows), population['failures'], len({r['bank'] for r in rows})))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--self-test', action='store_true')
    sub = p.add_subparsers(dest='phase')
    r = sub.add_parser('run')
    r.add_argument('--table', default=str(TABLE))
    r.add_argument('--pairs', default=str(PAIRS))
    r.add_argument('--record', default=str(RECORD))
    c = sub.add_parser('check')
    c.add_argument('--record', default=str(RECORD))
    c.add_argument('--pairs', default=str(PAIRS))
    a = p.parse_args()
    if a.self_test:
        self_test()
    elif a.phase == 'run':
        run(Path(a.table), Path(a.pairs), Path(a.record))
    elif a.phase == 'check':
        check(Path(a.record), Path(a.pairs))
    else:
        p.error('choose run or check, or pass --self-test')


if __name__ == '__main__':
    main()
