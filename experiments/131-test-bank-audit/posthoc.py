#!/usr/bin/env python3
"""Post hoc, descriptive computations of 131 on the used miniF2F-test banks (strategy exception, 2026-11-15).

Calls frozen code unchanged; computes only the exception's two items.

  headroom --run R --split test --out F
      scripts/early_abort.py: load_bank(R, split, 16) then headroom(theorems, boot=2000), as 006.
      With --split valid --reference 006/valid-clean.json, checks the call path reproduces 006.
  between --run TR --features TF --eval-run ER --eval-features EF --encoder MINILM --layer L
          --freeze 107/freeze.json --exclude 051/public-solutions.json --overlap overlap.json --out F
      scripts/dissociation_test.py: the frozen run's loading, fits and B1-B3 (part_between), on the full test
      bank (a check against the frozen run's test.json) and on the clean subset of overlap.json, as part_public
      does for the unlisted theorems. Only B1-B3 keys are written.
"""
import argparse
import json
import os
import resource
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import early_abort as ea  # noqa: E402

B_KEYS = ('never', 'solvable', 'always', 'prompt', 'statement', 'statement_text', 'prompt_minus_statement',
          'prompt_minus_statement_text')
D_KEYS = ('B1_strong_between_signal', 'B2_beyond_statement', 'B3_beyond_statement_text', 'rule', 'rule_B3')


def compute(started, cpu0):
    return dict(host=os.uname().nodename, wall_seconds=round(time.monotonic() - started, 1),
                cpu_seconds=round(time.process_time() - cpu0, 1),
                peak_rss_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024),
                gpu_seconds=0, api_calls=0, lean_processes=0)


def cmd_headroom(a):
    started, cpu0 = time.monotonic(), time.process_time()
    theorems, report = ea.load_bank(a.run, a.split, 16, sealed_ok=a.split != 'valid')
    if report['incomplete_excluded']:
        raise SystemExit('incomplete bank: %d theorems' % len(report['incomplete_excluded']))
    out = dict(script='experiments/131-test-bank-audit/posthoc.py headroom',
               early_abort_sha256=ea.sha_file(ROOT / 'scripts' / 'early_abort.py'), split=a.split, bank=report,
               headroom=ea.headroom(theorems, boot=2000),
               label='post hoc, descriptive, computed after the sealed analyses' if a.split != 'valid' else
               'call-path check on valid')
    if a.reference:
        ref = json.loads(a.reference.read_text())['headroom']
        got = json.loads(json.dumps(out['headroom'], default=float))
        out['reproduces_reference'] = got == json.loads(json.dumps(ref, default=float))
        if not out['reproduces_reference']:
            raise SystemExit('headroom differs from %s' % a.reference)
    out['compute'] = compute(started, cpu0)
    a.out.write_text(json.dumps(out, indent=1, default=float) + '\n')
    h = out['headroom']
    print(json.dumps(dict(split=a.split, s_max=h['s_max'], classes=h['classes'], gate=h['gate'],
                          reproduces=out.get('reproduces_reference')), indent=1, default=float))


def keep_b(d):
    out = {k: d[k] for k in B_KEYS if k in d}
    out['decision'] = {k: d['decision'][k] for k in D_KEYS if k in d['decision']}
    return out


def cmd_between(a):
    import numpy as np
    import dissociation_test as dt
    started, cpu0 = time.monotonic(), time.process_time()
    frozen = dt.check_freeze(a.freeze, a.exclude, (None, None))
    train, trep = ea.load_bank(a.run, 'valid', a.train_pool, keep_tokens=True)
    if trep['incomplete_excluded']:
        raise SystemExit('training bank incomplete')
    tf = dt.load_features(train, a.features, layer=a.layer)
    enc = dt.check_encoder(a.encoder)
    st, _ = dt.statement_inputs(train, a.run, 'valid', a.encoder)
    evalb, erep = ea.load_bank(a.eval_run, 'test', dt.POOL, keep_tokens=True, sealed_ok=True)
    if erep['incomplete_excluded']:
        raise SystemExit('evaluation bank incomplete')
    extra = set(erep['verifier_policies']) - set(trep['verifier_policies'])
    if extra:
        raise SystemExit('evaluation labels use another verifier policy: %s' % sorted(extra))
    ef = dt.load_features(evalb, a.eval_features, layer=a.layer)
    est, _ = dt.statement_inputs(evalb, a.eval_run, 'test', a.encoder)
    if set(est) & set(st):
        raise SystemExit('evaluation names overlap the training bank')
    st = dict(st, **est)
    ste, ste_model = dt.ste_fit_apply(train, evalb, st)
    ov = json.loads(a.overlap.read_text())
    clean = set(ov['clean'])
    names = {t.name for t in evalb}
    if not clean <= names or ov['theorems'] != len(evalb):
        raise SystemExit('overlap file does not describe this bank')
    full, _ = dt.part_between(train, tf, evalb, ef, a.boot, ste=ste)
    keep = np.array([t.name in clean for t in evalb])
    sub, sf = dt.subset_by(evalb, ef, lambda t: t.name in clean)
    part, _ = dt.part_between(train, tf, sub, sf, a.boot, ste=ste[keep])
    out = dict(script='experiments/131-test-bank-audit/posthoc.py between', frozen_sha256=frozen,
               freeze=str(a.freeze), encoder_sha256=enc, layer=a.layer, train_pool=a.train_pool,
               train_bank=dict(theorems=trep['theorems']), eval_bank=dict(theorems=erep['theorems']),
               statement_text_model=ste_model, overlap=str(a.overlap), overlap_sha256=ea.sha_file(a.overlap),
               full_bank_check=keep_b(full), clean=dict(theorems=int(keep.sum()), **keep_b(part)),
               label='post hoc, descriptive, computed after the sealed analyses; B1-B3 only')
    out['compute'] = compute(started, cpu0)
    a.out.write_text(json.dumps(out, indent=1, default=float) + '\n')
    print(json.dumps(dict(full=full['decision'], clean_theorems=int(keep.sum()), clean_never=part['never'],
                          compute=out['compute']), indent=1, default=float))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)
    h = sub.add_parser('headroom')
    h.add_argument('--run', type=Path, required=True)
    h.add_argument('--split', required=True)
    h.add_argument('--reference', type=Path)
    h.add_argument('--out', type=Path, required=True)
    b = sub.add_parser('between')
    for k in ('run', 'features', 'eval_run', 'eval_features', 'encoder', 'freeze', 'exclude', 'overlap', 'out'):
        b.add_argument('--' + k.replace('_', '-'), type=Path, required=True)
    b.add_argument('--layer', type=int, required=True)
    b.add_argument('--train-pool', type=int, default=16)
    b.add_argument('--boot', type=int, default=2000)
    a = ap.parse_args()
    (cmd_headroom if a.cmd == 'headroom' else cmd_between)(a)


if __name__ == '__main__':
    sys.exit(main())
