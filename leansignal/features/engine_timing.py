#!/usr/bin/env python3
"""Time prefill and decode on the one generation engine: the measured generator currency.

Every token-currency result in this repository charges a reused prefix token at a convention
(F1 176 charges 0.3 of a generated token). This module measures the fraction instead. It times a
full batch of `max_num_seqs` requests at a controlled prompt length P and a forced output length G,
on the same engine and protocol as the bank runs, and writes one row per (P, G, repetition).

`studies/gpu_currency.py` fits `seconds = a*generated + b*prefilled + c` from these rows; `b/a` is
the measured prefix charge and `a`, `b` price every replay candidate (`c` is per-batch overhead).

Phases:
  run        (GPU) the frozen 3 x 3 grid for one model's protocol; resumable, one row per cell/rep
  self-test  (CPU) the grid, the batching and the synthetic prompt builder

Nothing here reads a bank, a verdict or Lean output. Prefix caching stays off because
`harness.engine` never shares cached prompt blocks: vLLM 0.8.5 corrupted whole theorems' samples
under prefix caching (experiment 005). Every output is forced to exactly G tokens (`min_tokens`,
`ignore_eos`) so G is not a random variable.
"""
import argparse
import json
from pathlib import Path
import random
import time

# Frozen grid: prompt tokens x forced output tokens; every cell is one full batch of max_num_seqs.
PROMPTS = (1024, 4096, 8192)
OUTPUTS = (8, 256, 2048)
REPS = 3
WARMUP = (1024, 64)   # not recorded: cudagraph capture and kernel autotune
# The two bank protocols of the re-formalisation records (max_num_seqs is the batch size timed).
PROTOCOLS = {'goedel': dict(max_model_len=40960, max_num_seqs=18),
             'deepseek': dict(max_model_len=32768, max_num_seqs=7)}
TOKEN_LO, TOKEN_HI = 1000, 30000   # ordinary vocabulary ids; no special token, no bank text


def cells():
    """The frozen cells, cheapest output length first, so a wall-time stop loses the expensive tail."""
    return [(p, g) for g in OUTPUTS for p in PROMPTS]


def prompt_ids(prompt_tokens, batch, seed):
    """`batch` synthetic prompts of exactly `prompt_tokens` ids, reproducible from the seed."""
    rng = random.Random(seed)
    return [[rng.randrange(TOKEN_LO, TOKEN_HI) for _ in range(prompt_tokens)] for _ in range(batch)]


def pending(path, reps):
    """Frozen cells and repetitions not yet in the append-only timing file."""
    done = set()
    if path.exists():
        for line in path.read_text().splitlines():
            row = json.loads(line)
            done.add((row['prompt_tokens'], row['output_tokens'], row['rep']))
    return [(p, g, r) for (p, g) in cells() for r in range(reps) if (p, g, r) not in done]


def parse_models(items):
    """[('goedel', path), ...] from repeated --model key=path; several models share one GPU job."""
    out = []
    for item in items or []:
        key, sep, path = item.partition('=')
        if not sep or key not in PROTOCOLS or not path:
            raise SystemExit('--model must be <key>=<path> with key in %s' % sorted(PROTOCOLS))
        out.append((key, path))
    if not out:
        raise SystemExit('run needs at least one --model key=path')
    return out


def run(args):
    import gc
    import torch
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine

    work = Path(args.work)
    work.mkdir(parents=True, exist_ok=True)
    for model_key, model in parse_models(args.model):
        cfg = PROTOCOLS[model_key]
        batch = cfg['max_num_seqs']
        out = work / ('timing-%s.jsonl' % model_key)
        todo = pending(out, args.reps)
        if not todo:
            print('%s complete: nothing pending' % model_key, flush=True)
            continue
        print('%s pending %d rows' % (model_key, len(todo)), flush=True)
        engine = generation_engine(model, cfg['max_model_len'], cfg['max_num_seqs'])

        def timed(prompt_tokens, output_tokens):
            params = SamplingParams(temperature=1.0, top_p=0.95, max_tokens=output_tokens,
                                    min_tokens=output_tokens, ignore_eos=True, seed=0)
            ids = prompt_ids(prompt_tokens, batch, 1000 + 31 * prompt_tokens + output_tokens)
            prompts = [{'prompt_token_ids': row} for row in ids]
            started = time.perf_counter()
            outs = engine.generate(prompts, params, use_tqdm=False)
            seconds = time.perf_counter() - started
            return seconds, sum(len(o.outputs[0].token_ids) for o in outs)

        timed(*WARMUP)   # discard: the first batch pays cudagraph capture and autotune
        meta = dict(model_key=model_key, model=str(model), batch=batch, protocol=cfg,
                    prompts=list(PROMPTS), outputs=list(OUTPUTS), reps=args.reps, warmup=list(WARMUP),
                    token_range=[TOKEN_LO, TOKEN_HI], gpu=torch.cuda.get_device_name(0),
                    prefix_caching=False)
        (work / ('timing-%s-meta.json' % model_key)).write_text(json.dumps(meta, indent=1) + '\n')
        started = time.monotonic()
        with out.open('a') as f:
            for (p, g, rep) in todo:
                if args.max_seconds and time.monotonic() - started > args.max_seconds:
                    print('stopping before walltime; rerun to resume', flush=True)
                    break
                seconds, generated = timed(p, g)
                row = dict(model_key=model_key, prompt_tokens=p, output_tokens=g, rep=rep, batch=batch,
                           seconds=seconds, generated=generated)
                f.write(json.dumps(row) + '\n')
                f.flush()
                print(json.dumps(row), flush=True)
        del engine
        gc.collect()
        torch.cuda.empty_cache()


def self_test():
    assert cells() == [(p, g) for g in OUTPUTS for p in PROMPTS]
    assert len(cells()) == len(set(cells())) == 9
    assert all(p % 1024 == 0 and g >= 8 for p, g in cells())
    for p, g in cells():
        assert p + g <= PROTOCOLS['deepseek']['max_model_len'] <= PROTOCOLS['goedel']['max_model_len']
    a = prompt_ids(64, 5, seed=7)
    b = prompt_ids(64, 5, seed=7)
    assert a == b and len(a) == 5 and all(len(row) == 64 for row in a)
    assert a != prompt_ids(64, 5, seed=8)
    assert all(TOKEN_LO <= x < TOKEN_HI for row in a for x in row)
    assert parse_models(['goedel=/m/g', 'deepseek=/m/d']) == [('goedel', '/m/g'), ('deepseek', '/m/d')]
    parsed = parser().parse_args(['run', '--work', '/w', '--model', 'goedel=/m/g', '--model', 'deepseek=/m/d'])
    assert parse_models(parsed.model) == [('goedel', '/m/g'), ('deepseek', '/m/d')]
    for bad in ([], ['goedel'], ['other=/m']):
        try:
            parse_models(bad)
        except SystemExit:
            pass
        else:
            raise AssertionError(bad)
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / 'timing-goedel.jsonl'
        assert len(pending(path, 3)) == 27
        path.write_text(json.dumps(dict(prompt_tokens=1024, output_tokens=8, rep=0)) + '\n')
        left = pending(path, 3)
        assert len(left) == 26 and (1024, 8, 0) not in left
    print('engine_timing self-test passed')


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('phase', choices=['run', 'self-test'])
    p.add_argument('--model', action='append', help='<key>=<model path>; repeat for several models')
    p.add_argument('--work')
    p.add_argument('--reps', type=int, default=REPS)
    p.add_argument('--max-seconds', type=float, default=0.0)
    return p


def main():
    p = parser()
    a = p.parse_args()
    if a.phase == 'self-test':
        return self_test()
    if not a.work:
        p.error('run needs --work')
    run(a)


if __name__ == '__main__':
    main()
