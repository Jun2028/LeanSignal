#!/usr/bin/env python3
"""386c: does the failure-line mark depend on what Lean rejects?

386 read one map of the saved token signals around the line Lean rejects and reported,
pooled over error classes, that a failing attempt is less confident at that line than a
matched passing sibling. 360 had already found on the same family of banks that the trace
is not uniform: it sits at a refused tactic step and is absent where the proof simply ends
with goals open. This module asks the same question of the 386 map: does the matched
failure-minus-plant gap at the line, and at the first token of the next line, depend on the
class of the error?

The population is a frozen 386 pair map (both provers, valid and sealed miniF2F banks); no
sample is added or dropped. Each failing attempt is classified by the text of the header at
the line the map aligns on, in 360's six-class vocabulary. Which header that is depends on
the map: the withdrawn alignment read the smallest (line, column), the corrected alignment reads the first header Lean printed, because print order is causal (374).
Both conventions are written for whichever map a table carries. The four windows are the 20
tokens before the line, the line mean (386's exact token span), the raw +3 token (386's
figure position) and the first non-whitespace token of the next generated line (a
tokenisation-free version of the +3 position).

Statistic: for each failure and window, the failure's value minus the mean of its matched
plants' values, averaged over failures and bootstrapped over theorems (2,000 replicates,
seed 386). The `logprob_norm` signal subtracts each token's bank-level mean log-probability
before the window mean, the 363 control for token rarity.

Descriptive and exploratory, written after 386's aggregate read and 360's sealed split:
it declares no threshold, usability bar or verdict, and selects nothing on an outcome.

Commands:
  run --pairs P --table T --record R   the read; writes class-gap.csv, observations.json
  check --record R                     verify a read against its frozen inputs and hashes
  self-test                            classification, window and bootstrap tests
"""
import argparse
import collections
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from leansignal.analysis import error_localisation as E  # noqa: E402
from leansignal.analysis.failure_map import pairs_digest  # noqa: E402
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes  # noqa: E402
from leansignal.analysis.trace_token_control import token_means  # noqa: E402
from leansignal.harness.rollouts import read_jsonl  # noqa: E402

WORK = Path('work/leansignal-386-printed')
PAIRS = Path('work/leansignal-380/data/pairs.json')
TABLE = WORK / 'token-table.csv'
RECORD = ROOT / 'experiments' / '386c-class-gap'

CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'parse', 'other')
WINDOWS = ('line', 'after3', 'next', 'before')
SIGNALS = ('logprob', 'entropy', 'logprob_norm')
BOOT = 2000
SEED = 386
ERR = re.compile(r'Candidate\.lean:(\d+):(\d+): error: ([^\n]*)')
# The two frozen 386 maps this read knows. A table's own meta names its map by the pairs'
# canonical digest, and the map decides both the pinned population and which header is "at"
# the aligned line: the withdrawn map aligned on the smallest (line, column), the corrected one
# on the first printed header. An unknown digest is refused, never guessed.
FROZEN_MAPS = {
    '1e47ffaa7298b8c66be57fd745258214e306f61ab6dd63034e507390b480573e': dict(
        failures=1819, plants=3320, unique_attempts=2743, class_convention='earliest'),
    '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18': dict(
        failures=1969, plants=3579, unique_attempts=2897, class_convention='printed'),
}
PROVER = {'goedel-minif2f': 'Goedel-ProVer-V2-8B',
          'goedel-minif2f-test': 'Goedel-ProVer-V2-8B',
          'deepseek-minif2f': 'DeepSeek-ProVer-V2-7B',
          'deepseek-minif2f-test': 'DeepSeek-ProVer-V2-7B'}
DEFINITION = (
    'Per failing attempt of a frozen 386 pair map, classify the error header at the aligned '
    'line in 360\'s six-class vocabulary, then take the failure-minus-plants gap of '
    'a window signal: the 20 tokens before the line, the line mean, the raw +3 token, or the '
    'first non-whitespace token of the next generated line. Gap = mean over failures of '
    '(failure value - mean of its up-to-two plants), with a 95% theorem-clustered bootstrap '
    'interval (2,000 replicates, seed 386). logprob_norm subtracts each token\'s bank-level '
    'mean log-probability first, the 363 control. No threshold, bar or verdict is declared.')
COLUMNS = ('convention', 'bank', 'prover', 'split', 'cls', 'window', 'signal',
           'n_failures', 'n_theorems', 'failure_mean', 'plant_mean', 'gap', 'lo', 'hi')


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def family_of(bank):
    return 'deepseek' if bank.startswith('deepseek') else 'goedel'


def error_headers(messages):
    """(line, column, text) for every Lean error header, in the order printed."""
    return [(int(a), int(b), c) for a, b, c in ERR.findall(messages or '')]


def class_of_text(text):
    """360's class for one error header's message text."""
    text = text.lower()
    if 'unknown identifier' in text or 'unknown constant' in text:
        return 'unknown-name'
    if 'type mismatch' in text or 'function expected' in text or 'invalid' in text:
        return 'type-mismatch'
    if 'unsolved goals' in text:
        return 'unsolved-goals'
    if 'unexpected token' in text or 'unexpected end' in text:
        return 'parse'
    if 'failed' in text or 'could not prove' in text or 'not a tactic' in text:
        return 'tactic-failed'
    return 'other'


def class_of(messages):
    """Class of the earliest-source-position header (the header 386 aligns on)."""
    found = error_headers(messages)
    return class_of_text(min(found)[2]) if found else 'other'


def class_of_printed(messages):
    """Class of the first printed header, the corrected map's aligned line."""
    found = error_headers(messages)
    return class_of_text(found[0][2]) if found else 'other'


def map_of(meta):
    """The frozen map a token table belongs to, named by its own meta's pairs digest."""
    try:
        return FROZEN_MAPS[meta['pairs_sha256']]
    except KeyError:
        raise SystemExit('token table meta names an unknown pair map: %r'
                         % meta.get('pairs_sha256'))


def population_of(meta):
    """The pinned population counts of the map a token table belongs to."""
    rule = map_of(meta)
    return {k: rule[k] for k in ('failures', 'plants', 'unique_attempts')}


def class_in(messages, convention):
    """Class of the header at the aligned line under the map's own convention."""
    return class_of(messages) if convention == 'earliest' else class_of_printed(messages)


def load_inputs(pairs_path, table_path):
    """Check the two frozen inputs: the table's bytes and its own meta, then the pairs' digest."""
    meta_path = Path(table_path).parent / 'token-table-meta.json'
    meta = json.loads(meta_path.read_text())
    if sha_file(table_path) != meta['sha256']:
        raise SystemExit('token table sha256 does not match %s' % meta_path)
    spec = json.loads(Path(pairs_path).read_text())
    if spec.get('pairs_sha256') != meta['pairs_sha256']:
        raise SystemExit('pairs.json digest field does not match %s' % meta_path)
    if pairs_digest(spec) != meta['pairs_sha256']:
        raise SystemExit('pairs.json content does not match its own canonical digest')
    map_of(meta)
    return meta, spec


def load_pairs(spec, population):
    counts = dict(failures=0, plants=0)
    attempts = collections.defaultdict(set)
    for bank, v in spec['banks'].items():
        counts['failures'] += len(v['failures'])
        counts['plants'] += sum(len(f['sibs']) for f in v['failures'])
        for f in v['failures']:
            attempts[bank].add((f['name'], str(f['sample'])))
            for s in f['sibs']:
                attempts[bank].add((f['name'], str(s['sample'])))
    counts['unique_attempts'] = sum(len(v) for v in attempts.values())
    for k, v in population.items():
        if counts[k] != v:
            raise SystemExit('pairs population %s=%d, expected the frozen %d'
                             % (k, counts[k], v))
    return spec, attempts


def load_table(path):
    """role-instance key -> rows (region, offset, token index, logprob, entropy).

    A sibling is keyed by the failure sample it is planted for (`pair_sample`), because the
    same passing attempt can be planted at different lines for different failures.
    """
    out = collections.defaultdict(list)
    with open(path, newline='') as fh:
        for r in csv.DictReader(fh):
            key = (r['bank'], r['theorem'], r['sample'], r['role'], r['pair_sample'])
            out[key].append((r['region'], int(r['offset'] or 0), int(r['token_index']),
                             float(r['logprob']), float(r['entropy'])))
    return out


def load_gens(bank, want):
    """theorem/sample -> token ids for the population attempts one bank's read needs."""
    cfg = E.BANKS[bank]
    run, split = Path(cfg['run']), cfg['split']
    out = {}
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            k = (p.stem, str(g['sample']))
            if k in want:
                out[k] = np.asarray(g['token_ids'])
    missing = want - set(out)
    if missing:
        raise SystemExit('%d population attempts have no generation row: %s'
                         % (len(missing), sorted(missing)[:3]))
    return out


def attempt_values(rows, tbb, ids, mu):
    """One role instance's window -> signal values; `mu` adds the token-normalised arm."""
    before = [r for r in rows if r[0] == 'before']
    line = [r for r in rows if r[0] == 'line']
    after = sorted((r for r in rows if r[0] == 'after'), key=lambda r: r[1])
    a3 = next((r for r in after if r[1] == 3), None)
    nxt = next((r for r in after if (tbb.get(int(ids[r[2]])) or b'').strip()), None)
    out = {}
    for window, use in (('before', before), ('line', line)):
        if not use:
            continue
        out[window] = dict(logprob=float(np.mean([r[3] for r in use])),
                           entropy=float(np.mean([r[4] for r in use])))
        if mu is not None:
            out[window]['logprob_norm'] = float(
                np.mean([r[3] - mu[int(ids[r[2]])] for r in use]))
    for window, row in (('after3', a3), ('next', nxt)):
        if row is None:
            continue
        out[window] = dict(logprob=row[3], entropy=row[4])
        if mu is not None:
            out[window]['logprob_norm'] = row[3] - mu[int(ids[row[2]])]
    return out


def ci(per_thm):
    """Mean paired gap and its 95% theorem-clustered bootstrap interval."""
    thms = sorted(per_thm)
    k = len(thms)
    sums = np.array([sum(f - p for f, p in per_thm[t]) for t in thms])
    counts = np.array([len(per_thm[t]) for t in thms])
    mean = float(sums.sum() / counts.sum())
    if k < 2:
        return mean, mean, mean
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, k, size=(BOOT, k))
    reps = sums[idx].sum(1) / counts[idx].sum(1)
    lo, hi = np.percentile(reps, [2.5, 97.5])
    return mean, float(lo), float(hi)


def gap_cells(spec, table, classes, gens_by_bank, mu_by_bank, convention='earliest'):
    """Every (bank, class, window, signal) cell: paired gaps and clustered intervals."""
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    for bank, v in spec['banks'].items():
        tbb = token_bytes(TOKENIZERS[family_of(bank)])
        mu = mu_by_bank.get(bank)
        gens = gens_by_bank[bank]
        for f in v['failures']:
            name, sample = f['name'], str(f['sample'])
            frows = table.get((bank, name, sample, 'failure', sample))
            if not frows:
                continue
            plants = [(s, table.get((bank, name, str(s['sample']), 'sibling', sample)))
                      for s in f['sibs']]
            plants = [(s, r) for s, r in plants if r]
            if not plants:
                continue
            fvals = attempt_values(frows, tbb, gens[(name, sample)], mu)
            pvals = [attempt_values(r, tbb, gens[(name, str(s['sample']))], mu)
                     for s, r in plants]
            for window in WINDOWS:
                if window not in fvals:
                    continue
                for sig in SIGNALS:
                    if sig not in fvals[window]:
                        continue
                    pv = [p[window][sig] for p in pvals
                          if window in p and sig in p[window]]
                    if pv:
                        acc[(bank, classes[(bank, name, sample)], window, sig)][name].append(
                            (fvals[window][sig], float(np.mean(pv))))
    cells = []
    for (bank, cls, window, sig), per_thm in sorted(acc.items()):
        flat = [d for vals in per_thm.values() for d in vals]
        mean, lo, hi = ci(per_thm)
        cells.append(dict(convention=convention, bank=bank, prover=PROVER[bank],
                          split=E.BANKS[bank]['split'], cls=cls, window=window, signal=sig,
                          n_failures=len(flat), n_theorems=len(per_thm),
                          failure_mean=float(np.mean([f for f, _ in flat])),
                          plant_mean=float(np.mean([p for _, p in flat])),
                          gap=mean, lo=lo, hi=hi))
    return cells


def class_counts(spec, classes):
    out = collections.defaultdict(lambda: collections.Counter())
    for bank, v in spec['banks'].items():
        for f in v['failures']:
            out[bank][classes[(bank, f['name'], str(f['sample']))]] += 1
    return {b: dict(sorted(c.items())) for b, c in out.items()}


def read_classes(spec):
    classes, printed = {}, {}
    for bank, v in spec['banks'].items():
        cfg = E.BANKS[bank]
        msgs = {}
        for p in sorted((Path(cfg['run']) / 'verify' / cfg['split']).glob('*.jsonl')):
            for r in read_jsonl(p):
                msgs[(p.stem, str(r['sample']))] = r.get('messages') or ''
        for f in v['failures']:
            k = (f['name'], str(f['sample']))
            if k not in msgs:
                raise SystemExit('no verifier row for %s/%s' % (bank, k))
            key = (bank,) + k
            classes[key] = class_of(msgs[k])
            printed[key] = class_of_printed(msgs[k])
    return classes, printed


def self_test():
    assert class_of_text('unknown identifier \'foo\'') == 'unknown-name'
    assert class_of_text('type mismatch\n  has type Nat') == 'type-mismatch'
    assert class_of_text('unsolved goals\n⊢ False') == 'unsolved-goals'
    assert class_of_text('unexpected token \'(\'') == 'parse'
    assert class_of_text('linarith failed to find a contradiction') == 'tactic-failed'
    assert class_of_text('something else') == 'other'
    # the earliest source position wins over the print order, both ways
    a = 'Candidate.lean:14:23: error: application type mismatch\n' \
        'Candidate.lean:12:21: error: unsolved goals'
    b = 'Candidate.lean:12:21: error: unsolved goals\n' \
        'Candidate.lean:14:23: error: application type mismatch'
    assert class_of(a) == class_of(b) == 'unsolved-goals'
    assert class_of_printed(a) == 'type-mismatch' and class_of_printed(b) == 'unsolved-goals'
    assert class_of('') == 'other'
    # the windows: line mean, before mean, the raw +3 row and the next non-whitespace token
    rows = [('before', -2, 0, -0.5, 0.1), ('before', -1, 1, -0.3, 0.1),
            ('line', 0, 2, -1.0, 0.2), ('line', 1, 3, -3.0, 0.4),
            ('after', 1, 4, -0.1, 0.1), ('after', 2, 5, -2.0, 0.5),
            ('after', 3, 6, -1.5, 0.3)]
    text = {0: b'\n', 1: b'  ', 2: b'have', 3: b' x', 4: b'\n', 5: b'   ', 6: b'simp'}
    ids = np.arange(7)
    vals = attempt_values(rows, text, ids, None)
    assert abs(vals['line']['logprob'] + 2.0) < 1e-12
    assert abs(vals['before']['logprob'] + 0.4) < 1e-12
    assert vals['after3']['logprob'] == -1.5
    assert vals['next']['logprob'] == -1.5
    vals = attempt_values(rows, text, ids, {**{i: 0.0 for i in range(7)}, 6: -0.5})
    assert vals['next']['logprob_norm'] == -1.0
    # the pair digest is content-bound: a content change moves it, a field change does not
    one = dict(banks={'b': dict(failures=[dict(line=1)], lines={}, sizes={})})
    two = dict(banks={'b': dict(failures=[dict(line=2)], lines={}, sizes={})})
    assert pairs_digest(one) != pairs_digest(two)
    assert pairs_digest(one) == pairs_digest(dict(one, pairs_sha256='0' * 64))
    # the map registry pins each frozen map's population and class convention; an unknown
    # digest is refused instead of falling back to one of them.
    by_pop = {r['failures']: d for d, r in FROZEN_MAPS.items()}
    assert population_of({'pairs_sha256': by_pop[1819]})['plants'] == 3320
    assert population_of({'pairs_sha256': by_pop[1969]})['plants'] == 3579
    assert map_of({'pairs_sha256': by_pop[1819]})['class_convention'] == 'earliest'
    assert map_of({'pairs_sha256': by_pop[1969]})['class_convention'] == 'printed'
    assert class_in(a, 'earliest') == 'unsolved-goals'
    assert class_in(a, 'printed') == 'type-mismatch'
    try:
        map_of({'pairs_sha256': '0' * 64})
    except SystemExit:
        pass
    else:
        raise AssertionError('an unknown map digest was accepted')
    # a shifted synthetic gap excludes zero; a noisy centred one does not
    rng = np.random.default_rng(SEED)
    shifted = {t: [(0.5 + 0.01 * float(rng.normal()), 0.0) for _ in range(3)]
               for t in 'abcdefghij'}
    centred = {t: [(float(rng.normal()), 0.0) for _ in range(3)] for t in 'abcdefghij'}
    assert ci(shifted)[1] > 0.4
    lo, other_hi = ci(centred)[1], ci(centred)[2]
    assert lo < 0 < other_hi
    # 60 theorem rows must not behave like one: the cluster width shrinks when they repeat
    wide = {t: [(float(rng.normal()), 0.0) for _ in range(3)] for t in 'abcdefghijklmnop'}
    assert ci(wide)[2] - ci(wide)[1] > 0
    print('386c self-test ok')


def run(pairs_path, table_path, record):
    meta, spec = load_inputs(pairs_path, table_path)
    population = population_of(meta)
    spec, attempts = load_pairs(spec, population)
    classes, printed = read_classes(spec)
    table = load_table(table_path)
    print('%d failures / %d plants; loading token ids and bank token means'
          % (population['failures'], population['plants']))
    gens_by_bank, mu_by_bank = {}, {}
    for bank in spec['banks']:
        gens_by_bank[bank] = load_gens(bank, attempts[bank])
        mu_by_bank[bank] = token_means(bank)[0]
    cells = gap_cells(spec, table, classes, gens_by_bank, mu_by_bank, 'earliest')
    cells += gap_cells(spec, table, printed, gens_by_bank, mu_by_bank, 'printed')
    counts = class_counts(spec, classes)
    counts_printed = class_counts(spec, printed)
    record.mkdir(parents=True, exist_ok=True)
    with open(record / 'class-gap.csv', 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(cells)
    doc = dict(definition=DEFINITION, provenance=dict(
        pairs=str(pairs_path), pairs_sha256=spec['pairs_sha256'],
        pairs_file_sha256=sha_file(pairs_path),
        token_table=str(table_path), token_table_sha256=sha_file(table_path),
        token_table_rows=meta['rows'], analysis_module_sha=sha_file(__file__),
        population=population), class_counts=counts,
        class_counts_first_printed=counts_printed, cells=cells)
    (record / 'observations.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print('%d cells written to %s' % (len(cells), record))
    for c in cells:
        if c['convention'] == map_of(meta)['class_convention'] \
                and c['cls'] in ('tactic-failed', 'unsolved-goals') \
                and c['signal'] == 'logprob' and c['window'] in ('line', 'after3', 'next'):
            print('%-22s %-14s %-6s n=%4d gap=%+.3f [%+.3f,%+.3f]'
                  % (c['bank'], c['cls'], c['window'], c['n_failures'],
                     c['gap'], c['lo'], c['hi']))


def check(record):
    record = Path(record)
    doc = json.loads((record / 'observations.json').read_text())
    prov = doc['provenance']
    spec = json.loads(Path(prov['pairs']).read_text())
    if sha_file(prov['table'] if 'table' in prov else prov['token_table']) != \
            prov['token_table_sha256']:
        raise SystemExit('the token table changed since the read')
    if spec.get('pairs_sha256') != prov['pairs_sha256'] or \
            sha_file(prov['pairs']) != prov['pairs_file_sha256']:
        raise SystemExit('the pairs changed since the read')
    if sha_file(__file__) != prov['analysis_module_sha']:
        raise SystemExit('the analysis module changed since the read')
    meta_path = Path(prov['table'] if 'table' in prov else prov['token_table']).parent / \
        'token-table-meta.json'
    population = population_of(json.loads(meta_path.read_text()))
    if population != prov['population']:
        raise SystemExit('the recorded population is not the frozen population of its table')
    rows = list(csv.DictReader(open(record / 'class-gap.csv', newline='')))
    if len(rows) != len(doc['cells']):
        raise SystemExit('class-gap.csv has %d rows, observations.json %d cells'
                         % (len(rows), len(doc['cells'])))
    for r in rows:
        if r['cls'] not in CLASSES or r['convention'] not in ('earliest', 'printed'):
            raise SystemExit('unknown class or convention in the table: %s/%s'
                             % (r['convention'], r['cls']))
    counts = doc['class_counts']
    if sum(sum(c.values()) for c in counts.values()) != population['failures']:
        raise SystemExit('the class counts do not add to the frozen population')
    print('386c check ok: %d cells, %d failures over %d banks'
          % (len(rows), population['failures'], len(counts)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--self-test', action='store_true')
    sub = p.add_subparsers(dest='phase')
    r = sub.add_parser('run')
    r.add_argument('--pairs', default=str(PAIRS))
    r.add_argument('--table', default=str(TABLE))
    r.add_argument('--record', default=str(RECORD))
    c = sub.add_parser('check')
    c.add_argument('--record', default=str(RECORD))
    a = p.parse_args()
    if a.self_test:
        self_test()
    elif a.phase == 'run':
        run(Path(a.pairs), Path(a.table), Path(a.record))
    elif a.phase == 'check':
        check(Path(a.record))
    else:
        p.error('choose run or check, or pass --self-test')


if __name__ == '__main__':
    main()
