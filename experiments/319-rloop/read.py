"""Record read for 319's reduced one-round cell: score it against the pre-read fresh-draw forecast.

The frozen `analyse` (experiments/319-rloop/PLAN.md, AMENDMENT-4) writes the co-primaries,
goal-state split, format descriptives and token match. Two things it does not emit are needed
to read the cell as a next-check decision:

  * per-bank counts (miniF2F and ProofNet# differ in price by 2.4x per block), and
  * the pre-read forecast's scoring (`fresh-forecast.json`, posted on 319 before this read).

This script never computes a verdict; it reports counts and rates and applies the forecast's
frozen scoring rule, so `analyse` and this read cannot disagree. It refuses a partial work
folder (every one of the 826 attempts must have all three arms' round-0 verify rows).

Run from the repository root:
    python3 experiments/319-rloop/read.py --work work/p319-reduced/work \
        --out experiments/319-rloop/read.json
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

BANKS = ('goedel-minif2f', 'goedel-proofnet')
ARMS = ('Own', 'Proof', 'Filler')
# Frozen forecast thresholds, posted on 319 before the read existed (comment 2026-11-28 02:19Z):
# one fresh draw is forecast at 86.4 of 826; a count of 102 or more clears it, 72 or fewer is worse.
FRESH_CLEAR_AT = 102
FRESH_WORSE_AT = 72
# Charge-matched thresholds from the same post: a rewrite block costs 1.70 fresh draws on miniF2F
# and 0.77 on ProofNet#, so at equal charge it must pass 34.6% and 4.2% respectively.
CHARGE_REQUIRED = {'goedel-minif2f': 0.346, 'goedel-proofnet': 0.042}
POSTED_FRESH_CHARGE = {'goedel-minif2f': 4857.0, 'goedel-proofnet': 11307.0}
POSTED_REWRITE_CHARGE = {'goedel-minif2f': 8235.0, 'goedel-proofnet': 8666.0}
LAMBDA = 0.3


def charge(input_tokens, output_tokens):
    return output_tokens + LAMBDA * input_tokens


def fresh_call_verdict(count):
    if count >= FRESH_CLEAR_AT:
        return 'clears the fresh draw'
    if count <= FRESH_WORSE_AT:
        return 'worse than the fresh draw'
    return 'matches the fresh draw'


def fresh_charge_verdict(rate, bank):
    return 'clears the fresh draw at equal charge' if rate >= CHARGE_REQUIRED[bank] \
        else 'does not clear the fresh draw at equal charge'


def forecast_expected(detail, attempts, draws):
    """Expected passes over `attempts` for `draws` independent fresh draws per attempt.

    detail maps "bank/theorem" to {attempts, k, n}; p = k/n is the theorem's fresh-draw pass
    probability (the forecast's MLE variant), and one draw is the posted call-matched unit.
    """
    total = 0.0
    for row in attempts:
        key = '%s/%s' % (row['bank'], row['theorem'])
        p = detail[key]['k'] / detail[key]['n']
        total += 1.0 - (1.0 - p) ** draws
    return total


def load_attempts(work):
    doc = json.loads((Path(work) / 'population.json').read_text())
    return doc


def read(args):
    from leansignal.studies import rloop

    work = Path(args.work)
    doc = load_attempts(work)
    population = doc['population']
    forecast = json.loads(Path(args.forecast).read_text())
    out = {'analysis': '319-rloop', 'fresh_draw_forecast': str(Path(args.forecast).name),
           'thresholds': {'call_matched_clear_at': FRESH_CLEAR_AT,
                          'call_matched_worse_at': FRESH_WORSE_AT,
                          'charge_required': CHARGE_REQUIRED},
           'coverage': {}, 'by_bank': {}, 'pooled': {}, 'charge': {}, 'forecast': {}}

    cells = {}
    verified = 0
    for bank in BANKS:
        gens, vers, bank_cells = rloop.load_cells(work, bank, False)
        cells[bank] = bank_cells
        rows = [r for r in population if r['bank'] == bank]
        per_arm = {arm: {'solve3': 0, 'round0_passed': 0, 'charge_sum': 0.0, 'charge_n': 0,
                         'output_sum': 0, 'input_sum': 0} for arm in ARMS}
        for row in rows:
            for arm in ARMS:
                key = (arm, row['theorem'], row['sample'], 0)
                ver = vers.get(key)
                if ver is None:
                    continue
                verified += 1
                per_arm[arm]['round0_passed'] += 1 if ver.get('passed') is True else 0
                traj = rloop.cell_trajectory(bank_cells, (row['theorem'], row['sample'], arm), 1)
                per_arm[arm]['solve3'] += 1 if any(p for (p, _, _, _) in traj) else 0
                gen = gens.get(key)
                if gen is not None:
                    per_arm[arm]['charge_sum'] += charge(gen.get('input_tokens', 0),
                                                         gen.get('output_tokens', 0))
                    per_arm[arm]['output_sum'] += gen.get('output_tokens', 0)
                    per_arm[arm]['input_sum'] += gen.get('input_tokens', 0)
                    per_arm[arm]['charge_n'] += 1
        n = len(rows)
        out['by_bank'][bank] = {'attempts': n, 'theorems': len({r['theorem'] for r in rows})}
        for arm, c in per_arm.items():
            out['by_bank'][bank][arm] = {
                'round0_passed': c['round0_passed'],
                'round0_rate': round(c['round0_passed'] / n, 6),
                'solve3': c['solve3'],
                'solve3_rate': round(c['solve3'] / n, 6),
                'mean_charge': round(c['charge_sum'] / c['charge_n'], 2) if c['charge_n'] else None,
                'mean_output_tokens': round(c['output_sum'] / c['charge_n'], 2) if c['charge_n'] else None,
                'mean_input_tokens': round(c['input_sum'] / c['charge_n'], 2) if c['charge_n'] else None,
            }
    expected = len(population) * len(ARMS)
    out['coverage'] = {'attempts': len(population), 'scheduled_verify_rows': expected,
                       'verified_rows': verified, 'complete': verified == expected}
    if verified != expected:
        out['status'] = 'INCOMPLETE'
        Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
        print('INCOMPLETE: %d of %d verify rows' % (verified, expected))
        return 1

    out['coverage'].update(generated_blocks=sum(
        1 for bank in BANKS for _key in cells[bank]), scheduled_blocks=expected)
    total = len(population)
    pooled = {'attempts': total}
    for arm in ARMS:
        passed = sum(out['by_bank'][b][arm]['round0_passed'] for b in BANKS)
        solved = sum(out['by_bank'][b][arm]['solve3'] for b in BANKS)
        pooled[arm] = {'round0_passed': passed, 'round0_rate': round(passed / total, 6),
                       'solve3': solved, 'solve3_rate': round(solved / total, 6)}
    out['pooled'] = pooled

    detail = forecast['detail']
    for bank in BANKS:
        bank_attempts = out['by_bank'][bank]['attempts']
        rewrite = out['by_bank'][bank]['Own']['mean_charge']
        fresh = POSTED_FRESH_CHARGE[bank]
        ratio = rewrite / fresh
        bank_fresh_rate = forecast['by_bank'][bank]['expected'] / bank_attempts
        out['charge'][bank] = {
            'posted_rewrite_charge': POSTED_REWRITE_CHARGE[bank],
            'posted_fresh_charge': fresh,
            'posted_ratio': round(POSTED_REWRITE_CHARGE[bank] / fresh, 3),
            'realised_own_charge': rewrite,
            'realised_ratio': round(ratio, 3),
            'required_rate_posted': CHARGE_REQUIRED[bank],
            'own_round0_rate': out['by_bank'][bank]['Own']['round0_rate'],
            'proof_round0_rate': out['by_bank'][bank]['Proof']['round0_rate'],
            'own_verdict': fresh_charge_verdict(
                out['by_bank'][bank]['Own']['round0_rate'], bank),
            'proof_verdict': fresh_charge_verdict(
                out['by_bank'][bank]['Proof']['round0_rate'], bank),
            # Descriptive only: the same threshold rebuilt from the realised charge ratio and the
            # bank's forecast fresh rate. The frozen verdict above uses the posted threshold.
            'forecast_fresh_rate': round(bank_fresh_rate, 6),
            'required_rate_from_realised_ratio': round(ratio * bank_fresh_rate, 6),
        }

    mle = forecast_expected(detail, population, 1.0)
    out['forecast'] = {
        'posted_beta_expected': forecast['expected'],
        'forecast_json_predictive': [forecast['predictive']['lo95'], forecast['predictive']['hi95']],
        'forecast_post_wrote': '73 to 101 in the 319 comment; the committed draw lower percentile is the value above',
        'mle_expected_single_draw': round(mle, 2),
        'mle_by_bank': {b: round(forecast_expected(detail, [r for r in population
                                                           if r['bank'] == b], 1.0), 2)
                        for b in BANKS},
        'call_matched': {arm: {'solve3': pooled[arm]['solve3'],
                               'verdict': fresh_call_verdict(pooled[arm]['solve3'])}
                         for arm in ('Own', 'Proof')},
        'charge_matched': {b: {arm.lower(): {
            'round0_passed': out['by_bank'][b][arm]['round0_passed'],
            'round0_rate': out['by_bank'][b][arm]['round0_rate'],
            'required_rate': CHARGE_REQUIRED[b],
            'verdict': out['charge'][b]['%s_verdict' % arm.lower()]}
            for arm in ('Own', 'Proof')} for b in BANKS},
    }
    # Declared sensitivity, fixed in the 319 issue before the read: the co-primary is on
    # call-matched attempts, so a block that hit the output cap enters as unsolved; report the
    # same contrast over attempts whose Own and Proof blocks both finished (cannot change the
    # frozen verdict).
    gens_by_bank = {b: rloop.gen_done(work, b, False) for b in BANKS}
    keep, trunc = [], {arm: 0 for arm in ARMS}
    for row in population:
        bank = row['bank']
        keys = {arm: (arm, row['theorem'], row['sample'], 0) for arm in ARMS}
        for arm in ARMS:
            g = gens_by_bank[bank].get(keys[arm])
            if g is None or g.get('finish_reason') != 'stop':
                trunc[arm] += 1
        g_own = gens_by_bank[bank].get(keys['Own'])
        g_proof = gens_by_bank[bank].get(keys['Proof'])
        if g_own and g_proof and g_own.get('finish_reason') == 'stop' \
                and g_proof.get('finish_reason') == 'stop':
            keep.append(row)
    diff = sum(1 for r in keep
               if any(p for (p, _, _, _) in rloop.cell_trajectory(cells[r['bank']],
                                                                  (r['theorem'], r['sample'], 'Own'), 1))
               and not any(p for (p, _, _, _) in rloop.cell_trajectory(cells[r['bank']],
                                                                      (r['theorem'], r['sample'], 'Proof'), 1)))
    diff -= sum(1 for r in keep
                if any(p for (p, _, _, _) in rloop.cell_trajectory(cells[r['bank']],
                                                                   (r['theorem'], r['sample'], 'Proof'), 1))
                and not any(p for (p, _, _, _) in rloop.cell_trajectory(cells[r['bank']],
                                                                        (r['theorem'], r['sample'], 'Own'), 1)))
    out['truncation_sensitivity'] = {
        'truncated_blocks_by_arm': trunc,
        'paired_attempts_both_completed': len(keep),
        'own_minus_proof_pp_point': round(100.0 * diff / len(keep), 3) if keep else None,
        'note': 'point difference over attempts whose Own and Proof blocks both finished; '
                'reported beside the frozen verdict, cannot change it (declared on 319 before the read)',
    }
    out['status'] = 'COMPLETE'
    Path(args.out).write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(out['forecast'], indent=1))
    return 0


def self_test():
    assert fresh_call_verdict(102) == 'clears the fresh draw'
    assert fresh_call_verdict(101) == 'matches the fresh draw'
    assert fresh_call_verdict(73) == 'matches the fresh draw'
    assert fresh_call_verdict(72) == 'worse than the fresh draw'
    assert fresh_charge_verdict(0.346, 'goedel-minif2f').startswith('clears')
    assert fresh_charge_verdict(0.345, 'goedel-minif2f').startswith('does not')
    assert fresh_charge_verdict(0.042, 'goedel-proofnet').startswith('clears')
    assert charge(1000, 4000) == 4300.0
    rows = [{'bank': 'goedel-minif2f', 'theorem': 'a'},
            {'bank': 'goedel-minif2f', 'theorem': 'b'}]
    detail = {'goedel-minif2f/a': {'k': 8, 'n': 16}, 'goedel-minif2f/b': {'k': 0, 'n': 16}}
    assert abs(forecast_expected(detail, rows, 1.0) - 0.5) < 1e-12
    # three independent draws, p = 1/2 each: 1 - (1/2)^3 = 0.875
    assert abs(forecast_expected(detail, rows[:1], 3.0) - 0.875) < 1e-12
    print('self-test ok')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', help='the frozen 319 work folder')
    parser.add_argument('--forecast', default=str(Path(__file__).with_name('fresh-forecast.json')),
                       help='the pre-read fresh-draw forecast (committed copy)')
    parser.add_argument('--out', default='read.json')
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test:
        self_test()
    elif not args.work:
        parser.error('--work is required')
    else:
        sys.exit(read(args))
