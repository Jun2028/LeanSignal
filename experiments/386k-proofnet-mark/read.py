#!/usr/bin/env python3
"""386k: the token-probability mark on the hard ProofNet# bank.

Descriptive read of 359/386's matched-line construction on the third bank the
386 map leaves out: the ProofNet#-test bank (Goedel only). The population is
`error_states.bank_pairs('proofnet-test')`, the 386 map's own alignment: for a
failed attempt the target is the token whose next-token prediction is the first
printed error line's first token; a plant is a passing attempt of the same
theorem with a line boundary within 2% of the failure's relative position.

For each row, rel = target / n. For each family, p is 359's near-band
percentile (mean over a 16-token window, stride 4, windows whose centre lies
within +-10% of the proof around rel), for the failure and for each plant at the
same rel. Gap = mean(p_failed) - mean(p_plants), theorem-clustered bootstrap
(4,000 replicates, seed 359). logprob is the primary descriptive; entropy,
top20_mean_logprob and mass_above are secondaries of the same next-token
distribution. Error class is the first printed header, the convention the map's
alignment uses (`failure_class_gap.class_of_printed`; the base commit predates
the `class_in(messages, 'printed')` alias). No bar, no verdict.

Run from the repository root:
  python3 experiments/386k-proofnet-mark/read.py

Writes analysis.json beside this file and prints a summary.
"""
import collections
import hashlib
import json
from pathlib import Path
import statistics
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.analysis import error_localisation as E  # noqa: E402
from leansignal.analysis.failure_class_gap import class_of_printed  # noqa: E402
from leansignal.analysis.failure_map import align as map_align, line_records  # noqa: E402
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes  # noqa: E402
from leansignal.features.error_states import BAND, BANKS, bank_pairs, family_of  # noqa: E402
from leansignal.harness.rollouts import full_code, read_jsonl  # noqa: E402

RECORD = Path(__file__).resolve().parent
BANK = 'proofnet-test'
BOOT = 4000
SEED = 359
CLASSES = ('tactic-failed', 'unsolved-goals', 'type-mismatch', 'unknown-name', 'other', 'parse')
DEFINITION = (
    'Near-band percentile of a window-mean per-token family at the line the failure map '
    'aligns on: for each failed attempt of the ProofNet#-test bank, rel = target / n with '
    'target the token whose next-token prediction is the first printed error line\'s first '
    'token; p = share of +-10%-of-n band windows (16-token mean, stride 4) that are more '
    'confident than the window nearest rel, so a higher percentile means the error window is '
    'more uncertain; logprob (lower = more uncertain), entropy and mass_above (higher = more '
    'uncertain) read this way; top20_mean_logprob reads the opposite under the flatter-head '
    'convention and is not a named result; each plant is the same quantity at the failure\'s '
    'rel; gap = mean(p_failed) - mean(p_plants), theorem-clustered bootstrap (4,000 '
    'replicates, seed 359). Descriptive; no bar, no verdict.')


def verifier_messages(cfg):
    """(theorem, sample) -> the verifier row's saved Lean messages."""
    out = {}
    for path in sorted((Path(cfg['run']) / 'verify' / cfg['split']).glob('*.jsonl')):
        for row in read_jsonl(path):
            out[(path.stem, str(row['sample']))] = row.get('messages') or ''
    return out


def measure(rows, features, messages):
    """Build the per-theorem table 359's gap_bootstrap consumes, plus exclusion counts."""
    exclusions = collections.Counter({
        'failure_no_arrays': 0, 'failure_length_mismatch': 0, 'failure_no_percentile': 0,
        'plant_no_arrays': 0, 'plant_length_mismatch': 0, 'plant_no_percentile': 0,
        'no_plant_left': 0, 'rows_used': 0, 'plants_used': 0})
    table = collections.defaultdict(list)
    for row in rows:
        try:
            arrays = E.load_arrays(features, row['name'], row['sample'])
        except FileNotFoundError:
            exclusions['failure_no_arrays'] += 1
            continue
        if any(len(arrays[f]) != row['n'] for f in E.FAMS):
            exclusions['failure_length_mismatch'] += 1
            continue
        p_fail = {f: E.near_percentile(arrays[f], row['rel'], E.LOSSY[f]) for f in E.FAMS}
        if any(x is None for x in p_fail.values()):
            exclusions['failure_no_percentile'] += 1
            continue
        plants = []
        for sib in row['sibs']:
            try:
                plant = E.load_arrays(features, row['name'], sib['sample'])
            except FileNotFoundError:
                exclusions['plant_no_arrays'] += 1
                continue
            if any(len(plant[f]) != sib['n'] for f in E.FAMS):
                exclusions['plant_length_mismatch'] += 1
                continue
            p_plant = {f: E.near_percentile(plant[f], row['rel'], E.LOSSY[f]) for f in E.FAMS}
            if any(x is None for x in p_plant.values()):
                exclusions['plant_no_percentile'] += 1
                continue
            plants.append(p_plant)
        if not plants:
            exclusions['no_plant_left'] += 1
            continue
        table[row['name']].append(dict(
            sample=row['sample'], rel=row['rel'],
            cls=class_of_printed(messages.get((row['name'], str(row['sample'])), '')),
            fail=p_fail, sibs=plants))
        exclusions['rows_used'] += 1
        exclusions['plants_used'] += len(plants)
    return table, dict(exclusions)


def gap(table, family):
    """359's theorem-clustered gap with the field names this record reports."""
    got = E.gap_bootstrap(table, family, boot=BOOT, seed=SEED)
    return dict(point=got['point'], lo=got['lo'], hi=got['hi'],
                fail_mean=got['fail_mean'], plant_mean=got['sib_mean'],
                n_failed=got['n_failed'], n_plants=got['n_sib'])


def class_gaps(table):
    """The logprob gap inside each first-printed error class."""
    out = {}
    for cls in CLASSES:
        subset = {name: [r for r in rows if r['cls'] == cls] for name, rows in table.items()}
        subset = {name: rows for name, rows in subset.items() if rows}
        got = gap(subset, 'logprob') if subset else None
        out[cls] = dict(
            failures=sum(len(rows) for rows in subset.values()),
            plants=sum(len(r['sibs']) for rows in subset.values() for r in rows),
            theorems=len(subset),
            logprob=got)
    return out


def population(rows, yield_):
    """The matched population and the descriptive spread of its positions and lengths."""
    failures = {(r['name'], str(r['sample'])) for r in rows}
    plants = {(r['name'], str(s['sample'])) for r in rows for s in r['sibs']}
    rel = sorted(r['rel'] for r in rows)
    lengths = sorted(r['n'] for r in rows)
    return dict(
        failures=len(rows),
        plants=sum(len(r['sibs']) for r in rows),
        theorems=len({r['name'] for r in rows}),
        unique_failures=len(failures),
        unique_plant_attempts=len(plants),
        unique_attempts=len(failures | plants),
        rel=dict(median=statistics.median(rel), min=rel[0], max=rel[-1]),
        generated_tokens=dict(median=statistics.median(lengths), min=lengths[0],
                              max=lengths[-1]),
        mixed_theorems_note=(
            'the bank has 26 mixed theorems (364); one (proofnet_Rudin_exercise_1_17) '
            'contributes no frozen row because bank_pairs tries only the first two eligible '
            'passing attempts and neither boundary falls within the 2% band. A third eligible '
            'pass exists; the third_pass block reads the excluded failures against it.'),
        sha256=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest(),
        yield_=yield_)


def third_pass_sensitivity(rows, cfg):
    """What the first-two-pass cap costs: the excluded failures read against a third pass.

    `bank_pairs` tries only `passed[name][:2]`, so a theorem whose third eligible passing
    attempt is the only one in the band contributes no frozen row. This re-read adds every
    eligible pass after the first two for the failures the frozen rows do not contain, and
    reports the pooled gap over the extended population. The frozen population is unchanged.
    """
    run, split = Path(cfg['run']), cfg['split']
    names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict, gens = {}, {}
    for path in sorted((run / 'verify' / split).glob('*.jsonl')):
        for row in read_jsonl(path):
            verdict[(path.stem, str(row['sample']))] = row
    for path in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(path):
            gens[(path.stem, str(g['sample']))] = g
    tb = token_bytes(TOKENIZERS[family_of(BANK)])
    passed, failures = {}, {}
    for (name, s), g in gens.items():
        v = verdict.get((name, s))
        if v is None or g['finish_reason'] != 'stop':
            continue
        code, _ = full_code(names[name]['lean4_code'], g['text'])
        if code is None or v.get('code_sha256') != E.sha_text(code):
            continue
        if v.get('passed'):
            passed.setdefault(name, []).append(s)
        else:
            failures[(name, s)] = (g, code, v)
    frozen = {(r['name'], str(r['sample'])) for r in rows}
    extra = []
    for (name, s), (g, code, v) in sorted(failures.items()):
        if (name, s) in frozen or len(passed.get(name, [])) <= 2:
            continue
        a, _ = map_align(dict(g, _messages=v.get('messages') or ''), code, tb)
        if a is None:
            continue
        n = len(g['token_ids'])
        sibs = []
        for s2 in passed[name][2:]:
            g2 = gens.get((name, s2))
            if g2 is None or g2['finish_reason'] != 'stop':
                continue
            n2 = len(g2['token_ids'])
            bounds = [rec[1] for rec in line_records(g2, tb)]
            if not bounds:
                continue
            t2 = min(bounds, key=lambda t: abs(t / n2 - a['rel']))
            if abs(t2 / n2 - a['rel']) > BAND:
                continue
            sibs.append(dict(sample=s2, target=t2, n=n2))
        if not sibs:
            continue
        extra.append(dict(name=name, sample=s, target=a['target'], n=n, rel=a['rel'],
                          sibs=sibs))
    table, exclusions = measure(rows + extra, cfg['features'], verifier_messages(cfg))
    got = gap(table, 'logprob')
    got['n_theorems'] = len(table)
    return dict(rows_added=len(extra),
                plant_instances_added=sum(len(r['sibs']) for r in extra),
                theorems_added=len({r['name'] for r in extra}),
                rows_used=exclusions['rows_used'], plants_used=exclusions['plants_used'],
                logprob=got)


def main():
    cfg = BANKS[BANK]
    rows, yield_ = bank_pairs(BANK)
    messages = verifier_messages(cfg)
    table, exclusions = measure(rows, cfg['features'], messages)
    families = {f: gap(table, f) for f in E.FAMS}
    for family in families.values():
        family['n_theorems'] = len(table)
    out = dict(
        question=('Does the token-probability mark that 359/386 read on miniF2F appear on '
                  'the hard ProofNet#-test bank, which the map excludes?'),
        bank=BANK,
        prover='Goedel-ProVer-V2-8B',
        split=cfg['split'],
        definition=DEFINITION,
        population=population(rows, yield_),
        exclusions=exclusions,
        families=families,
        class_split=dict(
            convention='printed',
            classifier='failure_class_gap.class_of_printed',
            classes=class_gaps(table)),
        third_pass=third_pass_sensitivity(rows, cfg),
        bootstrap=dict(replicates=BOOT, seed=SEED, cluster='theorem'),
        compute=dict(device='CPU', gpu=False, lean_calls=0, generation=False, api_calls=0),
    )
    (RECORD / 'analysis.json').write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print('population: %(failures)d failures / %(plants)d plants over %(theorems)d theorems'
          % out['population'])
    print('yield: %s' % yield_)
    print('exclusions: %s' % exclusions)
    for fam in E.FAMS:
        g = families[fam]
        print('%-20s fail %.3f plant %.3f gap %+.3f [%+.3f, %+.3f] n=%d/%d th=%d' % (
            fam, g['fail_mean'], g['plant_mean'], g['point'], g['lo'], g['hi'],
            g['n_failed'], g['n_plants'], g['n_theorems']))
    tp = out['third_pass']
    print('third-pass sensitivity: +%d rows / +%d plants over %d theorems; logprob %+.3f '
          '[%+.3f, %+.3f] %d/%d' % (
              tp['rows_added'], tp['plant_instances_added'], tp['theorems_added'],
              tp['logprob']['point'], tp['logprob']['lo'], tp['logprob']['hi'],
              tp['rows_used'], tp['plants_used']))
    for cls, g in out['class_split']['classes'].items():
        if g['logprob']:
            print('%-16s n=%d th=%d gap %+.3f [%+.3f, %+.3f]' % (
                cls, g['failures'], g['theorems'], g['logprob']['point'],
                g['logprob']['lo'], g['logprob']['hi']))


if __name__ == '__main__':
    main()
