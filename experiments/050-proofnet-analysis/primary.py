#!/usr/bin/env python3
"""036's primary-bank rule applied to ProofNet# valid (PLAN.md section 1).

  --sim S       internal_signals.py simulate output on ProofNet# valid (labels and lengths only)
  --screen C    038 screen.py output on the finished ProofNet# bank (text only)
  --minif2f R   036 report.json (miniF2F-valid's verdict and P(0.70, M))
  [--inspected-clean]  the 038 record documents that an eye inspection of a triggered screen found
                       no first-bank corruption (038's stop rule)
  --self-test

Conditions 2-4 of 036 section 3 run unchanged through 036's own `primary_rule`; condition 1 is the
bank's own corruption screen, 038's stop rule. Prints and writes JSON; reads no verify file itself.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'experiments' / '036-clean-valid-health'))
from health import MODEST_AUROC, nearest_power, primary_rule  # noqa: E402  (036's frozen rule)

GARBAGE_MAX = 0.10   # 038 stop rule: more than 10% of samples carry garbage


def screen_ok(screen, inspected_clean=False):
    """038's stop rule, read mechanically: triggered by any all-degenerate theorem or > 10% garbage.
    A triggered screen passes only if the 038 eye inspection found no first-bank corruption."""
    garbage = screen['garbage'] / max(1, screen['samples'])
    triggered = bool(screen['all_degenerate_theorems']) or garbage > GARBAGE_MAX
    return dict(garbage_share=garbage, all_degenerate_theorems=len(screen['all_degenerate_theorems']),
                triggered=triggered, inspected_clean=inspected_clean,
                ok=(not triggered) or inspected_clean)


def decide(sim_doc, screen, minif2f_report, inspected_clean=False):
    bank = sim_doc['bank']
    if bank.get('family') != 'proofnet':
        raise SystemExit('the simulation is not on the proofnet family')
    sim = sim_doc['simulation']
    sc = screen_ok(screen, inspected_clean)
    m = sim['pool_mixed_theorems']
    rule = primary_rule(sim, sc['ok'], m)
    p_pn = nearest_power(sim, MODEST_AUROC, m)[0]
    mini = minif2f_report['primary_bank']
    p_mini = mini['checks']['power_at_modest']['value']
    if mini['minif2f_stays_primary']:
        primary, why = 'miniF2F-valid', 'miniF2F-valid passed its own rule (036)'
    elif all(c['ok'] for c in rule['checks'].values()):
        primary, why = 'ProofNet# valid', 'miniF2F-valid failed and ProofNet# valid passes conditions 1-4'
    else:
        better = p_pn is not None and p_mini is not None and p_pn > p_mini
        primary = 'ProofNet# valid' if better else 'miniF2F-valid'
        why = 'both banks fail: larger P(0.70, M) is primary, a tie goes to miniF2F; C4 underpowered on both'
    return dict(theorems=bank['theorems'], screen=sc, proofnet_rule=rule,
                power_at_modest=dict(proofnet=p_pn, minif2f=p_mini),
                minif2f_stays_primary=mini['minif2f_stays_primary'], primary=primary, reason=why)


def self_test():
    def sim(floor, power):
        return dict(bank=dict(family='proofnet', theorems=154), simulation=dict(
            floor=dict(auroc=floor), pool_mixed_theorems=30,
            power={'%.2f' % a: {str(k): dict(power=power) for k in (6, 18, 50, 100)} for a in (0.7, 0.75, 0.9)}))
    clean = dict(samples=2464, garbage=10, all_degenerate_theorems=[])
    mini = dict(primary_bank=dict(minif2f_stays_primary=False, checks=dict(power_at_modest=dict(value=1.0))))
    assert decide(sim(0.75, 0.9), clean, mini)['primary'] == 'ProofNet# valid'
    # no floor: ProofNet# fails; both fail and miniF2F has the larger P(0.70, M)
    assert decide(sim(None, 0.9), clean, mini)['primary'] == 'miniF2F-valid'
    # floor above 0.90 fails condition 2
    assert decide(sim(0.95, 1.0), clean, mini)['primary'] == 'miniF2F-valid'
    # a triggered screen fails condition 1 unless the 038 inspection cleared it
    bad = dict(clean, all_degenerate_theorems=['x'])
    assert decide(sim(0.75, 0.9), bad, mini)['primary'] == 'miniF2F-valid'
    assert decide(sim(0.75, 0.9), bad, mini, inspected_clean=True)['primary'] == 'ProofNet# valid'
    assert screen_ok(dict(clean, garbage=300))['triggered']
    print('self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--sim', type=Path)
    ap.add_argument('--screen', type=Path)
    ap.add_argument('--minif2f', type=Path, default=ROOT / 'experiments/036-clean-valid-health/report.json')
    ap.add_argument('--inspected-clean', action='store_true')
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if not (a.sim and a.screen and a.out):
        ap.error('--sim, --screen and --out are required')
    out = decide(json.loads(a.sim.read_text()), json.loads(a.screen.read_text()),
                 json.loads(a.minif2f.read_text()), a.inspected_clean)
    a.out.write_text(json.dumps(out, indent=1) + '\n')
    print(json.dumps(dict(primary=out['primary'], reason=out['reason']), indent=1))


if __name__ == '__main__':
    sys.exit(main())
