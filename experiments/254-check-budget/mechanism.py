#!/usr/bin/env python3
"""Pi (254), post hoc mechanism: reuse's passing candidates cost more to verify.

Read after the frozen analysis, not pre-registered. C's call currency counts a check as one; its CPU
currency shows U spending more per theorem. This asks where the difference sits: among *passing*
checks only, are the U arm's blocks more expensive to elaborate than the fresh samples?

Writes mechanism.json; refuses to overwrite it. Same frozen banks and loader as the record.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / 'experiments' / '224-verifier-currency'))

import currency as C  # noqa: E402
import loader as L  # noqa: E402
from leansignal.analysis import check_budget as K  # noqa: E402

FRESH = (5.0, 17.0, 20.0)
BLOCK = (5.0, 17.0, 20.0)


def passing_costs(bank):
    data, _, diag = L.load(bank)
    fresh, block = [], []
    for t in data.values():
        fresh.extend(c for c, p in zip(t['cpu'], t['y']) if p)
        for rows in t['blocks'].values():
            block.extend(cpu for _g, _p, ok, cpu, _chk in rows if ok)
    return fresh, block, diag


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--out', type=Path, default=HERE / 'mechanism.json')
    args = parser.parse_args(argv)
    if args.out.exists():
        raise SystemExit('refusing to overwrite ' + str(args.out))
    out = {}
    for bank in C.BANKS:
        fresh, block, diag = passing_costs(bank)
        out[bank] = dict(
            theorems=diag['theorems'],
            fresh=dict(n=len(fresh), quantiles=K.quantiles(fresh, (0.5, 0.9)),
                       share_at={str(c): sum(1 for x in fresh if x <= c) / len(fresh) for c in FRESH}),
            blocks=dict(n=len(block), quantiles=K.quantiles(block, (0.5, 0.9)),
                        share_at={str(c): sum(1 for x in block if x <= c) / len(block) for c in BLOCK}),
        )
    args.out.write_text(json.dumps(out, indent=1, sort_keys=True) + '\n')
    print('wrote', args.out)
    for bank, v in out.items():
        f, b = v['fresh'], v['blocks']
        print('%-22s fresh p50 %.1f p90 %.1f  <=5s %.1f%% | blocks p50 %.1f p90 %.1f  <=5s %.1f%%'
              % (bank, f['quantiles']['p50'], f['quantiles']['p90'], 100 * f['share_at']['5.0'],
                 b['quantiles']['p50'], b['quantiles']['p90'], 100 * b['share_at']['5.0']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
