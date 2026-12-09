#!/usr/bin/env python3
"""Teacher-forced features for saved rollouts: one prefill pass per sample.

Each saved sample (prompt + generated token ids) is run once through the prover with
Hugging Face transformers. Because the model is causal, the hidden state at output
position k depends only on the prompt and the first k output tokens, so one pass gives
every prefix's features exactly as if generation had been stopped there.

Phases:
  estimate  (CPU) token totals and storage for a split's saved generations
  extract   (GPU) per-token confidence arrays and prefix hidden states, one .npz per sample
  regen     (GPU) fresh vLLM samples that record generation-time log-probabilities
  compare   (CPU) generation-time versus teacher-forced log-probabilities
  gpu-run   (GPU) regen -> extract(regen) -> compare -> extract(bank), each in a subprocess
  self-test (CPU) tiny random-weight Qwen3 and YaRN Llama: indexing, chunking, causality, nucleus, resume, depth

The feature definition below is frozen (FEATURES); change it only with a new version
string and a new output directory, never after seeing test outcomes.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from leansignal.harness.rollouts import read_jsonl, sha, write_new

FEATURES = dict(
    version='prefill-v1',
    prefixes=[512, 1024, 2048, 4096, 8192, 16384],
    extra_positions=['prompt_last', 'end'],
    # 1-based decoder layers; layer L is the output of decoder block L before the final RMSNorm
    # (HF hidden_states[L] for L < num_layers; for L = num_layers, hidden_states[-1] is post-norm).
    layers=[9, 18, 27, 36],
    token_arrays=dict(
        logprob='log p(t) under the full distribution',
        entropy='entropy (nats) of the full distribution',
        top1_logprob='log-probability of the most likely token',
        top20_mean_logprob='mean log-probability of the 20 most likely tokens (negative DeepConf token confidence)',
        mass_above='total probability of tokens strictly more likely than t; t is inside the top-p nucleus '
                   'iff mass_above < top_p',
        nucleus_logmass='log of the probability mass of the top-p nucleus (vLLM keep rule: excluded '
                        'mass of more likely tokens < top_p)'),
    top_p=0.95,
    top_k_confidence=20,
    hidden_dtype='float32',
)
HIDDEN_BYTES = 4


def quarter_layers(num_layers):
    """1-based decoder layers at a quarter, half, three quarters and all of the depth (halves round up)."""
    return [(num_layers * q + 2) // 4 for q in (1, 2, 3, 4)]


def features_for(num_layers):
    """The feature definition for a model of this depth; FEATURES itself for 36 layers."""
    layers = quarter_layers(num_layers)
    return FEATURES if layers == FEATURES['layers'] else dict(FEATURES, layers=layers)


def feature_hash(features=None):
    return sha(json.dumps(FEATURES if features is None else features, sort_keys=True))


def token_stats(logits, targets, top_p=FEATURES['top_p'], k=FEATURES['top_k_confidence']):
    """Per-row statistics of float logits [n, V] for the realised next tokens targets [n]."""
    import torch
    logp = torch.log_softmax(logits.float(), dim=-1)
    probs = logp.exp()
    tok = logp.gather(1, targets[:, None])[:, 0]
    entropy = -(probs * logp).sum(-1)
    sorted_p, _ = probs.sort(dim=-1, descending=True)
    excl = sorted_p.cumsum(-1) - sorted_p
    nucleus = (sorted_p * (excl < top_p)).sum(-1)
    p_tok = tok.exp()
    mass_above = (probs * (probs > p_tok[:, None])).sum(-1)
    top = logp.topk(min(k, logp.shape[-1]), dim=-1).values
    return dict(logprob=tok, entropy=entropy, top1_logprob=top[:, 0], top20_mean_logprob=top.mean(-1),
                mass_above=mass_above, nucleus_logmass=nucleus.log())


def nucleus_logprob(arrays, top_p=FEATURES['top_p']):
    """Log-probability under the renormalised top-p distribution (NaN outside the nucleus)."""
    import numpy as np
    lp = arrays['logprob'] - arrays['nucleus_logmass']
    return np.where(arrays['mass_above'] < top_p, lp, np.nan)


def hidden_positions(n_prompt, n_out):
    """Labelled absolute positions whose hidden states are kept; prefixes longer than the trace are absent."""
    pos = [('prompt_last', n_prompt - 1)]
    pos += [('prefix_%d' % k, n_prompt + k - 1) for k in FEATURES['prefixes'] if k <= n_out]
    if n_out > 0:
        pos.append(('end', n_prompt + n_out - 1))
    return pos


def prefill(model, prompt_ids, output_ids, chunk=2048):
    """Run one sequence; return (token arrays as float32 numpy, labels, hidden [P, L, H] float32 numpy)."""
    import numpy as np
    import torch
    device = next(model.parameters()).device
    ids = torch.tensor([list(prompt_ids) + list(output_ids)], device=device)
    n_prompt, n_out = len(prompt_ids), len(output_ids)
    labelled = hidden_positions(n_prompt, n_out)
    index = torch.tensor([p for _, p in labelled], device=device)
    blocks = model.model.layers
    layers = features_for(len(blocks))['layers']
    captured, hooks = {}, []
    for layer in layers:
        def hook(_module, _inputs, output, layer=layer):
            h = output[0] if isinstance(output, tuple) else output
            captured[layer] = h[0].index_select(0, index).float().cpu()
        hooks.append(blocks[layer - 1].register_forward_hook(hook))
    try:
        with torch.inference_mode():
            last = model.model(input_ids=ids, use_cache=False).last_hidden_state[0]
            parts = {}
            for s in range(0, n_out, chunk):
                e = min(n_out, s + chunk)
                logits = model.lm_head(last[n_prompt - 1 + s:n_prompt - 1 + e])
                stats = token_stats(logits, ids[0, n_prompt + s:n_prompt + e])
                for name, v in stats.items():
                    parts.setdefault(name, []).append(v.float().cpu())
    finally:
        for h in hooks:
            h.remove()
    arrays = {name: (torch.cat(parts[name]).numpy() if n_out else np.zeros(0, np.float32))
              for name in FEATURES['token_arrays']}
    hidden = torch.stack([captured[layer] for layer in layers], dim=1).numpy()
    return arrays, [lab for lab, _ in labelled], hidden


def cut_ids(ids, first_tokens):
    """The first `first_tokens` output ids (all if None). The model is causal, so every token array and
    prefix state inside the cut equals a full pass's; the saved hash stays that of the full ids."""
    return list(ids) if not first_tokens else list(ids)[:first_tokens]


def cut_labels(labels, n_kept, n_full):
    """A cut trace's last state is not the trace end: label it cut_<n> instead of end."""
    return labels if n_kept == n_full else [('cut_%d' % n_kept if x == 'end' else x) for x in labels]


def chat_prompt_ids(tokenizer, prompt):
    return tokenizer.apply_chat_template([{'role': 'user', 'content': prompt}], tokenize=True,
                                         add_generation_prompt=True)


def load_model(path, device, attn, dtype='auto'):
    """Weights in bfloat16 on GPU and float32 on CPU unless dtype is given."""
    if attn != 'flash_attention_2':
        # The job container ships a flash-attn build compiled against another torch; transformers
        # imports it on GPU nodes when present, which fails. Mark it unavailable unless requested.
        sys.modules.setdefault('flash_attn', None)
    import torch
    from transformers import AutoModelForCausalLM
    if dtype == 'auto':
        dtype = 'bfloat16' if device != 'cpu' else 'float32'
    dtype = getattr(torch, dtype)
    model = AutoModelForCausalLM.from_pretrained(str(path), torch_dtype=dtype, attn_implementation=attn,
                                                 local_files_only=True).to(device)
    model.eval()
    return model


def save_npz(path, **arrays):
    import numpy as np
    tmp = path.with_name(path.name + '.tmp.npz')
    np.savez(tmp, **arrays)
    os.replace(tmp, path)


def extract(args, prompt_ids_fn=None):
    """Write <out>/<split>/<name>.<sample>.npz plus one index row per sample; resumable."""
    import numpy as np
    import torch
    theorems = {t['name']: t for t in json.loads((args.run / 'bank.json').read_text())['theorems']
                if t['split'] == args.split}
    gen_dir = args.gen_dir or args.run / 'gen' / args.split
    out_dir = args.out / args.split
    out_dir.mkdir(parents=True, exist_ok=True)
    spec = args.out / 'features.json'
    features = features_for(json.loads((Path(args.model) / 'config.json').read_text())['num_hidden_layers'])
    if spec.exists():
        if json.loads(spec.read_text())['hash'] != feature_hash(features):
            raise SystemExit('Output directory holds a different feature version')
    else:
        write_new(spec, dict(hash=feature_hash(features), features=features))
    index_path = out_dir / 'index.jsonl'
    done = {(r['name'], r['sample']) for r in read_jsonl(index_path)}
    work = []
    for gen_path in sorted(gen_dir.glob('*.jsonl')):
        if gen_path.stem not in theorems:
            continue
        for g in read_jsonl(gen_path):
            if (gen_path.stem, g['sample']) not in done:
                work.append((gen_path.stem, g))
    if args.limit:
        work = work[:args.limit]
    print('To extract: %d samples (%d already done)' % (len(work), len(done)), flush=True)
    if not work:
        return
    model = load_model(args.model, args.device, args.attn, getattr(args, 'dtype', 'auto'))
    if prompt_ids_fn is None:
        from transformers import AutoTokenizer
        tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
        prompt_ids_fn = lambda prompt: chat_prompt_ids(tokenizer, prompt)  # noqa: E731
    prompt_cache = {}
    started, tokens, cpu0 = time.monotonic(), 0, time.process_time()
    deadline = started + args.max_seconds
    with open(index_path, 'a') as index:
        for i, (name, g) in enumerate(work, 1):
            if name not in prompt_cache:
                prompt_cache[name] = list(prompt_ids_fn(theorems[name]['prompt']))
            p_ids = prompt_cache[name]
            if len(p_ids) != g['prompt_tokens']:
                raise SystemExit('Prompt length mismatch for %s/%d: %d vs saved %d' % (
                    name, g['sample'], len(p_ids), g['prompt_tokens']))
            t0 = time.monotonic()
            out_ids = cut_ids(g['token_ids'], getattr(args, 'first_tokens', 0))
            arrays, labels, hidden = prefill(model, p_ids, out_ids, args.chunk)
            labels = cut_labels(labels, len(out_ids), len(g['token_ids']))
            if args.device != 'cpu':
                torch.cuda.synchronize()
            seconds = time.monotonic() - t0
            path = out_dir / ('%s.%d.npz' % (name, g['sample']))
            extra = {}
            if 'gen_logprobs' in g:
                extra['gen_logprob'] = np.asarray(g['gen_logprobs'], np.float32)
            save_npz(path, hidden=hidden, positions=np.asarray(labels), **arrays, **extra)
            row = dict(name=name, sample=g['sample'], prompt_tokens=len(p_ids), output_tokens=len(g['token_ids']),
                       token_ids_sha256=sha(json.dumps(g['token_ids'])), positions=labels, seconds=seconds,
                       file=path.name, bytes=path.stat().st_size, features=FEATURES['version'])
            if len(out_ids) < len(g['token_ids']):
                row['first_tokens'] = len(out_ids)
            index.write(json.dumps(row) + '\n')
            index.flush()
            tokens += len(p_ids) + len(g['token_ids'])
            if i % 50 == 0:
                el = time.monotonic() - started
                print('done %d/%d  tokens %d  %.0f tok/s  %.0fs' % (i, len(work), tokens, tokens / el, el), flush=True)
            if time.monotonic() > deadline:
                print('Stopping before walltime; remaining samples resume next job', flush=True)
                break
    record = dict(split=args.split, gen_dir=str(gen_dir), samples=i, tokens=tokens,
                  wall_seconds=time.monotonic() - started, process_cpu_seconds=time.process_time() - cpu0,
                  device=args.device, dtype=getattr(args, 'dtype', 'auto'), attn=args.attn, chunk=args.chunk,
                  job=os.environ.get('PBS_JOBID'),
                  host=os.uname().nodename, features=FEATURES['version'])
    if args.device != 'cpu':
        import importlib.metadata
        record.update(gpu=torch.cuda.get_device_name(0), peak_gpu_bytes=torch.cuda.max_memory_allocated(),
                      versions={p: importlib.metadata.version(p) for p in ('torch', 'transformers')})
    write_new(args.out / ('extract-%s-%d.json' % (args.split, time.time_ns())), record)
    print(json.dumps(record), flush=True)


def regen(args):
    """Fresh samples for --regen-theorems with generation-time sampled-token log-probabilities.

    vLLM 0.8.5 (V0 engine, VLLM_USE_V1=0 as in study.pbs) computes returned log-probabilities after
    temperature and top-p masking, so they are expected to match the nucleus-renormalised
    teacher-forced value, not the full-distribution one; compare reports both.
    """
    from transformers import AutoTokenizer
    from vllm import SamplingParams
    from leansignal.harness.engine import generation_engine
    protocol = json.loads((args.run / 'protocol.json').read_text())['generation']
    theorems = [t for t in json.loads((args.run / 'bank.json').read_text())['theorems'] if t['split'] == args.split]
    theorems = theorems[:args.regen_theorems]
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    out_dir = args.out / 'regen' / args.split
    out_dir.mkdir(parents=True, exist_ok=True)
    prompts, keys = [], []
    for t in theorems:
        ids = chat_prompt_ids(tokenizer, t['prompt'])
        for s in range(args.regen_samples):
            prompts.append({'prompt_token_ids': ids})
            keys.append((t['name'], s, len(ids)))
    longest = min(protocol['max_model_len'], max(n for _, _, n in keys) + args.regen_max_tokens)
    engine = generation_engine(args.model, longest, len(prompts), gpu_memory_utilization=0.85)
    started = time.monotonic()
    params = [SamplingParams(temperature=protocol['temperature'], top_p=protocol['top_p'],
                             max_tokens=args.regen_max_tokens, logprobs=1, seed=1000 + i) for i in range(len(keys))]
    outs = engine.generate(prompts, params, use_tqdm=False)
    tokens, rows = 0, {}
    for (name, s, n_in), out in zip(keys, outs):
        o = out.outputs[0]
        lps = [d[t].logprob for d, t in zip(o.logprobs, o.token_ids)]
        rows.setdefault(name, []).append(dict(sample=s, prompt_tokens=n_in, output_tokens=len(o.token_ids),
                                              finish_reason=o.finish_reason, token_ids=list(o.token_ids),
                                              gen_logprobs=lps))
        tokens += len(o.token_ids)
    for name, rs in rows.items():
        (out_dir / (name + '.jsonl')).write_text(''.join(json.dumps(r) + '\n' for r in rs))
    write_new(args.out / ('regen-%s.json' % args.split), dict(
        theorems=[t['name'] for t in theorems], samples_per_theorem=args.regen_samples,
        max_tokens=args.regen_max_tokens, output_tokens=tokens, seconds=time.monotonic() - started,
        job=os.environ.get('PBS_JOBID'), engine='vLLM V0' if os.environ.get('VLLM_USE_V1') == '0' else 'unknown'))


def compare(args):
    """Summarise |generation-time - teacher-forced| log-probability over the regenerated samples."""
    import numpy as np
    d_full, d_nuc, outside, n = [], [], 0, 0
    folder = (args.features or args.out / 'regen-features') / args.split
    for path in sorted(folder.glob('*.npz')):
        z = np.load(path)
        gen = z['gen_logprob']
        d_full.append(gen - z['logprob'])
        nuc = nucleus_logprob(z)
        ok = ~np.isnan(nuc)
        outside += int((~ok).sum())
        d_nuc.append(np.abs(gen[ok] - nuc[ok]))
        n += len(gen)
    if not n:
        raise SystemExit('No regenerated features to compare')
    q = lambda a: {p: float(np.quantile(a, p / 100)) for p in (50, 90, 99, 100)}  # noqa: E731
    signed = np.concatenate(d_full)
    full, nuc = np.abs(signed), np.concatenate(d_nuc)
    result = dict(tokens=n, samples=len(d_full), sampled_outside_teacher_nucleus=outside,
                  abs_diff_full=dict(mean=float(full.mean()), quantiles=q(full)),
                  abs_diff_nucleus=dict(mean=float(nuc.mean()), quantiles=q(nuc)),
                  mean_signed_diff_full=float(signed.mean()))
    write_new(args.out / ('compare-%s.json' % args.split), result)
    print(json.dumps(result, indent=1))


def gpu_run(args):
    """Consistency check first (small), then the bank; each step in a fresh process to free GPU memory."""
    base = [sys.executable, '-m', __spec__.name]
    repo = Path(__file__).resolve().parents[2]
    common = ['--run', str(args.run), '--split', args.split, '--model', str(args.model), '--device', 'cuda',
              '--attn', args.attn, '--chunk', str(args.chunk)]
    if not (args.out / ('compare-%s.json' % args.split)).exists():
        if not (args.out / ('regen-%s.json' % args.split)).exists():
            subprocess.run(base + ['regen', '--out', str(args.out)] + common + [
                '--regen-theorems', str(args.regen_theorems), '--regen-samples', str(args.regen_samples),
                '--regen-max-tokens', str(args.regen_max_tokens)], check=True, cwd=repo)
        subprocess.run(base + ['extract', '--out', str(args.out / 'regen-features'),
                               '--gen-dir', str(args.out / 'regen' / args.split)] + common, check=True, cwd=repo)
        subprocess.run(base + ['compare', '--out', str(args.out), '--split', args.split], check=True, cwd=repo)
    subprocess.run(base + ['extract', '--out', str(args.out / 'bank'), '--max-seconds', str(args.max_seconds)]
                   + common, check=True, cwd=repo)


def estimate(args):
    """Tokens and storage from saved generations (reads text lengths only, never Lean outcomes)."""
    gen_dir = args.gen_dir or args.run / 'gen' / args.split
    samples = tokens = positions = 0
    lengths = []
    for gen_path in sorted(gen_dir.glob('*.jsonl')):
        for g in read_jsonl(gen_path):
            samples += 1
            n = g['prompt_tokens'] + g['output_tokens']
            tokens += n
            lengths.append(n)
            positions += len(hidden_positions(g['prompt_tokens'], g['output_tokens']))
    layers, width = len(FEATURES['layers']), args.hidden_size
    hidden_bytes = positions * layers * width * HIDDEN_BYTES
    token_bytes = sum(lengths) * len(FEATURES['token_arrays']) * 4
    flops = sum(2 * args.params * n + 2 * n * n * args.attn_width * args.num_layers for n in lengths)
    print(json.dumps(dict(samples=samples, tokens=tokens, mean_tokens=tokens / max(1, samples),
                          max_tokens=max(lengths, default=0), hidden_positions=positions,
                          hidden_gb=hidden_bytes / 1e9, token_array_gb=token_bytes / 1e9,
                          prefill_pflop=flops / 1e15,
                          gpu_hours_at_200_tflops=flops / 200e12 / 3600,
                          gpu_hours_at_100_tflops=flops / 100e12 / 3600), indent=1))


def tiny_model(seed=0):
    import torch
    from transformers import Qwen3Config, Qwen3ForCausalLM
    torch.manual_seed(seed)
    config = Qwen3Config(vocab_size=97, hidden_size=32, intermediate_size=64, num_hidden_layers=max(FEATURES['layers']),
                         num_attention_heads=4, num_key_value_heads=2, head_dim=8, max_position_embeddings=20000,
                         tie_word_embeddings=False, torch_dtype='float32')
    model = Qwen3ForCausalLM(config)
    with torch.no_grad():
        model.lm_head.weight.mul_(30)
    return model.eval()


def self_test():
    import numpy as np
    import torch
    torch.manual_seed(1)
    model = tiny_model()
    V = model.config.vocab_size
    saved_prefixes = FEATURES['prefixes']
    FEATURES['prefixes'] = [3, 8, 30, 1000]
    try:
        prompt = torch.randint(0, V, (7,)).tolist()
        out = torch.randint(0, V, (41,)).tolist()
        arrays, labels, hidden = prefill(model, prompt, out, chunk=6)
        assert labels == ['prompt_last', 'prefix_3', 'prefix_8', 'prefix_30', 'end'], labels
        c_arr, c_lab, c_hid = prefill(model, prompt, cut_ids(out, 20), chunk=6)
        c_lab = cut_labels(c_lab, 20, len(out))
        assert c_lab == ['prompt_last', 'prefix_3', 'prefix_8', 'cut_20'], c_lab
        for k in c_arr:
            assert np.allclose(c_arr[k], arrays[k][:20], atol=1e-5), k
        assert np.allclose(c_hid[:3], hidden[:3], atol=1e-4)
        assert cut_ids(out, 0) == out and cut_labels(labels, len(out), len(out)) == labels
        assert hidden.shape == (5, len(FEATURES['layers']), 32) and hidden.dtype == np.float32
        ids = torch.tensor([prompt + out])
        with torch.inference_mode():
            ref = model(ids, output_hidden_states=True)
        logp = torch.log_softmax(ref.logits[0].float(), -1)
        want = logp[len(prompt) - 1:-1].gather(1, torch.tensor(out)[:, None])[:, 0].numpy()
        assert np.allclose(arrays['logprob'], want, atol=1e-5), np.abs(arrays['logprob'] - want).max()
        ent = -(logp.exp() * logp).sum(-1)[len(prompt) - 1:-1].numpy()
        assert np.allclose(arrays['entropy'], ent, atol=1e-4)
        assert np.allclose(arrays['top1_logprob'], logp[len(prompt) - 1:-1].max(-1).values.numpy(), atol=1e-5)
        whole, _, h2 = prefill(model, prompt, out, chunk=10 ** 6)
        assert all(np.allclose(arrays[k], whole[k], atol=1e-6) for k in arrays) and np.allclose(hidden, h2, atol=1e-6)
        n_layers = model.config.num_hidden_layers
        abs_pos = [len(prompt) - 1, len(prompt) + 2, len(prompt) + 7, len(prompt) + 29, len(prompt) + 40]
        for li, layer in enumerate(FEATURES['layers']):
            ref_h = ref.hidden_states[layer][0, abs_pos]
            if layer == n_layers:
                got = model.model.norm(torch.from_numpy(hidden[:, li]))
            else:
                got = torch.from_numpy(hidden[:, li])
            assert torch.allclose(got, ref_h, atol=1e-4), (layer, (got - ref_h).abs().max())
        _, lab8, h8 = prefill(model, prompt, out[:8])
        assert lab8[-1] == 'end' and np.allclose(h8[-1], hidden[labels.index('prefix_8')], atol=1e-4)
        assert hidden_positions(5, 0) == [('prompt_last', 4)]
    finally:
        FEATURES['prefixes'] = saved_prefixes
    logits = torch.randn(200, V) * 3
    targets = torch.randint(0, V, (200,))
    st = token_stats(logits, targets)
    probs = torch.softmax(logits, -1)
    for r in range(200):
        ps, idx = probs[r].sort()  # ascending, as vLLM _apply_top_k_top_p
        mask = ps.cumsum(0) <= 1 - FEATURES['top_p']
        mask[-1] = False
        kept = set(idx[~mask].tolist())
        assert (targets[r].item() in kept) == (st['mass_above'][r].item() < FEATURES['top_p']), r
        assert abs(st['nucleus_logmass'][r].item() - probs[r, list(kept)].sum().log().item()) < 1e-5
        top = torch.log(probs[r]).topk(20).values.mean().item()
        assert abs(st['top20_mean_logprob'][r].item() - top) < 1e-4
    nl = nucleus_logprob({k: v.numpy() for k, v in st.items()})
    inside = st['mass_above'].numpy() < FEATURES['top_p']
    renorm = torch.log(probs.gather(1, targets[:, None])[:, 0] / st['nucleus_logmass'].exp()).numpy()
    assert np.isnan(nl[~inside]).all() and np.allclose(nl[inside], renorm[inside], atol=1e-5)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        model_dir = tmp / 'model'
        model.save_pretrained(model_dir)
        run = tmp / 'run'
        (run / 'gen' / 'valid').mkdir(parents=True)
        bank = dict(theorems=[dict(name='a', split='valid', prompt='pa'), dict(name='b', split='valid', prompt='pb'),
                              dict(name='c', split='test', prompt='pc')])
        (run / 'bank.json').write_text(json.dumps(bank))
        fake_prompt = {'pa': [1, 2, 3], 'pb': [4, 5, 6, 7], 'pc': [8]}
        rows = {'a': [(0, 20), (1, 2)], 'b': [(0, 9)], 'c': [(0, 5)]}
        for name, samples in rows.items():
            with open(run / 'gen' / 'valid' / (name + '.jsonl'), 'w') as f:
                for s, n in samples:
                    toks = torch.randint(0, V, (n,)).tolist()
                    f.write(json.dumps(dict(sample=s, prompt_tokens=len(fake_prompt['p' + name]), output_tokens=n,
                                            token_ids=toks, gen_logprobs=[-0.1] * n)) + '\n')
        a = argparse.Namespace(run=run, split='valid', gen_dir=None, out=tmp / 'out', model=model_dir, device='cpu',
                               attn='sdpa', chunk=4, max_seconds=1e9, limit=1)
        fn = lambda p: fake_prompt[p]  # noqa: E731
        extract(a, fn)
        a.limit = 0
        extract(a, fn)
        index = read_jsonl(tmp / 'out' / 'valid' / 'index.jsonl')
        assert sorted((r['name'], r['sample']) for r in index) == [('a', 0), ('a', 1), ('b', 0)], index
        z = np.load(tmp / 'out' / 'valid' / 'a.0.npz')
        assert z['logprob'].shape == (20,) and list(z['positions']) == ['prompt_last', 'end']
        assert z['hidden'].shape == (2, len(FEATURES['layers']), 32)
        extract(a, fn)
        assert len(read_jsonl(tmp / 'out' / 'valid' / 'index.jsonl')) == 3
        compare(argparse.Namespace(out=tmp / 'out', features=tmp / 'out', split='valid'))
        result = json.loads((tmp / 'out' / 'compare-valid.json').read_text())
        assert result['tokens'] == 31 and result['samples'] == 3
    assert quarter_layers(36) == FEATURES['layers'] and features_for(36) is FEATURES
    assert quarter_layers(30) == [8, 15, 23, 30] and quarter_layers(6) == [2, 3, 5, 6]
    from transformers import LlamaConfig, LlamaForCausalLM
    torch.manual_seed(2)
    llama = LlamaForCausalLM(LlamaConfig(vocab_size=97, hidden_size=32, intermediate_size=64, num_hidden_layers=6,
                                         num_attention_heads=4, num_key_value_heads=4, max_position_embeddings=1024,
                                         rope_scaling=dict(type='yarn', factor=4.0, original_max_position_embeddings=256,
                                                           beta_fast=32, beta_slow=1, mscale=True),
                                         tie_word_embeddings=False, torch_dtype='float32')).eval()
    prompt, out = torch.randint(0, 97, (5,)).tolist(), torch.randint(0, 97, (12,)).tolist()
    arrays, labels, hidden = prefill(llama, prompt, out)
    with torch.inference_mode():
        ref = llama(torch.tensor([prompt + out]), output_hidden_states=True)
    assert labels == ['prompt_last', 'end'] and hidden.shape == (2, 4, 32), (labels, hidden.shape)
    for li, layer in enumerate(quarter_layers(6)):
        got = torch.from_numpy(hidden[:, li])
        if layer == 6:
            got = llama.model.norm(got)
        want = ref.hidden_states[layer][0, [p for _, p in hidden_positions(len(prompt), len(out))]]
        assert torch.allclose(got, want, atol=1e-4), (layer, (got - want).abs().max())
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        llama.save_pretrained(tmp / 'model')
        run = tmp / 'run'
        (run / 'gen' / 'valid').mkdir(parents=True)
        (run / 'bank.json').write_text(json.dumps(dict(theorems=[dict(name='a', split='valid', prompt='pa')])))
        (run / 'gen' / 'valid' / 'a.jsonl').write_text(json.dumps(dict(sample=0, prompt_tokens=3, output_tokens=9,
                                                                      token_ids=out[:9])) + '\n')
        a = argparse.Namespace(run=run, split='valid', gen_dir=None, out=tmp / 'out', model=tmp / 'model',
                               device='cpu', attn='sdpa', chunk=4, max_seconds=1e9, limit=0)
        extract(a, lambda p: [1, 2, 3])
        spec = json.loads((tmp / 'out' / 'features.json').read_text())
        assert spec['features']['layers'] == [2, 3, 5, 6] and spec['hash'] != feature_hash()
        assert np.load(tmp / 'out' / 'valid' / 'a.0.npz')['hidden'].shape[1:] == (4, 32)
    print('prefill_features self-test passed (feature hash %s)' % feature_hash()[:12])


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['estimate', 'extract', 'regen', 'compare', 'gpu-run', 'self-test'])
    p.add_argument('--run', type=Path, help='study 002 run directory (bank.json, protocol.json, gen/)')
    p.add_argument('--split', choices=['valid', 'test'])
    p.add_argument('--gen-dir', type=Path, help='per-theorem generation JSONL directory (default run/gen/split)')
    p.add_argument('--out', type=Path, help='feature output directory (outside Git)')
    p.add_argument('--model', type=Path)
    p.add_argument('--device', default='cuda')
    p.add_argument('--attn', default='sdpa')
    p.add_argument('--dtype', default='auto', choices=['auto', 'bfloat16', 'float32'],
                   help='model weights (auto: bfloat16 on GPU, float32 on CPU)')
    p.add_argument('--chunk', type=int, default=2048, help='tokens per LM-head chunk')
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--limit', type=int, default=0)
    p.add_argument('--first-tokens', type=int, default=0,
                   help='extract: only the first N output tokens of each sample (0: all); exact inside the cut')
    p.add_argument('--features', type=Path, help='compare: extracted regen features (default out/regen-features)')
    p.add_argument('--regen-theorems', type=int, default=4)
    p.add_argument('--regen-samples', type=int, default=2)
    p.add_argument('--regen-max-tokens', type=int, default=4096)
    p.add_argument('--hidden-size', type=int, default=4096)
    p.add_argument('--params', type=float, default=8.19e9)
    p.add_argument('--attn-width', type=int, default=4096, help='heads * head_dim')
    p.add_argument('--num-layers', type=int, default=36)
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    elif a.phase == 'gpu-run':
        gpu_run(a)
    else:
        globals()[a.phase](a)
