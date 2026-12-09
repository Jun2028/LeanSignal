#!/usr/bin/env python3
"""386g: does the within-attempt profile reach the never-solved failures?

386f showed the frozen 386 map covers only 34.4% of the failure
stream, because no matched passing sibling exists for theorems the prover
never solved. 386d showed class-selective paired gaps (tactic-failed at the
line, unsolved-goals at +3). This read asks the within-attempt form on every
aligned failed attempt, whatever its population: the refusal line and the
token at +3 against the attempt's own 20 tokens before the line. The
statistic per attempt per saved signal is `window_mean - before_mean` for
window `line` and for the single token at +3, for the three primary signals
`logprob`, `entropy` and `mass_above` (negative logprob gap = less
confident; positive entropy/mass gap = less confident). Capped messages,
statement errors, no raw line, missing arrays and incomplete reference
windows are statuses, never dropped silently. Populations freeze as in the
plan: `no-error-line`, `no-raw-line`, `edge`, `empty-span`, `no-line-grid`,
`no-arrays`, `incomplete-window`, `in-map` (same-failure control),
`never-solved` (the theorem's bank has no passing attempt for that prover)
and `band` (the theorem passed but no planting attempt lies within the
frozen +/-2% relative band) partition the loaded failed attempts exactly
once; `incomplete-window` overlaps a population only as the count of its
windowed members. Mean over attempts with a 95% theorem-clustered bootstrap
(2,000 replicates, seed 386, 386's cell_stats). Descriptive only: no
threshold, usability bar, decision rule or verdict.

The frozen derivation is reused live from failure_map (align, line_records,
load_len, read_arrays, pairs_digest, cell_stats, BAND, SIBS); the run aborts
unless the re-derived pair map content hash matches the chosen pairs.json, the
per-bank yield counts equal the chosen map.json's yields, and the class mix
equals 386d's, so this is the population that map read. The class is the
header at the aligned line under that map's own convention (earliest source
position for the withdrawn map, first printed for the corrected map).

Commands:
  run --record R [--pairs P --map M]   the read; writes within.csv, within.json
  check --record R [--pairs P --map M]  byte-for-byte re-run and compare
  --self-test        gap math, windows, population partition, guard refusal
CPU only. Token spend by the reading agent is unmetered here: unavailable,
not zero.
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
from leansignal.analysis.failure_class_gap import class_in, map_of  # noqa: E402
from leansignal.analysis import failure_map as FM  # noqa: E402
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes  # noqa: E402
from leansignal.harness.rollouts import full_code, read_jsonl  # noqa: E402

PAIRS = Path('work/leansignal-380/data/pairs.json')
RECORD = ROOT / 'experiments' / '386g-within'
FROZEN_MAP = ROOT / 'experiments' / '386-failure-map' / 'map.json'
LINE_SHAPE = ROOT / 'experiments' / '386d-line-shape' / 'shape.csv'
FAMILIES = ('logprob', 'entropy', 'mass_above')
WINDOWS = ('line', 'after3')
CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name',
           'parse', 'other')
BAND_STATUSES = ('no-error-line', 'no-raw-line', 'edge', 'empty-span',
                 'no-line-grid', 'no-arrays')
POPULATIONS = ('in-map', 'never-solved', 'band', 'plant')
BANKS = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f',
         'deepseek-minif2f-test')
PROVER = {'goedel-minif2f': 'Goedel-ProVer-V2-8B',
          'goedel-minif2f-test': 'Goedel-ProVer-V2-8B',
          'deepseek-minif2f': 'DeepSeek-ProVer-V2-7B',
          'deepseek-minif2f-test': 'DeepSeek-ProVer-V2-7B'}
BOOT, SEED = 2000, 386
COLUMNS = ['population', 'bank', 'prover', 'split', 'signal', 'window', 'cls',
           'n_attempts', 'n_theorems', 'gap', 'lo', 'hi']
DEFINITION = (
    'Within-attempt gaps of the saved per-token signals aligned on the line '
    'Lean rejects: for every failed attempt whose error line aligns and whose '
    'reference windows are complete, the mean over the target line and the '
    'single +3 token, minus the mean over the 20 tokens immediately before '
    'the line start, averaged over attempts with a 95% theorem-clustered '
    'bootstrap (2,000 replicates, seed 386). Computed on the control '
    '(in-map) and the populations with no plant (never-solved, band) '
    're-derived from the four saved banks with 386\'s own alignment, and '
    'the same statistic on the control plants as a reference. Descriptive; '
    'no threshold, bar or verdict.')


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def arrays_ok(bank):
    feats = E.BANKS[bank]['features']
    return lambda name, sample: FM.load_len(feats, name, sample)


def derive_bank(bank):
    """Frozen 386 derivation plus the aligned orphans it discarded.

    Mirrors failure_map.bank_pairs stem-for-stem, but keeps every aligned
    failure that found no plant (its span, line and messages) so the
    within-attempt windows can be read for it. The guards in
    verify_derivation (pairs digest and per-bank yields) prove the mirror
    did not drift: a divergence from the frozen derivation aborts the run.
    `orphans` holds non-ok aligned failures with their population split:
    `never-solved` when the bank's loaded attempts contain no passing
    attempt for the theorem (the same passing set 386f uses), `band`
    when the theorem passed but no plant lies within the frozen band.
    """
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
    tb = token_bytes(TOKENIZERS[FM.family_of(bank)])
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
    okf = arrays_ok(bank)
    rows, y = [], collections.Counter()
    sizes, lines = {}, {}
    orphans = []
    for (name, s), (g, code, v) in sorted(outcomes.items()):
        if v.get('passed'):
            continue
        y['failed'] += 1
        g2 = dict(g, _messages=v.get('messages') or '')
        got, reason = FM.align(g2, code, tb)
        if got is None:
            y[reason] += 1
            continue
        n = len(g['token_ids'])
        if okf(name, s) != n:
            y['failure_no_arrays'] += 1
            continue
        rel = got['rel']
        sibs = []
        for s2 in sorted(passed.get(name, []), key=int):
            gp = gens.get((name, s2))
            if gp is None or gp['finish_reason'] != 'stop':
                continue
            if okf(name, s2) != len(gp['token_ids']):
                continue
            grid2 = FM.line_records(gp, tb)
            if not grid2:
                continue
            n2 = len(gp['token_ids'])
            j = min(range(len(grid2)), key=lambda k: abs(grid2[k][1] / n2 - rel))
            b2 = grid2[j][1]
            if abs(b2 / n2 - rel) > FM.BAND:
                continue
            sibs.append(dict(sample=str(s2), n=n2, target=b2, line=j,
                             rel=b2 / n2, prompt_tokens=int(gp['prompt_tokens'])))
            if len(sibs) >= FM.SIBS:
                break
        if not sibs:
            y['no_sibling'] += 1
            proved = bool(passed.get(name))
            orphans.append(dict(name=name, sample=str(s), n=n,
                                prompt_tokens=int(g['prompt_tokens']),
                                target=got['target'], line=got['line'], rel=rel,
                                span=[got['grid'][got['line']][2],
                                      got['grid'][got['line']][3]],
                                messages=v.get('messages') or '',
                                population='band' if proved else 'never-solved'))
            continue
        row = dict(name=name, sample=str(s), n=n, prompt_tokens=int(g['prompt_tokens']),
                   target=got['target'], line=got['line'], rel=rel,
                   span=[got['grid'][got['line']][2], got['grid'][got['line']][3]],
                   sibs=sibs)
        rows.append(row)
        y['ok'] += 1
        for name2, sample2, grid2, n2, ptok2 in (
                [(name, str(s), got['grid'], n, int(g['prompt_tokens']))] +
                [(name, x['sample'], FM.line_records(gens[(name, x['sample'])], tb), x['n'],
                  x['prompt_tokens']) for x in sibs]):
            k2 = FM.key(name2, sample2)
            if k2 not in lines:
                lines[k2] = [[int(b), int(st), int(en)] for _, b, st, en, _ in grid2]
            if k2 not in sizes:
                sizes[k2] = [int(ptok2), int(n2)]
    y['unique_samples'] = len(lines)
    return dict(rows=rows, yield_=dict(y), lines=lines, sizes=sizes, orphans=orphans)


def partition_status(reason=None, has_sibs=True, proved=False):
    """The population of one loaded failed attempt (frozen in the plan).

    Alignment failures are statuses; aligned attempts are classified by
    whether they carry a plant; the no-plant rest split on whether the
    theorem ever passed in this bank, which is the same passing set
    386f uses.
    """
    if reason == 'no_error_line':
        return 'no-error-line'
    if reason == 'no_error_line_in_grid':
        return 'no-raw-line'
    if reason == 'target_at_edge':
        return 'edge'
    if reason == 'empty_line_span':
        return 'empty-span'
    if reason == 'no_line_grid':
        return 'no-line-grid'
    if reason == 'failure_no_arrays':
        return 'no-arrays'
    if has_sibs:
        return 'in-map'
    return 'band' if proved else 'never-solved'


# --- windows ----------------------------------------------------------------

def windows_for(feature_dir, theorem, sample, start, end, n):
    """Per-signal `(line_mean, before_mean, after3)` or None when incomplete.

    `before` requires all 20 tokens before `start`. `after3` is the single
    token at `end + 2`, mirroring 386d's +3 offset. Any missing array or
    wrong length, any NaN contribution or any short reference span makes
    the whole finding `None` (status `incomplete-window` / `no-arrays`),
    never a partial window.
    """
    try:
        arr = FM.read_arrays(feature_dir, theorem, sample)
    except (FileNotFoundError, KeyError, ValueError):
        return None
    if any(len(arr[f]) != n for f in FAMILIES):
        return None
    if start < FM.BEFORE or end + 2 >= n:
        return None
    out = {}
    for f in FAMILIES:
        a = np.asarray(arr[f], dtype=np.float64)
        seg = np.concatenate([a[start - FM.BEFORE:start], a[start:end],
                              a[end + 2:end + 3]])
        if np.isnan(seg).any():
            return None
        out[f] = (float(a[start:end].mean()),
                  float(a[start - FM.BEFORE:start].mean()),
                  float(a[end + 2]))
    return out


def gap_of(values, signal, window):
    """(window_mean - before_mean) of the saved value tuple."""
    line_mean, before_mean, after3 = values[signal]
    return (line_mean - before_mean) if window == 'line' else (after3 - before_mean)


def verdict_messages(bank):
    """(theorem, sample) -> saved verifier messages for class labelling."""
    cfg = E.BANKS[bank]
    msgs = {}
    for p in sorted((Path(cfg['run']) / 'verify' / cfg['split']).glob('*.jsonl')):
        for r in read_jsonl(p):
            msgs[(p.stem, str(r['sample']))] = r.get('messages') or ''
    return msgs


def observations_for(bank, attempts, messages, convention):
    """Aligned attempts -> (observations, number with incomplete windows)."""
    feats = Path(E.BANKS[bank]['features'])
    fs, incomplete = [], 0
    for f in attempts:
        vals = windows_for(feats, f['name'], f['sample'], f['span'][0], f['span'][1], f['n'])
        if vals is None:
            incomplete += 1
            continue
        cls = class_in(messages.get((f['name'], f['sample'])) or '', convention)
        for signal in FAMILIES:
            for window in WINDOWS:
                fs.append(dict(bank=bank, population=f['population'], cls=cls,
                               window=window, signal=signal, theorem=f['name'],
                               gap=gap_of(vals, signal, window)))
    return fs, incomplete


def aggregate(observations, rng):
    """(bank, population, cls, window, signal) -> theorem -> gaps, then rows."""
    per = collections.defaultdict(lambda: collections.defaultdict(list))
    for o in observations:
        per[(o['bank'], o['population'], o['cls'], o['window'], o['signal'])][o['theorem']].append(o['gap'])
    rows = []
    for (bank, pop, cls, window, signal), cell in sorted(per.items()):
        st = FM.cell_stats(cell, rng)
        if st is None:
            continue
        rows.append(dict(population=pop, bank=bank,
                         prover=PROVER[bank], split=E.BANKS[bank]['split'], signal=signal,
                         window=window, cls=cls, n_attempts=st['n_attempts'],
                         n_theorems=st['n_theorems'], gap=st['mean'], lo=st['lo'], hi=st['hi']))
    return rows


def verify_derivation(derived, messages_by_bank, pairs_path, map_path):
    """Guards 1-3 of the plan: digest, yields and population equality."""
    want = json.loads(Path(pairs_path).read_text())
    mux = {'banks': {b: {'failures': info['rows'], 'lines': info['lines'],
                          'sizes': info['sizes']} for b, info in derived.items()}}
    if FM.pairs_digest(mux) != want['pairs_sha256']:
        raise SystemExit('re-derived pair map does not recompute to the frozen pairs digest')
    frozen = json.loads(Path(map_path).read_text())
    if frozen['provenance']['pairs_sha256'] != want['pairs_sha256']:
        raise SystemExit('the map and the pairs are different frozen maps')
    for bank, info in derived.items():
        got = info['yield_']
        want_y = frozen['population'][bank]['yield_']
        for k in sorted(set(got) | set(want_y)):
            if got.get(k, 0) != want_y.get(k, 0):
                raise SystemExit('derived yield %s.%s=%r, map.json has %r'
                                 % (bank, k, got.get(k, 0), want_y.get(k, 0)))
        if len(info['rows']) != frozen['population'][bank]['failures']:
            raise SystemExit('derived %s in-map count %d, map.json has %d'
                             % (bank, len(info['rows']),
                                frozen['population'][bank]['failures']))
        if sum(len(f['sibs']) for f in info['rows']) != \
                frozen['population'][bank]['plants']:
            raise SystemExit('derived %s plant count, map.json has %d'
                             % (bank, frozen['population'][bank]['plants']))
    base = ROOT / 'experiments' / '386d-line-shape' / 'shape.csv'
    want_class = collections.Counter()
    if base.exists():
        for r in csv.DictReader(open(base, newline='')):
            if r['level'] == 'class' and r['control'] == 'all' and r['window'] == 'line' \
                    and r['signal'] == 'logprob':
                want_class[r['cls']] += int(r['n_failures'])
    got_class = collections.Counter()
    convention = map_of({'pairs_sha256': want['pairs_sha256']})['class_convention']
    for bank, info in derived.items():
        msgs = messages_by_bank[bank]
        for f in info['rows']:
            got_class[class_in(msgs.get((f['name'], f['sample'])) or '', convention)] += 1
    if want_class and got_class != want_class:
        raise SystemExit('in-map class mix %r does not match 386d %r' % (got_class, want_class))


def build(record, pairs_path, map_path):
    record = Path(record)
    record.mkdir(parents=True, exist_ok=True)
    derived = {b: derive_bank(b) for b in BANKS}
    messages_by_bank = {b: verdict_messages(b) for b in BANKS}
    verify_derivation(derived, messages_by_bank, pairs_path, map_path)
    convention = map_of({'pairs_sha256': json.loads(
        Path(pairs_path).read_text())['pairs_sha256']})['class_convention']
    observations, incomplete = [], collections.Counter()
    plant_incomplete = collections.Counter()
    for bank in BANKS:
        info = derived[bank]
        attempts = [dict(x, population='in-map') for x in info['rows']] + list(info['orphans'])
        fs, n_inc = observations_for(bank, attempts, messages_by_bank[bank], convention)
        observations.extend(fs)
        incomplete[bank] = n_inc
        # Drift reference: the same statistic on the matched plants of every
        # control pairing (class from the paired failure, one observation
        # per failure-plant pair, as 386d's n_plants accounting).
        plants = []
        for f in info['rows']:
            for sib in f['sibs']:
                k2 = FM.key(f['name'], sib['sample'])
                grid = info['lines'][k2]
                if sib['line'] >= len(grid):
                    continue
                plants.append(dict(name=f['name'], sample=sib['sample'], n=sib['n'],
                                   span=[grid[sib['line']][1], grid[sib['line']][2]],
                                   population='plant',
                                   cls=class_in(messages_by_bank[bank].get(
                                       (f['name'], f['sample'])) or '', convention)))
        for x in plants:
            feats = Path(E.BANKS[bank]['features'])
            vals = windows_for(feats, x['name'], x['sample'], x['span'][0], x['span'][1], x['n'])
            if vals is None:
                plant_incomplete[bank] += 1
                continue
            for signal in FAMILIES:
                for window in WINDOWS:
                    observations.append(dict(bank=bank, population='plant', cls=x['cls'],
                                             window=window, signal=signal, theorem=x['name'],
                                             gap=gap_of(vals, signal, window)))
    rows = aggregate(observations, np.random.default_rng(SEED))
    out = sorted(rows, key=lambda r: (POPULATIONS.index(r['population']), r['bank'],
                                      r['cls'], r['window'], r['signal']))
    with open(record / 'within.csv', 'w', newline='') as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(out)
    status_doc = dict(banks={b: dict(derived[b]['yield_'],
                                     in_map=len(derived[b]['rows']),
                                     never_solved=sum(1 for o in derived[b]['orphans']
                                                      if o['population'] == 'never-solved'),
                                     band=sum(1 for o in derived[b]['orphans']
                                              if o['population'] == 'band'),
                                     incomplete_window=incomplete[b])
                             for b in BANKS})
    doc = dict(definition=DEFINITION, cells=len(out),
               population=dict(in_map=sum(len(derived[b]['rows']) for b in BANKS),
                               never_solved=sum(
                                   1 for b in BANKS for o in derived[b]['orphans']
                                   if o['population'] == 'never-solved'),
                               band=sum(1 for b in BANKS for o in derived[b]['orphans']
                                        if o['population'] == 'band'),
                               incomplete_window=sum(incomplete.values()),
                               plant_incomplete_window=sum(plant_incomplete.values())),
               statuses=status_doc,
               pairs_sha256=json.loads(Path(pairs_path).read_text())['pairs_sha256'],
               provenance=dict(boot=BOOT, seed=SEED, before=FM.BEFORE))
    (record / 'within.json').write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')
    print('wrote %d cells to %s' % (len(out), record))
    return record


def check(record, pairs_path, map_path):
    import tempfile
    record = Path(record)
    got = record / 'within.csv'
    with tempfile.TemporaryDirectory(prefix='386g-check-') as tmp:
        build(tmp, pairs_path, map_path)
        want = Path(tmp) / 'within.csv'
        same = got.read_bytes() == want.read_bytes()
    if not same:
        raise SystemExit('within.csv does not reproduce byte for byte from the frozen inputs')
    doc = json.loads((record / 'within.json').read_text())
    rows = list(csv.DictReader(open(record / 'within.csv', newline='')))
    if len(rows) != doc['cells'] or any(r['population'] not in POPULATIONS for r in rows):
        raise SystemExit('within.csv inconsistent with within.json')
    for r in rows:
        if not (float(r['lo']) <= float(r['gap']) <= float(r['hi'])):
            raise SystemExit('cell interval does not bracket its point estimate: %r' % r)
        if r['window'] not in WINDOWS or r['signal'] not in FAMILIES or r['cls'] not in CLASSES:
            raise SystemExit('unknown window/signal/class in the table: %r' % r)
    print('386g check ok: %d cells, %d in-map + %d never-solved + %d band failures'
          % (len(rows), doc['population']['in_map'], doc['population']['never_solved'],
             doc['population']['band']))


def self_test():
    import tempfile
    # window arithmetic on synthetic arrays: short baselines and missing
    # +3 tokens are refusals, never partial windows.
    with tempfile.TemporaryDirectory() as tmp:
        feats = Path(tmp)
        np.savez_compressed(feats / 't.0.npz', logprob=np.arange(40.0), entropy=np.full(40, 1.0),
                            top20_mean_logprob=np.arange(40.0) * 10.0,
                            mass_above=np.arange(40.0) * -1.0)
        vals = windows_for(feats, 't', '0', 20, 25, 40)
        assert vals is not None
        line, before, after3 = vals['logprob']
        assert abs(line - 22.0) < 1e-12 and abs(before - 9.5) < 1e-12 and abs(after3 - 27.0) < 1e-12
        assert abs(gap_of(vals, 'logprob', 'line') - 12.5) < 1e-12
        assert abs(gap_of(vals, 'entropy', 'line')) < 1e-12
        assert windows_for(feats, 't', '0', 19, 25, 40) is None
        assert windows_for(feats, 't', '0', 38, 39, 40) is None
        assert windows_for(feats, 'missing', '0', 20, 25, 40) is None
    # population partition is exhaustive and mutual.
    assert partition_status('no_error_line') == 'no-error-line'
    assert partition_status('no_error_line_in_grid') == 'no-raw-line'
    assert partition_status('target_at_edge') == 'edge'
    assert partition_status('empty_line_span') == 'empty-span'
    assert partition_status('no_line_grid') == 'no-line-grid'
    assert partition_status('failure_no_arrays') == 'no-arrays'
    assert partition_status(has_sibs=True) == 'in-map'
    assert partition_status(has_sibs=False, proved=False) == 'never-solved'
    assert partition_status(has_sibs=False, proved=True) == 'band'
    # a constant gap gives that gap; intervals bracket the point estimate.
    obs = [dict(bank='goedel-minif2f', population='in-map', cls='-', window='line', signal='logprob',
                theorem=t, gap=g) for t, gs in {'t1': [0.4, 0.4], 't2': [0.4]}.items() for g in gs]
    rows = aggregate(obs, np.random.default_rng(0))
    assert abs(rows[0]['gap'] - 0.4) < 1e-12 and rows[0]['lo'] <= rows[0]['gap'] <= rows[0]['hi'] \
        and rows[0]['n_attempts'] == 3 and rows[0]['n_theorems'] == 2
    # the class tags agree with the frozen labels' inclusion: unknown errors
    # are `other`, never silently dropped.
    assert class_in('Candidate.lean:9:3: error: wat', 'printed') == 'other'
    assert class_in('Candidate.lean:9:3: error: unsolved goals', 'printed') == \
        'unsolved-goals'
    assert class_in('Candidate.lean:14:2: error: linarith failed\n'
                    'Candidate.lean:9:1: error: unsolved goals', 'printed') == 'tactic-failed'
    assert class_in('Candidate.lean:14:2: error: linarith failed\n'
                    'Candidate.lean:9:1: error: unsolved goals', 'earliest') == \
        'unsolved-goals'
    # a tampered pair map must not hash to the frozen digest (guard refusal
    # path end-to-end): flip one element and confirm the digest moves.
    spec = {'banks': {'b': {'failures': [{'name': 't', 'sample': '0', 'n': 1, 'prompt_tokens': 1,
                                          'target': 0, 'line': 0, 'rel': 0.0, 'span': [0, 1],
                                          'sibs': []}],
                      'lines': {'t#0': [[0, 0, 1]]}, 'sizes': {'t#0': [1, 1]}}}}
    tampered = json.loads(json.dumps(spec))
    tampered['banks']['b']['failures'][0]['span'] = [0, 2]
    assert FM.pairs_digest(tampered) != FM.pairs_digest(spec)
    print('failure_within_attempt self-test passed')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--self-test', action='store_true')
    sub = p.add_subparsers(dest='phase')
    for name in ('run', 'check'):
        q = sub.add_parser(name)
        q.add_argument('--record', default=str(RECORD))
        q.add_argument('--pairs', default=str(PAIRS))
        q.add_argument('--map', default=str(FROZEN_MAP))
    a = p.parse_args()
    if a.self_test:
        self_test()
    elif a.phase == 'run':
        build(Path(a.record), Path(a.pairs), Path(a.map))
    elif a.phase == 'check':
        check(Path(a.record), Path(a.pairs), Path(a.map))
    else:
        p.error('choose run or check, or pass --self-test')


if __name__ == '__main__':
    main()
