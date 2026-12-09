#!/usr/bin/env python3
"""Reduce R1's work folder to per-block rows without text (run after the record merges).

usage: reduce.py <work> <out_dir> <scripts_dir>
Writes <out_dir>/blocks-<bank>.jsonl: one row per generated block with tokens, finish reason,
verdict, and the near-copy similarity to the attempt's own final block (None: no new closed block).
The generated text in <work> can then be deleted.
"""
import json
from pathlib import Path
import sys

work, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, sys.argv[3])
import reformalise as R  # noqa: E402
from rollouts import read_jsonl  # noqa: E402

out.mkdir(parents=True, exist_ok=True)
for bank in R.BANKS:
    run = Path(R.BANKS[bank]['run'])
    bnds = R.load_boundaries(work, bank)
    ver = {}
    for r in read_jsonl(work / ('verify-%s.jsonl' % bank)):
        ver.setdefault((r['theorem'], r['sample'], r['k']), r)
    texts = {}
    dest = out / ('blocks-%s.jsonl' % bank)
    if dest.exists():
        raise SystemExit(str(dest) + ' exists')
    for (name, s, k), g in sorted(R.gen_done(work, bank).items()):
        if (name, s) not in texts:
            for x in read_jsonl(run / 'gen' / R.SPLIT / (name + '.jsonl')):
                texts.setdefault((name, x['sample']), x['text'])
        orig = texts[(name, s)]
        pre = R.prefix_of(bnds[(name, s)], orig)
        nb = R.new_block(pre + g['text'], len(pre)) if g['finish_reason'] == 'stop' else None
        _, last = R.last_block(orig)
        v = ver.get((name, s, k), {})
        R.write_line(dest, dict(theorem=name, sample=s, k=k, input_tokens=g['input_tokens'],
                                prefix_tokens=g['prefix_tokens'], output_tokens=g['output_tokens'],
                                finish_reason=g['finish_reason'], kind=v.get('kind'), passed=v.get('passed'),
                                cpu=v.get('cpu'), similarity=R.similarity(nb, last.group(1)) if nb is not None else None))
    print(bank, 'done')
