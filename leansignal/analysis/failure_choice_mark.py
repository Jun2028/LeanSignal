#!/usr/bin/env python3
"""386e: at the line Lean refuses, which token carries the mark?

386 aligned the saved token signals on the line Lean rejects and reported one failure-minus-plant
gap per line. 386c split that gap by the kind of error and 386d by the line's shape. This read
asks a third question on the same frozen table: **inside** the line, which tokens carry the gap —
the line's first word (the tactic the prover chooses) or the tokens that spell out its arguments?

For every failing attempt of the frozen 386 pair map and every matched passing plant, the line
Lean names is split into the tokens that intersect its first whitespace-delimited word (the
leading indentation is not part of the word) and the line's remaining tokens. Each window's signal
is the mean over its tokens; the statistic is the paired failure-minus-plants gap, averaged over
failures with a 95% theorem-clustered bootstrap (2,000 replicates, seed 386), per bank and error
class. The concentration row compares the two windows inside the same role instance. The class
is the header at the line the map aligns on under the map's own convention (earliest source
position for the withdrawn map, first printed for the corrected map).

The cut follows an exploratory pass over the same frozen table after 386c and 386d, and the
record is descriptive: no threshold, usability bar, decision rule or verdict, and no sample is
added, dropped or selected on a signal value.

Commands:
  run --table T --pairs P --record R [--anchor A]   the read; writes choice-gap.csv,
                                       choice-words.csv, observations.json
  check --table T --pairs P --record R [--anchor A]  re-run the read into a temporary folder
                                       and compare it with the committed files
  self-test                            word split, class rule, pairing and bootstrap checks

Requires Python 3.9+, numpy and the study container's tokenizers; CPU only, no GPU, Lean, model
or API call. The table is the frozen 386 token table (sha256 in its `token-table-meta.json`).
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
from leansignal.analysis.failure_class_gap import class_in, map_of, population_of  # noqa: E402
from leansignal.analysis.failure_map import pairs_digest  # noqa: E402
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes  # noqa: E402
from leansignal.analysis.trace_token_control import token_means  # noqa: E402
from leansignal.harness.rollouts import read_jsonl  # noqa: E402

TABLE = Path('work/leansignal-386-printed/token-table.csv')
PAIRS = Path('work/leansignal-380/data/pairs.json')
RECORD = ROOT / 'experiments' / '386e-choice-mark'
ANCHOR = ROOT / 'experiments' / '386c-class-gap' / 'class-gap.csv'

SIGNALS = ('logprob', 'logprob_norm', 'entropy', 'mass_above')
WINDOWS = ('line', 'word', 'rest')
CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'parse', 'other')
READ_CLASSES = ('all',) + CLASSES
BOOT, SEED = 2000, 386
MIN_WORD = 15
PROVER = {'goedel-minif2f': 'Goedel-ProVer-V2-8B',
          'goedel-minif2f-test': 'Goedel-ProVer-V2-8B',
          'deepseek-minif2f': 'DeepSeek-ProVer-V2-7B',
          'deepseek-minif2f-test': 'DeepSeek-ProVer-V2-7B'}
SPLIT = {'goedel-minif2f': 'valid', 'deepseek-minif2f': 'valid',
         'goedel-minif2f-test': 'test', 'deepseek-minif2f-test': 'test'}
BANKS = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')
COLUMNS = ['bank', 'prover', 'split', 'cls', 'window', 'signal', 'n_failures', 'n_theorems',
           'n_plants', 'failure_mean', 'plant_mean', 'gap', 'lo', 'hi']
WORD_COLUMNS = ['bank', 'cls', 'first_word', 'n_failures', 'n_theorems',
                'word_gap', 'word_lo', 'word_hi', 'rest_gap', 'rest_lo', 'rest_hi']
DEFINITION = (
    'Within the line Lean names, the paired failure-minus-matched-plants gap of the 386 token '
    'signals on the tokens of its first whitespace-delimited word (leading indentation excluded) '
    'and on the line\'s remaining tokens, per bank and the error class at the aligned line '
    'under the map\'s own convention. '
    'Averaged over failures with a 95% theorem-clustered bootstrap (2,000 replicates, seed 386). '
    'The word_minus_rest row compares the two windows inside the same role instance. Descriptive; '
    'no threshold, bar or verdict.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


# --- inputs ------------------------------------------------------------------------------

def load_table(path):
    """instance key -> {'span': (target, line_tokens, rank), 'rows': {offset: token + signals}}.

    The line rows are the failing/planted line's own tokens; every row must place its token at
    `target + 1 + offset` and every instance must carry the full 0..line_tokens-1 offset range,
    so a row from a neighbouring line (the trap 386d found on the boundary rows) cannot be read
    as this line's token."""
    out = collections.defaultdict(dict)
    with open(path, newline='') as fh:
        for r in csv.DictReader(fh):
            if r['region'] != 'line':
                continue
            k = (r['bank'], r['theorem'], r['sample'], r['role'], r['pair_sample'])
            d = out[k]
            span = (int(r['target_token']), int(r['line_tokens']), int(r['target_line']))
            if 'span' in d and d['span'] != span:
                raise SystemExit('instance %r has two line spans %r and %r' % (k, d['span'], span))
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
    return out


def split_word(pieces):
    """(word offsets, rest offsets) of a line from its token byte pieces.

    The word is the first whitespace-delimited run, without the leading indentation; a token
    that straddles the word's end is part of the word. Everything else on the line is the rest."""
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


def load_instances(spec, table, convention):
    """instance key -> {signal: {window: value}}; and failure key -> (class, first word).

    The line text is rebuilt from the saved token ids and must equal the raw block's rank-th
    non-empty line; both paths must agree before the instance is used."""
    vals, lab = {}, {}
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
        msgs = {}
        for p in sorted((run / 'verify' / split).glob('*.jsonl')):
            for r in read_jsonl(p):
                msgs[(p.stem, str(r['sample']))] = r.get('messages') or ''
        tb = token_bytes(TOKENIZERS['deepseek' if bank.startswith('deepseek') else 'goedel'])
        mu = token_means(bank)[0]
        for (b, thm, sample, role, pair), d in sorted(table.items()):
            if b != bank:
                continue
            g = gens[(thm, sample)]
            ids = np.asarray(g['token_ids'])
            # the table's target_token is the boundary before the line; the line's own tokens
            # start one place later (the map's `start_k`), and that span is what it reads
            start, n, rank = d['span'][0] + 1, d['span'][1], d['span'][2]
            end = start + n
            if end > len(ids):
                raise SystemExit('line span %d..%d is past the saved output' % (start, end))
            pieces = [tb.get(int(t)) for t in ids[start:end]]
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
                    raw = [rows[o]['logprob'] - mu[int(ids[rows[o]['token']])]
                           for o in range(n)]
                else:
                    raw = [rows[o][fam] for o in range(n)]
                out[fam] = dict(line=float(np.mean(raw)) if raw else None,
                                word=float(np.mean([raw[o] for o in word])) if word else None,
                                rest=float(np.mean([raw[o] for o in rest])) if rest else None)
            k = (bank, thm, sample, role, pair)
            vals[k] = out
            if role == 'failure':
                words = text.split()
                lab[k] = (class_in(msgs.get((thm, sample)) or '', convention),
                          words[0].strip('():,') if words else '')
    return vals, lab


# --- statistic ---------------------------------------------------------------------------

def ci(per_thm):
    """Row-weighted mean paired gap and its 95% theorem-clustered bootstrap interval."""
    thms = sorted(per_thm)
    sums = np.array([sum(f - p for f, p in per_thm[t]) for t in thms])
    counts = np.array([len(per_thm[t]) for t in thms])
    mean = float(sums.sum() / counts.sum())
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(thms), (BOOT, len(thms)))
    reps = sums[idx].sum(1) / counts[idx].sum(1)
    return mean, float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5)), \
        int(counts.sum()), len(thms)


def plants_of(spec, bank, f, vals, window, fam):
    pv = []
    for s in f['sibs']:
        pk = (bank, f['name'], str(s['sample']), 'sibling', str(f['sample']))
        if pk in vals and vals[pk][fam][window] is not None:
            pv.append(vals[pk][fam][window])
    return pv


def paired(spec, vals, lab, want_cls, window, fam):
    """bank -> theorem -> [(failure value, mean plant value)] and the plant count."""
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    used = collections.Counter()
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            fk = (bank, f['name'], str(f['sample']), 'failure', str(f['sample']))
            if fk not in vals:
                continue
            if want_cls != 'all' and lab[fk][0] != want_cls:
                continue
            fv = vals[fk][fam][window]
            if fv is None:
                continue
            pv = plants_of(spec, bank, f, vals, window, fam)
            if not pv:
                continue
            cells[bank][f['name']].append((fv, float(np.mean(pv))))
            used[bank] += len(pv)
    return cells, used


def concentration(spec, vals, lab, want_cls, fam):
    """bank -> theorem -> [(word-rest failure, mean word-rest plants)]."""
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            fk = (bank, f['name'], str(f['sample']), 'failure', str(f['sample']))
            if fk not in vals:
                continue
            if want_cls != 'all' and lab[fk][0] != want_cls:
                continue
            fv = vals[fk][fam]
            if fv['word'] is None or fv['rest'] is None:
                continue
            pv = []
            for s in f['sibs']:
                pk = (bank, f['name'], str(s['sample']), 'sibling', str(f['sample']))
                if pk in vals and vals[pk][fam]['word'] is not None \
                        and vals[pk][fam]['rest'] is not None:
                    pv.append(vals[pk][fam]['word'] - vals[pk][fam]['rest'])
            if not pv:
                continue
            cells[bank][f['name']].append((fv['word'] - fv['rest'], float(np.mean(pv))))
    return cells


def words_of(spec, vals, lab, bank, want_cls, want_word, window):
    """theorem -> [(failure value, mean plant value)] for one first word and window."""
    per = collections.defaultdict(list)
    for f in spec['banks'][bank]['failures']:
        fk = (bank, f['name'], str(f['sample']), 'failure', str(f['sample']))
        if fk not in vals or lab[fk][0] != want_cls or lab[fk][1] != want_word:
            continue
        fv = vals[fk]['logprob'][window]
        if fv is None:
            continue
        pv = [vals[pk]['logprob'][window] for pk in
              [(bank, f['name'], str(s['sample']), 'sibling', str(f['sample']))
               for s in f['sibs']]
              if pk in vals and vals[pk]['logprob'][window] is not None]
        if pv:
            per[f['name']].append((fv, float(np.mean(pv))))
    return per


def anchor_line_means(anchor, rows, convention):
    """Assert the line window reproduces 386c's published class gaps exactly.

    The same population, class rule and pairing must give the same line-window gap; a mismatch
    means this read is not reading the table (386c read). Only the convention the map's own
    aligned line uses is anchored, and only cells this read can carry: the bootstrap needs two
    theorem clusters, so a class with a single theorem in a bank is absent here and is skipped
    in the anchor only for that reason."""
    want = {}
    with open(anchor, newline='') as fh:
        for r in csv.DictReader(fh):
            if r['convention'] != convention or r['window'] != 'line':
                continue
            want[(r['bank'], r['cls'], r['signal'])] = (
                float(r['gap']), int(r['n_failures']), int(r['n_theorems']))
    seen = set()
    for row in rows:
        if row['window'] != 'line' or row['cls'] == 'all':
            continue
        k = (row['bank'], row['cls'], row['signal'])
        if k not in want:
            if row['signal'] in ('logprob', 'entropy', 'logprob_norm'):
                raise SystemExit('line window cell has no 386c anchor: %r' % (k,))
            continue  # mass_above is this read's fourth signal, not in 386c's table
        gap, nf, _nt = want[k]
        if row['n_failures'] != nf or abs(row['gap'] - gap) > 2e-6:
            raise SystemExit('line window does not reproduce 386c for %r: %r vs %r'
                             % (k, (row['gap'], row['n_failures']), want[k]))
        seen.add(k)
    dropped = [k for k in want if k not in seen and want[k][2] >= 2]
    if dropped:
        raise SystemExit('this read dropped %d of 386c\'s anchored class cells: %r'
                         % (len(dropped), dropped[:3]))


# --- run / check -------------------------------------------------------------------------

def read(spec, vals, lab):
    rows = []
    for bank in BANKS:
        for cls in READ_CLASSES:
            for fam in SIGNALS:
                for window in WINDOWS:
                    cells, used = paired(spec, vals, lab, cls, window, fam)
                    per = cells.get(bank) or {}
                    if len(per) < 2:
                        continue
                    mean, lo, hi, nf, nt = ci(per)
                    fails = [f for t in per for f, _ in per[t]]
                    plants = [p for t in per for _, p in per[t]]
                    rows.append(dict(
                        bank=bank, prover=PROVER[bank], split=SPLIT[bank], cls=cls,
                        window=window, signal=fam, n_failures=nf, n_theorems=nt,
                        n_plants=used[bank], failure_mean=round(float(np.mean(fails)), 6),
                        plant_mean=round(float(np.mean(plants)), 6), gap=round(mean, 6),
                        lo=round(lo, 6), hi=round(hi, 6)))
                cells = concentration(spec, vals, lab, cls, fam)
                per = cells.get(bank) or {}
                if len(per) < 2:
                    continue
                mean, lo, hi, nf, nt = ci(per)
                rows.append(dict(
                    bank=bank, prover=PROVER[bank], split=SPLIT[bank], cls=cls,
                    window='word_minus_rest', signal=fam, n_failures=nf, n_theorems=nt,
                    n_plants='', failure_mean='', plant_mean='', gap=round(mean, 6),
                    lo=round(lo, 6), hi=round(hi, 6)))
    order = {'line': 0, 'word': 1, 'rest': 2, 'word_minus_rest': 3}
    rows.sort(key=lambda r: (r['bank'], r['cls'], r['signal'], order[r['window']]))
    words = []
    for bank in BANKS:
        for cls in CLASSES:
            counts = collections.Counter(lab[(bank, f['name'], str(f['sample']), 'failure',
                                              str(f['sample']))][1]
                                         for f in spec['banks'][bank]['failures']
                                         if (bank, f['name'], str(f['sample']), 'failure',
                                             str(f['sample'])) in lab
                                         and lab[(bank, f['name'], str(f['sample']), 'failure',
                                                  str(f['sample']))][0] == cls)
            for word, n in counts.most_common():
                if n < MIN_WORD:
                    continue
                wper = words_of(spec, vals, lab, bank, cls, word, 'word')
                rper = words_of(spec, vals, lab, bank, cls, word, 'rest')
                if len(wper) < 2 or len(rper) < 2:
                    continue
                wmean, wlo, whi, nf, nt = ci(wper)
                rmean, rlo, rhi, _rn, _rt = ci(rper)
                words.append(dict(bank=bank, cls=cls, first_word=word, n_failures=nf,
                                  n_theorems=nt, word_gap=round(wmean, 6),
                                  word_lo=round(wlo, 6), word_hi=round(whi, 6),
                                  rest_gap=round(rmean, 6), rest_lo=round(rlo, 6),
                                  rest_hi=round(rhi, 6)))
    words.sort(key=lambda r: (r['bank'], r['cls'], -r['n_failures'], r['first_word']))
    return rows, words


def load_evidence(table_path, pairs_path):
    meta = json.loads((Path(table_path).parent / 'token-table-meta.json').read_text())
    if sha_file(table_path) != meta['sha256']:
        raise SystemExit('token table does not match its own meta sha256')
    rule = map_of(meta)
    spec = json.loads(Path(pairs_path).read_text())
    if pairs_digest(spec) != meta['pairs_sha256']:
        raise SystemExit('pairs content does not match the table meta pairs sha256')
    counts = dict(failures=0, plants=0, unique_attempts=0)
    for v in spec['banks'].values():
        counts['failures'] += len(v['failures'])
        counts['plants'] += sum(len(f['sibs']) for f in v['failures'])
        counts['unique_attempts'] += len(v['lines'])
    for k, want in population_of(meta).items():
        if counts[k] != want:
            raise SystemExit('pairs population %s=%d, expected %d' % (k, counts[k], want))
    table = load_table(table_path)
    if len(table) != rule['failures'] + rule['plants']:
        raise SystemExit('%d role instances, expected %d'
                         % (len(table), rule['failures'] + rule['plants']))
    return spec, table, meta, rule


def write_read(spec, vals, lab, meta, rule, anchor, record):
    rows, words = read(spec, vals, lab)
    anchor_line_means(anchor, rows, rule['class_convention'])
    record = Path(record)
    record.mkdir(parents=True, exist_ok=True)
    with open(record / 'choice-gap.csv', 'w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    with open(record / 'choice-words.csv', 'w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=WORD_COLUMNS)
        writer.writeheader()
        writer.writerows(words)
    first_words = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    for (bank, _thm, _sample, role, _pair), (cls, word) in lab.items():
        if role == 'failure':
            first_words[bank][cls][word] += 1
    doc = dict(definition=DEFINITION, population=population_of(meta), banks=list(BANKS),
               signals=list(SIGNALS), windows=list(WINDOWS), classes=list(READ_CLASSES),
               min_word=MIN_WORD, boot=BOOT, seed=SEED, cells=len(rows), words=len(words),
               table_sha256=meta['sha256'], pairs_sha256=meta['pairs_sha256'],
               anchor='experiments/386c-class-gap/class-gap.csv',
               first_words={b: {c: dict(cnt) for c, cnt in d.items()}
                            for b, d in first_words.items()})
    (record / 'observations.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    return len(rows), len(words)


def run(table_path, pairs_path, anchor, record):
    spec, table, meta, rule = load_evidence(table_path, pairs_path)
    vals, lab = load_instances(spec, table, rule['class_convention'])
    n, w = write_read(spec, vals, lab, meta, rule, anchor, record)
    print('wrote %d cells and %d first-word cells to %s' % (n, w, record))


def check(table_path, pairs_path, anchor, record):
    record = Path(record)
    with tempfile.TemporaryDirectory() as tmp:
        run(table_path, pairs_path, anchor, tmp)
        bad = []
        for name in ('choice-gap.csv', 'choice-words.csv', 'observations.json'):
            if Path(tmp, name).read_bytes() != (record / name).read_bytes():
                bad.append(name)
        if bad:
            raise SystemExit('the frozen read does not reproduce: %s' % ', '.join(bad))
    print('check passed: the committed read reproduces byte for byte')


def self_test():
    # the word boundary: leading indentation is not part of the word; everything after it is
    pieces = [b'  ', b'rw', b' [', b'h', b']', b' at hx']
    word, rest = split_word(pieces)
    assert word == [1] and rest == [0, 2, 3, 4, 5], (word, rest)
    # a first word split across tokens is one word; a straddling token belongs to it
    assert split_word([b'   ', b' n', b'lin', b'arith', b' [']) == ([1, 2, 3], [0, 4])
    # the map's own convention selects the header at the aligned line: the withdrawn map read
    # the earliest source position, the corrected map the first printed header
    msg = ('Candidate.lean:14:23: error: application type mismatch\n'
           'Candidate.lean:12:21: error: unsolved goals')
    assert class_in(msg, 'earliest') == 'unsolved-goals'
    assert class_in(msg, 'printed') == 'type-mismatch'
    # the bootstrap: a constant paired difference is recovered, and the counts are failure-level
    per = {'a': [(0.1, 0.0)] * 3, 'b': [(-0.2, 0.0)] * 2}
    mean, lo, hi, nf, nt = ci(per)
    assert abs(mean - (0.1 * 3 - 0.2 * 2) / 5) < 1e-12 and lo <= mean <= hi
    assert (nf, nt) == (5, 2)
    print('failure_choice_mark self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='phase', required=True)
    for name, fn in (('run', run), ('check', check)):
        q = sub.add_parser(name)
        q.add_argument('--table', type=Path, default=TABLE)
        q.add_argument('--pairs', type=Path, default=PAIRS)
        q.add_argument('--anchor', type=Path, default=ANCHOR)
        q.add_argument('--record', type=Path, default=RECORD)
        q.set_defaults(fn=lambda a, fn=fn: fn(a.table, a.pairs, a.anchor, a.record))
    sub.add_parser('self-test').set_defaults(fn=lambda a: self_test())
    a = p.parse_args()
    a.fn(a)


if __name__ == '__main__':
    main()
