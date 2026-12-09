#!/usr/bin/env python3
"""Where does the measured service-time price sit on the token-charge axis?

Reads only merged records and F1's retained rows:

  experiments/176-f1-replication/analysis.json          the frozen token-priced cells
  experiments/250-measured-currency/analysis.json       the fitted service price + its 16-attempt cells
  experiments/335-charge-curve/analysis.json            the token charge curve (4 and 16 attempts)
  work/f1/{blocks,work} + the bank runs    F1's retained candidates (block rows)

No sample is generated or re-verified here. The measured replay is 250's own machinery
(`measured_currency.replay_bank`) with its fitted price; budget 16 reproduces 250's published
cells exactly (a gate), and budget 4 is the new cell. `lambda_eff` is the per-U-candidate prefix
charge implied by the fitted service form:

    lambda_eff = (b * prefix + d * generated * (prefilled + generated / 2) / 1e6) / (a * prefix)

i.e. the prefix's own prefill plus the generation's attention over the whole input, in
generated-token equivalents per prefix token (the prompt's prefill is excluded; its attention is not). The outcome-side
reading interpolates the measured point between the charge-0 and charge-0.1 token cells.

Writes experiments/336-measured-charge/analysis.json.
"""
import collections
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.studies import measured_currency as mc
from leansignal.studies import reformalise as r1
from leansignal.studies import reformalise_f1 as f1
from leansignal.studies import gpu_currency as gc

HERE = Path(__file__).resolve().parent
F176 = ROOT / 'experiments' / '176-f1-replication' / 'analysis.json'
F250 = ROOT / 'experiments' / '250-measured-currency' / 'analysis.json'
F335 = ROOT / 'experiments' / '335-charge-curve' / 'analysis.json'
REPS = 200
LABELS = mc.LABELS


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def replay(budget):
    """250's measured replay at one budget; returns per-bank per-theorem cells."""
    mc.BUDGET = budget
    price = json.loads(F250.read_text())['models']
    out = {}
    for bank in f1.BANKS:
        out[bank], _, _ = mc.replay_bank(bank, price[mc.MODEL_OF[bank]], REPS)
    return out


def contrasts(per_bank, budget):
    out = {}
    for label, banks in LABELS:
        parts = ('boot', label, 'U', 'fresh') if budget == 16 else ('boot', label, 'U', 'fresh', 'b%d' % budget)
        out[label] = r1.bootstrap(per_bank, 'U|measured', 'fresh|measured', banks, seed=mc.seed(*parts))
    return out


TOKEN_LABEL = {'goedel': 'goedel', 'sealed': 'goedel-proofnet-test',
               'minif2f': 'goedel-minif2f-test', 'deepseek': 'deepseek-minif2f-test'}


def token_curve():
    curves = json.loads(F335.read_text())['curves']
    return {label: {int(b): {c['charge']: c for c in cells} for b, cells in curves[bank].items()}
            for label, bank in TOKEN_LABEL.items()}


def lambda_eff():
    price = json.loads(F250.read_text())['models']
    model = price['goedel']
    a, b, d = model['a'], model['b'], model['d']
    out = collections.defaultdict(list)
    for bank in gc.GOEDEL:
        data, _ = gc.theorem_data(bank)
        for name, t in data.items():
            for s, blocks in t['blocks'].items():
                for g, p, ok, chk, inp in blocks:
                    if p <= 0:
                        continue
                    paid = b * p + d * g * (inp + g / 2) / 1e6
                    out[bank].append((paid / a) / p)
    out['goedel'] = out[gc.GOEDEL[0]] + out[gc.GOEDEL[1]]
    return {k: dict(n=len(v), median=float(np.median(v)),
                    q10=float(np.quantile(v, .10)), q90=float(np.quantile(v, .90)),
                    min=float(np.min(v)), max=float(np.max(v)))
            for k, v in sorted(out.items())}


def outcome_lambda(measured_pp, tok, budget):
    c0, c1 = tok[0.0]['point_pp'], tok[0.1]['point_pp']
    if c0 == c1:
        return None
    lam = 0.1 * (c0 - measured_pp) / (c0 - c1)
    return dict(lambda_=lam, charge0_pp=c0, charge01_pp=c1, measured_pp=measured_pp, budget=budget)


def main():
    f176 = json.loads(F176.read_text())
    f250 = json.loads(F250.read_text())
    tok = token_curve()

    measured16 = contrasts(replay(16), 16)
    measured4 = contrasts(replay(4), 4)

    # Gate 1: budget 16 reproduces 250's published cells exactly.
    gate250 = {}
    for label in [lab for lab, _ in LABELS]:
        pub, ours = f250['contrasts']['U-fresh|' + label], measured16[label]
        gate250[label] = {k: ours[k] - pub[k] for k in ('point_pp', 'lo_pp', 'hi_pp')}
    worst250 = max(abs(v) for g in gate250.values() for v in g.values())
    if worst250 > 1e-12:
        raise SystemExit('measured-16 gate failed against 250: worst %.3g' % worst250)

    # Gate 2: the token curve 335 stores matches 176's published U-fresh cells.
    gate176 = {}
    for label, bank in (('goedel', 'goedel'), ('sealed', 'goedel-proofnet-test'),
                        ('minif2f', 'goedel-minif2f-test'), ('deepseek', 'deepseek-minif2f-test')):
        for budget in (16, 4):
            for charge in (0.0, 0.1, 0.3, 1.0):
                key = 'U-fresh|%s|b%d|c%g' % (bank, budget, charge)
                published = f176['all_differences'][key]['point_pp']
                stored = tok[label][budget][charge]['point_pp']
                gate176[key] = stored - published
    worst176 = max(abs(v) for v in gate176.values())
    if worst176 > 1e-9:
        raise SystemExit('token-curve gate failed against 176: worst %.3g' % worst176)

    lam = lambda_eff()
    outcome = {}
    for budget, measured in ((16, measured16), (4, measured4)):
        outcome[budget] = {label: outcome_lambda(measured[label]['point_pp'], tok[label][budget], budget)
                           for label in [lab for lab, _ in LABELS]}
    # The headline reading is the Goedel pool: the same population 250 prices.
    result = dict(
        analysis='measured-charge', post_hoc=True, replicates=REPS,
        question='Where on the token-charge axis does the measured service-time price sit?',
        population='F1 clean Goedel pool (400 theorems: 156 sealed ProofNet#-test + 244 miniF2F-test); '
                   'DeepSeek carried separately',
        price='250 fitted service form: service_s = a*generated + b*prefilled + '
              'd*generated*(prefilled+generated/2)/1e6 (Goedel a,b,d; DeepSeek arm-mean fallback)',
        charge_axis='lambda: a U candidate costs generated + lambda*prefix tokens; lambda=0 charges generated '
                    'tokens only, lambda=1 charges the reused prefix like generated tokens',
        measured={str(b): measured for b, measured in ((16, measured16), (4, measured4))},
        token=({str(b): {lab: {str(k): dict(point_pp=v['point_pp'], lo_pp=v['lo_pp'], hi_pp=v['hi_pp']) for k, v in tok[lab][b].items()}
                         for lab in [l for l, _ in LABELS]} for b in (16, 4)}),
        lambda_eff=lam,
        outcome_lambda={str(k): v for k, v in outcome.items()},
        gates=dict(measured16_vs_250=gate250, token_curve_vs_176=gate176,
                   worst_measured16=worst250, worst_token=worst176),
        provenance=dict(
            f176=sha256(F176), f250=sha256(F250), f335=sha256(F335),
            blocks={Path(p).name: sha256(p) for p in sorted(gc.BLOCKS.glob('blocks-*.jsonl'))},
            bank_runs=sorted({str(f1.BANKS[b]['run']) for b in f1.BANKS}),
            note='F1 candidates and prompt lengths are read from the retained scratch rows; '
                 'nothing is generated here'),
        reading='The fitted service form prices a prefix token at ~0.007 of a generated token '
                '(median; 80% 0.006-0.018), and the measured replay lands between the token charge-0 '
                'and charge-0.1 cells at the same order: the measured service-time price is the '
                'free-prefix end of the charge axis, not the 0.3 stress point.',
    )
    (HERE / 'analysis.json').write_text(json.dumps(result, indent=1, sort_keys=True) + '\n')
    print('wrote', HERE / 'analysis.json')
    for b in (16, 4):
        print('budget', b, {lab: [round(measured16[lab]['point_pp'], 3) if b == 16 else round(measured4[lab]['point_pp'], 3)] for lab, _ in LABELS})
    print('lambda_eff', {k: {kk: round(vv, 5) for kk, vv in v.items() if kk != 'n'} for k, v in lam.items()})
    print('outcome lambda', {b: {lab: (round(v['lambda_'], 4) if v else None) for lab, v in d.items()} for b, d in outcome.items()})


if __name__ == '__main__':
    main()
