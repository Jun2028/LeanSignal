#!/usr/bin/env python3
"""P320 boundary pre-flight: run the test's CPU `boundary` phase on an existing run, read-only.

The test's `boundary` phase runs after the 720-sample fresh arm and its Lean verification, so a
failure there would stall the test near the compute window's end. This script re-runs the same
functions (`scope`, `token_boundary`, `apply_chat_template`) on a run that already has generations
and writes nothing. It was first run on the valid pilot (171 samples, outside the primary) on
2026-11-25 before any test sample existed; the record is in [dev_log.md](dev_log.md).

Usage, in the study container (tokenizer needs transformers):

    python3 experiments/320-mobench-retest/preflight_boundary.py \
        --run work/p320/pilot --split valid \
        --model models/Goedel-LM__Goedel-Prover-V2-8B

Exit status is 0 only when every row re-tokenises to its stored `prompt_tokens`, every in-scope
boundary is token-exact, and no prompt+prefix exceeds the protocol's context.
"""
import argparse
import collections
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from leansignal.harness.rollouts import read_jsonl  # noqa: E402
from leansignal.studies.reformalise import scope, token_boundary  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--run', required=True, help='run dir with bank.json and gen/<split>/')
    ap.add_argument('--split', default='valid')
    ap.add_argument('--model', required=True, help='pinned prover checkpoint dir')
    args = ap.parse_args(argv)

    from transformers import AutoTokenizer
    run, split = Path(args.run), args.split
    th = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    proto = json.loads((run / 'protocol.json').read_text())['generation']
    max_len = proto['max_model_len']
    tok = AutoTokenizer.from_pretrained(args.model, local_files_only=True)

    def decode(ids):
        return tok.decode(ids, skip_special_tokens=True)

    c, bad = collections.Counter(), []
    for name in sorted(th):
        gens = {r['sample']: r for r in read_jsonl(run / 'gen' / split / (name + '.jsonl'))}
        for s, g in sorted(gens.items()):
            ids_p = tok.apply_chat_template([{'role': 'user', 'content': th[name]['prompt']}],
                                            tokenize=True, add_generation_prompt=True)
            c['rows'] += 1
            if len(ids_p) != g['prompt_tokens']:
                c['prompt_mismatch'] += 1
                bad.append((name, s, 'prompt_tokens', len(ids_p), g['prompt_tokens']))
            ok, why, b = scope(g)
            if not ok:
                c['out_' + why] += 1
                continue
            c['in_scope'] += 1
            j, _, exact = token_boundary(decode, g['token_ids'], g['text'], b)
            c['prefix_tokens'] += j
            if exact:
                c['exact'] += 1
            else:
                c['inexact'] += 1
                bad.append((name, s, 'inexact', j, b))
            if len(ids_p) + j >= max_len:
                c['over_context'] += 1
                bad.append((name, s, 'over_context', len(ids_p), j))
    print(json.dumps({'run': str(run), 'split': split, 'counts': dict(c),
                      'n_bad': len(bad), 'bad': bad[:10]}, indent=1))
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
