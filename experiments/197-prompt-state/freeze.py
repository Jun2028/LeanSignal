#!/usr/bin/env python3
"""Freeze hashes and the reading for 197-A1 (experiments/197-prompt-state).

Written after the label-free CPU extraction of the 61 audit-false prompts and before the one-shot
analysis. `--write` records the hashes; `--check` re-verifies them and refuses if the extraction is
incomplete or if the code that defines the reading has moved.

  python3 experiments/197-prompt-state/freeze.py --write
  python3 experiments/197-prompt-state/freeze.py --check
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

RECORD = Path(__file__).resolve().parent
REPO = RECORD.parents[1]
S = Path('data')
BANK = S / '197-misformalisation/bank-20261124b'
STATES = S / '197-misformalisation/prompt-states'
FEATURES = {'valid': S / '038-features-20261114/bank/valid', 'test': S / '145-features/bank/test'}
RUNS = {'valid': S / '038-proofnet-valid-20261114', 'test': S / '145-proofnet-test'}
FILES = {'plan': RECORD / 'PLAN.md', 'extract': RECORD / 'extract_false.py',
         'analysis': REPO / 'leansignal/analysis/prompt_truth.py',
         'labels': RECORD.parent / '197-misformalisation/labels.json',
         'check_side': REPO / 'leansignal/analysis/misformalised.py',
         'head': REPO / 'leansignal/analysis/dissociation.py',
         'auroc': REPO / 'leansignal/analysis/early_abort.py'}


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def payload():
    index = [json.loads(line) for line in (STATES / 'index.jsonl').read_text().splitlines() if line.strip()]
    if len(index) != 61:
        raise SystemExit('extraction is not complete: %d/61 rows' % len(index))
    meta = json.loads((STATES / 'extract-meta.json').read_text())
    banks = {}
    for name, run in [('false', BANK), ('valid', RUNS['valid']), ('test', RUNS['test'])]:
        banks[name] = dict(path=str(run / 'bank.json'), sha256=sha256(run / 'bank.json'),
                           theorems=len(json.loads((run / 'bank.json').read_text())['theorems']))
    feats = {}
    for split, d in FEATURES.items():
        feats[split] = dict(path=str(d), features_sha256=sha256(d.parent / 'features.json'),
                            index_sha256=sha256(d / 'index.jsonl'),
                            layers=json.loads((d.parent / 'features.json').read_text())['features']['layers'])
    return dict(
        created=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
        study='197-prompt-state',
        record=dict(file=str(RECORD.relative_to(REPO)), hashes={k: sha256(v) for k, v in FILES.items()}),
        banks=banks,
        features=feats,
        extraction=dict(index=str(STATES / 'index.jsonl'), index_sha256=sha256(STATES / 'index.jsonl'),
                        meta=str(STATES / 'extract-meta.json'), meta_sha256=sha256(STATES / 'extract-meta.json'),
                        theorems=len(index), splits=dict(
                            valid=sum(1 for r in index if r['split'] == 'valid'),
                            test=sum(1 for r in index if r['split'] == 'test')),
                        compute=meta['compute'], versions=meta['versions'], model=meta['model'],
                        dtype=meta['dtype'], device=meta['device']),
        population=dict(false=dict(valid=31, test=29), hard_true=dict(valid=123, test=125),
                        control_solved=dict(valid=28, test=29),
                        excluded=dict(audit_conflict=1, unaudited=5)),
        reading=dict(
            primary=('one-shot test transfer: train on valid false vs hard-true, score test; '
                     'H = prompt_last layer 27, 197 head (L2 logistic, C by inner 5-fold CV)'),
            helps='state AUROC point >= 0.70, low95 > 0.50, and H - best valid text baseline low95 > 0',
            no_separation='state high95 < 0.70, or H - best baseline high95 < +0.05',
            inconclusive='otherwise; report point, interval and the detection floor',
            control=('solved vs hard-true, same state/head, valid OOF must be >= 0.70 for a truth '
                     'null to be read as evidence about truth'),
            best_baseline='selected on the valid OOF read among text_length / text_tfidf / '
                          'text_tfidf_length / textbook, then applied to test'),
        join_check=dict(theorem='proofnet_Artin_exercise_10_2_4', layers=[9, 18, 27, 36],
                        cosine=[0.999991, 0.999968, 0.999909, 0.999925],
                        relative_l2=[0.004335, 0.008039, 0.013592, 0.012684]),
        commands=dict(
            extract=('python3 experiments/197-prompt-state/extract_false.py --run %s --out %s '
                     '--model models/Goedel-LM__Goedel-Prover-V2-8B '
                     '--render-model models/Goedel-LM__Goedel-Prover-V2-8B'
                     % (BANK, STATES)),
            analyse=('python3 -m leansignal.analysis.prompt_truth analyse --labels '
                     'experiments/197-misformalisation/labels.json --bank-run %s --valid-run %s '
                     '--test-run %s --features-valid %s --features-test %s --states-false %s '
                     '--out experiments/197-prompt-state/analysis.json'
                     % (BANK, RUNS['valid'], RUNS['test'], FEATURES['valid'], FEATURES['test'], STATES)),
            self_test='python3 -m leansignal.analysis.prompt_truth self-test'),
        compute=dict(extraction=meta['compute'], analysis_gpu_seconds=0, lean_processes=0,
                     api_calls=0, model_forward_pass='prompt-only, no generated tokens'),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--write', action='store_true')
    p.add_argument('--check', action='store_true')
    a = p.parse_args()
    path = RECORD / 'freeze.json'
    if a.write:
        path.write_text(json.dumps(payload(), indent=1, sort_keys=True) + '\n')
        print('wrote', path)
    elif a.check:
        frozen = json.loads(path.read_text())
        for k, v in frozen['record']['hashes'].items():
            if sha256(FILES[k]) != v:
                raise SystemExit('hash moved: ' + k)
        for k, v in frozen['features'].items():
            d = FEATURES[k]
            if sha256(d / 'index.jsonl') != v['index_sha256']:
                raise SystemExit('feature index moved: ' + k)
        if sha256(STATES / 'index.jsonl') != frozen['extraction']['index_sha256']:
            raise SystemExit('extraction index moved')
        print('freeze check passed')
    else:
        p.error('one of --write/--check is required')


if __name__ == '__main__':
    main()
