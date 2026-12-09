#!/usr/bin/env python3
"""Frozen confirmatory analysis of the within/between-theorem dissociation on a sealed split.

Every model (probe, PCA, hazard, cost) is fitted on the training bank (miniF2F-valid) only
and applied unchanged to the evaluation bank. Three parts, each with a rule fixed in the plan:

  within   the two frozen within-theorem primaries at 4,096 tokens (DeepConf lowest-window
           confidence; theorem-centred layer-27 probe): equivalence to no signal (TOST, margin),
           detection and usefulness (Bonferroni over the two primaries)
  between  the prompt-only hidden state (prompt_last, layer 27): AUROC of never-solved versus
           solvable theorems, and its paired difference against the statement baseline (B2) and,
           by an amendment, against the strong statement-text baseline STE:cv of 053 (B3)
  alloc    declared secondary: solved theorems at 10% of the all-16 budget, prompt signal
           versus round-robin, then versus failed-draw lengths (fixed sequence)
  base     declared secondary (086 amendment), only with --base-features: the same prompt-only
           stage-1 model on the base model's (Qwen/Qwen3-8B) prompt state for the identical prompt,
           and the prover's AUROC minus the base model's (B4), reported beside B1-B3, not gated by them
  public   declared sensitivity (amendment), only with --exclude: the within and between parts
           rerun, models unchanged, on the evaluation theorems not on a list of theorems with public
           full solutions; with the solve counts of listed and unlisted theorems. Reported beside the
           headline; it does not change any decision above

Commands:
  --self-test                         synthetic checks with hand-computed answers
  power --run R --features D --encoder E --simulation S --out F
                                      valid only: equivalence power by planted signals, margin table,
                                      between-theorem power by resampling out-of-fold valid scores
  analyze --run R --features D --encoder E --eval-run R2 --eval-features D2 --eval-split test --freeze J
          --exclude L --base-features Q --eval-base-features Q2 --out F
                                      the one confirmatory run; refuses unless the five scripts match
                                      the hashes in the freeze file, the encoder files match ENCODER_SHA256
                                      and, when the freeze file pins one, the exclusion list matches it
  analyze ... --dry-run insample|holdout
                                      valid as if it were test (output marked as a dry run)
  freeze [--exclude L] [--base-features Q --eval-base-features Q2] --out J
                                      write the hashes of the five scripts, the frozen encoder files, the
                                      exclusion list and the base model's prompt-state files
  power ... --exclude L               also between-theorem power on valid theorems not on the list

Another prover (107): --layer L reads the prompt and prefix hidden states at decoder layer L (default 27,
Goedel-Prover-V2-8B's; the rule is third_quarter_layer(n): 27 of 36, 23 of 30); --train-pool K fits on the
training bank's first K samples per theorem (default 16; the evaluation bank always has 16). Features of a
model of another depth are accepted when they are prefill-v1 with that depth's quarter layers. With the
defaults every output is the one frozen by 051.

Requires Python 3.9+ and numpy; B3 (power, analyze) also needs scikit-learn, torch and transformers
and a local copy of the frozen encoder.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
try:
    import resource
except ImportError:
    resource = None
import sys
import time

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
from leansignal.analysis import early_abort as ea
from leansignal.analysis import internal_signals as isg
from leansignal.analysis import allocation as al
from leansignal.analysis import dissociation as ds

PREFIX = 4096
LAYER = 27
POOL = 16
L2 = 1.0
BOOT = 2000
SEED = 0
MARGIN = 0.10
TOST_ALPHA = 0.05
DETECT_ALPHA = 0.05 / 2
BETWEEN_BAR = 0.75
ALLOC_BUDGET = 0.1
DESCRIPTIVE_BUDGETS = (0.2, 0.3)
FROZEN_FILES = ('leansignal/analysis/dissociation_test.py', 'leansignal/analysis/internal_signals.py', 'leansignal/analysis/allocation.py',
                'leansignal/analysis/early_abort.py', 'leansignal/analysis/dissociation.py')
# B3's encoder (053): sentence-transformers/all-MiniLM-L6-v2, revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41
ENCODER_SHA256 = {
    'REVISION': '9d73db3316b1ee7a5b46683908230341a0e9c5bf26d88af2f26aec590b10fb57',
    'config.json': '953f9c0d463486b10a6871cc2fd59f223b2c70184f49815e7efbcab5d8908b41',
    'model.safetensors': '53aa51172d142c89d9012cce15ae4d6cc0ca6895895114379cacb4fab128d9db',
    'special_tokens_map.json': '303df45a03609e4ead04bc3dc1536d0ab19b5358db685b6f3da123d05ec200e3',
    'tokenizer.json': 'be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037',
    'tokenizer_config.json': 'acb92769e8195aabd29b7b2137a9e6d6e25c476a4f15aa4355c233426c61576b',
    'vocab.txt': '07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3'}
DRY_RUN_TRAIN_FOLDS = (0, 1, 2)
GOEDEL_LAYERS = (9, 18, 27, 36)


def quarter_layers(n):
    """prefill_features.quarter_layers: 1-based layers at a quarter, half, three quarters and all of the depth."""
    return [(n * q + 2) // 4 for q in (1, 2, 3, 4)]


def third_quarter_layer(n):
    """The layer rule (107): the third of quarter_layers, which gives 051's 27 for 36 layers and 23 for 30."""
    return quarter_layers(n)[2]


def check_spec(spec):
    """prefill-v1 features: 007's frozen definition (hash prefix), or the same definition with another depth's
    quarter layers (prefill_features.features_for), whose recorded hash must be the hash of that definition."""
    f = spec['features']
    if f['version'] != isg.FEATURE_VERSION:
        return False
    layers = list(f.get('layers', []))
    if spec['hash'].startswith(isg.FEATURE_HASH_PREFIX):
        return layers == list(GOEDEL_LAYERS)
    sha = lambda d: hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()  # noqa: E731
    return (len(layers) == 4 and layers == quarter_layers(layers[-1]) and spec['hash'] == sha(f)
            and sha(dict(f, layers=list(GOEDEL_LAYERS))).startswith(isg.FEATURE_HASH_PREFIX))


def load_features(theorems, feat_dir, p=PREFIX, layer=LAYER):
    """One pass over a split's prefill-v1 files: prompt_last (n x d, mean over samples, as 045),
    and for samples longer than p, DeepConf lowest-group confidence and the prefix hidden state."""
    spec = json.loads((feat_dir.parent / 'features.json').read_text())
    if not check_spec(spec):
        raise SystemExit('Feature version or hash differs from prefill-v1')
    if layer not in spec['features']['layers']:
        raise SystemExit('Layer %d is not among the extracted layers %s' % (layer, spec['features']['layers']))
    li = spec['features']['layers'].index(layer)
    index = {(r['name'], r['sample']): r for r in ea.read_jsonl(feat_dir / 'index.jsonl')}
    prompt, conf, hid, bad = None, {}, {}, 0
    for ti, t in enumerate(theorems):
        for s in t.samples:
            row = index.get((t.name, s.index))
            if row is None:
                raise SystemExit('Features missing for %s %d' % (t.name, s.index))
            if row['token_ids_sha256'] != hashlib.sha256(json.dumps(s.token_ids).encode()).hexdigest():
                bad += 1
            z = np.load(feat_dir / row['file'])
            pos = list(z['positions'])
            h = z['hidden'][:, li].astype(np.float32)
            if prompt is None:
                prompt = np.zeros((len(theorems), h.shape[1]), np.float64)
            prompt[ti] += h[pos.index('prompt_last')] / len(t.samples)
            if s.length > p:
                arrays = {k: z[k][:p] for k in ('top20_mean_logprob', 'logprob', 'entropy', 'mass_above')}
                conf[(t.name, s.index)] = isg.confidence_features(arrays, p)['deepconf_lowest_group']
                hid[(t.name, s.index)] = h[pos.index('prefix_%d' % p)]
    if bad:
        raise SystemExit('%d feature files do not match the saved token ids' % bad)
    return dict(prompt=prompt, conf=conf, hid=hid,
                report=dict(dir=str(feat_dir), index_sha256=ea.sha_file(feat_dir / 'index.jsonl'),
                            features_hash=spec['hash']))


def subset(theorems, feats, keep):
    """Theorems whose fold is in keep, with their features (dry run only)."""
    return subset_by(theorems, feats, lambda t: ea.fold_of(t.name) in keep)


def subset_by(theorems, feats, keep):
    """Theorems for which keep(theorem) is true, with their features."""
    idx = [i for i, t in enumerate(theorems) if keep(t)]
    names = {theorems[i].name for i in idx}
    out = dict(prompt=feats['prompt'][idx], conf={k: v for k, v in feats['conf'].items() if k[0] in names},
               hid={k: v for k, v in feats['hid'].items() if k[0] in names}, report=feats['report'])
    if 'base' in feats:
        out['base'] = feats['base'][idx]
    return [theorems[i] for i in idx], out


def load_base(theorems, path, layer=LAYER):
    """B4 (086): the base model's prompt-only state at `layer` (leansignal/features/prompt_states.py output: names, hidden
    [n, 4, d], layers), one row per theorem in bank order; the file must cover exactly these theorems."""
    z = np.load(path)
    names = [str(n) for n in z['names']]
    if sorted(names) != sorted(t.name for t in theorems) or len(set(names)) != len(names):
        raise SystemExit('Base prompt states in %s do not cover exactly the bank theorems' % path)
    pos = {n: i for i, n in enumerate(names)}
    li = [int(v) for v in z['layers']].index(layer)
    return z['hidden'][[pos[t.name] for t in theorems], li].astype(np.float64), dict(
        file=str(path), sha256=ea.sha_file(path), layer=layer)


def at_risk(theorems, p=PREFIX):
    return [(t.name, s.index, s.success) for t in theorems for s in t.samples if s.length > p]


def within_interval(score, y, names, boot=BOOT, seed=SEED):
    """Within-theorem AUROC with theorem-clustered percentile intervals at 90%, 95% and Bonferroni-2."""
    score, y = np.asarray(score, float), np.asarray(y, bool)
    g = isg.group_ids(list(names))
    U, P = isg.group_u(score, y, g)
    if P.sum() == 0:
        return dict(within=None, mixed_theorems=0, samples=len(y))
    W = isg.boot_weights(len(U), boot, seed)
    den = W @ P
    vals = np.where(den > 0, (W @ U) / np.where(den > 0, den, 1), np.nan)
    q = lambda v: float(np.nanpercentile(vals, v))  # noqa: E731
    a, b = 100 * TOST_ALPHA, 100 * DETECT_ALPHA / 2
    return dict(within=float(U.sum() / P.sum()), mixed_theorems=int((P > 0).sum()), pairs=int(P.sum()),
                samples=len(y), successes=int(y.sum()), low90=q(a), high90=q(100 - a), low95=q(2.5), high95=q(97.5),
                low_bonferroni=q(b), high_bonferroni=q(100 - b))


def equivalence_verdict(st, margin=MARGIN):
    """Frozen labels for one primary (orientation fixed: higher = more likely to succeed)."""
    if st.get('within') is None:
        return dict(verdict='not evaluable')
    lo, hi = 0.5 - margin, 0.5 + margin
    below = st['high90'] < hi
    equivalent = below and st['low90'] > lo
    detected = st['low_bonferroni'] > 0.5 or st['high_bonferroni'] < 0.5
    useful = st['low_bonferroni'] > hi or st['high_bonferroni'] < lo
    tag = ' (detected, inside the margin)' if detected else ''
    if useful:
        v = 'useful signal' + (' (reversed)' if st['high_bonferroni'] < lo else '')
    elif equivalent:
        v = 'no useful signal in either direction' + tag
    elif below:
        v = 'no useful signal in the frozen orientation' + (' (reversal detected)' if detected else '')
    elif detected:
        v = 'detected, usefulness undetermined'
    else:
        v = 'inconclusive'
    return dict(verdict=v, below_margin=bool(below), equivalent=bool(equivalent), detected=bool(detected),
                useful=bool(useful), margin=margin,
                smallest_margin_shown=float(max(abs(st['low90'] - 0.5), abs(st['high90'] - 0.5))),
                smallest_upper_margin_shown=float(max(0.0, st['high90'] - 0.5)))


def probe_fit(theorems, hid, p=PREFIX):
    """Theorem-centred probe on all training rows at p: PCA (32, standardised) + L2 logistic."""
    rows = at_risk(theorems, p)
    x = isg.demean(np.stack([hid[(r[0], r[1])] for r in rows]).astype(np.float64), [r[0] for r in rows])
    pca = al.pca_fit(x, isg.PCA_DIM)
    w = ea.fit_logistic(al.pca_apply(pca, x), np.array([r[2] for r in rows], float), L2)
    return pca, w


def probe_score(model, rows, hid):
    pca, w = model
    x = isg.demean(np.stack([hid[(r[0], r[1])] for r in rows]).astype(np.float64), [r[0] for r in rows])
    z = al.pca_apply(pca, x)
    return np.hstack([np.ones((len(z), 1)), z]) @ w


def part_within(train, tf, evalb, ef, boot=BOOT):
    rows = at_risk(evalb)
    y = np.array([r[2] for r in rows], bool)
    names = [r[0] for r in rows]
    scores = dict(confidence=np.array([ef['conf'][(r[0], r[1])] for r in rows]),
                  probe=probe_score(probe_fit(train, tf['hid']), rows, ef['hid']))
    out = {}
    for k, sc in scores.items():
        st = within_interval(sc, y, names, boot)
        out[k] = dict(stats=st, pooled_auroc=ea.auroc(sc, y), **equivalence_verdict(st))
    out['decision'] = dict(
        no_useful_within_signal=bool(all(out[k].get('below_margin') for k in scores)),
        no_useful_within_signal_either_direction=bool(all(out[k].get('equivalent') for k in scores)),
        C4=('supported: ' + ', '.join(k for k in scores if out[k].get('useful'))) if any(
            out[k].get('useful') for k in scores) else 'not supported',
        rule='primary: no useful within-theorem signal iff both primaries have upper 90%% theorem-clustered bounds '
             'under %.2f (one-sided at %.2f each, intersection-union); stronger: both 90%% intervals inside '
             '(%.2f, %.2f); C4 supported iff a Bonferroni-2 interval lies beyond the margin'
             % (0.5 + MARGIN, TOST_ALPHA, 0.5 - MARGIN, 0.5 + MARGIN))
    return out, scores


def statement_matrix(theorems):
    fam = [ea.family(t.name) for t in theorems]
    return np.column_stack([np.log(np.maximum([t.prompt_chars for t in theorems], 1))] +
                           [np.array([float(a == f) for a in fam]) for f in ea.FAMILIES])


def rate_model(x, rate, pca):
    """Theorem-level logistic on fractional pass rates (045's stage 1). Returns a scorer x -> log-odds."""
    if pca:
        m = al.pca_fit(x, al.PCA_DIM)
        tf = lambda v: al.pca_apply(m, v)  # noqa: E731
    else:
        mu, sd = x.mean(0), x.std(0)
        sd = np.where(sd > 0, sd, 1.0)
        tf = lambda v: (v - mu) / sd  # noqa: E731
    w = ea.fit_logistic(tf(x), rate, L2)

    def score(v):
        p = np.clip(ea.predict_logistic(w, tf(v)), 1e-6, 1 - 1e-6)
        return np.log(p / (1 - p))
    return score


def theorem_rates(theorems):
    return np.array([t.solved_samples / len(t.samples) for t in theorems])


def auroc_boot(scores, pos, W):
    """AUROC per bootstrap multiplicity row (first row = point); scores: dict name -> higher = never solved."""
    return {k: np.array([al.weighted_auroc(v, pos, w) if w @ pos > 0 and w @ ~pos > 0 else np.nan for w in W])
            for k, v in scores.items()}


def interval(v):
    rest = v[1:]
    return dict(point=float(v[0]), low95=float(np.nanpercentile(rest, 2.5)), high95=float(np.nanpercentile(rest, 97.5)))


def statement_inputs(theorems, run, split, encoder):
    """053's statement text for each theorem (from the run's bank.json, this split only): Lean tokens and the
    frozen encoder's embedding. Returns name -> (tokens, embedding) and the number truncated by the encoder."""
    bank = json.loads((run / 'bank.json').read_text())
    prompts = {t['name']: t['prompt'] for t in bank['theorems'] if t['split'] == split}
    missing = [t.name for t in theorems if t.name not in prompts]
    if missing:
        raise SystemExit('No prompt in bank.json for %d theorems' % len(missing))
    texts = [ds.statement_text(prompts[t.name]) for t in theorems]
    emb, truncated = ds.encode(texts, encoder)
    return {t.name: (ds.lean_tokens(x), e) for t, x, e in zip(theorems, texts, emb)}, truncated


def ste_blocks(theorems, st, tfidf):
    """053's S+T+E blocks: length + source, TF-IDF (vocabulary fitted elsewhere), encoder embedding."""
    return [('dense', statement_matrix(theorems)), ('tfidf', ds.tfidf_apply(tfidf, [st[t.name][0] for t in theorems])),
            ('dense', np.stack([st[t.name][1] for t in theorems]))]


def ste_fit_apply(train, evalb, st):
    """B3's statement baseline, fit-on-valid form of 053's STE:cv: TF-IDF vocabulary, block scaling and C (inner
    5-fold theorem CV on never-vs-solvable AUROC) from the training theorems only; one L2 logistic fit on all of
    them; predicted pass rate for the evaluation theorems."""
    tfidf = ds.tfidf_fit([st[t.name][0] for t in train])
    n = len(train)
    tr = np.r_[np.ones(n, bool), np.zeros(len(evalb), bool)]
    x = ds.prep([(k, np.vstack([a, b])) for (k, a), (_, b) in zip(ste_blocks(train, st, tfidf),
                                                                   ste_blocks(evalb, st, tfidf))], tr, colscale=True)
    rate = np.r_[theorem_rates(train), np.zeros(len(evalb))]
    inner = np.r_[[ea.fold_of('inner:' + t.name) for t in train], np.full(len(evalb), -1)]
    pred, C = ds.fit_cv_head(x, rate, rate == 0, tr, ~tr, inner)
    return pred, dict(C=C, tfidf_vocab=len(tfidf[0]), train_theorems=n)


def part_between(train, tf, evalb, ef, boot=BOOT, ste=None):
    rate = theorem_rates(train)
    prompt_m = rate_model(tf['prompt'], rate, pca=True)
    stmt_m = rate_model(statement_matrix(train), rate, pca=False)
    scores = dict(prompt=-prompt_m(ef['prompt']), statement=-stmt_m(statement_matrix(evalb)))
    if ste is not None:
        scores['statement_text'] = -ste
    if 'base' in tf:                             # B4 (086)
        scores['base'] = -rate_model(tf['base'], rate, pca=True)(ef['base'])
    s = np.array([t.solved_samples for t in evalb])
    never = s == 0
    W = np.vstack([np.ones(len(evalb)), al.boot_matrix(len(evalb), boot, SEED + 1)])
    a = auroc_boot(scores, never, W)
    out = dict(never=int(never.sum()), solvable=int((~never).sum()), always=int((s == POOL).sum()))
    for k in scores:
        out[k] = interval(a[k])
    out['prompt_minus_statement'] = interval(a['prompt'] - a['statement'])
    if ste is not None:
        out['prompt_minus_statement_text'] = interval(a['prompt'] - a['statement_text'])
        out['within_family'] = within_family(scores, never, [t.name for t in evalb], boot)
    if 'base' in scores:
        out['prompt_minus_base'] = interval(a['prompt'] - a['base'])
        if ste is not None:
            out['base_minus_statement_text'] = interval(a['base'] - a['statement_text'])
    keep = s < POOL
    am = auroc_boot({k: v[keep] for k, v in scores.items()}, never[keep], W[:, keep])
    out['never_vs_mixed'] = {k: interval(v) for k, v in am.items()}
    b1 = out['prompt']['low95'] > BETWEEN_BAR
    b2 = b1 and out['prompt_minus_statement']['low95'] > 0
    out['decision'] = dict(
        B1_strong_between_signal=bool(b1), B2_beyond_statement=bool(b2),
        rule='B1: lower 95%% bound of the prompt AUROC (never vs solvable) > %.2f; B2, tested only if B1 holds '
             '(fixed sequence): lower 95%% bound of prompt minus statement AUROC > 0' % BETWEEN_BAR)
    if ste is not None:
        out['decision']['B3_beyond_statement_text'] = bool(b2 and out['prompt_minus_statement_text']['low95'] > 0)
        out['decision']['rule_B3'] = ('B3 (amendment), tested only if B1 and B2 hold (fixed sequence): lower 95% '
                                      'bound of prompt minus statement-text (053 STE:cv, fitted on all training '
                                      'theorems) AUROC > 0; within_family is reported, not tested')
    if 'base' in scores:
        d = out['prompt_minus_base']
        out['decision']['B4_prover_vs_base'] = b4_label(d)
        out['decision']['rule_B4'] = ('B4 (amendment 086), declared secondary outside the B1-B3 sequence and '
                                      'reported whatever they show: 95% interval of prompt minus base-model AUROC '
                                      '(never vs solvable, same resamples); above 0: prover above base; below 0: '
                                      'base above prover; otherwise not resolved')
    return out, prompt_m


def b4_label(d):
    if d['low95'] > 0:
        return 'prover above base'
    if d['high95'] < 0:
        return 'base above prover'
    return 'not resolved'


def strat_boot(fam, boot, seed):
    """Bootstrap multiplicity rows resampling theorems within each stratum (stratum sizes fixed); row 0 = ones."""
    rng = np.random.default_rng(seed)
    W = np.zeros((boot, len(fam)))
    for f in sorted(set(fam)):
        idx = np.flatnonzero(fam == f)
        draws = rng.integers(0, len(idx), (boot, len(idx)))
        for b in range(boot):
            W[b, idx] = np.bincount(draws[b], minlength=len(idx))
    return np.vstack([np.ones(len(fam)), W])


def within_family(scores, never, names, boot=BOOT, seed=SEED + 2):
    """Reported secondary, not a gate (as 064 recommended): never-vs-solvable AUROC pooled over
    Mann-Whitney pairs inside each source family (early_abort.family), so ranking between families does not
    count; stratified theorem bootstrap (within families); point and 95% per score and prompt minus each."""
    fam = np.array([ea.family(n) for n in names])
    W = strat_boot(fam, boot, seed)
    vals = {k: np.zeros(len(W)) for k in scores}
    pairs = np.zeros(len(W))
    used = []
    for f in sorted(set(fam)):
        m = fam == f
        if never[m].any() and (~never[m]).any():
            used.append(f)
            Wm = W[:, m]
            P = (Wm @ never[m]) * (Wm @ ~never[m])
            pairs += P
            for k, v in scores.items():
                a = np.array([al.weighted_auroc(v[m], never[m], w) if p > 0 else 0.0 for w, p in zip(Wm, P)])
                vals[k] += a * P
    vals = {k: np.where(pairs > 0, v / np.where(pairs > 0, pairs, 1), np.nan) for k, v in vals.items()}
    out = dict(families=used, pairs=float(pairs[0]))
    for k, v in vals.items():
        out[k] = interval(v)
        if k != 'prompt':
            out['prompt_minus_' + k] = interval(vals['prompt'] - v)
    return out


def load_exclude(path, split):
    """Names of the split's theorems with public full solutions, from the list file (public_solutions.py)."""
    d = json.loads(path.read_text())
    if split not in d:
        raise SystemExit('No %s list in %s' % (split, path))
    return set(d[split])


def fisher_two_sided(a, b, c, d):
    """Fisher's exact test for the 2x2 table [[a, b], [c, d]]: two-sided p (tables no more likely)."""
    r1, c1, n = a + b, a + c, a + b + c + d

    def prob(x):
        return math.comb(c1, x) * math.comb(n - c1, r1 - x) / math.comb(n, r1)
    p0 = prob(a)
    lo, hi = max(0, r1 + c1 - n), min(r1, c1)
    return float(min(1.0, sum(prob(x) for x in range(lo, hi + 1) if prob(x) <= p0 * (1 + 1e-9))))


def solve_table(evalb, listed):
    """Never / mixed / always counts of listed and unlisted theorems; Fisher p for never-solved and for
    always-solved shares (reported, not tested)."""
    out = {}
    for key, member in (('listed', True), ('unlisted', False)):
        s = [t.solved_samples for t in evalb if (t.name in listed) == member]
        out[key] = dict(theorems=len(s), never=sum(x == 0 for x in s), mixed=sum(0 < x < POOL for x in s),
                        always=sum(x == POOL for x in s), mean_pass_rate=float(np.mean(s) / POOL) if s else None)
    L, U = out['listed'], out['unlisted']
    out['fisher_p_never'] = fisher_two_sided(L['never'], L['theorems'] - L['never'],
                                             U['never'], U['theorems'] - U['never'])
    out['fisher_p_always'] = fisher_two_sided(L['always'], L['theorems'] - L['always'],
                                              U['always'], U['theorems'] - U['always'])
    return out


def part_public(train, tf, evalb, ef, ste, listed, boot=BOOT):
    """Declared sensitivity: within and between, models fitted on the training bank as in the headline,
    evaluated on the theorems not in listed. B3's statement-text scores are the headline's (the fit uses training
    theorems only, so they do not depend on which evaluation theorems are kept)."""
    keep = np.array([t.name not in listed for t in evalb])
    sub, sf = subset_by(evalb, ef, lambda t: t.name not in listed)
    out = dict(excluded=int((~keep).sum()), kept=len(sub), solve_table=solve_table(evalb, listed),
               note='declared sensitivity, reported beside the headline; it changes no headline decision')
    out['within'], _ = part_within(train, tf, sub, sf, boot)
    out['between'], _ = part_between(train, tf, sub, sf, boot, ste=ste[keep])
    return out


def transfer_hazard(tb, eb, tr_scalars, ev_scalars):
    """allocation.fit_hazard with one split: fit on training bank tb (first TRAIN_ORDERS orders),
    predict on evaluation bank eb (all orders). Scalars are (value, present-or-None) pairs."""
    k = tb.k
    j = np.arange(k)
    full_t, full_e = (tb.n, tb.first.shape[1], k), (eb.n, eb.first.shape[1], eb.k)
    risk = j[None, None, :] <= tb.first[:, :al.TRAIN_ORDERS, None]
    tr_sc, ev_sc = [], []
    for (vt, pt), (ve, pe) in zip(tr_scalars, ev_scalars):
        v_tr = np.broadcast_to(vt, full_t)[:, :al.TRAIN_ORDERS]
        p_tr = np.broadcast_to(pt, full_t)[:, :al.TRAIN_ORDERS] if pt is not None else None
        sel = risk if p_tr is None else risk & p_tr
        mu, sd = v_tr[sel].mean(), v_tr[sel].std()
        sd = sd if sd > 0 else 1.0
        p_ev = np.broadcast_to(pe, full_e) if pe is not None else None
        for v, pr, out in (((v_tr - mu) / sd, p_tr, tr_sc), ((np.broadcast_to(ve, full_e) - mu) / sd, p_ev, ev_sc)):
            out.append((np.where(pr, v, 0.0) if pr is not None else v, pr))
    X = al.design(tr_sc, risk.shape)
    y = j[None, None, :] == tb.first[:, :al.TRAIN_ORDERS, None]
    w = ea.fit_logistic(X[risk], y[risk].astype(float), L2)
    Xe = design_beyond(ev_sc, full_e, k).reshape(-1, X.shape[-1])
    q = ea.predict_logistic(w, Xe).reshape(full_e)
    xa = np.hstack([np.ones((int(risk.sum()), 1)), X[risk]])
    pen = np.full(xa.shape[1], L2)
    pen[0] = 0.0
    beta = np.linalg.solve(xa.T @ xa + np.diag(pen), xa.T @ tb.Lo[:, :al.TRAIN_ORDERS][risk])
    c = np.maximum(np.hstack([np.ones((len(Xe), 1)), Xe]) @ beta, al.MIN_COST).reshape(full_e)
    return q, c


def design_beyond(scalars, shape, k_fit):
    """allocation.design for an evaluation bank with more draws than the training bank (107: training on K < 16
    samples): the draw-index indicators stop at the last fitted draw (draws >= k_fit share draw k_fit - 1's), the
    log(1 + j) interactions continue. With equal draw counts this is allocation.design itself."""
    if shape[-1] == k_fit:
        return al.design(scalars, shape)
    jc = np.minimum(np.broadcast_to(np.arange(shape[-1]), shape), k_fit - 1)
    j = np.broadcast_to(np.arange(shape[-1]), shape)
    cols = [(jc == i).astype(float) for i in range(1, k_fit)]
    for val, present in scalars:
        val = np.broadcast_to(val, shape)
        cols += [val, val * np.log1p(j)]
        if present is not None:
            cols.append(1.0 - np.broadcast_to(present, shape))
    return np.stack(cols, -1)


def budget_points(eb, curves, W, budgets):
    """Expected solved at each budget share of the all-16 cost: point (row 0) and per bootstrap row."""
    full = W @ curves['U']['cost'][:, -1]
    out = {}
    for name, cur in curves.items():
        cost, solved = W @ cur['cost'], W @ cur['solved']
        out[name] = {b: np.array([al.solved_at(cost[i], solved[i], b * full[i]) for i in range(len(W))])
                     for b in budgets}
    return out


def part_alloc(train, tf, evalb, ef, prompt_m, boot=BOOT, layer=LAYER):
    m1 = 'M1_prompt_l%d' % layer
    tb, eb = al.Bank.from_theorems(train), al.Bank.from_theorems(evalb)
    oof, _ = al.stage1_crossfit(tb, tf['prompt'], np.arange(tb.n))    # training values out of fold, as 045
    m1_tr, m1_ev = (oof[:, None, None], None), (prompt_m(ef['prompt'])[:, None, None], None)
    st_tr, st_ev = al.statement_scalars(tb), al.statement_scalars(eb)
    curves = dict(U=al.cap_curve(eb), O=al.index_curve(eb, al.oracle_q(eb)))
    for name, tr, ev in (('S+L', st_tr + al.trace_scalars(tb), st_ev + al.trace_scalars(eb)),
                         (m1, st_tr + [m1_tr], st_ev + [m1_ev])):
        q, c = transfer_hazard(tb, eb, tr, ev)
        curves[name] = al.index_curve(eb, q / c)
    W = np.vstack([np.ones(eb.n), al.boot_matrix(eb.n, boot, SEED)])
    budgets = (ALLOC_BUDGET,) + DESCRIPTIVE_BUDGETS
    pts = budget_points(eb, curves, W, budgets)
    out = dict(solved={n: {'%.1f' % b: float(v[b][0]) for b in budgets} for n, v in pts.items()},
               s_max=int((eb.s > 0).sum()), all16_cost=float(curves['U']['cost'][:, -1].sum()))
    cmp = {}
    for a, b in ((m1, 'U'), (m1, 'S+L'), ('S+L', 'U'), ('O', 'U')):
        for bud in budgets:
            cmp['%s_over_%s@%.1f' % (a, b, bud)] = interval(pts[a][bud] - pts[b][bud])
    out['comparisons'] = cmp
    a1 = cmp['%s_over_U@%.1f' % (m1, ALLOC_BUDGET)]['low95'] > 0
    a2 = a1 and cmp['%s_over_S+L@%.1f' % (m1, ALLOC_BUDGET)]['low95'] > 0
    out['decision'] = dict(
        A1_prompt_beats_round_robin=bool(a1), A2_prompt_beats_failed_lengths=bool(a2),
        rule='declared secondary at %.0f%% of the all-16 cost: A1 lower 95%% bound of M1 minus U > 0; A2, only if '
             'A1 holds (fixed sequence): lower 95%% bound of M1 minus S+L > 0' % (100 * ALLOC_BUDGET))
    return out


def planted(y, names, a, rng):
    return isg.planted(y, names, a, 1.0, rng)


def equivalence_power(theorems, sizes, aurocs, margins=(0.05, 0.075, 0.10), reps=500, boot=1000, seed=SEED):
    """Share of planted-signal draws (true within AUROC a) whose 90% interval lies inside (0.5 +- margin),
    resampling the bank's at-risk mixed theorems (real labels) to each size."""
    rows = at_risk(theorems)
    pool = {}
    for r in rows:
        pool.setdefault(r[0], []).append(r[2])
    mixed = [np.array(v, bool) for v in pool.values() if 0 < sum(v) < len(v)]
    rng = np.random.default_rng(seed)
    out = dict(pool_mixed_theorems=len(mixed), reps=reps, boot=boot, table={})
    for a in aurocs:
        row = {}
        for n in sizes:
            hits = {m: 0 for m in margins}
            upper = {m: 0 for m in margins}
            det, widths = 0, []
            for _ in range(reps):
                pick = rng.integers(0, len(mixed), n)
                yy = np.concatenate([mixed[i] for i in pick])
                nn = np.concatenate([np.full(len(mixed[i]), j) for j, i in enumerate(pick)]).astype(str)
                st = within_interval(planted(yy, nn, a, rng), yy, nn, boot, int(rng.integers(1 << 30)))
                for m in margins:
                    hits[m] += st['low90'] > 0.5 - m and st['high90'] < 0.5 + m
                    upper[m] += st['high90'] < 0.5 + m
                det += st['low_bonferroni'] > 0.5 or st['high_bonferroni'] < 0.5
                widths.append(st['high90'] - st['low90'])
            row[str(n)] = dict({'equivalent_margin_%.3f' % m: hits[m] / reps for m in margins},
                               **{'below_margin_%.3f' % m: upper[m] / reps for m in margins},
                               detected=det / reps, median_width90=float(np.median(widths)))
        out['table']['%.2f' % a] = row
    return out


def margin_table(sim):
    """What a within-theorem AUROC buys on valid: 025's planted-signal abort savings, net of the null."""
    s = sim['simulation']
    ref = s['reference']
    h = s['headroom']['tau_1.0']
    null = h['0.50']['mean_headroom']
    return dict(oracle_headroom=ref['oracle_headroom'], null_mean_saving=null,
                rows={a: dict(mean_saving=v['mean_headroom'], net_of_null=v['mean_headroom'] - null,
                              share_of_oracle=(v['mean_headroom'] - null) / ref['oracle_headroom'])
                      for a, v in h.items()})


def between_power(theorems, feats, sizes=(244, 122), reps=300, boot=500, seed=SEED, st=None, pool=None):
    """Resample valid theorems with their out-of-fold prompt and statement scores; share of resamples where
    B1 and B2 (and, with st, B3 and the sequence B1-B2-B3) would hold (nested bootstrap). Adding st leaves the
    random stream and so the B1 and B2 numbers unchanged. pool: indices to resample from (default all); the
    out-of-fold scores always come from all theorems."""
    rate = theorem_rates(theorems)
    folds = np.array([ea.fold_of(t.name) for t in theorems])
    xs = statement_matrix(theorems)
    sc = dict(prompt=np.zeros(len(theorems)), statement=np.zeros(len(theorems)))
    for f in range(5):
        tr, te = folds != f, folds == f
        sc['prompt'][te] = -rate_model(feats['prompt'][tr], rate[tr], True)(feats['prompt'][te])
        sc['statement'][te] = -rate_model(xs[tr], rate[tr], False)(xs[te])
    never = np.array([t.solved_samples == 0 for t in theorems])
    if st is not None:      # 053's out-of-fold STE:cv, recomputed (same folds and inner folds as 053)
        names = [t.name for t in theorems]
        inner = np.array([ea.fold_of('inner:' + n) for n in names])
        toks = [st[n][0] for n in names]
        emb = np.stack([st[n][1] for n in names])
        S = statement_matrix(theorems)
        pred, chosen = ds.oof_scores(lambda tr: [('dense', S), ('tfidf', ds.tfidf_apply(ds.tfidf_fit(
            [toks[i] for i in np.flatnonzero(tr)]), toks)), ('dense', emb)], rate, never, folds, inner, 'cv')
        sc['statement_text'] = -pred
    rng = np.random.default_rng(seed)
    out = dict(oof_valid={k: ea.auroc(v, never) for k, v in sc.items()}, reps=reps, boot=boot, sizes={})
    if pool is not None:
        out['pool'] = dict(theorems=len(pool), never=int(never[pool].sum()),
                           oof_auroc={k: ea.auroc(v[pool], never[pool]) for k, v in sc.items()})
    if st is not None:
        out['statement_text_chosen_C'] = chosen
    for n in sizes:
        b1 = b2 = b3 = b3_alone = 0
        for _ in range(reps):
            pick = rng.integers(0, len(theorems), n) if pool is None else rng.choice(pool, n)
            W = np.vstack([np.ones(n), al.boot_matrix(n, boot, int(rng.integers(1 << 30)))])
            a = auroc_boot({k: v[pick] for k, v in sc.items()}, never[pick], W)
            ok1 = np.nanpercentile(a['prompt'][1:], 2.5) > BETWEEN_BAR
            b1 += ok1
            ok2 = ok1 and np.nanpercentile((a['prompt'] - a['statement'])[1:], 2.5) > 0
            b2 += ok2
            if st is not None:
                ok3 = np.nanpercentile((a['prompt'] - a['statement_text'])[1:], 2.5) > 0
                b3_alone += ok3
                b3 += ok2 and ok3
        out['sizes'][str(n)] = dict(B1=b1 / reps, B1_and_B2=b2 / reps)
        if st is not None:
            out['sizes'][str(n)].update(B3_alone=b3_alone / reps, B1_B2_and_B3=b3 / reps)
    return out


def alloc_power_from_045(path):
    """Normal-approximation power of A1 and A2 at 10% from 045's exploratory gains and bootstrap SEs."""
    d = json.loads(path.read_text())
    z = 1.959963984540054
    out = {}
    for key in ('M1_prompt_l27_over_U', 'M1_prompt_l27_over_S+L'):
        g, se = d[key]['budget0.1']['gain'], d[key]['budget0.1']['se']
        out[key] = dict(gain=g, se=se, power=0.5 * (1 + math.erf((g / se - z) / math.sqrt(2))))
    return out


def file_hashes():
    root = HERE.parents[1]
    return {f: ea.sha_file(root / f) for f in FROZEN_FILES}


def check_freeze(path, exclude=None, base=None):
    """Script hashes must match; if the freeze pins an exclusion list, exclude must be that file; if it pins
    the base model's prompt-state files (086), base must be (training file, evaluation file) with those hashes."""
    d = json.loads(path.read_text())
    frozen = d['sha256']
    now = dict(file_hashes(), **{f: ea.sha_file(HERE.parents[1] / f) for f in frozen if f not in FROZEN_FILES})
    bad = [f for f in sorted(set(FROZEN_FILES) | set(frozen)) if frozen.get(f) != now[f]]
    if bad:
        raise SystemExit('Not the frozen analysis: %s differ from %s' % (', '.join(bad), path))
    if 'exclude_sha256' in d and (exclude is None or ea.sha_file(exclude) != d['exclude_sha256']):
        raise SystemExit('The freeze pins an exclusion list; --exclude is missing or differs from it')
    if 'base_sha256' in d:
        pinned = d['base_sha256']
        if base is None or None in base or [ea.sha_file(base[0]), ea.sha_file(base[1])] != [pinned['train'],
                                                                                           pinned['eval']]:
            raise SystemExit('The freeze pins base-model prompt states; --base-features or --eval-base-features '
                             'is missing or differs from it')
    return now


def check_encoder(d):
    """The encoder directory must hold exactly the frozen files (053's MiniLM revision)."""
    if d is None:
        raise SystemExit('--encoder is required (B3)')
    now = {f.name: ea.sha_file(f) for f in sorted(d.iterdir()) if f.is_file()}
    if now != ENCODER_SHA256:
        raise SystemExit('Encoder files in %s differ from the frozen MiniLM revision' % d)
    return now


def self_test():
    rng = np.random.default_rng(3)
    base = dict(within=0.5, low90=0.45, high90=0.55, low_bonferroni=0.42, high_bonferroni=0.58)
    assert equivalence_verdict(base)['verdict'] == 'no useful signal in either direction'
    assert equivalence_verdict(dict(base, within=0.55, low90=0.52, high90=0.58, low_bonferroni=0.51,
                                    high_bonferroni=0.59))['verdict'] == \
        'no useful signal in either direction (detected, inside the margin)'
    v = equivalence_verdict(dict(base, within=0.46, low90=0.399, high90=0.52, low_bonferroni=0.38,
                                 high_bonferroni=0.53))
    assert v['verdict'] == 'no useful signal in the frozen orientation' and v['below_margin'] and not v['equivalent']
    assert equivalence_verdict(dict(base, within=0.43, low90=0.37, high90=0.49, low_bonferroni=0.35,
                                    high_bonferroni=0.495))['verdict'] == \
        'no useful signal in the frozen orientation (reversal detected)'
    assert equivalence_verdict(dict(base, within=0.7, low90=0.64, high90=0.76, low_bonferroni=0.62,
                                    high_bonferroni=0.78))['verdict'] == 'useful signal'
    assert equivalence_verdict(dict(base, within=0.3, low90=0.24, high90=0.36, low_bonferroni=0.22,
                                    high_bonferroni=0.38))['verdict'] == 'useful signal (reversed)'
    assert equivalence_verdict(dict(base, low90=0.38, high90=0.62, low_bonferroni=0.35,
                                    high_bonferroni=0.65))['verdict'] == 'inconclusive'
    assert equivalence_verdict(dict(base, within=0.6, low90=0.53, high90=0.67, low_bonferroni=0.51,
                                    high_bonferroni=0.69))['verdict'] == 'detected, usefulness undetermined'
    y = rng.random(400) < 0.4
    names = rng.integers(0, 40, 400).astype(str)
    sc = 0.8 * y + rng.normal(size=400)
    a, b = within_interval(sc, y, names, 300, 7), isg.within_stats(sc, y, names, 300, 7)
    assert abs(a['within'] - b['within']) < 1e-12 and abs(a['low95'] - b['low95']) < 1e-12
    assert abs(a['low_bonferroni'] - b['low_bonferroni']) < 1e-12
    assert abs(a['high_bonferroni'] - b['high_bonferroni']) < 1e-12 and a['low_bonferroni'] < a['low95']
    assert a['low_bonferroni'] <= a['low95'] <= a['low90'] <= a['within'] <= a['high90'] <= a['high95']
    def bank(n, seed):
        r = np.random.default_rng(seed)
        ths, hid = [], {}
        for i in range(n):
            u = r.normal(size=8) * 5
            smp = []
            for k in range(POOL):
                ok = bool(r.random() < 0.5)
                smp.append(ea.Sample(k, 5000, ok))
                hid[('t%d' % i, k)] = (u + r.normal(size=8) + 1.5 * ok * np.eye(8)[0]).astype(np.float32)
            ths.append(ea.Theorem('t%d' % i, smp, 100))
        return ths, hid
    tr, htr = bank(60, 1)
    ev, hev = bank(30, 2)
    rows = at_risk(ev)
    s = probe_score(probe_fit(tr, htr), rows, hev)
    w = within_interval(s, [r[2] for r in rows], [r[0] for r in rows], 200)
    assert w['within'] > 0.75, w
    n, k = 160, POOL
    rate = np.where(rng.random(n) < 0.2, 0.0, rng.beta(1, 1, n))
    Y = rng.random((n, k)) < rate[:, None]
    L = np.where(Y, rng.integers(500, 3000, (n, k)), rng.integers(2000, 20000, (n, k))).astype(float)
    sb = al.Bank(['t%03d' % i for i in range(n)], L, Y, np.zeros((n, k), bool), rng.integers(100, 400, n), orders=60)
    good = ((sb.s == 0) + 0.3 * rng.normal(size=n))[:, None, None]
    qg, cg = transfer_hazard(sb, sb, [(good, None)], [(good, None)])
    qv, cv = transfer_hazard(sb, sb, [], [])
    assert abs(cv[:, :, 0].mean() - sb.L.mean()) < 0.05 * sb.L.mean()
    curves = dict(U=al.cap_curve(sb), G=al.index_curve(sb, qg / cg), V=al.index_curve(sb, qv / cv))
    W = np.vstack([np.ones(n), al.boot_matrix(n, 50, 0)])
    pts = budget_points(sb, curves, W, (0.2,))
    assert pts['G'][0.2][0] > pts['U'][0.2][0] + 5, (pts['G'][0.2][0], pts['U'][0.2][0])
    assert abs(pts['V'][0.2][0] - pts['U'][0.2][0]) < 0.06 * n, (pts['V'][0.2][0], pts['U'][0.2][0])
    rate2 = np.where(rng.random(n) < 0.2, 0.0, rng.beta(1, 1, n))
    Y2 = rng.random((n, k)) < rate2[:, None]
    L2_ = np.where(Y2, rng.integers(500, 3000, (n, k)), rng.integers(2000, 20000, (n, k))).astype(float)
    eb = al.Bank(['e%03d' % i for i in range(n)], L2_, Y2, np.zeros((n, k), bool), rng.integers(100, 400, n), orders=60)
    good2 = ((eb.s == 0) + 0.3 * rng.normal(size=n))[:, None, None]
    q2, c2 = transfer_hazard(sb, eb, [(good, None)], [(good2, None)])
    c_eb = dict(U=al.cap_curve(eb), G=al.index_curve(eb, q2 / c2))
    p2 = budget_points(eb, c_eb, np.ones((1, n)), (0.2,))
    assert p2['G'][0.2][0] > p2['U'][0.2][0] + 5
    x = rng.normal(size=(120, 40))
    r = 1 / (1 + np.exp(-2 * x[:, 0]))
    sc = -rate_model(x, r, pca=True)(x)
    assert ea.auroc(sc, r < 0.3) > 0.85
    pos = r < 0.3
    assert abs(auroc_boot(dict(a=sc), pos, np.ones((1, 120)))['a'][0] - ea.auroc(sc, pos)) < 1e-12
    def sbank(n, prefix, r):
        ths, st = [], {}
        for i in range(n):
            hard = bool(r.random() < 0.25)
            ok = r.random(POOL) < (0.0 if hard else 0.6)
            ths.append(ea.Theorem('%s_%d' % (prefix, i), [ea.Sample(k, 1000, bool(o)) for k, o in enumerate(ok)],
                                  int(r.integers(100, 400))))
            toks = ['theorem', 'x', ':', 'ℝ'] + (['hardtok'] if hard ^ (r.random() < 0.1) else ['easytok'])
            st[ths[-1].name] = (toks + list(r.choice(['a', 'b', 'c', 'd'], 3)), r.normal(size=6))
        return ths, st
    tr_b, st_tr = sbank(120, 'mathd_algebra_tr', rng)
    ev_b, st_ev = sbank(80, 'mathd_algebra_ev', rng)
    pred, info = ste_fit_apply(tr_b, ev_b, dict(st_tr, **st_ev))
    nev = np.array([t.solved_samples == 0 for t in ev_b])
    assert ea.auroc(-pred, nev) > 0.8 and info['C'] in ds.C_GRID, (ea.auroc(-pred, nev), info)
    wf = within_family(dict(prompt=-pred, other=rng.normal(size=80)), nev, [t.name for t in ev_b], 20)
    assert wf['families'] == ['mathd_algebra'] and abs(wf['prompt']['point'] - ea.auroc(-pred, nev)) < 1e-12
    assert 'leansignal/analysis/dissociation.py' in FROZEN_FILES
    sb_w = strat_boot(np.array(['a'] * 5 + ['b'] * 3), 50, 0)
    assert (sb_w[:, :5].sum(1) == 5).all() and (sb_w[:, 5:].sum(1) == 3).all() and (sb_w[0] == 1).all()
    assert abs(fisher_two_sided(3, 1, 1, 3) - 34 / 70) < 1e-12
    assert abs(fisher_two_sided(4, 0, 0, 4) - 2 / 70) < 1e-12
    tab = solve_table(ev_b, {ev_b[0].name, ev_b[1].name})
    assert tab['listed']['theorems'] == 2 and tab['unlisted']['theorems'] == 78
    sub, _ = subset_by(ev_b, dict(prompt=np.zeros((80, 2)), conf={}, hid={}, report={}), lambda t: t.name != ev_b[0].name)
    assert len(sub) == 79 and sub[0].name == ev_b[1].name
    def planted_x(ths, r, strength):
        nev_ = np.array([t.solved_samples == 0 for t in ths], float)
        return strength * nev_[:, None] * np.eye(40)[0] + r.normal(size=(len(ths), 40))
    tf_b = dict(prompt=planted_x(tr_b, rng, 3.0), base=planted_x(tr_b, rng, 0.0))
    ef_b = dict(prompt=planted_x(ev_b, rng, 3.0), base=planted_x(ev_b, rng, 0.0), conf={}, hid={}, report={})
    ob, _ = part_between(tr_b, tf_b, ev_b, ef_b, 200)
    assert abs(ob['prompt_minus_base']['point'] - (ob['prompt']['point'] - ob['base']['point'])) < 1e-12
    assert ob['decision']['B4_prover_vs_base'] == 'prover above base', ob['prompt_minus_base']
    assert b4_label(dict(low95=-0.1, high95=-0.01)) == 'base above prover'
    assert b4_label(dict(low95=-0.1, high95=0.1)) == 'not resolved'
    assert 'B4_prover_vs_base' not in part_between(tr_b, dict(prompt=tf_b['prompt']), ev_b, ef_b, 20)[0]['decision']
    sub_b, sf_b = subset_by(ev_b, ef_b, lambda t: t.name != ev_b[0].name)
    assert (sf_b['base'] == ef_b['base'][1:]).all()
    assert third_quarter_layer(36) == LAYER == 27 and third_quarter_layer(30) == 23
    assert quarter_layers(36) == list(GOEDEL_LAYERS) and quarter_layers(30) == [8, 15, 23, 30]
    sc8 = [(good, None), (rng.normal(size=(n, 1, 1)), np.ones((n, 1, 1), bool))]
    assert np.array_equal(design_beyond(sc8, (n, 60, k), k), al.design(sc8, (n, 60, k)))
    d16 = design_beyond(sc8, (n, 2, 16), 8)
    assert d16.shape[-1] == al.design(sc8, (n, 2, 8)).shape[-1]
    assert np.array_equal(d16[..., :8, :], al.design(sc8, (n, 2, 8)))
    assert np.array_equal(d16[..., 8:, :7], np.broadcast_to(d16[..., 7:8, :7], d16[..., 8:, :7].shape))
    sb8 = al.Bank(sb.names, sb.L[:, :8], sb.Y[:, :8], sb.T[:, :8], sb.prompt_chars, orders=60)
    good8 = ((sb8.s == 0) + 0.3 * rng.normal(size=n))[:, None, None]
    q8, c8 = transfer_hazard(sb8, eb, [(good8, None)], [(good2, None)])
    assert q8.shape == (n, eb.first.shape[1], 16) and c8.shape == q8.shape
    p8 = budget_points(eb, dict(U=al.cap_curve(eb), G=al.index_curve(eb, q8 / c8)), np.ones((1, n)), (0.2,))
    assert p8['G'][0.2][0] > p8['U'][0.2][0] + 5
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        pth = Path(d) / 'freeze.json'
        pth.write_text(json.dumps(dict(sha256=file_hashes())))
        check_freeze(pth)
        bad = dict(file_hashes(), **{FROZEN_FILES[0]: '0' * 64})
        pth.write_text(json.dumps(dict(sha256=bad)))
        try:
            check_freeze(pth)
            raise AssertionError('freeze mismatch not caught')
        except SystemExit:
            pass
        extra = 'leansignal/features/prefill_features.py'          # a freeze may pin more files than FROZEN_FILES (107)
        pth.write_text(json.dumps(dict(sha256=dict(file_hashes(), **{extra: ea.sha_file(HERE.parents[1] / extra)}))))
        check_freeze(pth)
        pth.write_text(json.dumps(dict(sha256=dict(file_hashes(), **{extra: '0' * 64}))))
        try:
            check_freeze(pth)
            raise AssertionError('extra pinned file mismatch not caught')
        except SystemExit:
            pass
        lst = Path(d) / 'list.json'
        lst.write_text(json.dumps(dict(test=['a'])))
        pth.write_text(json.dumps(dict(sha256=file_hashes(), exclude_sha256=ea.sha_file(lst))))
        check_freeze(pth, lst)
        for wrong in (None, pth):
            try:
                check_freeze(pth, wrong)
                raise AssertionError('exclusion list mismatch not caught')
            except SystemExit:
                pass
        q1, q2 = Path(d) / 'q1.npz', Path(d) / 'q2.npz'
        order = [t.name for t in ev_b]
        np.savez(q1, names=np.array(order[::-1]), hidden=np.arange(80 * 4 * 3, dtype=np.float32).reshape(80, 4, 3),
                 layers=np.array([9, 18, 27, 36]))
        hb, _ = load_base(ev_b, q1)
        assert (hb[0] == np.arange(80 * 4 * 3).reshape(80, 4, 3)[79, 2]).all()
        np.savez(q2, names=np.array(order[1:]), hidden=np.zeros((79, 4, 3), np.float32), layers=np.array([9, 18, 27, 36]))
        try:
            load_base(ev_b, q2)
            raise AssertionError('incomplete base states not caught')
        except SystemExit:
            pass
        pth.write_text(json.dumps(dict(sha256=file_hashes(), base_sha256=dict(train=ea.sha_file(q1),
                                                                               eval=ea.sha_file(q2)))))
        check_freeze(pth, None, (q1, q2))
        for wrong in (None, (q1, None), (q2, q1)):
            try:
                check_freeze(pth, None, wrong)
                raise AssertionError('base-state mismatch not caught')
            except SystemExit:
                pass
        try:
            check_encoder(Path(d))
            raise AssertionError('encoder mismatch not caught')
        except SystemExit:
            pass
    try:
        ea.load_bank(Path('/nonexistent'), 'test', POOL)
        raise AssertionError('test split not refused')
    except SystemExit:
        pass
    print('self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('command', nargs='?', choices=('power', 'analyze', 'freeze'))
    ap.add_argument('--run', type=Path, help='training rollout run (valid split)')
    ap.add_argument('--features', type=Path, help='training feature split directory (<features>/bank/valid)')
    ap.add_argument('--eval-run', type=Path)
    ap.add_argument('--eval-features', type=Path)
    ap.add_argument('--eval-split', default='test')
    ap.add_argument('--dry-run', choices=('insample', 'holdout'))
    ap.add_argument('--freeze', type=Path, help='freeze.json with the frozen script hashes (required for test)')
    ap.add_argument('--encoder', type=Path, help="local copy of B3's frozen encoder (053's MiniLM revision)")
    ap.add_argument('--simulation', type=Path, help="025's simulation-clean-valid.json (margin table)")
    ap.add_argument('--alloc-exploratory', type=Path, help="045's exploratory-budget10.json (allocation power)")
    ap.add_argument('--exclude', type=Path, help='list of theorems with public full solutions (declared sensitivity)')
    ap.add_argument('--base-features', type=Path, help="B4: base model's prompt states for the training bank")
    ap.add_argument('--eval-base-features', type=Path, help="B4: base model's prompt states for the evaluation bank")
    ap.add_argument('--boot', type=int, default=BOOT)
    ap.add_argument('--layer', type=int, default=LAYER, help='decoder layer of the prompt and prefix states (107)')
    ap.add_argument('--train-pool', type=int, default=POOL, help='training samples per theorem (107)')
    ap.add_argument('--out', type=Path)
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if a.command == 'freeze':
        d = dict(sha256=file_hashes(), encoder_sha256=ENCODER_SHA256)
        if a.exclude:
            d['exclude_sha256'] = ea.sha_file(a.exclude)
        if a.base_features or a.eval_base_features:
            if not (a.base_features and a.eval_base_features):
                ap.error('freeze needs both --base-features and --eval-base-features')
            d['base_sha256'] = dict(train=ea.sha_file(a.base_features), eval=ea.sha_file(a.eval_base_features))
        a.out.write_text(json.dumps(d, indent=1) + '\n')
        return
    if not (a.command and a.run and a.features and a.out):
        ap.error('a command, --run, --features and --out are required')
    started, cpu0 = time.monotonic(), time.process_time()
    train, trep = ea.load_bank(a.run, 'valid', a.train_pool, keep_tokens=True)
    if trep['incomplete_excluded']:
        raise SystemExit('Training bank incomplete at %d samples: %d theorems' % (a.train_pool,
                                                                                 len(trep['incomplete_excluded'])))
    tf = load_features(train, a.features, layer=a.layer)
    if a.base_features:
        tf['base'], brep = load_base(train, a.base_features)
    result = dict(script='leansignal/analysis/dissociation_test.py', command=a.command, train_bank=trep,
                  train_features=tf['report'], script_sha256=file_hashes())
    if (a.layer, a.train_pool) != (LAYER, POOL):     # defaults leave 051's output keys unchanged
        result['prover_options'] = dict(layer=a.layer, train_pool=a.train_pool)
    enc = check_encoder(a.encoder)
    st, truncated = statement_inputs(train, a.run, 'valid', a.encoder)
    result['encoder'] = dict(dir=str(a.encoder), files_sha256=enc, train_truncated=truncated)
    if a.base_features:
        result['train_base_features'] = brep
    if a.command == 'power':
        mixed = equivalence_power(train, (1,), (0.5,), reps=1, boot=2)['pool_mixed_theorems']
        result['equivalence_power'] = equivalence_power(
            train, sizes=(mixed, 30, 20), aurocs=(0.40, 0.45, 0.46, 0.49, 0.50, 0.55, 0.60, 0.65, 0.70))
        if a.simulation:
            result['margin_table'] = margin_table(json.loads(a.simulation.read_text()))
            result['margin_table']['source_sha256'] = ea.sha_file(a.simulation)
        result['between_power'] = between_power(train, tf, st=st)
        if a.alloc_exploratory:
            result['alloc_power'] = alloc_power_from_045(a.alloc_exploratory)
        if a.exclude:
            listed = load_exclude(a.exclude, 'valid')
            pool = np.array([i for i, t in enumerate(train) if t.name not in listed])
            result['exclude'] = dict(file=str(a.exclude), sha256=ea.sha_file(a.exclude), split='valid',
                                     listed=len(listed))
            result['between_power_public_excluded'] = between_power(train, tf, sizes=(160, 120), seed=SEED + 3,
                                                                    st=st, pool=pool)
    else:
        if a.dry_run:
            evalb, ef = train, tf
            if a.dry_run == 'holdout':
                rest = tuple(f for f in range(5) if f not in DRY_RUN_TRAIN_FOLDS)
                evalb, ef = subset(train, tf, rest)
                train, tf = subset(train, tf, DRY_RUN_TRAIN_FOLDS)
            result['dry_run'] = a.dry_run
            result['note'] = 'DRY RUN on miniF2F-valid as if it were test: not evidence, decisions are illustrative'
        else:
            if not (a.eval_run and a.eval_features and a.freeze):
                ap.error('analyze needs --eval-run, --eval-features and --freeze (or --dry-run)')
            result['freeze'] = dict(file=str(a.freeze), sha256=check_freeze(
                a.freeze, a.exclude, (a.base_features, a.eval_base_features)))
            evalb, erep = ea.load_bank(a.eval_run, a.eval_split, POOL, keep_tokens=True, sealed_ok=True)
            if erep['incomplete_excluded']:
                raise SystemExit('Evaluation bank incomplete: %d theorems' % len(erep['incomplete_excluded']))
            extra = set(erep['verifier_policies']) - set(trep['verifier_policies'])
            if extra:
                raise SystemExit('Evaluation labels use another verifier policy: %s' % sorted(extra))
            ef = load_features(evalb, a.eval_features, layer=a.layer)
            if a.base_features:
                if not a.eval_base_features:
                    ap.error('--base-features needs --eval-base-features')
                ef['base'], result['eval_base_features'] = load_base(evalb, a.eval_base_features)
            est, etrunc = statement_inputs(evalb, a.eval_run, a.eval_split, a.encoder)
            if set(est) & set(st):
                raise SystemExit('Evaluation theorem names overlap the training bank')
            st = dict(st, **est)
            result['encoder']['eval_truncated'] = etrunc
            result.update(eval_split=a.eval_split, eval_bank=erep, eval_features=ef['report'])
        result['train_theorems'], result['eval_theorems'] = len(train), len(evalb)
        result['within'], _ = part_within(train, tf, evalb, ef, a.boot)
        ste, result['statement_text_model'] = ste_fit_apply(train, evalb, st)
        result['between'], prompt_m = part_between(train, tf, evalb, ef, a.boot, ste=ste)
        result['alloc'] = part_alloc(train, tf, evalb, ef, prompt_m, a.boot, layer=a.layer)
        if a.exclude:
            split = 'valid' if a.dry_run else a.eval_split
            listed = load_exclude(a.exclude, split)
            known = {t.name for t in evalb} | ({t.name for t in train} if a.dry_run else set())
            if listed - known:
                raise SystemExit('%d listed theorems are not in the %s bank' % (len(listed - known), split))
            result['exclude'] = dict(file=str(a.exclude), sha256=ea.sha_file(a.exclude), split=split,
                                     listed=len(listed), listed_in_eval=sum(t.name in listed for t in evalb))
            result['public'] = part_public(train, tf, evalb, ef, ste, listed, a.boot)
    import sklearn
    import torch
    import transformers
    result['versions'] = dict(numpy=np.__version__, sklearn=sklearn.__version__, torch=torch.__version__,
                              transformers=transformers.__version__)
    result['compute'] = dict(host=os.uname().nodename if hasattr(os, 'uname') else os.name,
                             wall_seconds=time.monotonic() - started,
                             cpu_seconds=time.process_time() - cpu0,
                             peak_rss_mb=(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
                                          if resource is not None else None),
                             gpu_seconds=0, api_calls=0, lean_processes=0)
    a.out.write_text(json.dumps(result, indent=1, default=float) + '\n')
    print(json.dumps(dict(command=a.command, dry_run=a.dry_run, compute=result['compute']), indent=1))


if __name__ == '__main__':
    sys.exit(main())
