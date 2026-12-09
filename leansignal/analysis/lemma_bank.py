"""Saved whole-proof attempts of the development banks and the lemma-label files read from them."""
import collections
import glob
import json
from pathlib import Path

from leansignal.harness.rollouts import full_code, read_jsonl

ROOT = 'data'
BANKS = {
    'goedel-minif2f': dict(run=ROOT + '/002-rollouts-v2-20261114', features=ROOT + '/002-features-v2-20261114/bank/valid'),
    'goedel-proofnet': dict(run=ROOT + '/038-proofnet-valid-20261114', features=ROOT + '/038-features-20261114/bank/valid'),
    'goedel-leanworkbook': dict(run=ROOT + '/129-lean-workbook/bank', features=ROOT + '/129-lean-workbook/features/valid'),
    'deepseek-minif2f': dict(run=ROOT + '/054-second-prover-valid-20261114',
                             features=ROOT + '/054-features-20261114/valid/bank/valid'),
}
SPLIT = 'valid'
PORTFOLIO = ['norm_num', 'simp', 'linarith', 'positivity', 'omega', 'decide', 'nlinarith', 'aesop']


def attempts(bank):
    run = Path(BANKS[bank]['run'])
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    for gen_path in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        name = gen_path.stem
        if theorems[name]['split'] != SPLIT:
            raise SystemExit('refusing a non-development theorem: ' + name)
        for g in read_jsonl(gen_path):
            if g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(theorems[name]['lean4_code'], g['text'])
            if code is None:
                continue
            yield name, theorems[name].get('theorem', name), g['sample'], code


def lemma_text(h):
    return (h['binders'] + ' : ' if h['binders'] else '') + h['statement']


def load_instances(work, bank):
    return [json.loads(x) for x in open(Path(work) / ('instances-%s.jsonl' % bank))]


def results(work, bank):
    """All check lines from every round, by key."""
    by = collections.defaultdict(list)
    for p in sorted(glob.glob(str(Path(work) / 'lean' / bank / '*' / 'out-*.jsonl'))):
        for line in open(p):
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            by[r['key']].append(r)
    return by


def key_of(bank, r):
    return '%s/%s/%d/%d' % (bank, r['theorem'], r['sample'], r['have'])
