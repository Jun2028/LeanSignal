"""The ten certified counterexamples behind the submission's disproof result.

The refute arm (323) certifies 10 of 60 audited-false statements pooled over
both halves of the audit (16.7%, exact 95% 8.3-28.5); this script rebuilds the certificates behind
that count: seven on the development (valid) half and three on the test half. A count is an
average; the evidence is a Lean proof term that compiles against the pinned toolchain and proves
the negation of the formal statement.

This script rebuilds the evidence from the frozen 323 rows, outside Git at
`work/leansignal-323/cued-false/`:

  bank.json            the negated statements the prover saw (`lean4_code`, `q4`, `split`)
  gen/<split>/*.jsonl  the raw generation, one row per (theorem, sample)
  verify/<split>/*.jsonl the Lean outcome per draw (`kind == verified`, `code_sha256`)

For each theorem with at least one verified draw it takes the **first** verified draw, rebuilds
the compiled code with the same extractor the study used (`rollouts.full_code`), checks the
sha256 the verifier recorded, and keeps the code verbatim as `talk/refutations/<theorem>.lean`.
`index.json` carries the provenance: source rows, sample, hashes, model, Lean/Mathlib pin.

    python3 talk/refutations.py --write   # rebuild certificates + index.json from the frozen rows
    python3 talk/refutations.py --check   # exit 1 if a count, hash or certificate moves
    python3 talk/refutations.py           # print the table quoted in refutations.md

`--write` needs the frozen work folder; `--check` stays useful without it (it checks the committed
certificates against `index.json` and, when the folder is present, against the raw rows).
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from leansignal.harness.rollouts import full_code  # noqa: E402

WORK = Path('work/leansignal-323')
RUN = 'cued-false'
SPLITS = ('valid', 'test')
CERT_DIR = Path(__file__).resolve().parent / 'refutations'
INDEX = CERT_DIR / 'index.json'

# The record's counts (experiments/323-negation/README.md, Status and Compute), per split. --check
# fails if the frozen rows no longer produce them, so a changed row cannot silently change the
# submission.
EXPECTED = {
    'valid': dict(theorems=31, draws=496, verified_rows=21, statements=7),
    'test': dict(theorems=29, draws=464, verified_rows=22, statements=3),
}
POOLED = dict(theorems=60, draws=960, verified_rows=43, statements=10)

# The audited failure population behind the page's 19.5% and ~3% (talk/refutations.md, "Not new
# mathematics, and not the benchmark's failure rate"): the 60 audit-false rows of the frozen 197
# label table plus the 248 audited-true rows this prover does not solve at 16 samples. --check
# fails if either count moves.
LABELS = ROOT / 'experiments' / '197-misformalisation' / 'labels.json'
AUDIT = dict(false=60, hard_true=248, audited_failures=308)

# The page states that population and its two derived rates; --check parses those tokens, so a page
# edit cannot move a number without failing. The interval is the exact 95% interval for 10 of 60
# (experiments/323-negation/README.md); one audited row is provable at 10/16, hence 59 of 307.
PAGE = Path(__file__).resolve().parent / 'refutations.md'
RECALL_CI = (8.3, 28.5)
PROVABLE = dict(k=10, n=16)
AUDIT_OWN_NEGATIONS = 57  # POPULATION_LABELS.md: "The audit refuted 57 of these 60 itself"
BASE_RATE = re.compile(
    r'The audit selected these (\d+) and refuted (\d+) itself: 10 of (\d+) is recall at '
    r'(\d+) samples\. Among the (\d+) audited ProofNet# statements in the (\d+)-check '
    r'failure population \(these (\d+) plus the (\d+) audited-true rows this prover does '
    r'not solve\), (\d+) carry the audit.s false label \S+ \*\*([\d.]+)%\*\* '
    r'\(one is provable at (\d+)/(\d+), so strictly (\d+) of (\d+)\) \S+ and run on '
    r'that population the search would certify \*\*(\d+) of (\d+), about (\d+)%\*\* '
    r'\(([\d.]+)-([\d.]+)% across the recall interval\), '
    r'assuming none of the (\d+) is refutable \(see the guard bound below\)\. '
    r'The ([\d.]+)% is recall among known-false statements; (\d+)% is the benchmark.s '
    r'end-to-end yield')

# The hand-read witness, from experiments/323-negation/dev_log.md and the certificates below;
# --check does not re-derive it.
WITNESS = {
    'proofnet_Artin_exercise_13_4_10': '`p = 2`, `r = 0`',
    'proofnet_Axler_exercise_4_4': 'the zero polynomial',
    'proofnet_Ireland_Rosen_exercise_18_4': '`0 = 1^3 + (-1)^3 = 2^3 + (-2)^3`',
    'proofnet_Ireland_Rosen_exercise_4_8': '`p = 5`, `a = 0`',
    'proofnet_Ireland_Rosen_exercise_5_13': '`p = -13`, `x = 2`',
    'proofnet_Pugh_exercise_3_63b': 'the terms `1/(k log^0 k)` tend to `0`',
    'proofnet_Rudin_exercise_5_2': '`f = id`, `g = y => 1/y`, at `x = 1`',
    'proofnet_Ireland_Rosen_exercise_1_30': '`n = 0`: the empty sum is `0`',
    'proofnet_Ireland_Rosen_exercise_4_6': '`p = 3`, `n = 1`: `3 equiv 0 (mod 3)`',
    'proofnet_Munkres_exercise_29_4': 'the product topology on `Nat -> Icc 0 1` is locally compact',
}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def read_jsonl(path):
    with open(path, encoding='utf-8') as f:
        return [json.loads(line) for line in f if line.strip()]


def audit_failure_population():
    """The 197 label table's frozen failure population, with the page's two rates."""
    labels = json.loads(LABELS.read_text(encoding='utf-8'))
    rows = labels['rows']
    checks = labels['samples_per_theorem']
    false = [r for r in rows if r['false'] and not r['conflict']]
    hard = [r for r in rows if r['q3'] == 'true' and r['in_bank'] and r['solved16'] == 0]
    population = dict(false=len(false), hard_true=len(hard),
                      audited_failures=len(false) + len(hard))
    if population != AUDIT:
        raise SystemExit('the 197 labels give %r; the page quotes %r' % (population, AUDIT))
    if POOLED['statements'] > population['false']:
        raise SystemExit('%d certified statements over a false population of %d'
                         % (POOLED['statements'], population['false']))
    return dict(population, checks=checks, certified=POOLED['statements'],
                false_rate=population['false'] / population['audited_failures'],
                certified_rate=POOLED['statements'] / population['audited_failures'])


def page_counts(rate):
    """The base-rate tokens the page quotes; --check fails if one moves from the record."""
    text = re.sub(r'\s+', ' ', PAGE.read_text(encoding='utf-8'))
    match = BASE_RATE.search(text)
    if match is None:
        raise SystemExit('%s no longer carries the base-rate sentence; update the sentence and '
                         'this check together' % PAGE.relative_to(ROOT))
    (selected, refuted, recall_theorems, recall_checks, audited, checks, false, hard,
     printed_false, false_rate, provable, provable_of, strict_false, strict_pop, certified,
     cert_pop, cert_rate, yield_lo, yield_hi, assumed_hard, recall_rate,
     yield_rate) = match.groups()
    got = dict(selected=int(selected), refuted=int(refuted),
               recall_theorems=int(recall_theorems), recall_checks=int(recall_checks),
               audited=int(audited), checks=int(checks), false=int(false), hard=int(hard),
               printed_false=int(printed_false), false_rate=float(false_rate),
               provable=int(provable), provable_of=int(provable_of),
               strict_false=int(strict_false), strict_pop=int(strict_pop),
               certified=int(certified), cert_pop=int(cert_pop), cert_rate=float(cert_rate),
               yield_lo=float(yield_lo), yield_hi=float(yield_hi),
               assumed_hard=int(assumed_hard), recall_rate=float(recall_rate),
               yield_rate=float(yield_rate))
    recall = POOLED['statements'] / POOLED['theorems']
    want = dict(selected=rate['false'], refuted=AUDIT_OWN_NEGATIONS,
                recall_theorems=POOLED['theorems'], recall_checks=rate['checks'],
                audited=rate['audited_failures'], checks=rate['checks'], false=rate['false'],
                hard=rate['hard_true'], printed_false=rate['false'],
                false_rate=round(100 * rate['false_rate'], 1),
                provable=PROVABLE['k'], provable_of=PROVABLE['n'],
                strict_false=rate['false'] - 1, strict_pop=rate['audited_failures'] - 1,
                certified=rate['certified'], cert_pop=rate['audited_failures'],
                cert_rate=round(100 * rate['certified_rate']),
                yield_lo=round(100 * rate['certified_rate'] * RECALL_CI[0] / (100 * recall), 1),
                yield_hi=round(100 * rate['certified_rate'] * RECALL_CI[1] / (100 * recall), 1),
                assumed_hard=rate['hard_true'], recall_rate=round(100 * recall, 1),
                yield_rate=round(100 * rate['certified_rate']))
    if got != want:
        moved = ['%s: page %r, record %r' % (key, got[key], want[key])
                 for key in got if got[key] != want[key]]
        raise SystemExit('the page moves from the record: ' + '; '.join(moved))
    return got


def sources(split):
    """The frozen run's rows for one split, or None when the work folder has been cleaned up."""
    bank_path = WORK / RUN / 'bank.json'
    if not bank_path.is_file():
        return None
    bank = json.loads(bank_path.read_text(encoding='utf-8'))
    protocol = json.loads((WORK / RUN / 'protocol.json').read_text(encoding='utf-8'))
    theorems = {t['name']: t for t in bank['theorems'] if t['split'] == split}
    verified = {}
    for path in sorted(glob.glob(str(WORK / RUN / 'verify' / split / '*.jsonl'))):
        name = os.path.basename(path)[:-6]
        for row in read_jsonl(path):
            if row.get('kind') == 'verified':
                verified.setdefault(name, {})[row['sample']] = row
    draws = {}
    for path in sorted(glob.glob(str(WORK / RUN / 'gen' / split / '*.jsonl'))):
        name = os.path.basename(path)[:-6]
        draws[name] = {row['sample']: row for row in read_jsonl(path)}
    return dict(split=split, bank=bank, protocol=protocol, theorems=theorems,
                verified=verified, draws=draws)


def rebuild(src):
    """One entry per verified statement: the first verified draw, its code and its recorded hash."""
    out = {}
    for name in sorted(src['verified']):
        theorem = src['theorems'][name]
        samples = sorted(src['verified'][name])
        first = samples[0]
        code, why = full_code(theorem['lean4_code'], src['draws'][name][first]['text'])
        if code is None:
            raise SystemExit('%s sample %d: extractor failed (%s)' % (name, first, why))
        recorded = src['verified'][name][first].get('code_sha256')
        if sha(code) != recorded:
            raise SystemExit('%s sample %d: rebuilt code does not match the verifier hash' % (name, first))
        out[name] = dict(
            name=name, theorem=theorem['theorem'], split=src['split'],
            audit_error_type=theorem.get('q4'),
            verified_samples=samples, first_sample=first, samples_scheduled=16,
            code_sha256=recorded, code=code,
            output_tokens=src['draws'][name][first].get('output_tokens'),
            prompt_tokens=src['draws'][name][first].get('prompt_tokens'),
            gen_row='%s/%s/gen/%s/%s.jsonl' % (WORK, RUN, src['split'], name),
            verify_row='%s/%s/verify/%s/%s.jsonl' % (WORK, RUN, src['split'], name))
    counts = dict(theorems=len(src['theorems']),
                  draws=sum(len(v) for v in src['draws'].values()),
                  verified_rows=sum(len(v) for v in src['verified'].values()),
                  statements=len(out))
    if counts != EXPECTED[src['split']]:
        raise SystemExit('%s counts %r differ from the record %r' % (src['split'], counts,
                                                                     EXPECTED[src['split']]))
    return out, counts


def document(pairs):
    first = pairs[0][0]
    return dict(
        study='323: explicit negation search on the audit\'s mis-formalised population',
        population='the 60 audited-false statements (31 valid / 29 test; frozen 197 labels)',
        reading='a statement counts when at least one of its 16 draws compiles a proof of its negation',
        model=first['protocol']['model'],
        verification=first['protocol']['verification'],
        rows='%s/%s/' % (WORK, RUN),
        counts=dict(pooled=POOLED, by_split={src['split']: counts for src, _, counts in pairs}),
        theorems=[{k: v for k, v in rows[name].items() if k != 'code'}
                  for _, rows, _ in pairs for name in sorted(rows)])


def write(pairs):
    CERT_DIR.mkdir(parents=True, exist_ok=True)
    for _, rows, _ in pairs:
        for name, row in sorted(rows.items()):
            (CERT_DIR / (name + '.lean')).write_text(row['code'], encoding='utf-8')
    INDEX.write_text(json.dumps(document(pairs), indent=1) + '\n', encoding='utf-8')
    print('wrote %d certificates and %s' % (
        sum(len(rows) for _, rows, _ in pairs), INDEX.relative_to(ROOT)))


def check():
    if not INDEX.is_file():
        raise SystemExit('%s is missing: run --write once on the frozen rows' % INDEX)
    doc = json.loads(INDEX.read_text(encoding='utf-8'))
    if doc['counts']['pooled'] != POOLED or doc['counts']['by_split'] != EXPECTED:
        raise SystemExit('index counts %r differ from the record' % doc['counts'])
    rate = audit_failure_population()
    found = {}
    for row in doc['theorems']:
        path = CERT_DIR / (row['name'] + '.lean')
        if not path.is_file():
            raise SystemExit('%s is missing' % path.relative_to(ROOT))
        code = path.read_text(encoding='utf-8')
        if sha(code) != row['code_sha256']:
            raise SystemExit('%s does not hash to its recorded code_sha256' % path.relative_to(ROOT))
        found[row['name']] = row
    rebuildable = [(src, *rebuild(src)) for src in (sources(s) for s in SPLITS) if src is not None]
    if rebuildable:
        rows = {name: row for _, rs, _ in rebuildable for name, row in rs.items()}
        if sorted(rows) != sorted(found):
            raise SystemExit('the frozen rows now name different statements than index.json')
        for name in rows:
            if rows[name]['code_sha256'] != found[name]['code_sha256']:
                raise SystemExit('%s: certificate moved relative to the frozen rows' % name)
        counts = dict(pooled=POOLED, by_split={src['split']: c for src, _, c in rebuildable})
        print('ok: %d of %d statements, %d verified rows, %d draws, %d certificates' % (
            counts['pooled']['statements'], counts['pooled']['theorems'],
            counts['pooled']['verified_rows'], counts['pooled']['draws'], len(rows)))
    else:
        print('ok: %d certificates match index.json (frozen rows at %s are gone)' % (
            len(found), doc['rows']))
    page = page_counts(rate)
    print('ok: audited failure population %d (%d false, %.1f%%), the search certifies %d (%.2f%%)' % (
        rate['audited_failures'], rate['false'], 100 * rate['false_rate'],
        rate['certified'], 100 * rate['certified_rate']))
    print('ok: the page quotes the same counts and rates (%d-check, %d of %d, %.1f%%, %d of %d, '
          '%d%%, %.1f-%.1f%%)' % (
              page['checks'], page['strict_false'], page['strict_pop'], page['false_rate'],
              page['certified'], page['cert_pop'], page['cert_rate'],
              page['yield_lo'], page['yield_hi']))


def table(pairs):
    print('\n| theorem | split | the audit\'s error type | the counterexample | first verified draw |')
    print('| --- | --- | --- | --- | ---: |')
    for _, rows, _ in pairs:
        for name in sorted(rows):
            row = rows[name]
            print('| `%s` | %s | `%s` | %s | %d of 16 |' % (
                name, row['split'], row['audit_error_type'], WITNESS[name], row['first_sample'] + 1))
    print('\n%d verified rows over %d of %d statements in %d draws' % (
        POOLED['verified_rows'], POOLED['statements'], POOLED['theorems'], POOLED['draws']))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--write', action='store_true', help='rebuild certificates + index.json')
    parser.add_argument('--check', action='store_true', help='exit 1 if a count, hash or file moved')
    args = parser.parse_args()
    if args.check:
        return check()
    srcs = [sources(s) for s in SPLITS]
    if any(src is None for src in srcs):
        raise SystemExit('the frozen rows are not at %s/%s; only --check works without them' % (WORK, RUN))
    pairs = [(src, *rebuild(src)) for src in srcs]
    if args.write:
        write(pairs)
    else:
        table(pairs)


if __name__ == '__main__':
    sys.exit(main())
