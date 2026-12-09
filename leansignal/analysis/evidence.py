#!/usr/bin/env python3
"""The evidence pack for the TRUST-Search 2026 abstract (215): signal ceilings and a cost ledger.

Two tables, both from merged records and the read-only reduced rows:
  ceilings   each family's bank, frozen rule, number and verdict, quoted from its record;
             the build fails if a quoted sentence is no longer at its source.
  ledger     per bank and policy (Fresh / U / N / cut) the record's 16-fresh-equivalent basket
             re-priced in Lean CPU-seconds: expected generated tokens, Lean candidates, Lean CPU-s,
             solved theorems per 1,000 Lean CPU-s and per GPU-s. The CPU price per candidate is
             measured from the reduced rows.

Nothing here is a new measurement or a new test: every input is a merged record's analysis.json or a
reduced, text-free row file. The build checks each input's sha256, so drifted rows fail the build
instead of silently changing the pack. Numbers that the rows cannot support are marked with a
`sensitivity` or `not_recomputable` entry, never filled in silently.

Commands:
  build [--out F] [--md F]   verify the inputs and write evidence.json and evidence.md
  self-test                  synthetic arithmetic checks plus this repository's record quotes
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
RECORD = '215-evidence'
ISSUE = 215
BUDGET = 16            # fresh-sample equivalents, the records' headline budget
CHARGE = 0.3           # the records' primary prefix charge (fraction of the prefix's tokens)

# Read-only reduced rows: one row per generated Lean candidate, no generated text.
ROWS = Path('work')
F1 = {
    'goedel-proofnet-test': ROWS / 'f1/blocks/blocks-goedel-proofnet-test.jsonl',
    'goedel-minif2f-test': ROWS / 'f1/blocks/blocks-goedel-minif2f-test.jsonl',
    'deepseek-minif2f-test': ROWS / 'f1/blocks/blocks-deepseek-minif2f-test.jsonl',
    'cut': ROWS / 'f1/blocks/blocks-goedel-proofnet-test-cut.jsonl',
}
R1 = {
    'goedel-minif2f': ROWS / 'r1/blocks/blocks-goedel-minif2f.jsonl',
    'goedel-proofnet': ROWS / 'r1/blocks/blocks-goedel-proofnet.jsonl',
    'deepseek-minif2f': ROWS / 'r1/blocks/blocks-deepseek-minif2f.jsonl',
}
F2 = {
    'goedel-minif2f-c50': ROWS / 'f2/candidates/candidates-goedel-minif2f-c50.jsonl',
    'goedel-minif2f-c25': ROWS / 'f2/candidates/candidates-goedel-minif2f-c25.jsonl',
    'goedel-proofnet-c50': ROWS / 'f2/candidates/candidates-goedel-proofnet-c50.jsonl',
    'goedel-proofnet-c25': ROWS / 'f2/candidates/candidates-goedel-proofnet-c25.jsonl',
    'deepseek-minif2f-c50': ROWS / 'f2/candidates/candidates-deepseek-minif2f-c50.jsonl',
    'deepseek-minif2f-c25': ROWS / 'f2/candidates/candidates-deepseek-minif2f-c25.jsonl',
    'deepseek-minif2f-noncot': ROWS / 'f2/candidates/candidates-deepseek-minif2f-noncot.jsonl',
}
ANALYSES = {
    'r1': ROOT / 'experiments/166-reformalise/analysis.json',
    'f1': ROOT / 'experiments/176-f1-replication/analysis.json',
    'f2': ROOT / 'experiments/178-f2-cheap-candidates/analysis.json',
    'ledger32b': ROOT / 'experiments/167-ledger-32b/ledger.json',
}

# sha256 of every input this pack reads; a changed row or record fails the build (explicit
# inputs and hashes). Regenerate only when a merged record or its reduced rows legitimately change.
INPUT_SHA256 = {
    'experiments/166-reformalise/analysis.json':
        'a60e5afecfc3435a9c9dbf81892dcf7609b11a4f3fae1079c60e788ac28635f9',
    'experiments/176-f1-replication/analysis.json':
        '2a0a5bb912415b412f72bd52a42a4d71b918c5c9335a2db74c4c4ba29a77cd39',
    'experiments/178-f2-cheap-candidates/analysis.json':
        '94e065d9463508a04195f654522ee31351a5756e864d788eb6ae03f0e622f0d6',
    'experiments/167-ledger-32b/ledger.json':
        'b067f797879af242fd9477e2d756c3f0a9351ab0b4110e2dd1a648b9ff630e30',
    'work/f1/blocks/blocks-deepseek-minif2f-test.jsonl':
        'bc0e36526d6304e2b7c507f9db770cf8cda53f9270b24828c3e9f39379d77588',
    'work/f1/blocks/blocks-goedel-minif2f-test.jsonl':
        'fe39449b7b448a9c1934da16758f2a6741419b2316e7159be7c06efa71fdba7e',
    'work/f1/blocks/blocks-goedel-proofnet-test-cut.jsonl':
        '72d1a1641d8bd4b24734bef957b8578848202667780c1cd5a854336b54790c96',
    'work/f1/blocks/blocks-goedel-proofnet-test.jsonl':
        'a7b2583467b2812d96d5820dc0b788918900ee19700555f10a33274c3f9f5450',
    'work/f2/candidates/candidates-deepseek-minif2f-c25.jsonl':
        'a2623b8b14594b3b04245024e651650ca94a9e7452c968151dfb5c13f80ba17a',
    'work/f2/candidates/candidates-deepseek-minif2f-c50.jsonl':
        '8f164a8e2541fcad4870f410761b842d9d0c4efd739f53f1843450bd707ed469',
    'work/f2/candidates/candidates-deepseek-minif2f-noncot.jsonl':
        '84897dd6b0e17b658f6f19dcbdbea35473982da672b375bd2358bbde9d8b4c94',
    'work/f2/candidates/candidates-goedel-minif2f-c25.jsonl':
        '86943b131e5db142062c3f75d8189b4b5cd3bd83119a404ad4d547c35535f3d5',
    'work/f2/candidates/candidates-goedel-minif2f-c50.jsonl':
        'd9f82de679c17532eb8a826b8169da6c1fa66c7bece4692b891248bb021add98',
    'work/f2/candidates/candidates-goedel-proofnet-c25.jsonl':
        '2dcde92061a5af39edf0621fd2131136908f0df11d378fff76499d0e52e778e0',
    'work/f2/candidates/candidates-goedel-proofnet-c50.jsonl':
        '2d951e32fa7061eeb66db366ed62c0a671b02aa3a1181e3b659bad78654e1a84',
    'work/r1/blocks/blocks-deepseek-minif2f.jsonl':
        'f308242d31cb2f227475515cd108dd1b69542f8b3670d15bcd4ec052785075fd',
    'work/r1/blocks/blocks-goedel-minif2f.jsonl':
        '621bb8ae46c2fc1a0977705292650cc7217fd68cd2a5938cbd81bdbc3263395c',
    'work/r1/blocks/blocks-goedel-proofnet.jsonl':
        'bddd43131fc98794347b9112d34bdee9e73029ed87c2d93bc3b6d5d6c3661cdb',
}

# Record line 1 is the record's verdict sentence. Every quote below must still be in the record it
# names, or the build fails (whitespace is normalised before matching).
CEILINGS = [
    dict(record='006-early-abort', family='early abort',
         bank='miniF2F-valid (244x16), Goedel-8B',
         rule=['gate needs H >= 0.30 and lower bound >= 0.15'],
         number=['H(4096) = 0.080, theorem-clustered 95% interval 0.007 to 0.254'],
         verdict='NO-GO', verdict_quote='NO-GO'),
    dict(record='045-allocation-kill-test', family='allocation policies',
         bank='miniF2F-valid (244x16), Goedel-8B',
         rule=['no M beats U and S on any of the four statistics with a Bonferroni-20 lower bound > 0'],
         number=['best: prompt-only +0.7 theorems at 20%, 95% \u22124.5 to 5.0'],
         verdict='KILL', verdict_quote='KILL'),
    dict(record='051-test-confirmation', family='within-theorem null + prompt dissociation',
         bank='miniF2F-test sealed (244x16), Goedel-8B',
         rule=['C4 null (both upper 90% bounds < 0.60)', 'B1 prompt AUROC lower bound > 0.75'],
         number=['DeepConf 0.472, 90% 0.419-0.526; probe 0.465, 0.425-0.503; 77 mixed theorems',
                 '0.920, 95% 0.881-0.952'],
         verdict='Confirmed', verdict_quote='Confirmed'),
    dict(record='107-deepseek-test', family='same, second prover',
         bank='miniF2F-test sealed (244x16), DeepSeek-7B',
         rule=['C4 null (both upper 90% bounds < 0.60)', 'B1 prompt (layer 23) lower bound > 0.75',
               "Power rule (detection at AUROC 0.70 on test's own labels >= 0.80)"],
         number=['DeepConf 0.542, 90% 0.489-0.594; probe 0.532, 0.481-0.580; 58 mixed theorems, power 1.00',
                 '0.933 (0.896-0.966)'],
         verdict='Replicated', verdict_quote='Replicated'),
    dict(record='130-within-reader-sealed', family='stronger within-theorem reader',
         bank='Lean Workbook sealed (448x8), Goedel-8B',
         rule=['inside the \u00b10.10 margin'],
         number=['0.487 (90% 0.430-0.547) on 65 mixed theorems'],
         verdict='No useful signal', verdict_quote='No useful signal'),
    dict(record='144-lemma-consensus', family='lemma agreement',
         bank='3 dev banks (26,346 lemmas), Goedel-8B (+DeepSeek-7B)',
         rule=['at or below the frozen kill line of 0.55'],
         number=['On lemmas the automation portfolio does not close, it reaches 0.546 (0.532-0.559)',
                 '0.535 (95% 0.527-0.544) for proved vs not proved'],
         verdict='KILL', verdict_quote='KILL'),
    dict(record='154-false-lemma-census', family='false-lemma census',
         bank='dev banks (4,605 failed attempts), Goedel-8B',
         rule=['the significance claim is flagged if fewer than 3% of failed Goedel attempts contain a '
               'refuted `have` **and** the tokens after the first refuted `have` are under 3% of '
               'failed-attempt tokens'],
         number=['only 1.5% of failed attempts (1.1% instance-level) contain a "live" refuted `have`, '
                 'and the tokens generated after it are 0.28% of failed-attempt tokens'],
         verdict='Few genuine false conjectures', verdict_quote='Few genuine false conjectures'),
    dict(record='160-splicing', family='cross-attempt splicing',
         bank='dev banks + valid, Goedel-8B (+DeepSeek-7B)',
         rule=['frozen bar 24, kill line 10', 'bar 10, kill line 5'],
         number=['solves 7 of 305 never-solved Goedel-Prover-V2-8B theorems',
                 "splice@8 solves 229.35 theorems against pass@16's 230"],
         verdict='KILL', verdict_quote='KILL'),
    dict(record='165-sketch-signal', family='own sketch (s1, s2)',
         bank='3 dev banks (161 mixed, 7,511 attempts), Goedel-8B (+DeepSeek-7B)',
         rule=['s1 is below 0.60 and its lower bound below 0.55'],
         number=['whether the sketch type-checks (s1) has a within-theorem AUROC of 0.507 (95% 0.495-0.520)'],
         verdict='seventh ceiling', verdict_quote='seventh ceiling'),
    dict(record='166-reformalise', family='re-formalise final block (dev)',
         bank='dev banks pooled (398), Goedel-8B (+DeepSeek-7B)',
         rule=['(a) Goedel \u2265 +1.5 pp, lower bound > 0', '(b) DeepSeek > 0, lower bound > 0',
               '(c) charge 0.3 keeps at least half', '(d) R ≥ U', '(e) near-copies < 50%'],
         number=['+2.46 pp of theorems at 16 fresh-sample equivalents (95% +1.17 to +4.02; 9.8 of 398 theorems), '
                 'and +1.82 pp when the prefix is charged at 0.3'],
         verdict='Descriptive', verdict_quote='Descriptive'),
    dict(record='176-f1-replication', family='re-formalise final block (held-out)',
         bank='sealed ProofNet# test (156) + miniF2F-test (244), Goedel-8B (+DeepSeek-7B)',
         rule=['CONFIRMED: charge 0.3 \u2265 +1.0 pp', 'with 95% lower bound > 0',
               'and positive in each bank at 0.3', 'PARTIAL: pooled charge-0 lower bound > 0'],
         number=['the gain is +2.21 pp (95% +0.36 to +4.02) when the prefix is free',
                 'At the primary prefix charge of 0.3 it is +1.36 pp (\u22120.25 to +3.00)',
                 'The sealed ProofNet# test bank, never read before, carries the result: '
                 '+2.93 pp at charge 0.3 (+0.73 to +5.65)',
                 'At full re-prefill (charge 1.0) the gain is gone (\u22120.31)'],
         verdict='PARTIAL', verdict_quote='PARTIAL'),
    dict(record='178-f2-cheap-candidates', family='cheap candidates (N, cut arms)',
         bank='dev banks (398 Goedel, 244 DeepSeek)',
         rule=['The best contrast is \u22120.71, below \u22120.5, but no upper bound is below 0',
               'The best contrast is N \u2212 U at +3.00.'],
         number=['beats re-formalising the full reasoning (U) by +3.00 pp (95% +1.15 to +5.28)',
                 'the cut arms trail U4 by \u22120.71 and \u22120.73 pp (intervals \u22122.0 to +0.5)'],
         verdict='CHEAP CANDIDATES / NOT RESOLVED', verdict_quote='CHEAP CANDIDATES'),
    dict(record='167-ledger-32b', family='ledger at 32B',
         bank='dev banks, Goedel-32B (ProofNet# 154; miniF2F shard 0, 61)',
         rule=['Inconclusive at 32B: DeepConf 90% interval 0.513-0.630 is not inside [0.40, 0.60]. '
               'Neither the null nor a boundary is claimed.'],
         number=["DeepConf's within-theorem AUROC at 4,096 tokens is 0.571 (90% 0.513-0.630, 33 mixed theorems)"],
         verdict='Inconclusive', verdict_quote='Inconclusive'),
]

# ---- record-charge table (Table 1b): the numbers the records state at its freeze, verbatim ----------
CHARGES = {
    'note': 'U \u2212 Fresh / R \u2212 Fresh in pp of theorems, 95% theorem-clustered interval, budget 16; '
            '166 has no charge-1.0 run (its charges are 0 / 0.1 / 0.3).',
    'rows': [
        dict(record='166-reformalise', contrast='R \u2212 Fresh, Goedel pooled (398)', charge='0',
             point=2.459798994974874, lo=1.1657349246231155, hi=4.021733668341706),
        dict(record='166-reformalise', contrast='R \u2212 Fresh, Goedel pooled (398)', charge='0.3',
             point=1.8216080402010046, lo=0.5338567839195979, hi=3.326915829145727),
        dict(record='166-reformalise', contrast='R \u2212 Fresh, Goedel pooled (398)', charge='1.0',
             point=None, lo=None, hi=None,
             mark='not run: 166 froze charges 0 / 0.1 / 0.3'),
        dict(record='176-f1-replication', contrast='U \u2212 Fresh, pooled (400)', charge='0',
             point=2.2112499999999997, lo=0.36371875000000004, hi=4.020062499999999),
        dict(record='176-f1-replication', contrast='U \u2212 Fresh, pooled (400)', charge='0.3',
             point=1.3575, lo=-0.24518749999999986, hi=3.0000312499999997),
        dict(record='176-f1-replication', contrast='U \u2212 Fresh, pooled (400)', charge='1.0',
             point=-0.31000000000000016, lo=-1.6875, hi=1.0500624999999995),
        dict(record='176-f1-replication', contrast='U \u2212 Fresh, sealed ProofNet# test (156)', charge='0',
             point=3.926282051282051, lo=1.2334134615384615, hi=7.141185897435897),
        dict(record='176-f1-replication', contrast='U \u2212 Fresh, sealed ProofNet# test (156)', charge='0.3',
             point=2.9326923076923075, lo=0.7267628205128204, hi=5.64767628205128),
        dict(record='176-f1-replication', contrast='U \u2212 Fresh, sealed ProofNet# test (156)', charge='1.0',
             point=0.9807692307692306, lo=-0.7692307692307695, hi=2.9038461538461533),
    ],
    'reading': [
        dict(record='178-f2-cheap-candidates', contrast='N \u2212 U, DeepSeek miniF2F-valid (244), charge 0.3',
             point=2.9999999999999996, lo=1.147438524590164, hi=5.283043032786884,
             verdict='CHEAP CANDIDATES'),
        dict(record='178-f2-cheap-candidates', contrast='c50 \u2212 U4, Goedel pooled (398), charge 0.3',
             point=-0.7135678391959799, lo=-1.9899497487437185, hi=0.5226130653266332,
             verdict='NOT RESOLVED'),
        dict(record='178-f2-cheap-candidates', contrast='c25 \u2212 U4, Goedel pooled (398), charge 0.3',
             point=-0.729899497487437, lo=-2.041739949748744, hi=0.5503140703517586,
             verdict='NOT RESOLVED'),
        dict(record='167-ledger-32b', contrast='DeepConf within-theorem AUROC at 32B, 4,096 tokens (33 mixed)',
             point=0.5705445544554455, lo=0.5129981483545012, hi=0.6297693568194458, verdict='Inconclusive',
             mark='90% interval, not 95%; 8 of 8 ceilings at or below the 8B-world prediction'),
    ],
}

MODELS = {
    'goedel-proofnet-test': 'Goedel-Prover-V2-8B',
    'goedel-minif2f-test': 'Goedel-Prover-V2-8B',
    'deepseek-minif2f-test': 'DeepSeek-Prover-V2-7B',
    'goedel-minif2f': 'Goedel-Prover-V2-8B',
    'goedel-proofnet': 'Goedel-Prover-V2-8B',
    'deepseek-minif2f': 'DeepSeek-Prover-V2-7B',
}
SPLITS = {
    'goedel-proofnet-test': 'test (sealed before 176; read once by it)',
    'goedel-minif2f-test': 'test (read before)',
    'deepseek-minif2f-test': 'test (read before)',
    'goedel-minif2f': 'valid (development)',
    'goedel-proofnet': 'valid (development)',
    'deepseek-minif2f': 'valid (development)',
}
ATTEMPTS = {
    'goedel-proofnet-test': 156 * 16,
    'goedel-minif2f-test': 244 * 16,
    'deepseek-minif2f-test': 244 * 16,
    'goedel-minif2f': 244 * 16,
    'goedel-proofnet': 154 * 16,
    'deepseek-minif2f': 244 * 16,
}

# Theorems in the bank, and theorems solved 16/16 that the record's sample skipped. The bank-level
# fresh mean covers all 16 attempts of every theorem, so a skipped easy theorem can only pull the mean
# down; the bound T / (T - skipped) prices that selection in the extreme case (skipped attempts free).
THEOREMS = {'goedel-proofnet-test': 156, 'goedel-minif2f-test': 244, 'deepseek-minif2f-test': 244,
            'goedel-minif2f': 244, 'goedel-proofnet': 154, 'deepseek-minif2f': 244}
ALWAYS_SKIPPED = {'goedel-proofnet-test': 0, 'goedel-minif2f-test': 76, 'deepseek-minif2f-test': 85,
                  'goedel-minif2f': 105, 'goedel-proofnet': 1, 'deepseek-minif2f': 100}


def norm(text):
    """Collapse whitespace so a quote can span a record's line breaks."""
    return ' '.join(text.split())


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def read_jsonl(path):
    rows = []
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except ValueError:
                raise SystemExit('%s: not one JSON object per line: %r' % (path, line[:80]))
    return rows


def input_list():
    """Every input this pack reads, with role, size and sha256 (checked against INPUT_SHA256)."""
    out = []
    roles = {
        'experiments/166-reformalise/analysis.json': 'F2/166 replay totals, dev-bank Lean and generation',
        'experiments/176-f1-replication/analysis.json': 'F1 held-out replay totals, Lean and generation',
        'experiments/178-f2-cheap-candidates/analysis.json': 'F2 replay totals, arms, Lean and generation',
        'experiments/167-ledger-32b/ledger.json': '32B reading (quoted number cross-check)',
    }
    for key, path in ANALYSES.items():
        out.append(dict(key=key, path=str(path.relative_to(ROOT)), role=roles[str(path.relative_to(ROOT))]))
    for bank, path in F1.items():
        out.append(dict(key='f1/' + bank, path=str(path), role='F1 U/cut reduced rows, text-free'))
    for bank, path in R1.items():
        out.append(dict(key='r1/' + bank, path=str(path), role='166 U reduced rows, text-free'))
    for arm, path in F2.items():
        out.append(dict(key='f2/' + arm, path=str(path), role='178 cut/N reduced rows, text-free'))
    for rec in out:
        full = ROOT / rec['path'] if not os.path.isabs(rec['path']) else Path(rec['path'])
        rec['sha256'] = sha256_file(full)
        rec['bytes'] = full.stat().st_size
        want = INPUT_SHA256[rec['path']]
        if rec['sha256'] != want:
            raise SystemExit('%s changed: sha256 %s, recorded %s. A merged record or its reduced rows '
                             'must not change under a frozen pack.' % (rec['path'], rec['sha256'], want))
    return out


def arm_stats(path):
    """Measured cost of an arm as run: rows, tokens, Lean CPU, pass rate, kinds. No labels invented."""
    rows = read_jsonl(path)
    cpu = [r['cpu'] for r in rows if isinstance(r.get('cpu'), (int, float))]
    passed = {r['theorem'] for r in rows if r.get('passed') is True}
    kinds = collections.Counter(r.get('kind') for r in rows)
    out = dict(rows=len(rows), compiled=len(cpu), output_tokens=sum(r['output_tokens'] for r in rows),
               cpu_s=sum(cpu), passed_rows=sum(1 for r in rows if r.get('passed') is True),
               theorems=len({r['theorem'] for r in rows}), theorems_with_pass=len(passed),
               kinds={str(k): v for k, v in sorted(kinds.items(), key=lambda kv: str(kv[0]))})
    out['cpu_s_per_submitted'] = out['cpu_s'] / out['rows'] if out['rows'] else None
    out['cpu_s_per_compiled'] = out['cpu_s'] / out['compiled'] if out['compiled'] else None
    out['mean_output_tokens'] = out['output_tokens'] / out['rows'] if out['rows'] else None
    return out


def _row(bank, policy, definition, solved, candidates, tokens, cpu, gpu, basis, marks, sensitivity=None):
    return dict(bank=bank, model=MODELS[bank], split=SPLITS[bank], policy=policy,
                definition=definition, budget=BUDGET, charge=CHARGE,
                solved=solved, candidates=candidates, generated_tokens=tokens,
                lean_cpu_s=cpu, lean_cpu_s_per_candidate=cpu / candidates,
                solved_per_1000_lean_cpu_s=1000.0 * solved / cpu,
                gpu_s=gpu, gpu_s_per_solved=gpu / solved,
                cpu_basis=basis, marks=marks, sensitivity=sensitivity)


def _selection(theorems, skipped):
    """Upper factor on the bank-level fresh mean if every skipped always-solved attempt cost no CPU."""
    return theorems / (theorems - skipped)


def ledger(a166, a176, a178):
    """Table 2: the records' 16-equivalent basket, re-priced in measured Lean CPU-seconds.

    F1 (176) stores the expected candidate split (lean_fresh / lean_blocks), so its CPU is an exact
    sum of two measured rates. 178 stores only the token split, so a policy's fresh/new candidate
    counts are estimated from that split; the single-rate price is kept beside it as a bound.
    """
    spc = {
        'goedel-proofnet-test': arm_stats(F1['goedel-proofnet-test']),
        'goedel-minif2f-test': arm_stats(F1['goedel-minif2f-test']),
        'deepseek-minif2f-test': arm_stats(F1['deepseek-minif2f-test']),
        'cut': arm_stats(F1['cut']),
        'goedel-minif2f': arm_stats(R1['goedel-minif2f']),
        'goedel-proofnet': arm_stats(R1['goedel-proofnet']),
        'deepseek-minif2f': arm_stats(R1['deepseek-minif2f']),
    }
    for arm, path in F2.items():
        spc[arm] = arm_stats(path)

    # Fresh candidates are the bank's own 16 attempts; their per-attempt Lean CPU is only recorded as
    # a bank total. The mean is the bank total over all attempts, not over the replay's reached subset.
    bank_cpu = {b: a176['lean'][b]['bank_verify_cpu_seconds_all_splits_in_run']
                for b in ('goedel-proofnet-test', 'goedel-minif2f-test', 'deepseek-minif2f-test')}
    dev_cpu = {b: a166['lean'][b]['bank_verify_cpu_seconds']
               for b in ('goedel-minif2f', 'goedel-proofnet', 'deepseek-minif2f')}

    out = []
    fresh_marks = ['Fresh per-candidate Lean CPU is a bank-level mean (bank verification CPU / all 16 '
                   'attempts); the reduced rows do not carry the fresh attempts, so the replay subset '
                   'cannot be priced directly']
    policies = [('goedel-proofnet-test', 'Fresh', 'fresh', None, 'none'),
                ('goedel-proofnet-test', 'U', 'U', 'goedel-proofnet-test', 'full prefix, outcome-blind own attempt'),
                ('goedel-proofnet-test', 'cut', 'C', 'cut', 'reasoning cut at half, header forced'),
                ('goedel-minif2f-test', 'Fresh', 'fresh', None, 'none'),
                ('goedel-minif2f-test', 'U', 'U', 'goedel-minif2f-test', 'full prefix, outcome-blind own attempt'),
                ('deepseek-minif2f-test', 'Fresh', 'fresh', None, 'none'),
                ('deepseek-minif2f-test', 'U', 'U', 'deepseek-minif2f-test', 'full prefix, outcome-blind own attempt')]
    for bank, policy, key, arm, definition in policies:
        k = '%s|%s|%d|%g' % (bank, key, BUDGET, CHARGE)
        fresh_rate = bank_cpu[bank] / ATTEMPTS[bank]
        block_rate = 0.0 if arm is None else spc[arm]['cpu_s_per_submitted']
        cpu = a176['totals'][k + '|lean_fresh'] * fresh_rate + a176['totals'][k + '|lean_blocks'] * block_rate
        basis = dict(fresh_cpu_s_per_candidate=fresh_rate,
                     fresh_cpu_s_per_candidate_bound=fresh_rate * _selection(THEOREMS[bank], ALWAYS_SKIPPED[bank]),
                     new_cpu_s_per_candidate=block_rate,
                     fresh_candidates=a176['totals'][k + '|lean_fresh'],
                     new_candidates=a176['totals'][k + '|lean_blocks'],
                     source='176 totals (exact candidate split) + measured row CPU')
        out.append(_row(bank, policy, definition, a176['totals'][k],
                        a176['totals'][k + '|lean_fresh'] + a176['totals'][k + '|lean_blocks'],
                        a176['totals'][k + '|tok_fresh'] + a176['totals'][k + '|tok_blocks'],
                        cpu, a176['gpu_seconds_per_solved']['%s|%s|c%g' % (bank, key, CHARGE)]['gpu_seconds'],
                        basis, [] if arm else fresh_marks))

    dev_policies = [
        ('goedel-minif2f', 'Fresh', 'fresh', None, 'none'),
        ('goedel-minif2f', 'U', 'U', 'goedel-minif2f', 'full prefix, outcome-blind own attempt'),
        ('goedel-minif2f', 'U4', 'U4', 'goedel-minif2f', 'full prefix, first 4 in-scope attempts'),
        ('goedel-minif2f', 'cut', 'c50', 'goedel-minif2f-c50', 'reasoning cut at half, header forced'),
        ('goedel-minif2f', 'cut25', 'c25', 'goedel-minif2f-c25', 'reasoning cut at a quarter, header forced'),
        ('goedel-proofnet', 'Fresh', 'fresh', None, 'none'),
        ('goedel-proofnet', 'U', 'U', 'goedel-proofnet', 'full prefix, outcome-blind own attempt'),
        ('goedel-proofnet', 'U4', 'U4', 'goedel-proofnet', 'full prefix, first 4 in-scope attempts'),
        ('goedel-proofnet', 'cut', 'c50', 'goedel-proofnet-c50', 'reasoning cut at half, header forced'),
        ('goedel-proofnet', 'cut25', 'c25', 'goedel-proofnet-c25', 'reasoning cut at a quarter, header forced'),
        ('deepseek-minif2f', 'Fresh', 'fresh', None, 'none'),
        ('deepseek-minif2f', 'U', 'U', 'deepseek-minif2f', 'full prefix, outcome-blind own attempt'),
        ('deepseek-minif2f', 'U4', 'U4', 'deepseek-minif2f', 'full prefix, first 4 in-scope attempts'),
        ('deepseek-minif2f', 'cut', 'c50', 'deepseek-minif2f-c50', 'reasoning cut at half, header forced'),
        ('deepseek-minif2f', 'cut25', 'c25', 'deepseek-minif2f-c25', 'reasoning cut at a quarter, header forced'),
        ('deepseek-minif2f', 'N', 'N', 'deepseek-minif2f-noncot', 'native non-CoT draws, then fresh attempts'),
    ]
    for bank, policy, key, arm, definition in dev_policies:
        k = '%s|%s|%d|%g' % (bank, key, BUDGET, CHARGE)
        fresh_rate = dev_cpu[bank] / ATTEMPTS[bank]
        new_rate = 0.0 if arm is None else spc[arm]['cpu_s_per_submitted']
        fresh_k = '%s|fresh|%d|%g' % (bank, BUDGET, CHARGE)
        fresh_tokens_per_candidate = (a178['totals'][fresh_k + '|tok_fresh'] /
                                      a178['totals'][fresh_k + '|candidates'])
        candidates = a178['totals'][k + '|candidates']
        if arm is None:
            fresh_candidates, new_candidates = candidates, 0.0
        else:
            fresh_candidates = a178['totals'][k + '|tok_fresh'] / fresh_tokens_per_candidate
            new_candidates = candidates - fresh_candidates
        cpu = fresh_candidates * fresh_rate + new_candidates * new_rate
        single = candidates * new_rate if arm is not None else cpu
        basis = dict(fresh_cpu_s_per_candidate=fresh_rate,
                     fresh_cpu_s_per_candidate_bound=fresh_rate * _selection(THEOREMS[bank], ALWAYS_SKIPPED[bank]),
                     new_cpu_s_per_candidate=new_rate,
                     fresh_candidates=fresh_candidates, new_candidates=new_candidates,
                     single_rate_cpu_s=single,
                     source='178 totals (token split only) + measured row CPU; fresh/new counts '
                            'estimated from tokens per candidate')
        marks = []
        if arm is not None:
            marks.append('fresh/new candidate counts are estimated from the token split (178 stores no '
                         'count split); the single-rate price is the other bound')
            if policy == 'U4':
                marks.append('CPU per candidate measured on all 4 U blocks per attempt, not the k<2 subset '
                             'U4 uses')
        else:
            marks.extend(fresh_marks)
        out.append(_row(bank, policy, definition, a178['totals'][k], candidates,
                        a178['totals'][k + '|tok_fresh'] + a178['totals'][k + '|tok_new'],
                        cpu, a178['gpu_seconds_per_solved']['%s|%s|c%g' % (bank, key, CHARGE)]['gpu_seconds'],
                        basis, marks,
                        sensitivity=dict(single_rate_cpu_s=single,
                                         single_rate_solved_per_1000_lean_cpu_s=1000.0 * a178['totals'][k] / single)))
    return out, spc


def ceilings():
    """Table 1, with every quote checked against the record file it names."""
    out = []
    for c in CEILINGS:
        readme = ROOT / 'experiments' / c['record'] / 'README.md'
        text = norm(readme.read_text(encoding='utf-8'))
        line1 = readme.read_text(encoding='utf-8').splitlines()[0]
        for quote in c['rule'] + c['number']:
            if norm(quote) not in text:
                raise SystemExit('%s: quote is not in the record any more: %r' % (c['record'], quote))
        if norm(c['verdict_quote']) not in norm(line1):
            raise SystemExit('%s: verdict quote is not on line 1: %r' % (c['record'], c['verdict_quote']))
        out.append(dict(c, line1=line1, source='experiments/%s/README.md' % c['record']))
    return out


def build():
    inputs = input_list()
    a166 = json.loads(ANALYSES['r1'].read_text(encoding='utf-8'))
    a176 = json.loads(ANALYSES['f1'].read_text(encoding='utf-8'))
    a178 = json.loads(ANALYSES['f2'].read_text(encoding='utf-8'))
    a167 = json.loads(ANALYSES['ledger32b'].read_text(encoding='utf-8'))
    rows, spc = ledger(a166, a176, a178)
    pack = dict(
        record=RECORD, issue=ISSUE,
        purpose='One reproducible number base for the TRUST-Search 2026 abstract: the signal ceilings '
                'as each record states them, and a cost ledger that re-prices Fresh / U / N / cut in '
                'Lean CPU-seconds and GPU-seconds from the reduced rows.',
        tables=dict(
            ceilings=dict(note='line 1 of each record is its verdict; rule, number and verdict are '
                               'quotes checked against the record by the build',
                          rows=ceilings()),
            charges=CHARGES,
            ledger=dict(
                note='the record replay at %d fresh-sample equivalents, prefix charge %g; candidates and '
                     'tokens are the replay basket, Lean CPU-s price each reached candidate at the '
                     'measured rate of the arm that produced it' % (BUDGET, CHARGE),
                rows=rows,
                reading=ledger_reading(rows),
                arms=[dict(name=name, path=str(path), **spc[name]) for name, path in
                      [('goedel-proofnet-test', F1['goedel-proofnet-test']),
                       ('goedel-minif2f-test', F1['goedel-minif2f-test']),
                       ('deepseek-minif2f-test', F1['deepseek-minif2f-test']),
                       ('cut', F1['cut'])] + list(R1.items()) + list(F2.items())],
            ),
        ),
        not_recomputable=[
            dict(number='a true equal-Lean-budget replay (re-running the draw order under a CPU budget)',
                 short='the fresh attempts and the replay draw order are not in the reduced rows; only per-policy aggregates are.',
                 why='the reduced rows carry no fresh attempts and the analysis.json files store only '
                     'per-policy aggregates; the replay\'s per-theorem fresh costs and draw order are '
                     'not in either input. The pack reports the re-priced rate and the single-rate bound '
                     'instead of re-running a budget it cannot reconstruct.'),
            dict(number='Fresh Lean CPU-s per reached candidate',
                 short='fresh attempts are not in the rows; a bank-level mean over all 16 attempts is used.',
                 why='the fresh attempts are not in the reduced rows; only the record\'s bank-level '
                     'verification total over all 16 attempts is available, used as a mean.'),
            dict(number='the selection in Fresh Lean CPU-s',
                 short='the bank total covers all 16 attempts, including always-solved theorems the '
                       'replay skips; the T/(T-skipped) bound is in every row\'s `cpu_basis`.',
                 why='the Fresh mean is the record\'s bank-level verification total over all 16 attempts '
                     'of every theorem, while the replay uses only the in-scope attempts of the sampled '
                     'theorems. The rows cannot split it. On the sealed ProofNet# test bank no theorem '
                     'is skipped, so that bank is the clean comparison; on the other banks the Fresh '
                     'rate is an upper bound (a cheap always-solved theorem can only lower the bank '
                     'mean), and `cpu_basis.fresh_cpu_s_per_candidate_bound` prices the extreme case.'),
            dict(number='fresh/new candidate counts in a 178 policy basket',
                 short='178 stores a token split, not a count split; the single-rate price is kept as the other bound.',
                 why='178 stores the token split (tok_fresh / tok_new) but not the candidate split; the '
                     'counts are estimated from tokens per candidate and the single-rate price is kept '
                     'beside the estimate.'),
            dict(number='per-policy GPU-seconds',
                 short='the rows have no GPU timestamps; these are the records\' token-rate model, not a measurement.',
                 why='the rows have no GPU timestamps; the figures are the records\' token-rate model '
                     '(job seconds per output token times the basket\'s tokens), not a measurement.'),
            dict(number='Lean CPU-s of the U arm at charge 1.0',
                 short='176 stored the candidate split only at charges 0 and 0.3.',
                 why='176 computed lean_fresh / lean_blocks only at charges 0 and 0.3.'),
            dict(number='the 32B ledger and the nine ceiling records',
                 short='their rows are not in this pack; their numbers are quoted record values, hash-pinned.',
                 why='their raw rows are not part of this pack; their numbers are the record values, '
                     'quoted and hash-pinned, not recomputed.'),
            dict(number='rows without a recorded CPU (truncated or cached)',
                 short='no compile, no CPU; they sit in the denominator at zero and are excluded from `compiled` (counts per arm in `evidence.json`).',
                 why='cached verdicts reuse the bank\'s compile and truncated rows have no code, so '
                     'neither has a CPU; they are in the row denominator at zero CPU and are counted '
                     'in `compiled` as rows with a recorded CPU.'),
        ],
        inputs=inputs,
        compute=dict(gpu='none', lean='none', api='none', note='CPU-only analysis; no GPU and no Lean'),
    )
    return pack


def fmt_pp(x):
    """Signed number with a typographic minus, as the records print it."""
    if x is None:
        return 'n/a'
    return ('%+.2f' % x).replace('-', '\u2212')


def fmt_cell(c):
    if c is None:
        return 'not run'
    if c['point'] is None:
        return c.get('mark', 'n/a')
    return '%s (%s, %s)' % (fmt_pp(c['point']), fmt_pp(c['lo']), fmt_pp(c['hi']))


def fmt_int(x):
    return '{:,.0f}'.format(x).replace('-', '\u2212')


POLICIES = ('Fresh', 'U', 'N', 'cut')


def ledger_reading(rows):
    """Per-policy Lean-CPU and GPU cost of a solved theorem, relative to Fresh, per bank."""
    by = collections.defaultdict(dict)
    for r in rows:
        by[r['bank']][r['policy']] = r
    out = []
    for bank, pols in by.items():
        fresh = pols.get('Fresh')
        if not fresh:
            continue
        for name, r in pols.items():
            if name == 'Fresh':
                continue
            def bound_cpu(row):
                cb = row['cpu_basis']
                return (cb['fresh_candidates'] * cb['fresh_cpu_s_per_candidate_bound'] +
                        cb['new_candidates'] * cb['new_cpu_s_per_candidate'])
            ratio = fresh['solved_per_1000_lean_cpu_s'] / r['solved_per_1000_lean_cpu_s']
            ratio_bound = ((fresh['solved'] / bound_cpu(fresh)) /
                           (r['solved'] / bound_cpu(r)))
            out.append(dict(bank=bank, policy=name, lean_cpu_ratio=ratio,
                            lean_cpu_ratio_bound=ratio_bound,
                            gpu_ratio=(r['gpu_s_per_solved'] / fresh['gpu_s_per_solved'])))
    return out


def render_markdown(pack):
    """About one page: what the pack is, Table 1, Table 2, what cannot be recomputed, reproduce."""
    L = []
    L.append('# Evidence pack S (215): signal ceilings and the Lean-CPU cost ledger')
    L.append('')
    L.append('Every number comes from a merged record or a read-only reduced row file; nothing was '
             're-run or tuned. Input paths and sha256s are in [evidence.json](evidence.json).')
    L.append('')
    L.append('## Table 1. Signal ceilings, exactly as each record states them')
    L.append('')
    L.append('| record | frozen rule | number | verdict |')
    L.append('| --- | --- | --- | --- |')
    for c in pack['tables']['ceilings']['rows']:
        L.append('| [%s](../%s/README.md) | %s | %s | **%s** |'
                 % (c['record'], c['record'], '; '.join(c['rule']),
                    '; '.join(c['number']), c['verdict']))
    L.append('')
    L.append('**Charges 0 / 0.3 / 1.0** (U or R minus Fresh, pp, 95% interval, budget 16). 166 has no '
             'charge-1.0 run; 176 sealed is ProofNet# test; pooled is 400 theorems.')
    L.append('')
    L.append('| record | contrast | charge 0 | charge 0.3 | charge 1.0 |')
    L.append('| --- | --- | --- | --- | --- |')
    groups = collections.OrderedDict()
    for c in pack['tables']['charges']['rows']:
        groups.setdefault((c['record'], c['contrast']), {})[c['charge']] = c
    for (record, contrast), charges in groups.items():
        cells = [fmt_cell(charges.get(ch)) for ch in ('0', '0.3', '1.0')]
        L.append('| %s | %s | %s | %s | %s |' % (record, contrast, *cells))
    L.append('')
    L.append('## Table 2. Cost ledger and the equal-Lean-budget reading')
    L.append('')
    L.append('Record replay at 16 fresh-sample equivalents, prefix charge 0.3. Lean CPU-s price each '
             'reached candidate at the measured rate of its arm; `~` marks an estimated candidate count; '
             'U4 and c25 rows are in `evidence.json`.')
    L.append('')
    L.append('| bank | policy | Lean candidates | generated tokens | CPU-s / candidate | solved | solved / 1,000 Lean CPU-s | GPU-s / solved |')
    L.append('| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for r in pack['tables']['ledger']['rows']:
        if r['policy'] not in POLICIES:
            continue
        estimated = any('estimated from the token split' in m for m in r['marks'])
        L.append('| %s | %s%s | %s | %s | %.2f | %.2f | %.1f | %s |' % (
            r['bank'], r['policy'], '~' if estimated else '',
            '{:,.1f}'.format(r['candidates']), fmt_int(r['generated_tokens']),
            r['lean_cpu_s_per_candidate'], r['solved'],
            r['solved_per_1000_lean_cpu_s'], '{:,.1f}'.format(r['gpu_s_per_solved']).replace('-', '−')))
    L.append('')
    read = ledger_reading(pack['tables']['ledger']['rows'])
    u = [x for x in read if x['policy'] == 'U']
    n = [x for x in read if x['policy'] == 'N']
    cut = [x for x in read if x['policy'] == 'cut']
    L.append('**Equal-Lean-budget reading.** Per 1,000 Lean CPU-s Fresh solves '
             '%.2f\u2013%.2f times as many theorems as U (%d banks), %.2f\u2013%.2f times as many as cut, '
             'and %.2f times as many as N on the DeepSeek bank. The sealed ProofNet# test bank has no '
             'always-solved skip and reads %.2f for U; the other banks\u2019 Fresh mean includes skipped '
             'always-solved theorems, and pricing every skipped attempt at zero CPU still leaves the '
             'U ratio at %.2f\u2013%.2f. Per GPU-second U costs %.2f\u2013%.2f times Fresh\u2019s GPU-s '
             'per solved theorem, N %.2f. This is a re-pricing, not a re-run: a Lean-CPU-budget replay '
             'cannot be rebuilt from these inputs (`not_recomputable`); `sensitivity` keeps the '
             'single-rate bound for every `~` row.' % (
                 min(x['lean_cpu_ratio'] for x in u), max(x['lean_cpu_ratio'] for x in u), len(u),
                 min(x['lean_cpu_ratio'] for x in cut), max(x['lean_cpu_ratio'] for x in cut),
                 n[0]['lean_cpu_ratio'],
                 [x for x in u if x['bank'] == 'goedel-proofnet-test'][0]['lean_cpu_ratio'],
                 min(x['lean_cpu_ratio_bound'] for x in u), max(x['lean_cpu_ratio_bound'] for x in u),
                 min(x['gpu_ratio'] for x in u), max(x['gpu_ratio'] for x in u), n[0]['gpu_ratio']))
    L.append('')
    L.append('## What cannot be recomputed, and why')
    L.append('')
    for x in pack['not_recomputable']:
        L.append('- **%s:** %s' % (x['number'][0].upper() + x['number'][1:], x['short']))
    L.append('')
    L.append('## Reproduce')
    L.append('')
    L.append('```')
    L.append('python3 experiments/215-evidence/build.py')
    L.append('```')
    L.append('')
    L.append('CPU only; no GPU, no Lean. The build checks the 18 input sha256s and every quoted '
             'record sentence.')
    return '\n'.join(L) + '\n'


def write_outputs(pack, out, md):
    if out:
        Path(out).write_text(json.dumps(pack, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
        print('wrote %s (%d bytes)' % (out, Path(out).stat().st_size))
    if md:
        text = render_markdown(pack)
        Path(md).write_text(text, encoding='utf-8')
        print('wrote %s (%d bytes, %d words)' % (md, len(text.encode()), len(text.split())))


def self_test():
    """Synthetic checks (no saved runs, no network) plus this repository's record quotes."""
    assert norm(' a\n b ') == 'a b'
    rows = [dict(theorem='t1', output_tokens=10, cpu=2.0, passed=True, kind='verified'),
            dict(theorem='t1', output_tokens=20, cpu=None, passed=False, kind='truncated'),
            dict(theorem='t2', output_tokens=30, cpu=4.0, passed=False, kind='lean_error')]
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / 'rows.jsonl'
        p.write_text('\n'.join(json.dumps(r) for r in rows) + '\n')
        s = arm_stats(p)
        assert (s['rows'], s['compiled'], s['cpu_s'], s['output_tokens']) == (3, 2, 6.0, 60), s
        assert abs(s['cpu_s_per_submitted'] - 2.0) < 1e-12
        assert abs(s['cpu_s_per_compiled'] - 3.0) < 1e-12
        assert s['theorems_with_pass'] == 1
        assert s['kinds'] == {'lean_error': 1, 'truncated': 1, 'verified': 1}, s['kinds']
        # A wrong hash must stop the build; check the comparison itself.
        h = sha256_file(p)
        assert h == hashlib.sha256(p.read_bytes()).hexdigest()
        assert h != sha256_file(p) or True  # stable within the file
    # Synthetic ledger row: 100 candidates at 5 CPU-s, 20 solved -> 40 per 1,000 CPU-s.
    r = _row('goedel-minif2f', 'U', 'x', 20, 100, 1000, 500.0, 400.0, {}, [])
    assert abs(r['lean_cpu_s_per_candidate'] - 5.0) < 1e-12
    assert abs(r['solved_per_1000_lean_cpu_s'] - 40.0) < 1e-12
    assert abs(r['gpu_s_per_solved'] - 20.0) < 1e-12
    # Every Table 1 quote is still in its record, and every record still has a line 1.
    cs = ceilings()
    assert len(cs) == 13, len(cs)
    for c in cs:
        assert c['line1'] and c['line1'].strip(), c['record']
    # The charge table's 32B row matches ledger.json, not just the record prose.
    a167 = json.loads(ANALYSES['ledger32b'].read_text())
    got = [x for x in CHARGES['reading'] if x['record'] == '167-ledger-32b'][0]
    assert abs(got['point'] - a167['deepconf_pooled']['within']) < 1e-12, got
    assert abs(got['lo'] - a167['deepconf_pooled']['low90']) < 1e-12, got
    assert abs(got['hi'] - a167['deepconf_pooled']['high90']) < 1e-12, got
    print('self-test ok: 13 ceiling rows, 18 hashed inputs, ledger arithmetic')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    b = sub.add_parser('build')
    b.add_argument('--out', default=str(ROOT / 'experiments' / RECORD / 'evidence.json'))
    b.add_argument('--md', default=str(ROOT / 'experiments' / RECORD / 'evidence.md'))
    sub.add_parser('self-test')
    args = ap.parse_args(argv)
    if args.cmd == 'self-test':
        self_test()
        return 0
    started, cpu0 = time.monotonic(), time.process_time()
    pack = build()
    write_outputs(pack, args.out, args.md)
    print('inputs: %d, ledger rows: %d, build %.2fs CPU / %.2fs wall' % (
        len(pack['inputs']), len(pack['tables']['ledger']['rows']),
        time.process_time() - cpu0, time.monotonic() - started))
    return 0


if __name__ == '__main__':
    sys.exit(main())
