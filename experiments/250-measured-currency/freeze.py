#!/usr/bin/env python3
"""Regenerate freeze.json for experiment 250 (G3): hashes of the code, inputs and request plan.

Run before the GPU job: `python3 experiments/250-measured-currency/freeze.py`. It writes the file
in place; it reads no outcome and computes no contrast.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from leansignal.studies import measured_currency as mc

HERE = Path(__file__).resolve().parent


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manifest(base, paths):
    rows = sorted('%s %s\n' % (Path(p).relative_to(base), sha(p)) for p in paths)
    return dict(files=len(rows), sha256=hashlib.sha256(''.join(rows).encode()).hexdigest())


def main():
    banks = {}
    for bank, cfg in mc.r1.BANKS.items():
        run = Path(cfg['run'])
        banks[bank] = dict(
            bank_json=sha(run / 'bank.json'), protocol_json=sha(run / 'protocol.json'),
            gen_valid=manifest(run, sorted((run / 'gen' / 'valid').glob('*.jsonl'))),
            verify_valid=manifest(run, sorted((run / 'verify' / 'valid').glob('*.jsonl'))))
    sel = mc.selection()
    code = {'measured_currency': 'leansignal/studies/measured_currency.py',
            'gpu_currency': 'leansignal/studies/gpu_currency.py',
            'reformalise': 'leansignal/studies/reformalise.py',
            'reformalise_f1': 'leansignal/studies/reformalise_f1.py'}
    freeze = dict(
        date='2026-11-24',
        code={k: sha(ROOT / v) for k, v in code.items()},
        frozen=dict(
            selection=dict(n_theorems=mc.N_THEOREMS, m_u=mc.M_U,
                           plan_sha256={k: mc.plan_hash(v) for k, v in sel.items()},
                           seed='seed_of("measured-currency","select",bank,theorem)'),
            batches=dict(seed='seed_of("measured-currency","batch")', full_batches_only=True,
                         batch={'goedel': 18, 'deepseek': 7}),
            protocol='each bank protocol.json: T=1.0, top_p=0.95, '
                     'max_tokens=max_model_len-input, prefix caching off',
            measurement='RequestMetrics: primary service_s = finished_time - first_scheduled_time; '
                        'queue, prefill, decode, model_forward reported',
            price_form='service_s = a*generated + b*prefilled + '
                       'd*generated*(prefilled+generated/2)/1e6, OLS without intercept, per model',
            fallback='if a<=0 or b<=0 or d<=0: per-arm measured mean service seconds',
            budget=mc.BUDGET, charge=mc.CHARGE, replicates=mc.REPS,
            bootstrap='theorem-clustered paired, 2000 replicates, 95% percentile',
            reading='descriptive; F1 verdict stands; no paper number changes; no abstract number moves',
            join='token replay must reproduce F1 analysis.json totals to <1e-6 theorem before output',
            models={k: v['path'] for k, v in mc.MODELS.items()},
            gpu_job=dict(gpus=1, walltime_hours=2, work='work/g3/work2')),
        inputs=dict(
            banks=banks,
            boundaries={p.name: sha(p) for p in sorted(mc.R1_WORK.glob('boundary-*.jsonl'))},
            f1=dict(analysis=sha(mc.F1 / 'analysis.json'),
                    blocks=manifest(mc.gc.BLOCKS, sorted(mc.gc.BLOCKS.glob('blocks-*.jsonl'))))))
    (HERE / 'freeze.json').write_text(json.dumps(freeze, indent=1) + '\n')
    print('code %s' % freeze['code']['measured_currency'])
    for k, v in freeze['frozen']['selection']['plan_sha256'].items():
        print('plan %-9s %s' % (k, v))


if __name__ == '__main__':
    main()
