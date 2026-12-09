#!/usr/bin/env python3
"""345: where does proof-text agreement live - tactic choice or statement echo?

Descriptive mechanism ablation of 340's text5 on the saved sealed
miniF2F-test banks. Same population and hash checks as
leansignal.analysis.attempt_shape (finish_reason stop, restorable code,
mixed theorems only); features are label-free and computed from the
completed 16-sample pool, statement excluded:

  text5     mean Jaccard of the attempt proof body's 5-word shingles with
      each sibling's (340 instrument, internal reference)
  tac5      the same mean Jaccard on the tactic-keyword-only token stream
      (fixed list in experiments/345-mechanism/PLAN.md)
  nostmt5   the same mean Jaccard with every token that appears in the
      theorem statement (header before := by) deleted from the body
  support   mean fraction of siblings stating each of the attempt's lemmas
      (340 control, from attempt_consensus.theorem_features)
  body      proof-body token count (negative-length control, 340)

Read per feature per bank: keep-the-best policy (solved theorems vs the
theorem's own pass rate, theorem-clustered bootstrap) and within-theorem
pair AUROC. Coverage: fraction of loaded attempts whose tactic-only
stream yields a non-empty shingle set.

No head is selected from this read; the frozen 340 candidate stays text5.
No GPU, Lean, API, generation or model call; reads only the sealed banks'
saved generations and verifier verdicts.

Commands:
  analyse --freeze F --out O
  freeze --out F
  self-test

Requires Python 3.9+ and numpy.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from leansignal.analysis.attempt_consensus import shingles, theorem_features
from leansignal.analysis.attempt_shape import BANKS, auroc, bank_digests, boot_mean, interval, policy, sha_file
from leansignal.analysis.lemma_extract import theorem_header_end
from leansignal.harness.rollouts import full_code, read_jsonl

SPLIT = 'test'
SEED = 345
FEATURES = ('text5', 'tac5', 'nostmt5', 'support', 'body')
TACTIC_TOKENS = frozenset(
    'aesop apply by_cases case cases change choose classical constructor '
    'contrapose conv decide done exact ext field_simp funext have '
    'induction intro linarith nlinarith norm_num obtain omega positivity '
    'refine rcases rfl ring rintro show simp simp_all simpa skip split '
    'split_ifs solve subst symm tauto trivial try unfold use'.split())
DEFINITION = ('descriptive mechanism ablation of text5 on the 340 population: '
              'tac5 = mean jaccard of whole-body 5-word shingles computed on the '
              'tactic-keyword-only token stream; nostmt5 = the same with statement '
              'header tokens deleted from the body; policy = keep the attempt with '
              'the highest score, the random reference is the theorem\'s own pass '
              'rate; auroc = within-theorem pass-vs-fail pair AUROC, ties 1/2. '
              'No head is selected from this read.')
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '345-mechanism' / 'PLAN.md'


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _shingle_set(toks, n=5):
    if len(toks) < n:
        return frozenset()
    return frozenset(' '.join(toks[i:i + n]) for i in range(len(toks) - n + 1))


def tactic_shingles(code, n=5):
    """n-word shingles of the tactic-keyword-only stream of the proof body."""
    end = theorem_header_end(code)
    body = code[end:] if end is not None else code
    toks = [t for t in body.split() if t in TACTIC_TOKENS]
    return _shingle_set(toks, n)


def nostmt_shingles(code, n=5):
    """n-word shingles of the proof body with statement-header tokens deleted."""
    end = theorem_header_end(code)
    if end is None:
        toks = code.split()
    else:
        stmt = set(code[:end].split())
        toks = [t for t in code[end:].split() if t not in stmt]
    return _shingle_set(toks, n)


def _jaccard(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _mean_agreement(shingle_map):
    """Mean jaccard of each sample's shingle set with its siblings'."""
    samples = sorted(shingle_map)
    n = len(samples)
    out = {}
    for s in samples:
        peers = [t for t in samples if t != s]
        out[s] = sum(_jaccard(shingle_map[s], shingle_map[t]) for t in peers) / (n - 1) if peers else 0.0
    return out


def load_bank(bank):
    """{theorem: [row, ...]} for mixed theorems, 340 population, with the 345 features."""
    run = Path(BANKS[bank])
    bank_json = json.loads((run / 'bank.json').read_text())['theorems']
    names = {t['name']: t for t in bank_json}
    verdict = {}
    for p in sorted((run / 'verify' / SPLIT).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    from leansignal.analysis.attempt_shape import body_tokens
    table, bad, loaded = {}, 0, 0
    tac_cov_num = tac_cov_den = 0
    for gen_path in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        name = gen_path.stem
        if names[name]['split'] != SPLIT:
            raise SystemExit('refusing a non-sealed theorem: ' + name)
        attempts, passed = {}, {}
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            v = verdict.get((name, s))
            if v is None:
                raise SystemExit('no verifier row for %s/%s' % (name, s))
            if g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(names[name]['lean4_code'], g['text'])
            if code is None:
                continue
            if v.get('code_sha256') != sha_text(code):
                bad += 1
                continue
            attempts[s] = dict(code=code, output_tokens=int(g['output_tokens']))
            passed[s] = v.get('passed') is True
            loaded += 1
        if bad:
            raise SystemExit('%d attempts of %s do not hash to the verifier row' % (bad, name))
        if len(attempts) < 2:
            continue
        feats, _ = theorem_features(attempts)
        samples = sorted(attempts)
        tac = {s: tactic_shingles(attempts[s]['code']) for s in samples}
        tac_cov_num += sum(1 for s in samples if tac[s])
        tac_cov_den += len(samples)
        extra = {
            'tac5': _mean_agreement(tac),
            'nostmt5': _mean_agreement({s: nostmt_shingles(attempts[s]['code']) for s in samples}),
        }
        rows = [dict(feats[s], passed=passed[s], body=body_tokens(attempts[s]['code']),
                     empty=not feats[s].get('n_lemmas', 0), sample=s,
                     tac5=extra['tac5'][s], nostmt5=extra['nostmt5'][s])
                for s in samples]
        if 0 < sum(r['passed'] for r in rows) < len(rows):
            table[name] = rows
    coverage = float(tac_cov_num / tac_cov_den) if tac_cov_den else 0.0
    return table, dict(loaded_attempts=loaded, mixed_theorems=len(table), tactic_coverage=coverage)


def analyse(args):
    banks = args.banks.split(',')
    check_freeze(args.freeze, banks)
    out = {}
    for bank in banks:
        table, count = load_bank(bank)
        feats = {}
        for key in FEATURES:
            diffs, solved, expected = policy(table, key)
            reps = boot_mean(diffs, seed=SEED)
            feats[key] = dict(
                policy=dict(point=float(np.mean([d[0] for d in diffs.values()])),
                            ci95=list(interval(reps, 95)),
                            solved=solved, expected=round(expected, 3), mixed=len(table)),
                auroc=auroc(table, key, seed=SEED))
        out[bank] = dict(count=count, features=feats)
    result = dict(definition=DEFINITION, split=SPLIT, banks=out)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def freeze(args):
    banks = args.banks.split(',')
    doc = dict(module='leansignal/analysis/attempt_mechanism.py', module_sha=sha_file(__file__),
               plan='experiments/345-mechanism/PLAN.md', plan_sha=sha_file(PLAN),
               split=SPLIT, banks=bank_digests(banks),
               rule=dict(features=list(FEATURES), policy='text5', select_no_head=True))
    Path(args.out).write_text(json.dumps(doc, indent=2) + '\n')
    print(json.dumps(doc, indent=2))
    return 0


def check_freeze(path, banks):
    doc = json.loads(Path(path).read_text())
    if doc['module_sha'] != sha_file(__file__):
        raise SystemExit('freeze mismatch: module changed')
    if doc['plan_sha'] != sha_file(PLAN):
        raise SystemExit('freeze mismatch: plan changed')
    if sorted(doc['banks']) != sorted(banks):
        raise SystemExit('freeze mismatch: bank set')
    if doc['banks'] != bank_digests(banks):
        raise SystemExit('freeze mismatch: sealed inputs changed')


def self_test():
    code = 'theorem t (a b : Nat) : a + b = b + a := by\n  intro a b\n  rw Nat.add_comm\n  exact rfl whatever\n'
    ts = tactic_shingles(code)
    assert ts == frozenset(), ts  # only 4 tactic tokens: intro rw exact rfl
    assert not any('Nat.add_comm' in s for s in ts), ts
    code2 = 'theorem t (a b : Nat) : a + b = b + a := by\n  intro a\n  simp only [Nat.add_comm]\n  rw add_comm\n  exact rfl\n'
    ns = nostmt_shingles(code2)
    assert not any(tok in ('(a', 'b', 'Nat', ')') for s in ns for tok in s.split()), ns
    assert any('add_comm' in s for s in ns), ns  # proof-body content survives
    a = _mean_agreement({'0': frozenset({'a b', 'b c'}), '1': frozenset({'a b', 'x y'})})
    assert abs(a['0'] - 1 / 3) < 1e-9 and abs(a['1'] - 1 / 3) < 1e-9, a
    print('attempt_mechanism self-test passed')


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('analyse')
    q.add_argument('--banks', default=','.join(BANKS))
    q.add_argument('--freeze', required=True)
    q.add_argument('--out', required=True)
    q = sub.add_parser('freeze')
    q.add_argument('--banks', default=','.join(BANKS))
    q.add_argument('--out', required=True)
    sub.add_parser('self-test')
    args = p.parse_args()
    if args.cmd == 'analyse':
        return analyse(args)
    if args.cmd == 'freeze':
        return freeze(args)
    self_test()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
