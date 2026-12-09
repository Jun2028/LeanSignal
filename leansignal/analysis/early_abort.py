#!/usr/bin/env python3
"""Exact offline replay of early-abort policies on a rollout bank.

Per theorem, saved samples are drawn in sample-index order. A drawn sample is
generated token by token; at a checkpoint it reaches, a policy may abort it
(spending the checkpoint's tokens, outcome failure). Otherwise it spends its
full length and yields its Lean label. A theorem stops at its first success,
when its per-theorem token budget runs out (the sample in progress is cut and
fails), or when its pool is exhausted (the rest of the budget is unspent; an
undrawn sample is never a success).

Commands:
  --self-test                         synthetic bank with hand-computed answers
  --run DIR --split valid --out F     oracle headroom, length caps, random control
  ... --features --tokenizer T        adds prefix text/Lean-structure baselines
  ... --verified-only                 pilot: skip theorems not yet fully verified
  ... --gpu-seconds-per-token G       adds secondary cost models (GPU, GPU + Lean CPU)

Only the valid split is accepted; the test split stays sealed.
Requires Python 3.9+ and numpy.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import sys
import tempfile
import time
import zlib

import numpy as np

PREFIXES = (512, 1024, 2048, 4096, 8192, 16384)
CAPS = tuple(range(1024, 40961, 1024))
GATE_PREFIX = 4096
TARGETS = (0.90, 0.95, 1.00)
HEADLINE_TARGET = 0.95


class Sample:
    __slots__ = ('index', 'length', 'success', 'kind', 'token_ids', 'prompt_tokens', 'verify_cpu', 'verify_wall')

    def __init__(self, index, length, success, kind='', token_ids=None, prompt_tokens=0, verify_cpu=0.0,
                 verify_wall=0.0):
        self.index, self.length, self.success, self.kind, self.token_ids = index, length, success, kind, token_ids
        self.prompt_tokens, self.verify_cpu, self.verify_wall = prompt_tokens, verify_cpu, verify_wall


class Theorem:
    def __init__(self, name, samples, prompt_chars=0):
        self.name = name
        self.samples = sorted(samples, key=lambda s: s.index)
        self.prompt_chars = prompt_chars

    @property
    def solved_samples(self):
        return sum(s.success for s in self.samples)


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def read_jsonl(path, tolerate_partial_tail=False):
    """Parse a JSONL file; optionally drop a final line still being written by another process."""
    with open(path) as f:
        lines = [line for line in f if line.strip()]
    rows = []
    for i, line in enumerate(lines):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            if tolerate_partial_tail and i == len(lines) - 1:
                break
            raise
    return rows


def load_bank(run, split, pool, keep_tokens=False, verified_only=False, verify_dir='verify', sealed_ok=False,
              family=None):
    """Return (theorems, report). Missing verify rows are an error, never a success.

    sealed_ok is set only by a frozen confirmatory script that has checked its own freeze.

    family keeps only bank rows with that `family` field (e.g. `proofnet` in the hard bank, whose
    valid split also holds MathOlympiadBench rows); None keeps every row of the split.

    With verified_only (pilot), a theorem whose verification is unfinished is
    excluded and counted instead. verify_dir names the label directory under the
    run (e.g. a merged re-check directory); it is recorded in the report."""
    if split != 'valid' and not sealed_ok:
        raise SystemExit('Only the valid split is accepted; the test split is sealed')
    bank = json.loads((run / 'bank.json').read_text())
    prompts = {t['name']: t['prompt'] for t in bank['theorems']
               if t['split'] == split and (family is None or t.get('family') == family)}
    hashes = {'bank.json': sha_file(run / 'bank.json'), 'protocol.json': sha_file(run / 'protocol.json')}
    theorems, incomplete, unverified, kinds, policies = [], [], [], {}, {}
    for name in sorted(prompts):
        gen_path = run / 'gen' / split / (name + '.jsonl')
        ver_path = run / verify_dir / split / (name + '.jsonl')
        gens = read_jsonl(gen_path) if gen_path.exists() else []
        if len({g['sample'] for g in gens}) < pool:
            incomplete.append(name)
            continue
        ver = {r['sample']: r for r in read_jsonl(ver_path, verified_only)} if ver_path.exists() else {}
        if verified_only and any(g['sample'] not in ver for g in gens if g['sample'] < pool):
            unverified.append(name)
            continue
        if not ver_path.exists():
            raise SystemExit('No verify file for %s' % name)
        hashes['gen/%s/%s.jsonl' % (split, name)] = sha_file(gen_path)
        hashes['%s/%s/%s.jsonl' % (verify_dir, split, name)] = sha_file(ver_path)
        samples = []
        for g in gens:
            if g['sample'] >= pool:
                continue
            if g['sample'] not in ver:
                raise SystemExit('Missing verdict for %s sample %d' % (name, g['sample']))
            v = ver[g['sample']]
            kind = v.get('kind') or 'unknown'
            kinds[kind] = kinds.get(kind, 0) + 1
            pol = json.dumps(v.get('policy'), sort_keys=True)
            policies[pol] = policies.get(pol, 0) + 1
            samples.append(Sample(g['sample'], g['output_tokens'], v.get('passed') is True, kind,
                                  g['token_ids'] if keep_tokens else None, g.get('prompt_tokens', 0),
                                  v.get('cpu_seconds') or 0.0, v.get('wall_seconds') or 0.0))
        theorems.append(Theorem(name, samples, len(prompts[name])))
    report = dict(theorems=len(theorems), names=[t.name for t in theorems], incomplete_excluded=incomplete,
                  verdict_kinds=kinds, verifier_policies=policies, input_sha256=hashes)
    if verified_only:
        report['unverified_excluded'] = unverified
    if family is not None:
        report['family'] = family
    return theorems, report


def no_abort(theorem, sample):
    return None


def length_cap(c):
    return lambda theorem, sample: c if sample.length > c else None


def oracle(p):
    return lambda theorem, sample: p if (not sample.success and sample.length > p) else None


def random_abort(p, rate, seed):
    rng = np.random.default_rng(seed)
    draws = {}

    def policy(theorem, sample):
        key = (theorem.name, sample.index)
        if key not in draws:
            draws[key] = rng.random()
        return p if (sample.length > p and draws[key] < rate) else None
    return policy


def scored(scores, thresholds):
    """scores[(name, index)][p] -> score; abort at the first checkpoint p with score < thresholds[p]."""
    def policy(theorem, sample):
        s = scores.get((theorem.name, sample.index), {})
        for p in sorted(thresholds):
            if sample.length > p and p in s and s[p] < thresholds[p]:
                return p
        return None
    return policy


def token_cost(sample, abort):
    return abort if abort is not None else sample.length


def gpu_cost(g, lean_cpu=False):
    """GPU-seconds: g per generated token plus a prefill charged at the decode rate per started
    sample; with lean_cpu, add the Lean CPU-seconds of every sample that finishes unaborted."""
    def cost(sample, abort):
        c = g * ((abort if abort is not None else sample.length) + sample.prompt_tokens)
        if lean_cpu and abort is None:
            c += sample.verify_cpu
        return c
    return cost


def trajectory(theorem, policy, cost=token_cost):
    """Infinite-budget run: total spend, cumulative spend at success (or None), and per-sample events."""
    spent, starts, aborted = 0, [], 0
    for s in theorem.samples:
        starts.append(spent)
        a = policy(theorem, s)
        if a is not None:
            if not 0 < a < s.length:
                raise ValueError('abort position %r outside (0, %d)' % (a, s.length))
            spent += cost(s, a)
            aborted += 1
            continue
        spent += cost(s, None)
        if s.success:
            return dict(total=spent, success_at=spent, starts=starts, aborted=aborted, exhausted=False)
    return dict(total=spent, success_at=None, starts=starts, aborted=aborted, exhausted=True)


def replay(theorems, policy, cost=token_cost):
    trajs = [trajectory(t, policy, cost) for t in theorems]
    total = np.array([r['total'] for r in trajs], dtype=float)
    succ = np.array([r['success_at'] if r['success_at'] is not None else np.inf for r in trajs], dtype=float)
    return dict(total=total, success_at=succ, trajs=trajs)


def tokens_at(total, success_at, s):
    """Tokens and budget at the smallest uniform budget B solving at least s theorems (inf if unreachable)."""
    if s <= 0:
        return 0.0, 0.0
    finite = np.sort(success_at[np.isfinite(success_at)])
    if s > len(finite):
        return math.inf, math.inf
    b = finite[s - 1]
    return float(np.minimum(total, b).sum()), float(b)


def budget_stats(theorems, result, b):
    """Solved, tokens, samples started, exhausted theorems at uniform budget b."""
    solved = int((result['success_at'] <= b).sum())
    tokens = float(np.minimum(result['total'], b).sum())
    started = sum(sum(1 for st in r['starts'] if st < b) for r in result['trajs'])
    exhausted = sum(1 for r in result['trajs'] if r['exhausted'] and r['total'] <= b)
    aborted = sum(r['aborted'] for r in result['trajs'])
    return dict(budget=b, solved=solved, tokens=tokens, samples_started=started,
                exhausted_theorems=exhausted, aborts_infinite_budget=aborted)


def outcome_class(theorem):
    k, n = theorem.solved_samples, len(theorem.samples)
    return 'never' if k == 0 else ('always' if k == n else 'mixed')


def target_count(s_max, frac):
    return int(math.ceil(frac * s_max - 1e-9))


def cap_envelope(cap_results, idx, s):
    best, best_c = math.inf, None
    for c, r in cap_results.items():
        t, _ = tokens_at(r['total'][idx], r['success_at'][idx], s)
        if t < best:
            best, best_c = t, c
    return best, best_c


def headroom(theorems, boot=2000, seed=0, random_seeds=200):
    n = len(theorems)
    base = replay(theorems, no_abort)
    s_max = int(np.isfinite(base['success_at']).sum())
    caps = {c: replay(theorems, length_cap(c)) for c in CAPS}
    oracles = {p: replay(theorems, oracle(p)) for p in PREFIXES}
    every = np.arange(n)
    out = dict(theorems=n, s_max=s_max, classes={}, targets={}, oracle_rates={}, random={})
    for cls in ('never', 'mixed', 'always'):
        out['classes'][cls] = sum(outcome_class(t) == cls for t in theorems)
    classes = np.array([outcome_class(t) for t in theorems])

    for frac in TARGETS:
        s = target_count(s_max, frac)
        row = dict(target_solved=s)
        t_none, b_none = tokens_at(base['total'], base['success_at'], s)
        row['no_abort'] = budget_stats(theorems, base, b_none)
        t_cap, c_best = cap_envelope(caps, every, s)
        row['best_cap'] = dict(cap=c_best, **budget_stats(theorems, caps[c_best], tokens_at(
            caps[c_best]['total'], caps[c_best]['success_at'], s)[1])) if c_best else None
        row['oracle'] = {}
        for p, r in oracles.items():
            t_o, b_o = tokens_at(r['total'], r['success_at'], s)
            st = budget_stats(theorems, r, b_o)
            st['headroom_vs_best_cap'] = 1 - t_o / t_cap if math.isfinite(t_cap) and t_cap > 0 else None
            st['saving_vs_no_abort'] = 1 - t_o / t_none if t_none > 0 else None
            if c_best:
                b_c = row['best_cap']['budget']
                st['tokens_by_class'] = {
                    cls: dict(oracle=float(np.minimum(r['total'], b_o)[classes == cls].sum()),
                              best_cap=float(np.minimum(caps[c_best]['total'], b_c)[classes == cls].sum()))
                    for cls in ('never', 'mixed', 'always')}
            row['oracle'][p] = st
        out['targets']['%.2f' % frac] = row

    for p in PREFIXES:
        reach = [s for t in theorems for s in t.samples if s.length > p]
        rate = sum(not s.success for s in reach) / len(reach) if reach else 0.0
        out['oracle_rates'][p] = dict(samples_reaching=len(reach), abort_rate=rate)
    s_head = target_count(s_max, HEADLINE_TARGET)
    p = GATE_PREFIX
    rate = out['oracle_rates'][p]['abort_rate']
    vals = []
    for k in range(random_seeds):
        r = replay(theorems, random_abort(p, rate, seed + 1 + k))
        vals.append(tokens_at(r['total'], r['success_at'], s_head)[0])
    vals = np.array(vals)
    reached = np.isfinite(vals)
    out['random'] = dict(prefix=p, rate=rate, seeds=random_seeds, target_solved=s_head,
                         share_reaching_target=float(reached.mean()),
                         mean_tokens_when_reached=float(vals[reached].mean()) if reached.any() else None)

    rng = np.random.default_rng(seed)
    draws = {p: [] for p in PREFIXES}
    for _ in range(boot):
        idx = rng.integers(0, n, n)
        sm = int(np.isfinite(base['success_at'][idx]).sum())
        s = target_count(sm, HEADLINE_TARGET)
        t_cap, _ = cap_envelope(caps, idx, s)
        for p, r in oracles.items():
            t_o, _ = tokens_at(r['total'][idx], r['success_at'][idx], s)
            draws[p].append(1 - t_o / t_cap if math.isfinite(t_cap) and t_cap > 0 else np.nan)
    out['bootstrap'] = dict(resamples=boot, seed=seed, target=HEADLINE_TARGET, headroom={
        p: dict(low=float(np.nanpercentile(v, 2.5)), high=float(np.nanpercentile(v, 97.5)))
        for p, v in draws.items()})
    h = out['targets']['%.2f' % HEADLINE_TARGET]['oracle'][GATE_PREFIX]['headroom_vs_best_cap']
    low = out['bootstrap']['headroom'][GATE_PREFIX]['low']
    out['gate'] = dict(prefix=GATE_PREFIX, target=HEADLINE_TARGET, headroom=h, low=low,
                       decision=gate(h, low))
    return out


def gate(h, low):
    if h is None or h < 0.15:
        return 'NO-GO'
    if h >= 0.30 and low >= 0.15:
        return 'GO'
    return 'WEAK'


def cost_comparison(theorems, costs, random_seeds=200, seed=0, boot=1000, prefixes=PREFIXES,
                    gate_prefix=GATE_PREFIX, caps=CAPS):
    """T(S*) at the headline target per policy under each cost, with H(p) and the policy ranking."""
    n = len(theorems)
    s_max = int(np.isfinite(replay(theorems, no_abort)['success_at']).sum())
    s = target_count(s_max, HEADLINE_TARGET)
    every = np.arange(n)
    reach = [x for t in theorems for x in t.samples if x.length > gate_prefix]
    rate = sum(not x.success for x in reach) / len(reach) if reach else 0.0
    out = dict(target_solved=s, random_rate=rate, costs={})
    for name, cost in costs.items():
        base = replay(theorems, no_abort, cost)
        capped = {c: replay(theorems, length_cap(c), cost) for c in caps}
        oracles = {p: replay(theorems, oracle(p), cost) for p in prefixes}
        t_none = tokens_at(base['total'], base['success_at'], s)[0]
        t_cap, c_best = cap_envelope(capped, every, s)
        row = dict(no_abort=t_none, best_cap=dict(cap=c_best, cost=t_cap), oracle={}, headroom={})
        for p, r in oracles.items():
            row['oracle'][p] = tokens_at(r['total'], r['success_at'], s)[0]
            row['headroom'][p] = 1 - row['oracle'][p] / t_cap if math.isfinite(t_cap) and t_cap > 0 else None
        vals = []
        for k in range(random_seeds):
            r = replay(theorems, random_abort(gate_prefix, rate, seed + 1 + k), cost)
            vals.append(tokens_at(r['total'], r['success_at'], s)[0])
        vals = np.array(vals)
        ok = np.isfinite(vals)
        row['random'] = dict(share_reaching_target=float(ok.mean()),
                             mean_cost_when_reached=float(vals[ok].mean()) if ok.any() else None)
        ranked = dict(no_abort=t_none, best_cap=t_cap, oracle_gate_prefix=row['oracle'][gate_prefix],
                      random_gate_prefix=row['random']['mean_cost_when_reached'] or math.inf)
        row['ranking'] = sorted(ranked, key=ranked.get)
        rng = np.random.default_rng(seed)
        draws = []
        for _ in range(boot):
            idx = rng.integers(0, n, n)
            sb = target_count(int(np.isfinite(base['success_at'][idx]).sum()), HEADLINE_TARGET)
            tc, _ = cap_envelope(capped, idx, sb)
            to, _ = tokens_at(oracles[gate_prefix]['total'][idx], oracles[gate_prefix]['success_at'][idx], sb)
            draws.append(1 - to / tc if math.isfinite(tc) and tc > 0 else np.nan)
        row['headroom_gate_prefix_interval'] = dict(low=float(np.nanpercentile(draws, 2.5)),
                                                    high=float(np.nanpercentile(draws, 97.5)), resamples=boot)
        out['costs'][name] = row
    return out


def verification_cost_summary(theorems):
    """CPU and wall quantiles of Lean checks per verdict kind (measured under login-node load)."""
    out = {}
    for kind in sorted({x.kind for t in theorems for x in t.samples}):
        cpu = np.array([x.verify_cpu for t in theorems for x in t.samples if x.kind == kind and x.verify_cpu])
        wall = np.array([x.verify_wall for t in theorems for x in t.samples if x.kind == kind and x.verify_wall])
        q = (0.1, 0.5, 0.9)
        out[kind] = dict(checked=len(cpu), cpu_quantiles=[float(np.quantile(cpu, v)) for v in q] if len(cpu) else None,
                         wall_quantiles=[float(np.quantile(wall, v)) for v in q] if len(wall) else None)
    return out


def byte_decoder():
    """Inverse of the GPT-2 byte-level BPE byte-to-unicode table."""
    bs = list(range(ord('!'), ord('~') + 1)) + list(range(ord('¡'), ord('¬') + 1)) + \
        list(range(ord('®'), ord('ÿ') + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return {chr(c): b for b, c in zip(bs, cs)}


class Detokenizer:
    def __init__(self, tokenizer_json):
        t = json.loads(Path(tokenizer_json).read_text())
        if t['model']['type'] != 'BPE' or t['decoder']['type'] != 'ByteLevel':
            raise ValueError('expected a byte-level BPE tokenizer')
        dec = byte_decoder()
        self.pieces = {}
        for tok, i in t['model']['vocab'].items():
            self.pieces[i] = bytes(dec[ch] for ch in tok)
        self.special = set()
        for a in t.get('added_tokens', []):
            self.pieces[a['id']] = a['content'].encode()
            if a.get('special'):
                self.special.add(a['id'])

    def decode(self, ids, skip_special=True):
        return b''.join(self.pieces[i] for i in ids
                        if not (skip_special and i in self.special)).decode('utf-8', errors='replace')


HESITATION = ('Wait', 'Hmm', 'Alternatively', 'But')
TACTICS = ('sorry', 'have', 'nlinarith', 'linarith', 'norm_num', 'simp', 'omega')
TEXT_FEATURES = ('compress_ratio', 'distinct_line_ratio', 'max_line_repeat', 'chars_per_token',
                 'prompt_chars') + tuple('per1k_' + w for w in HESITATION)
LEAN_FEATURES = ('lean_started', 'code_blocks', 'tokens_since_lean', 'max_lean_line_repeat') + \
    tuple('count_' + w for w in TACTICS)


def max_repeat(lines):
    counts = {}
    for line in lines:
        if line:
            counts[line] = counts.get(line, 0) + 1
    return max(counts.values()) if counts else 0


def prefix_features(text, n_tokens, prompt_chars, tokens_at_lean):
    raw = text.encode()
    lines = [x.strip() for x in text.split('\n')]
    nonempty = [x for x in lines if x]
    f = dict(compress_ratio=len(zlib.compress(raw, 6)) / max(1, len(raw)),
             distinct_line_ratio=len(set(nonempty)) / max(1, len(nonempty)),
             max_line_repeat=max_repeat(nonempty), chars_per_token=len(text) / max(1, n_tokens),
             prompt_chars=prompt_chars)
    for w in HESITATION:
        f['per1k_' + w] = 1000 * len(re.findall(r'\b%s\b' % w, text)) / max(1, n_tokens)
    start = text.find('```lean4')
    code = text[start:] if start >= 0 else ''
    f['lean_started'] = float(start >= 0)
    f['code_blocks'] = text.count('```lean4')
    f['tokens_since_lean'] = n_tokens - tokens_at_lean if tokens_at_lean is not None else 0
    f['max_lean_line_repeat'] = max_repeat([x.strip() for x in code.split('\n')])
    for w in TACTICS:
        f['count_' + w] = len(re.findall(r'\b%s\b' % w, code))
    return f


def sample_features(detok, theorem, sample, prefixes):
    """Features at each prefix the sample passes (length > p)."""
    pieces = [b'' if i in detok.special else detok.pieces[i] for i in sample.token_ids]
    ends = np.cumsum([len(x) for x in pieces])
    raw = b''.join(pieces)
    hit = raw.find(b'```lean4')
    lean_at = int(np.searchsorted(ends, hit + len(b'```lean4')) + 1) if hit >= 0 else None
    out = {}
    for p in prefixes:
        if sample.length <= p:
            break
        text = raw[:ends[p - 1]].decode('utf-8', errors='replace')
        out[p] = prefix_features(text, p, theorem.prompt_chars,
                                 lean_at if lean_at is not None and lean_at <= p else None)
    return out


def fold_of(name, k=5):
    return int(hashlib.sha256(name.encode()).hexdigest()[:8], 16) % k


def fit_logistic(x, y, l2=1.0, iters=50):
    """L2-penalized logistic regression by Newton (IRLS); intercept unpenalized."""
    n, d = x.shape
    xa = np.hstack([np.ones((n, 1)), x])
    w = np.zeros(d + 1)
    pen = np.full(d + 1, l2)
    pen[0] = 0.0
    for _ in range(iters):
        z = np.clip(xa @ w, -30, 30)
        prob = 1 / (1 + np.exp(-z))
        grad = xa.T @ (prob - y) + pen * w
        hess = (xa * (prob * (1 - prob))[:, None]).T @ xa + np.diag(pen) + 1e-9 * np.eye(d + 1)
        step = np.linalg.solve(hess, grad)
        w -= step
        if np.abs(step).max() < 1e-8:
            break
    return w


def predict_logistic(w, x):
    return 1 / (1 + np.exp(-np.clip(np.hstack([np.ones((len(x), 1)), x]) @ w, -30, 30)))


def auroc(score, y):
    """Mann-Whitney AUROC with average ranks for ties; None if one class is empty."""
    score, y = np.asarray(score, float), np.asarray(y, bool)
    pos, neg = y.sum(), (~y).sum()
    if pos == 0 or neg == 0:
        return None
    order = np.argsort(score, kind='mergesort')
    ranks = np.empty(len(score))
    s_sorted = score[order]
    i = 0
    while i < len(score):
        j = i
        while j + 1 < len(score) and s_sorted[j + 1] == s_sorted[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return float((ranks[y].sum() - pos * (pos + 1) / 2) / (pos * neg))


def auroc_split(score, y, groups):
    """AUROC over all pairs, over pairs from the same group (within) and from different groups (between)."""
    score, y, groups = np.asarray(score, float), np.asarray(y, bool), np.asarray(groups)
    pooled = auroc(score, y)
    if pooled is None:
        return None
    pairs = y.sum() * (~y).sum()
    u_all = pooled * pairs
    u_in, n_in, mixed = 0.0, 0, []
    for g in np.unique(groups):
        m = groups == g
        a = auroc(score[m], y[m])
        if a is not None:
            k = y[m].sum() * (~y[m]).sum()
            u_in += a * k
            n_in += k
            mixed.append(m)
    n_between = pairs - n_in
    in_mixed = np.any(mixed, axis=0) if mixed else np.zeros(len(y), bool)
    return dict(pooled=pooled, within=u_in / n_in if n_in else None, within_pairs=int(n_in),
                between=(u_all - u_in) / n_between if n_between else None, between_pairs=int(n_between),
                mixed_theorems=len(mixed), pooled_mixed_only=auroc(score[in_mixed], y[in_mixed]))


FAMILIES = ('mathd_algebra', 'mathd_numbertheory', 'amc12', 'aime', 'imo', 'algebra', 'numbertheory', 'induction')
PROMPT_FEATURES = ('prompt_chars',) + tuple('family_' + f for f in FAMILIES)


def family(name):
    return next((f for f in FAMILIES if name.startswith(f)), 'other')


def prompt_features(theorem):
    fam = family(theorem.name)
    return dict(prompt_chars=theorem.prompt_chars, **{'family_' + f: float(fam == f) for f in FAMILIES})


def split_half_rate(theorem, sample):
    """Solve rate of the theorem's samples with the other index parity: difficulty without the own label."""
    other = [x.success for x in theorem.samples if x.index % 2 != sample.index % 2]
    return sum(other) / len(other) if other else 0.5


def cv_scores(rows, k=5, l2=1.0):
    """rows: list of (theorem_name, sample_index, feature_vector, label). Out-of-fold P(success)."""
    x = np.array([r[2] for r in rows], float)
    y = np.array([r[3] for r in rows], float)
    folds = np.array([fold_of(r[0], k) for r in rows])
    pred = np.full(len(rows), np.nan)
    for f in range(k):
        tr, te = folds != f, folds == f
        if not te.any():
            continue
        mu, sd = x[tr].mean(0), x[tr].std(0)
        sd[sd == 0] = 1
        if y[tr].min() == y[tr].max():
            pred[te] = y[tr].mean()
            continue
        w = fit_logistic((x[tr] - mu) / sd, y[tr], l2)
        pred[te] = predict_logistic(w, (x[te] - mu) / sd)
    return pred


def feature_baselines(theorems, detok, boot=1000, seed=0):
    feats = {}
    for t in theorems:
        for s in t.samples:
            feats[(t.name, s.index)] = sample_features(detok, t, s, PREFIXES)
    sets = dict(text=TEXT_FEATURES, lean=LEAN_FEATURES, text_lean=TEXT_FEATURES + LEAN_FEATURES)
    base = replay(theorems, no_abort)
    s_max = int(np.isfinite(base['success_at']).sum())
    s = target_count(s_max, HEADLINE_TARGET)
    caps = {c: replay(theorems, length_cap(c)) for c in CAPS}
    t_cap, c_best = cap_envelope(caps, np.arange(len(theorems)), s)
    for t in theorems:
        pf = prompt_features(t)
        for smp in t.samples:
            for p in feats[(t.name, smp.index)]:
                feats[(t.name, smp.index)][p].update(pf, split_half_rate=split_half_rate(t, smp))
    # Diagnostics come after the frozen sets so the frozen sets' bootstrap draws are unchanged.
    sets.update(prompt=PROMPT_FEATURES, split_half_rate=('split_half_rate',))
    by_name = {t.name: i for i, t in enumerate(theorems)}
    rng = np.random.default_rng(seed)
    out = dict(target_solved=s, best_cap=dict(cap=c_best, tokens=t_cap), sets={},
               diagnostic_sets=['prompt', 'split_half_rate'])
    for set_name, cols in sets.items():
        res = {}
        for p in PREFIXES:
            rows = [(t.name, smp.index, [feats[(t.name, smp.index)][p][c] for c in cols], smp.success)
                    for t in theorems for smp in t.samples if p in feats[(t.name, smp.index)]]
            if not rows:
                continue
            pred = np.array([r[2][0] for r in rows]) if set_name == 'split_half_rate' else cv_scores(rows)
            y = np.array([r[3] for r in rows], bool)
            a = auroc(pred, y)
            groups = {}
            for i, r in enumerate(rows):
                groups.setdefault(by_name[r[0]], []).append(i)
            keys = list(groups)
            vals = []
            for _ in range(boot):
                pick = rng.integers(0, len(keys), len(keys))
                idx = np.concatenate([groups[keys[j]] for j in pick])
                v = auroc(pred[idx], y[idx])
                if v is not None:
                    vals.append(v)
            scores = {(r[0], r[1]): {p: pred[i]} for i, r in enumerate(rows)}
            sweep = []
            for q in np.linspace(0.05, 0.95, 19):
                thr = float(np.quantile(pred, q))
                r = replay(theorems, scored(scores, {p: thr}))
                t_s, _ = tokens_at(r['total'], r['success_at'], s)
                sweep.append(dict(quantile=round(float(q), 2), threshold=thr, tokens=t_s,
                                  vs_best_cap=1 - t_s / t_cap if math.isfinite(t_s) else None))
            reached = [x for x in sweep if x['vs_best_cap'] is not None]
            res[p] = dict(samples=len(rows), positives=int(y.sum()), auroc=a,
                          auroc_split=auroc_split(pred, y, [r[0] for r in rows]),
                          auroc_low=float(np.percentile(vals, 2.5)) if vals else None,
                          auroc_high=float(np.percentile(vals, 97.5)) if vals else None,
                          best_in_sample=max(reached, key=lambda x: x['vs_best_cap']) if reached else None,
                          sweep=sweep)
        out['sets'][set_name] = dict(features=list(cols), prefixes=res)
    return out


def synthetic():
    S = Sample
    return [Theorem('A', [S(0, 10, False), S(1, 20, True), S(2, 5, True)]),
            Theorem('B', [S(0, 12, False), S(1, 3, False)]),
            Theorem('C', [S(0, 6, True)])]


def self_test():
    th = synthetic()
    base = replay(th, no_abort)
    assert list(base['total']) == [30, 15, 6] and list(base['success_at'][[0, 2]]) == [30, 6]
    assert math.isinf(base['success_at'][1])
    assert tokens_at(base['total'], base['success_at'], 1) == (18.0, 6.0)
    assert tokens_at(base['total'], base['success_at'], 2) == (51.0, 30.0)
    assert math.isinf(tokens_at(base['total'], base['success_at'], 3)[0])
    st = budget_stats(th, base, 25)
    assert st['solved'] == 1 and st['tokens'] == 25 + 15 + 6, st
    assert st['samples_started'] == 2 + 2 + 1 and st['exhausted_theorems'] == 1, st
    o4 = replay(th, oracle(4))
    assert list(o4['total']) == [24, 7, 6] and tokens_at(o4['total'], o4['success_at'], 2) == (37.0, 24.0)
    c8 = replay(th, length_cap(8))
    assert list(c8['total']) == [21, 11, 6] and tokens_at(c8['total'], c8['success_at'], 2) == (38.0, 21.0)
    c4 = replay(th, length_cap(4))
    assert list(c4['total']) == [12, 7, 4] and not np.isfinite(c4['success_at']).any()
    c16 = replay(th, length_cap(16))
    assert tokens_at(c16['total'], c16['success_at'], 2) == (31.0 + 15 + 6, 31.0)
    r0 = replay(th, random_abort(4, 0.0, 1))
    assert list(r0['total']) == list(base['total'])
    r1 = replay(th, random_abort(8, 1.0, 1))
    assert list(r1['total']) == list(c8['total'])
    sc = replay(th, scored({('A', 0): {4: 0.1}, ('A', 1): {4: 0.9}}, {4: 0.5}))
    assert list(sc['total']) == [24, 15, 6]
    assert budget_stats(th, sc, 1e9)['solved'] == 2
    try:
        trajectory(th[2], lambda t, s: 6)
        raise AssertionError('accepted abort at the sample end')
    except ValueError:
        pass
    assert gate(0.31, 0.16) == 'GO' and gate(0.31, 0.10) == 'WEAK' and gate(0.14, 0.0) == 'NO-GO'
    assert gate(None, None) == 'NO-GO'
    assert auroc([0.1, 0.4, 0.35, 0.8], [0, 0, 1, 1]) == 0.75
    assert auroc([0.5, 0.5], [0, 1]) == 0.5 and auroc([1, 2], [1, 1]) is None
    rng = np.random.default_rng(0)
    x = rng.normal(size=(400, 2))
    y = (x[:, 0] + 0.3 * rng.normal(size=400) > 0).astype(float)
    w = fit_logistic(x, y)
    assert w[1] > 1 and abs(w[2]) < 0.5, w
    rows = [('t%d' % (i // 4), i % 4, [x[i, 0], x[i, 1]], y[i]) for i in range(400)]
    pred = cv_scores(rows)
    assert not np.isnan(pred).any() and auroc(pred, y) > 0.9
    enc = {b: c for c, b in byte_decoder().items()}
    vocab = {''.join(enc[b] for b in 'Hi'.encode()): 0, ''.join(enc[b] for b in ' ≥'.encode()): 1,
             ''.join(enc[b] for b in '\n'.encode()): 2}
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / 'tokenizer.json'
        p.write_text(json.dumps(dict(model=dict(type='BPE', vocab=vocab), decoder=dict(type='ByteLevel'),
                                     added_tokens=[dict(id=3, content='<|im_end|>', special=True)])))
        d = Detokenizer(p)
        assert d.decode([0, 1, 2, 3]) == 'Hi ≥\n' and d.decode([0, 3], skip_special=False) == 'Hi<|im_end|>'
    f = prefix_features('Plan\nWait\n```lean4\nhave h : x := by\n  nlinarith\n  nlinarith\n', 40, 100, 30)
    assert f['lean_started'] == 1 and f['count_nlinarith'] == 2 and f['max_lean_line_repeat'] == 2
    assert f['tokens_since_lean'] == 10 and f['per1k_Wait'] == 25.0
    t = Theorem('T', [Sample(0, 4, False, token_ids=[0, 2, 0, 1])], prompt_chars=7)
    sf = sample_features(d, t, t.samples[0], (1, 2, 3, 4))
    assert set(sf) == {1, 2, 3} and sf[3]['prompt_chars'] == 7 and sf[3]['chars_per_token'] == 5 / 3
    h = headroom(th, boot=50, random_seeds=5)
    assert h['s_max'] == 2 and h['classes'] == dict(never=1, mixed=1, always=1)
    for t in th:
        for x in t.samples:
            x.prompt_tokens, x.verify_cpu = 1, 100.0
    g1 = replay(th, no_abort, gpu_cost(1.0))
    assert list(g1['total']) == [32, 17, 7] and list(g1['success_at'][[0, 2]]) == [32, 7]
    o4g = replay(th, oracle(4), gpu_cost(0.5, lean_cpu=True))
    assert list(o4g['total']) == [2.5 + 110.5, 2.5 + 2 + 100, 3.5 + 100], list(o4g['total'])
    cc = cost_comparison(th, dict(tokens=token_cost, gpu=gpu_cost(1.0)), random_seeds=3, boot=20,
                         prefixes=(4,), gate_prefix=4, caps=(4, 8, 16))
    assert cc['costs']['tokens']['oracle'][4] == 37.0 and cc['costs']['gpu']['no_abort'] == 32 + 17 + 7
    assert cc['costs']['tokens']['best_cap'] == dict(cap=8, cost=38.0) and cc['random_rate'] == 2 / 5
    assert abs(cc['costs']['tokens']['headroom'][4] - (1 - 37 / 38)) < 1e-12
    for t in th:
        for x in t.samples:
            x.prompt_tokens, x.verify_cpu = 0, 0.0
    sp = auroc_split([0.2, 0.3, 0.0, 0.1], [0, 1, 0, 1], ['a', 'a', 'b', 'b'])
    assert sp['within'] == 1.0 and sp['within_pairs'] == 2 and sp['between'] == 0.5 and sp['pooled'] == 0.75, sp
    assert auroc_split([0.9, 0.1, 0.5], [1, 0, 1], ['a', 'b', 'c'])['within'] is None
    t = Theorem('X', [Sample(i, 10, i in (0, 1, 3)) for i in range(4)])
    assert split_half_rate(t, t.samples[0]) == 1.0 and split_half_rate(t, t.samples[1]) == 0.5
    assert split_half_rate(t, t.samples[2]) == 1.0 and family('amc12a_2019_p21') == 'amc12'
    assert family('mathd_numbertheory_64') == 'mathd_numbertheory' and family('foo') == 'other'
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        (run / 'gen' / 'valid').mkdir(parents=True)
        (run / 'verify' / 'valid').mkdir(parents=True)
        (run / 'bank.json').write_text(json.dumps(dict(theorems=[
            dict(name=n, split='valid', prompt='p', family='x' if n == 'a' else 'y') for n in ('a', 'b', 'c')])))
        (run / 'protocol.json').write_text('{}')
        for n in ('a', 'b', 'c'):
            (run / 'gen' / 'valid' / (n + '.jsonl')).write_text(''.join(json.dumps(dict(
                sample=i, output_tokens=5, prompt_tokens=2)) + '\n' for i in range(2)))
        (run / 'verify' / 'valid' / 'a.jsonl').write_text(
            '{"sample": 1, "kind": "verified", "passed": true, "cpu_seconds": 3.0}\n'
            '{"sample": 0, "kind": "truncated", "passed": false}\n')
        (run / 'verify' / 'valid' / 'b.jsonl').write_text('{"sample": 0, "kind": "truncated", "passed": false}\n{"sam')
        ths, rep_ = load_bank(run, 'valid', 2, verified_only=True)
        assert [t.name for t in ths] == ['a'] and rep_['unverified_excluded'] == ['b', 'c'], rep_
        assert ths[0].samples[1].verify_cpu == 3.0 and ths[0].samples[0].prompt_tokens == 2
        ths, rep_ = load_bank(run, 'valid', 2, family='x')
        assert [t.name for t in ths] == ['a'] and rep_['family'] == 'x' and len(rep_['input_sha256']) == 4, rep_
        try:
            load_bank(run, 'valid', 2)
            raise AssertionError('full mode accepted an unfinished verify file')
        except (SystemExit, json.JSONDecodeError):
            pass
    print('self-test passed')


def check_detokenizer(detok, run, split, theorems, n=20):
    """Decoding saved ids must reproduce saved text (special tokens skipped)."""
    bad, seen = 0, 0
    for t in theorems[:n]:
        for g in read_jsonl(run / 'gen' / split / (t.name + '.jsonl'))[:1]:
            seen += 1
            bad += detok.decode(g['token_ids']) != g['text']
    return dict(checked=seen, mismatched=bad)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--self-test', action='store_true')
    p.add_argument('--run', type=Path)
    p.add_argument('--split', default='valid')
    p.add_argument('--pool', type=int, default=16)
    p.add_argument('--out', type=Path)
    p.add_argument('--features', action='store_true')
    p.add_argument('--tokenizer', type=Path)
    p.add_argument('--boot', type=int, default=2000)
    p.add_argument('--verified-only', action='store_true',
                   help='pilot: exclude theorems whose verification is unfinished (never the gate)')
    p.add_argument('--verify-dir', default='verify',
                   help='label directory under --run (default: first-pass verify)')
    p.add_argument('--family', help='keep only bank rows of this family (e.g. proofnet)')
    p.add_argument('--gpu-seconds-per-token', type=float,
                   help='measured generation GPU-seconds per output token; adds the secondary cost models')
    a = p.parse_args()
    if a.self_test:
        self_test()
        return
    if not (a.run and a.out):
        p.error('--run and --out are required')
    started, cpu0 = time.monotonic(), time.process_time()
    theorems, report = load_bank(a.run, a.split, a.pool, keep_tokens=a.features, verified_only=a.verified_only,
                                 verify_dir=a.verify_dir, family=a.family)
    result = dict(script='leansignal/analysis/early_abort.py', split=a.split, verify_dir=a.verify_dir, pool=a.pool, pilot=a.verified_only,
                  prefixes=PREFIXES, caps=[CAPS[0], CAPS[-1], CAPS[1] - CAPS[0]], bank=report,
                  headroom=headroom(theorems, boot=a.boot))
    if a.gpu_seconds_per_token:
        g = a.gpu_seconds_per_token
        result['cost'] = dict(gpu_seconds_per_token=g, verification=verification_cost_summary(theorems),
                              **cost_comparison(theorems, dict(tokens=token_cost, gpu_seconds=gpu_cost(g),
                                                               gpu_plus_lean_cpu=gpu_cost(g, lean_cpu=True))))
    if a.features:
        detok = Detokenizer(a.tokenizer)
        result['detokenizer_check'] = check_detokenizer(detok, a.run, a.split, theorems)
        result['tokenizer_sha256'] = sha_file(a.tokenizer)
        result['features'] = feature_baselines(theorems, detok)
    result['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                             gpu_seconds=0, api_calls=0)
    a.out.write_text(json.dumps(result, indent=1, default=float) + '\n')
    g = result['headroom']['gate']
    print(json.dumps(dict(theorems=report['theorems'], s_max=result['headroom']['s_max'], gate=g), indent=1))


if __name__ == '__main__':
    sys.exit(main())
