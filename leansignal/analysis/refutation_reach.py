#!/usr/bin/env python3
"""372: how far does the refutation search get, and what does that explain?

323 asked the prover for a proof of the negation of each of the 60 audited-false
ProofNet# statements, 16 samples each, and Lean verified 43 disproofs over 10
statements. 370 showed that spend is heavy-tailed: the first refutation check on a
statement returns a disproof 4.48% of the time and the tenth adds little, so the
channel is a per-statement rate, not a queue-wide constant. An open puzzle asked
where that concentration comes from (5 of the 10 certificates are Ireland-Rosen,
from 7 of the 60 rows: 5/53 without that book).

This module reads the *failed* draws of the same frozen arm. Lean's first error has
a line number, and the assembled candidate has a known proof region, so a failed
draw has a reach: the fraction of the proof that Lean accepted before the first
error. A draw that verifies has reach 1.0. The questions are descriptive and
exploratory:

  primary    the reach distribution of the failed draws whose saved Lean message is
             shorter than the 4,000-character cap, and the best reach a statement's
             draws reach. The verifier stores only the last 4,000 characters, so a
             capped message can have lost the first error header; such a draw is
             reported as `message_cut` and excluded, never guessed.
  secondary  whether the audit's own defect class (the `q2` relation of the
             mis-formalisation audit: incomparable / stronger / weaker) or the
             statement's length separates refuted from unrefuted statements.
  control    the same cued prompt on the 60 audited-true-hard guard statements
             (8 draws each, no verified draw) is the negative control, compared at
             equal failed-draw budgets: if reach ordered the false arm's failures
             above the true arm's, reach would read as evidence about the statement
             rather than about the script.
  null       whether reach after k unresolved draws licenses an early stop. This
             cell has few events by construction and the record reports the counts
             with the estimate; no stopping rule is claimed.

The reach measure is a first-error position, not a distance to a counterexample: a
shotgun proof can fail late for reasons unrelated to the target. The record states
that limit and does not read reach as "closeness" beyond what is measured.

Commands:
  freeze  --out F                  hash this module, the plan and every frozen input
  analyse --freeze F --out O       the one read; refuses a partial or drifted input
  self-test                        hand-computable synthetic checks

CPU only: reads saved JSON/JSONL and assembles candidates in memory. No GPU, Lean,
generation or model call.
"""
import argparse
import glob
import hashlib
import json
import math
import os
import random
import re
from pathlib import Path

from leansignal.harness.rollouts import (HEADER, full_code, remove_comments,
                                         return_theorem_to_prove)

ROOT = Path(__file__).resolve().parents[2]
RECORD = ROOT / 'experiments/372-refutation-reach'
PLAN = RECORD / 'PLAN.md'
BANK = Path('work/leansignal-323/cued-false/bank.json')
GEN = Path('work/leansignal-323/cued-false/gen')
VERIFY = Path('work/leansignal-323/cued-false/verify')
GUARD_BANK = Path('work/leansignal-323/cued-true/bank.json')
GUARD_GEN = Path('work/leansignal-323/cued-true/gen')
GUARD_VERIFY = Path('work/leansignal-323/cued-true/verify')
LABELS = ROOT / 'experiments/197-misformalisation/labels.json'
REFUTATIONS = ROOT / 'talk/refutations/index.json'

N_STATEMENTS = 60
N_DRAWS = 16
GUARD_DRAWS = 8
CONTROL_K = (4, 8)
N_HITS = 43
N_REFUTED = 10
ERROR = re.compile(r'Candidate\.lean:(\d+):(\d+): error:')
BOOK = re.compile(r'proofnet_(.+?)_exercise_')
SEED = 553
REPS = 2000
MONTE_CARLO = 200000
STOP_K = (1, 2, 4, 8)
MESSAGE_CAP = 4000   # rollouts saves only the last 4,000 characters of Lean output
REACH_CUTS = (0.1, 0.2, 0.5, 0.8, 0.9)


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    with open(path) as f:
        return json.load(f)


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def write_json(path, doc):
    path = Path(path)
    if path.exists():
        raise SystemExit('%s exists; the read refuses to overwrite it' % path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n')


# ------------------------------------------------------------------ statistics


def auc(scores, labels):
    """P(a positive's score exceeds a negative's) with half credit for ties."""
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        raise ValueError('an AUC needs at least one positive and one negative')
    wins = sum(1 for p in pos for q in neg if p > q) + 0.5 * sum(1 for p in pos for q in neg if p == q)
    return wins / (len(pos) * len(neg))


def auc_bootstrap(scores, labels, reps=REPS, seed=SEED):
    rng = random.Random(seed)
    pairs = list(zip(scores, labels))
    out = []
    for _ in range(reps):
        sample = [rng.choice(pairs) for _ in pairs]
        if not any(y for _, y in sample) or all(y for _, y in sample):
            continue
        out.append(auc([s for s, _ in sample], [y for _, y in sample]))
    out.sort()
    if not out:
        return None
    return [round(out[int(0.025 * len(out))], 3), round(out[int(0.975 * len(out))], 3)]


def fisher_exact(a, b, c, d):
    """Two-sided Fisher exact p for [[a, b], [c, d]]."""
    n = a + b + c + d
    row, col = a + b, a + c

    def prob(x):
        return math.comb(row, x) * math.comb(n - row, col - x) / math.comb(n, col)

    lo, hi = max(0, col - (n - row)), min(row, col)
    observed = prob(a)
    return sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= observed + 1e-12)


def wilson(k, n, z=1.959963984540054):
    if n <= 0:
        raise ValueError('n must be positive')
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


# ------------------------------------------------------------------ frozen read


def assembled_prefix(code):
    """The statement prefix as the assembled candidate carries it (comments removed).

    `full_code` splices the proof into this prefix, and comment removal can collapse
    lines, so the raw bank code's line count is not the assembled line count.
    """
    statement = remove_comments(code.split(':= by')[0] + ':= by sorry')
    span = return_theorem_to_prove(statement)
    if span is None:
        raise ValueError('no theorem to prove')
    return statement[:span[1]].replace('sorry', '')


def reach_of(gen_row, ver_row, code):
    """(reach, status) for one draw; reach is the accepted fraction before the first error."""
    if ver_row.get('kind') == 'verified':
        return 1.0, 'verified'
    if ver_row.get('kind') == 'silence':
        return None, 'silence'
    if not gen_row or gen_row.get('finish_reason') != 'stop' or not gen_row.get('text'):
        return None, 'truncated'
    try:
        assembled, why = full_code(code, gen_row['text'])
    except ValueError:
        return None, 'unassembled'
    if assembled is None:
        return None, 'unassembled'
    messages = ver_row.get('messages') or ''
    if len(messages) >= MESSAGE_CAP:
        # the saved tail may have cut the first error header off; the first line is unknown
        return None, 'message_cut'
    match = ERROR.search(messages)
    if match is None:
        return None, 'no_error_line'
    try:
        prefix = assembled_prefix(code)
    except ValueError:
        return None, 'unassembled'
    prefix_lines = prefix.count('\n') + 1
    total = assembled.count('\n') + 1
    # the line carrying the error is not accepted, so it does not count towards reach
    reach = (int(match.group(1)) - prefix_lines - 1) / max(1, total - prefix_lines)
    return max(0.0, min(1.0, reach)), 'failed'


def load_arm(bank_path, gen_dir, verify_dir, n_draws, labelled):
    """One frozen arm: per-statement draws with a reach and a status."""
    bank = read_json(bank_path)
    if len(bank['theorems']) != N_STATEMENTS:
        raise SystemExit('expected %d statements in %s, found %d'
                         % (N_STATEMENTS, bank_path, len(bank['theorems'])))
    labels = {r['name']: r for r in read_json(LABELS)['rows']}
    statements = []
    for th in bank['theorems']:
        name, split = th['name'], th['split']
        meta = labels.get(name)
        if labelled and (meta is None or not meta.get('false')):
            raise SystemExit('%s is not an audited-false row in %s' % (name, LABELS))
        book = BOOK.match(name)
        gen_rows = {r['sample']: r for r in read_jsonl(gen_dir / split / (name + '.jsonl'))}
        ver_rows = {r['sample']: r for r in read_jsonl(verify_dir / split / (name + '.jsonl'))}
        if set(ver_rows) != set(range(n_draws)):
            raise SystemExit('%s does not carry verify samples 0-%d' % (name, n_draws - 1))
        if set(gen_rows) != set(range(n_draws)):
            raise SystemExit('%s does not carry gen samples 0-%d' % (name, n_draws - 1))
        draws = []
        for sample in range(n_draws):
            reach, status = reach_of(gen_rows[sample], ver_rows[sample], th['lean4_code'])
            draws.append(dict(sample=sample, reach=reach, status=status))
        statements.append(dict(
            name=name, split=split, book=book.group(1) if book else '?',
            q2=meta.get('q2') if meta else None, q4=meta.get('q4') if meta else None,
            statement_chars=code_length(th['lean4_code']),
            hits=sum(1 for d in draws if d['status'] == 'verified'), draws=draws,
        ))
    statements.sort(key=lambda s: s['name'])
    return statements


def load_statements():
    statements = load_arm(BANK, GEN, VERIFY, N_DRAWS, labelled=True)
    hits = sum(s['hits'] for s in statements)
    refuted = sum(1 for s in statements if s['hits'])
    index = read_json(REFUTATIONS)
    published = {t['name'] for t in index['theorems']}
    if published != {s['name'] for s in statements if s['hits']}:
        raise SystemExit('the refutations index and the verify rows name different refuted statements')
    if sum(len(t['verified_samples']) for t in index['theorems']) != hits:
        raise SystemExit('the refutations index and the verify rows disagree on the verified draws')
    if (hits, refuted) != (N_HITS, N_REFUTED):
        raise SystemExit('expected %d verified draws over %d statements, found %d over %d'
                         % (N_HITS, N_REFUTED, hits, refuted))
    return statements


def load_guard():
    """The soundness guard arm: 60 audited-true-hard statements, 8 cued-negation draws, 0 verified."""
    statements = load_arm(GUARD_BANK, GUARD_GEN, GUARD_VERIFY, GUARD_DRAWS, labelled=False)
    hits = sum(s['hits'] for s in statements)
    if hits:
        raise SystemExit('the guard arm verified %d draws; the frozen guard has none' % hits)
    return statements


def code_length(code):
    """Characters of the formal signature: the declaration after the theorem name, comments removed."""
    text = remove_comments(code.split(':= by')[0])
    match = re.search(r'\btheorem\s+\S+', text)
    return len(text[match.end():].strip()) if match else len(text.strip())


def reach_summary(statements):
    draws = [d for s in statements for d in s['draws']]
    failed = sorted(d['reach'] for d in draws if d['status'] == 'failed')
    status = {}
    for d in draws:
        status[d['status']] = status.get(d['status'], 0) + 1
    by_split = {}
    for split in ('valid', 'test'):
        rows = [d['reach'] for s in statements if s['split'] == split
                for d in s['draws'] if d['status'] == 'failed']
        by_split[split] = dict(failed=len(rows), median=round(_quantile(sorted(rows), 0.5), 3))
    return dict(
        draws=len(draws), status=status, failed=len(failed),
        quantiles={str(q): round(_quantile(failed, q), 3) for q in (0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95)},
        share_at_most={str(t): round(sum(1 for r in failed if r <= t) / len(failed), 4) for t in REACH_CUTS},
        share_at_least_0_9=round(sum(1 for r in failed if r >= 0.9) / len(failed), 4),
        by_split=by_split,
    )


def _quantile(values, q):
    if not values:
        return float('nan')
    position = q * (len(values) - 1)
    low = int(math.floor(position))
    high = min(low + 1, len(values) - 1)
    return values[low] + (values[high] - values[low]) * (position - low)


def concentration(statements):
    books = {}
    for s in statements:
        row = books.setdefault(s['book'], dict(rows=0, refuted=0, draw_hits=0))
        row['rows'] += 1
        row['refuted'] += 1 if s['hits'] else 0
        row['draw_hits'] += s['hits']
    observed = max(row['refuted'] for row in books.values())
    rng = random.Random(SEED)
    indices = list(range(len(statements)))
    extreme = 0
    for _ in range(MONTE_CARLO):
        pick = set(rng.sample(indices, N_REFUTED))
        counts = {}
        for index in pick:
            book = statements[index]['book']
            counts[book] = counts.get(book, 0) + 1
        if any(count >= observed for count in counts.values()):
            extreme += 1
    pooled = sum(1 for s in statements if s['hits'])
    without = [s for s in statements if s['book'] != 'Ireland_Rosen']
    without_hits = sum(1 for s in without if s['hits'])
    return dict(
        books={b: dict(rows=r['rows'], refuted=r['refuted'], draw_hits=r['draw_hits'])
               for b, r in sorted(books.items())},
        observed_max=observed, monte_carlo_p=round(extreme / MONTE_CARLO, 4),
        monte_carlo_draws=MONTE_CARLO, seed=SEED,
        refuted_statements=pooled, pooled_rows=len(statements),
        without_ireland_rosen=dict(refuted_statements=without_hits, rows=len(without),
                                   rate=round(without_hits / len(without), 4),
                                   wilson95=wilson(without_hits, len(without))),
    )


def relation(statements):
    table = {}
    for s in statements:
        row = table.setdefault(s['q2'], dict(rows=0, refuted=0))
        row['rows'] += 1
        row['refuted'] += 1 if s['hits'] else 0
    inc, strong = table.get('incomparable', dict(rows=0)), table.get('stronger', dict(rows=0))
    pooled = fisher_exact(inc['refuted'], inc['rows'] - inc['refuted'],
                          strong['refuted'], strong['rows'] - strong['refuted'])
    without = [s for s in statements if s['book'] != 'Ireland_Rosen']
    inc_w = [s for s in without if s['q2'] == 'incomparable']
    strong_w = [s for s in without if s['q2'] == 'stronger']
    inc_hits = sum(1 for s in inc_w if s['hits'])
    strong_hits = sum(1 for s in strong_w if s['hits'])
    without_p = fisher_exact(inc_hits, len(inc_w) - inc_hits,
                             strong_hits, len(strong_w) - strong_hits)
    return dict(by_q2={q: dict(rows=r['rows'], refuted=r['refuted']) for q, r in sorted(table.items())},
                incomparable_vs_stronger_p=round(pooled, 4),
                without_ireland_rosen=dict(
                    incomparable=[inc_hits, len(inc_w)], stronger=[strong_hits, len(strong_w)],
                    p=round(without_p, 4)))


def covariates(statements):
    labels = [bool(s['hits']) for s in statements]
    length = [s['statement_chars'] for s in statements]
    truncated = [sum(1 for d in s['draws'] if d['status'] == 'truncated') / N_DRAWS for s in statements]
    return dict(
        statement_chars_refuted=[round(_median([s['statement_chars'] for s in statements if s['hits']]), 1),
                                 round(_median([s['statement_chars'] for s in statements if not s['hits']]), 1)],
        length_auc_shorter_refutes=round(auc([-x for x in length], labels), 3),
        length_auc_95=auc_bootstrap([-x for x in length], labels),
        truncated_share_refuted=round(_median([t for t, y in zip(truncated, labels) if y]), 3),
        truncated_share_unrefuted=round(_median([t for t, y in zip(truncated, labels) if not y]), 3),
        truncated_auc=round(auc(truncated, labels), 3),
        truncated_auc_95=auc_bootstrap(truncated, labels),
    )


def _best_reach_summary(statements):
    """Best failed reach over the 16 draws of each uncertified statement; no-reach statements are dropped."""
    values = sorted(x for x in (best_failed_reach(s) for s in statements if not s['hits'])
                    if x is not None)
    return dict(n=len(values),
                quantiles={str(q): round(_quantile(values, q), 3) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
                share_at_most_0_5=round(sum(1 for x in values if x <= 0.5) / len(values), 4) if values else None)


def _median(values):
    values = sorted(values)
    if not values:
        return float('nan')
    middle = len(values) // 2
    return values[middle] if len(values) % 2 else 0.5 * (values[middle - 1] + values[middle])


def failed_reaches(statement):
    return [d['reach'] for d in statement['draws']
            if d['status'] == 'failed' and d['reach'] is not None]


def best_failed_reach(statement, k=None):
    """Best reach among the first k failed draws with a known position (all of them by default)."""
    reaches = failed_reaches(statement)
    if k is not None:
        reaches = reaches[:k]
    return max(reaches) if reaches else None


def best_reach_in_window(statement, k):
    """Best reach among the first k checks, for the elapsed-budget cells."""
    reaches = [d['reach'] for d in statement['draws'][:k]
               if d['status'] == 'failed' and d['reach'] is not None]
    return max(reaches) if reaches else None


def control(false_statements, guard_statements):
    """Does reach order the false arm's failures above the audited-true arm's? No is expected."""
    out = {}
    for k in CONTROL_K:
        a = [x for x in (best_failed_reach(s, k) for s in false_statements) if x is not None]
        b = [x for x in (best_failed_reach(s, k) for s in guard_statements) if x is not None]
        cell = dict(false_n=len(a), guard_n=len(b),
                    false_median=round(_median(a), 3), guard_median=round(_median(b), 3))
        if a and b:
            cell['auc_false_above_guard'] = round(auc(a + b, [True] * len(a) + [False] * len(b)), 3)
            cell['auc_95'] = auc_bootstrap(a + b, [True] * len(a) + [False] * len(b))
        out[str(k)] = cell
    out['truncated_share'] = {
        'false': round(sum(1 for s in false_statements for d in s['draws']
                           if d['status'] == 'truncated') / (N_STATEMENTS * N_DRAWS), 4),
        'guard': round(sum(1 for s in guard_statements for d in s['draws']
                           if d['status'] == 'truncated') / (N_STATEMENTS * GUARD_DRAWS), 4),
    }
    out['guard_reach'] = reach_summary(guard_statements)
    return out


def stopping(statements):
    """Does reach after k unresolved draws predict eventual refutation? Descriptive only."""
    out = {}
    for k in STOP_K:
        scores, labels, excluded = [], [], 0
        for s in statements:
            if any(d['status'] == 'verified' for d in s['draws'][:k]):
                continue
            reach = best_reach_in_window(s, k)
            if reach is None:
                excluded += 1
                continue
            scores.append(reach)
            labels.append(any(d['status'] == 'verified' for d in s['draws'][k:]))
        cell = dict(unresolved=len(scores) + excluded, analysed=len(scores), excluded_no_reach=excluded,
                    eventual_events=sum(labels))
        if 0 < sum(labels) < len(labels):
            cell['auc'] = round(auc(scores, labels), 3)
            cell['auc_95'] = auc_bootstrap(scores, labels)
        else:
            cell['auc'] = None
        out[str(k)] = cell
    return out


def analyse(statements, guard_statements):
    return dict(
        population=dict(statements=len(statements), draws=sum(len(s['draws']) for s in statements),
                        hits=sum(s['hits'] for s in statements),
                        refuted=sum(1 for s in statements if s['hits'])),
        reach=reach_summary(statements),
        best_reach=_best_reach_summary(statements),
        concentration=concentration(statements),
        relation=relation(statements),
        covariates=covariates(statements),
        stopping=stopping(statements),
        control=control(statements, guard_statements),
    )


# ------------------------------------------------------------------ phases


def input_manifest():
    manifest = dict(
        bank=sha_file(BANK), labels=sha_file(LABELS), refutations=sha_file(REFUTATIONS),
        gen={}, verify={}, guard_gen={}, guard_verify={},
    )
    for path in sorted(glob.glob(str(GEN / '*' / '*.jsonl'))):
        manifest['gen'][os.path.relpath(path, str(GEN))] = sha_file(path)
    for path in sorted(glob.glob(str(VERIFY / '*' / '*.jsonl'))):
        manifest['verify'][os.path.relpath(path, str(VERIFY))] = sha_file(path)
    for path in sorted(glob.glob(str(GUARD_GEN / '*' / '*.jsonl'))):
        manifest['guard_gen'][os.path.relpath(path, str(GUARD_GEN))] = sha_file(path)
    for path in sorted(glob.glob(str(GUARD_VERIFY / '*' / '*.jsonl'))):
        manifest['guard_verify'][os.path.relpath(path, str(GUARD_VERIFY))] = sha_file(path)
    if len(manifest['gen']) != N_STATEMENTS or len(manifest['verify']) != N_STATEMENTS:
        raise SystemExit('expected %d gen and verify files, found %d and %d'
                         % (N_STATEMENTS, len(manifest['gen']), len(manifest['verify'])))
    if len(manifest['guard_gen']) != N_STATEMENTS or len(manifest['guard_verify']) != N_STATEMENTS:
        raise SystemExit('expected %d guard files, found %d and %d'
                         % (N_STATEMENTS, len(manifest['guard_gen']), len(manifest['guard_verify'])))
    return manifest


def freeze(args):
    doc = dict(
        experiment=372, created=_now(),
        module=sha_file(__file__), plan=sha_file(PLAN),
        inputs=dict(bank=sha_file(BANK), guard_bank=sha_file(GUARD_BANK),
                    labels=sha_file(LABELS), refutations=sha_file(REFUTATIONS),
                    gen=hashlib.sha256(json.dumps(input_manifest()['gen'], sort_keys=True).encode()).hexdigest(),
                    verify=hashlib.sha256(json.dumps(input_manifest()['verify'], sort_keys=True).encode()).hexdigest(),
                    guard_gen=hashlib.sha256(json.dumps(input_manifest()['guard_gen'], sort_keys=True).encode()).hexdigest(),
                    guard_verify=hashlib.sha256(json.dumps(input_manifest()['guard_verify'], sort_keys=True).encode()).hexdigest(),
                    gen_files=N_STATEMENTS, verify_files=N_STATEMENTS, guard_files=N_STATEMENTS),
        population=dict(statements=N_STATEMENTS, draws=N_STATEMENTS * N_DRAWS,
                        verified_draws=N_HITS, refuted_statements=N_REFUTED),
    )
    write_json(args.out, doc)
    print('froze %s' % args.out)


def check_freeze(path):
    frozen = read_json(path)
    if frozen.get('module') != sha_file(__file__):
        raise SystemExit('the module changed since the freeze; re-freeze before the read')
    if frozen.get('plan') != sha_file(PLAN):
        raise SystemExit('the plan changed since the freeze; re-freeze before the read')
    manifest = input_manifest()
    inputs = frozen['inputs']
    if inputs['bank'] != sha_file(BANK) or inputs['guard_bank'] != sha_file(GUARD_BANK) \
            or inputs['labels'] != sha_file(LABELS) or inputs['refutations'] != sha_file(REFUTATIONS):
        raise SystemExit('a frozen JSON input changed; the read refuses to run')
    for kind, current in (('gen', manifest['gen']), ('verify', manifest['verify']),
                          ('guard_gen', manifest['guard_gen']), ('guard_verify', manifest['guard_verify'])):
        digest = hashlib.sha256(json.dumps(current, sort_keys=True).encode()).hexdigest()
        if inputs[kind] != digest:
            raise SystemExit('the %s rows changed since the freeze; the read refuses to run' % kind)
    return frozen


def analyse_phase(args):
    frozen = check_freeze(args.freeze)
    statements = load_statements()
    guard = load_guard()
    doc = dict(analysis='372-refutation-reach', issue=553, created=_now(),
               freeze=sha_file(args.freeze), inputs=frozen['inputs'], module=frozen['module'])
    doc.update(analyse(statements, guard))
    write_json(args.out, doc)
    print('wrote %s' % args.out)


def _now():
    import datetime
    return datetime.datetime.now().astimezone().strftime('%Y-%m-%dT%H:%M:%S%z')


def self_test():
    assert auc([1, 0], [True, False]) == 1.0
    assert auc([0, 1], [True, False]) == 0.0
    assert auc([1, 1], [True, False]) == 0.5
    assert abs(fisher_exact(8, 17, 2, 29) - 0.01724) < 1e-4
    assert abs(fisher_exact(1, 1, 1, 1) - 1.0) < 1e-9
    lo, hi = wilson(5, 53)
    assert lo < 5 / 53 < hi
    assert _quantile([0.0, 0.5, 1.0], 0.5) == 0.5
    assert _median([1, 2, 3, 4]) == 2.5
    # reach fraction: an error on the statement line is 0, on the last proof line it is 1
    statement = HEADER + 'theorem t : True := by'
    proof = 'theorem t : True := by\n  trivial\n  trivial\n  trivial'
    gen = dict(finish_reason='stop', text='```lean4\n' + proof + '\n```\n')
    ver = dict(kind='lean_error', messages='Candidate.lean:8:2: error: unsolved goals')
    assert reach_of(gen, ver, statement) == (0.0, 'failed')
    ver = dict(kind='lean_error', messages='Candidate.lean:11:2: error: unsolved goals')
    assert abs(reach_of(gen, ver, statement)[0] - 2 / 3) < 1e-9
    ver = dict(kind='lean_error', messages='Candidate.lean:10:2: error: unsolved goals')
    assert abs(reach_of(gen, ver, statement)[0] - 1 / 3) < 1e-9
    assert reach_of(dict(finish_reason='length', text=''), dict(kind='lean_error', messages=''), statement) \
        == (None, 'truncated')
    assert reach_of(gen, dict(kind='lean_error', messages=''), statement) == (None, 'no_error_line')
    assert code_length(HEADER + '/-- doc -/\ntheorem t : True := by -- x\n  trivial\n') == len(': True')
    # a multi-line doc comment collapses, so the raw line count is not the assembled prefix
    dotted = HEADER + '/-- one\ntwo -/\ntheorem t : True := by'
    assert assembled_prefix(dotted).count('\n') + 1 == 9
    assert dotted.count('\n') + 1 == 10
    # a message tail at the cap is unavailable even when it carries a later error header
    cut = dict(kind='lean_error', messages='Candidate.lean:20:2: error: x' + ' ' * MESSAGE_CAP)
    assert reach_of(gen, cut, statement) == (None, 'message_cut')
    stmt = dict(draws=[dict(status='verified', reach=1.0), dict(status='failed', reach=0.4),
                       dict(status='failed', reach=0.8), dict(status='truncated', reach=None)])
    assert best_failed_reach(stmt) == 0.8
    assert best_failed_reach(stmt, 1) == 0.4
    assert best_reach_in_window(stmt, 4) == 0.8
    assert best_reach_in_window(stmt, 1) is None
    print('refutation_reach self-test ok')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='phase', required=True)
    f = sub.add_parser('freeze')
    f.add_argument('--out', required=True, type=Path)
    a = sub.add_parser('analyse')
    a.add_argument('--freeze', required=True, type=Path)
    a.add_argument('--out', required=True, type=Path)
    sub.add_parser('self-test')
    args = parser.parse_args(argv)
    if args.phase == 'freeze':
        freeze(args)
    elif args.phase == 'analyse':
        analyse_phase(args)
    else:
        self_test()


if __name__ == '__main__':
    main()
