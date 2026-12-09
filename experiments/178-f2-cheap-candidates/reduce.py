#!/usr/bin/env python3
"""Reduce F2's work folder to per-candidate rows without text (run after the record merges).

usage: python3 experiments/178-f2-cheap-candidates/reduce.py <work> <out_dir>   (from the repository root)
Writes <out_dir>/candidates-<arm>.jsonl: tokens, finish reason, verdict kind, CPU, and for cut
blocks whether a new closed Lean block was written and its similarity to the attempt's own final
block. The gen-*.jsonl files (generated text) can then be deleted.
"""
import sys
from pathlib import Path

from leansignal.studies import reformalise as r1
from leansignal.studies import reformalise_f2 as f2

work, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
for arm in f2.ARMS:
    dest = out / ('candidates-%s.jsonl' % arm)
    if dest.exists():
        raise SystemExit(str(dest) + ' exists')
    gens, ver = f2.load_arm(work, arm)
    bank = f2.source(arm)
    bnds = {} if arm == f2.NONCOT else r1.load_boundaries(work, arm)
    orig = {}
    if arm != f2.NONCOT:
        for name, att in f2.bank_gens(bank, {n for n, _ in bnds}).items():
            for s, g in att.items():
                orig[(name, s)] = g['text']
    for (name, s, k), g in sorted(gens.items()):
        v = ver.get((name, s, k), {})
        row = dict(theorem=name, sample=s, k=k, input_tokens=g['input_tokens'], prefix_tokens=g['prefix_tokens'],
                   output_tokens=g['output_tokens'], finish_reason=g['finish_reason'], kind=v.get('kind'),
                   passed=v.get('passed'), cpu=v.get('cpu'), code_sha256=v.get('code_sha256'))
        if arm != f2.NONCOT and g['finish_reason'] == 'stop':
            pre = bnds[(name, s)]['prefix_text']
            nb = r1.new_block(pre + g['text'], len(pre) - len(f2.FORCED))
            _, last = r1.last_block(orig[(name, s)])
            row['new_block'] = nb is not None
            row['similarity'] = r1.similarity(nb, last.group(1)) if nb is not None else None
        r1.write_line(dest, row)
    print(arm, len(gens), flush=True)
