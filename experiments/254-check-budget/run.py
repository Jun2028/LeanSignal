#!/usr/bin/env python3
"""Pi (254): the check-cap frontier on C's three banks, and C's CPU contrast under it.

Design and constants are frozen in PLAN.md / freeze.json before this runs. Three parts:

  1. frontier   per bank and cap: solved theorems, verifier CPU-s, CPU per solved theorem, with
                theorem-clustered intervals, and the two caps the fixed rules select.
  2. bill       where the measured verifier CPU-s go (exploratory, read before the freeze).
  3. cap replay C's frozen CPU-budget replay (U/fresh at 16 equivalents) with capped costs and
                capped verdicts at `300` (join gate), `no_loss` and `half_bill`.

Writes analysis.json; refuses to overwrite it. Inputs are P's loader (C revision 2 without the
generation rows), so Part 1 and Part 3 read the same per-theorem record.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'experiments' / '224-verifier-currency'))

import currency as C  # noqa: E402  frozen C constants and replay primitives
import loader as L  # noqa: E402
from leansignal.analysis import check_budget as K  # noqa: E402
from leansignal.studies import reformalise as r1  # noqa: E402

ORDERINGS = 200
MODE = 'cpu'
EQUIVALENTS = 16
CAP_JOIN = 300.0
POLICIES = (('U', 'fresh'), ('R', 'fresh'), ('U', 'R'))
LABELS = C.LABELS


def say(*args):
    print(*args, flush=True)


def frontier_part(caps_frozen, data_by_bank, kinds_by_bank, diag_by_bank):
    out = {}
    for bank in C.BANKS:
        data = data_by_bank[bank]
        plain = [dict(cost=d['cpu'], passed=d['y'], check=d['check'])
                 for _, d in sorted(data.items())]
        table = K.frontier(plain, caps=caps_frozen)
        ci = K.bootstrap_frontier(plain, caps=caps_frozen, reps=r1.BOOT,
                                  seed=r1.seed_of('cap-boot', bank))
        noisy = {}
        for scale in (0.8, 1.2):
            scaled = [dict(cost=[c * scale for c in t['cost']], passed=t['passed'], check=t['check'])
                      for t in plain]
            noisy[str(scale)] = K.frontier(scaled, caps=caps_frozen)
        out[bank] = dict(diag=diag_by_bank[bank], table=table, chosen=K.choose_caps(table),
                         ci=ci, cost_sensitivity=noisy, bill=K.bill(plain),
                         kinds={k: dict(n=len(v), quantiles=K.quantiles(v), total=sum(v))
                                for k, v in sorted(kinds_by_bank[bank].items())})
        say('  frontier %-22s solved %d/%d  no_loss %.0f  half_bill %s'
            % (bank, table['ref']['solved'], table['theorems'], out[bank]['chosen']['no_loss'],
               out[bank]['chosen']['half_bill']))
    return out


def cap_replay(cap, data_by_bank):
    """C's CPU replay at one cap: per-theorem score per policy, RNG stream identical to C's."""
    scores, spend = {}, {}
    for bank in C.BANKS:
        per, per_spend = {}, {}
        for name, t in sorted(data_by_bank[bank].items()):
            rng = np.random.default_rng(r1.seed_of('f1-replay', bank, name))
            budget = K.capped_budget(t['cpu'], cap, equivalents=EQUIVALENTS, samples=r1.SAMPLES)
            acc = {'fresh': 0.0, 'R': 0.0, 'U': 0.0}
            used = dict(acc)
            for _ in range(ORDERINGS):
                seq = C.sequences(t, rng)          # one draw per ordering, C's exact stream
                for pol, items in seq.items():
                    solved, _g, _calls, cpu = C.walk(K.cap_items(items, cap), budget, MODE, 0.0)
                    acc[pol] += solved
                    used[pol] += cpu
            per[name] = {pol: v / ORDERINGS for pol, v in acc.items()}
            per_spend[name] = {pol: v / ORDERINGS for pol, v in used.items()}
        scores[bank] = per
        spend[bank] = per_spend
        say('  replay cap %-5.0f %-22s done' % (cap, bank))
    return scores, spend


def contrasts(scores):
    out = {}
    for pa, pb in POLICIES:
        for label, banks in LABELS:
            out.setdefault('%s-%s|%s|%d|0' % (pa, pb, MODE, EQUIVALENTS), {})[label] = \
                r1.bootstrap(scores, pa, pb, banks, seed=r1.seed_of('cap-boot-c', label, pa, pb))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', type=Path, default=HERE / 'analysis.json')
    args = parser.parse_args(argv)
    if args.out.exists():
        raise SystemExit('refusing to overwrite ' + str(args.out))

    frozen = json.load(open(HERE / 'freeze.json'))
    caps = [float(c) for c in frozen['frozen']['caps']]
    if tuple(caps) != tuple(K.CAPS):
        raise SystemExit('cap grid drifted from the module')

    data_by_bank, kinds_by_bank, diag_by_bank = {}, {}, {}
    for bank in C.BANKS:
        data_by_bank[bank], kinds_by_bank[bank], diag_by_bank[bank] = L.load(bank)
        say('loaded %-22s %s' % (bank, diag_by_bank[bank]))
    part1 = frontier_part(caps, data_by_bank, kinds_by_bank, diag_by_bank)

    chosen = {bank: part1[bank]['chosen'] for bank in C.BANKS}
    replay_caps = sorted({CAP_JOIN} | {c for ch in chosen.values() for c in ch.values() if c})
    part3 = {}
    for cap in replay_caps:
        scores, spend = cap_replay(cap, data_by_bank)
        part3[str(cap)] = dict(contrasts=contrasts(scores), spend=spend)

    published = json.load(open(ROOT / 'experiments' / '224-verifier-currency' /
                               'currency.json'))['contrasts']['U-fresh|cpu|%d|0' % EQUIVALENTS]
    gate = {}
    for label in ('sealed', 'goedel'):
        got = part3[str(CAP_JOIN)]['contrasts']['U-fresh|cpu|%d|0' % EQUIVALENTS][label]
        want = published[label]
        gate[label] = dict(recomputed=got['point_pp'], published=want['point_pp'],
                           delta=got['point_pp'] - want['point_pp'],
                           lo_recomputed=got['lo_pp'], hi_recomputed=got['hi_pp'],
                           lo_published=want['lo_pp'], hi_published=want['hi_pp'])
        if abs(got['point_pp'] - want['point_pp']) > 1e-6:
            raise SystemExit('cap-300 replay does not reproduce C: %s %r vs %r'
                             % (label, got['point_pp'], want['point_pp']))

    out = dict(part1=part1, part2={b: part1[b]['bill'] for b in C.BANKS}, part3=part3,
               chosen=chosen, replay_caps=replay_caps, join_gate=gate, mode=MODE,
               equivalents=EQUIVALENTS, orderings=ORDERINGS, boot=r1.BOOT,
               c_revision=json.load(open(ROOT / 'experiments' / '224-verifier-currency' /
                                         'currency.json')).get('revision'))
    args.out.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    say('wrote', args.out)
    for bank in C.BANKS:
        t, ch = part1[bank]['table'], chosen[bank]
        say('%-22s ref %3d solved / %8.0f CPU-s  no_loss %5.1f  half_bill %s'
            % (bank, t['ref']['solved'], t['ref']['cpu'], ch['no_loss'], ch['half_bill']))
    for label in ('sealed', 'goedel'):
        say('join %-7s got %+0.4f published %+0.4f' % (label, gate[label]['recomputed'],
                                                        gate[label]['published']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
