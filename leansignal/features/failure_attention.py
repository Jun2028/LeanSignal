#!/usr/bin/env python3
"""386b: where does the prover's attention go when Lean says no?

The 2026-11-26 direction asks for the model's own signals around the Lean
failure -- confidence, log-probability and **attention** -- described, not scored. This is
the attention half: one teacher-forced forward pass per saved attempt, with the attention
rows of the selected query positions aggregated on the fly, over the matched population of
the hidden-state read (361). Nothing here is a verdict or a usability bar: the record
reports group masses, entropy and top-1 as observations.

Population. The 361 matched population, imported unchanged from `error_states.bank_pairs`
and extended with the token span of every raw code line: per failed attempt, the target is
the last token before Lean's first error line (a line boundary), and one or two passing
siblings are planted at the same relative position (+-2%) of the same theorem. Banks:
Goedel and DeepSeek miniF2F, valid and sealed test, plus the descriptive ProofNet#-test.

Query sets. `dec` (the token immediately before the target line's first token), and the first
16 tokens of raw lines -2, -1, 0 (the target line) and +1 (the generated continuation,
declared post-hoc).

Key partition (six contiguous ranges, masses sum to 1). `prompt_pre`, `statement` (the
theorem declaration, with binder/type sub-masses), `prompt_post`, `own_far` (the model's
own output before the 20 tokens preceding its line), `own_recent` (those 20 tokens) and
`own_line` (the current line's tokens so far).

Signals. Per query token, per quarter-depth layer and per head: mass to each group, entropy
of the full key distribution, largest single-key mass. The full attention matrix is never
materialised: the model's attention output comes from `scaled_dot_product_attention`, and
the selected rows' weights are recomputed from the same q/k inside the attention call.

Class split. The same failed-minus-sibling cells are also reported within each error class
of the aligned line (the first header Lean printed, `386c`'s convention), for a class with at
least `MIN_CLASS` failures in a bank. It asks whether a difference at the rejected line is
carried by one line kind or holds across both; it adds no threshold, verdict or decision rule.

Length control. A group mass is a fraction of attention over every earlier key, and a failing
attempt has more of its own tokens before the same relative position than its plant does, so
a failed-versus-plant mass difference has a mechanical key-count part. Every label therefore
also reports the failure's and the plants' mean own-prefix length (the query's generated-token
index), and the same paired cells on the pairs whose failure and mean-plant own lengths agree
within `LENGTH_TOLS` (5, 10 and 20% of the larger). The full-population cells are unchanged;
the matched cells are descriptive sensitivities with their own n, never imputed and never a
threshold, bar or verdict.

Commands:
  pairs   --out D                              (CPU) population, line and statement spans
  freeze  --data D --out F                     (CPU) hashes of plan, module, inputs
  extract --data D --features F --freeze Z --model M --deepseek-model M2   (GPU) one pass per attempt
  analyse --data D --features F --freeze Z --out O   (CPU) tidy observations
  self-test

Requires Python 3.9+ and numpy (CPU); the extract phase needs torch/transformers.
No generation and no Lean call: every pass reads an already-saved attempt.
"""
import argparse
import collections
import json
import os
from pathlib import Path
import re
import time

import numpy as np

from leansignal.analysis import error_localisation as el
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.features.error_states import BANKS, bank_pairs, family_of, write_new
from leansignal.harness.rollouts import read_jsonl

MAX_QUERY = 16              # tokens queried per line
RECENT = 20                 # tokens immediately before the query's line
GROUPS = ('prompt_pre', 'statement', 'prompt_post', 'own_far', 'own_recent', 'own_line')
SUBS = ('binders', 'type')
METRICS = GROUPS + SUBS + ('entropy', 'top1')
QUERY_LABELS = ('dec', '-2', '-1', '0', '+1')
LINE_OFFSETS = (('-2', -2), ('-1', -1), ('0', 0), ('+1', 1))
BOOT = 4000
SEED = 386
MIN_CLASS = 20              # failures a class needs in a bank before its cells are reported
LENGTH_TOLS = (0.05, 0.10, 0.20)   # own-prefix agreement for the length control
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '386b-failure-attention' / 'PLAN.md'
DEFINITION = (
    'attention mass from the query tokens of a raw code line (its first 16 tokens; `dec` is the '
    'last token before the line) to six contiguous key groups -- prompt_pre, statement (theorem '
    'declaration, with binder/type sub-masses), prompt_post, own_far, own_recent (the 20 tokens '
    'before the line) and own_line -- plus the entropy (nats) of the full key distribution and '
    'the largest single-key mass, per quarter-depth layer and head. Failed attempts (Lean first '
    'error line) are compared with the same theorem\'s passing siblings planted at the same '
    'relative position (+-2%, line boundary). The same cells are reported within each error '
    'class of the aligned line (the first header Lean printed; 386c\'s convention) for the '
    'classes with at least ' + str(MIN_CLASS) + ' failures in a bank, and on the pairs whose '
    'failure and mean-plant own-prefix lengths agree within 5, 10 and 20% of the larger (a '
    'key-count control on a mass fraction; each label also reports both roles\' median '
    'own-prefix length). Observation only: no AUROC, no bar, no verdict.')
BRACKETS = {'(': ')', '[': ']', '{': '}'}


def sha(data):
    import hashlib
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def classifier_sha():
    """Hash of the module that turns Lean's printed header into the error class.

    The class cells read their labels from live verify rows through this module, so a freeze
    that pins the population but not the classifier would let a later edit change the cells
    under the same freeze."""
    from leansignal.analysis import failure_class_gap
    return sha(Path(failure_class_gap.__file__).read_bytes())


# --- spans (CPU) -------------------------------------------------------------------------

def parse_statement(rendered):
    """Char spans (start, colon, end) of the last theorem declaration in the prompt text.

    The type colon is the first ':' at bracket depth 0 after the declaration name; `end` is
    just after ':='. Returns None when the prompt has no parseable declaration."""
    cands = list(re.finditer(r'(?m)^theorem\s+', rendered))
    if not cands:
        return None
    start = cands[-1].start()
    m = re.match(r'[A-Za-z_][\w\'!?.]*', rendered[cands[-1].end():])
    if not m:
        return None
    i, depth, colon = cands[-1].end() + m.end(), 0, None
    while i < len(rendered):
        c = rendered[i]
        if c in BRACKETS:
            depth += 1
        elif c in ')]}':
            depth = max(0, depth - 1)
        elif c == ':' and depth == 0:
            if rendered.startswith(':=', i):
                return dict(start=start, colon=colon if colon is not None else i, end=i + 2)
            if colon is None:
                colon = i
        i += 1
    return None


def char_to_tokens(rendered, ends, c0, c1):
    """Token span [s, e) covering rendered[c0:c1): the token containing the first byte and the
    token containing the final byte are both included; an empty char span is refused."""
    b0, b1 = len(rendered[:c0].encode()), len(rendered[:c1].encode())
    if b1 <= b0:
        return None
    return int(np.searchsorted(ends, b0, 'right')), int(np.searchsorted(ends, b1 - 1, 'right')) + 1


def byte_alignment(ids, tb):
    """Cumulative token byte ends and the token byte string, or (None, None) if a byte is missing."""
    pieces = [tb.get(int(t)) for t in ids]
    if any(p is None for p in pieces):
        return None, None
    return np.cumsum([len(p) for p in pieces]).astype(np.int64), b''.join(pieces)


def statement_tokens(tokenizer, tb, prompt):
    """Frozen token spans of the theorem declaration inside the chat-templated prompt."""
    from leansignal.features.prefill_features import chat_prompt_ids
    ids = chat_prompt_ids(tokenizer, prompt)
    rendered = tokenizer.apply_chat_template([{'role': 'user', 'content': prompt}], tokenize=False,
                                             add_generation_prompt=True)
    ends, blob = byte_alignment(ids, tb)
    if ends is None or blob != rendered.encode():
        return None
    sp = parse_statement(rendered)
    if sp is None:
        return None
    start_end = char_to_tokens(rendered, ends, sp['start'], sp['end'])
    colon_end = char_to_tokens(rendered, ends, sp['colon'], sp['end'])
    if start_end is None or colon_end is None:
        return None
    s, e = start_end
    ts, te = colon_end
    if not (0 <= s < ts < te and te == e <= len(ids)):
        return None
    return dict(start=s, binders=[s, ts], type=[ts, te], end=e, prompt_tokens=len(ids))


def line_token_spans(g, tb):
    """Token spans [s, e) of every line of the raw code block, with the raw lines.

    The span is the line's own bytes: the token containing its first byte through the token
    containing its last byte. A token straddling the line boundary is counted in the line it
    starts, so a merged newline stays with the line it opens; the line's own last byte is
    always inside the span. The token immediately before the line's first token is the `dec`
    frame. Returns (spans, lines), or None."""
    rb = el.raw_block(g['text'])
    if rb is None:
        return None
    start, raw = rb
    if len(g['token_ids']) != int(g['output_tokens']):
        return None
    ends, _ = byte_alignment(g['token_ids'], tb)
    if ends is None:
        return None
    text, spans, raw_lines, off = g['text'], [], [], 0
    for line in raw.split('\n'):
        raw_lines.append(line)
        c0, c1 = start + off, start + off + len(line)
        if c1 > c0:
            b0, b1 = len(text[:c0].encode()), len(text[:c1].encode())
            s = int(np.searchsorted(ends, b0, 'right'))
            e = int(np.searchsorted(ends, b1 - 1, 'right')) + 1
            spans.append((s, e) if e > s else None)
        else:
            spans.append(None)
        off += len(line) + 1
    return spans, raw_lines


def line_after(spans, target, raws):
    """Index of the first content line whose first token is after `target` (the boundary).

    A whitespace-only line is skipped: it cannot be the line Lean rejects, and taking it as
    the target shifts every relative frame."""
    hits = [i for i, sp in enumerate(spans)
            if sp is not None and raws[i].strip() and sp[0] > target]
    return hits[0] if hits else None


def qlines(spans, i):
    """Query frames {label: {q: [s, e), line: L}} for a target line index.

    `dec` is the token immediately before line i's first token: the token whose row predicts
    the line's first token (the newline token before the line in most roles)."""
    out = {}
    for label, off in LINE_OFFSETS:
        j = i + off
        if 0 <= j < len(spans) and spans[j] is not None:
            s, e = spans[j]
            out[label] = dict(q=[s, min(e, s + MAX_QUERY)], line=s)
    s0 = spans[i][0]
    if s0 >= 1:
        out['dec'] = dict(q=[s0 - 1, s0], line=s0)
    return out


def frame_ranges(st, n_prompt, line_start, pos):
    """Six group ranges and two statement sub-ranges [a, b) for one query frame."""
    end = pos + 1

    def clamp(a, b):
        a, b = max(0, min(a, end)), max(0, min(b, end))
        return a, max(a, b)

    recent_start = max(n_prompt, line_start - RECENT)
    groups = [clamp(0, st['start']), clamp(st['start'], st['end']), clamp(st['end'], n_prompt),
              clamp(n_prompt, recent_start), clamp(recent_start, line_start), clamp(line_start, end)]
    subs = [clamp(*st['binders']), clamp(*st['type'])]
    return groups, subs


# --- population (CPU) --------------------------------------------------------------------

def bank_population(bank, statements):
    """361's matched rows plus each code line's token span; exclusions are counted, not imputed."""
    rows, y = bank_pairs(bank)
    cfg = BANKS[bank]
    run, split = Path(cfg['run']), cfg['split']
    gens = {}
    for p in sorted((run / 'gen' / split).glob('*.jsonl')):
        for g in read_jsonl(p):
            gens[(p.stem, str(g['sample']))] = g
    tb = token_bytes(TOKENIZERS[family_of(bank)])
    out, x = [], collections.Counter()
    for r in rows:
        g = gens.get((r['name'], str(r['sample'])))
        if g is None:
            x['no_gen'] += 1
            continue
        got = line_token_spans(g, tb)
        if got is None:
            x['no_line_spans'] += 1
            continue
        spans, raws = got
        i0 = line_after(spans, r['target'], raws)
        if i0 is None:
            x['target_not_a_line'] += 1
            continue
        if (bank, r['name']) not in statements:
            x['no_statement'] += 1
            continue
        sibs = []
        for s in r['sibs']:
            g2 = gens.get((r['name'], str(s['sample'])))
            got2 = line_token_spans(g2, tb) if g2 is not None else None
            j = None
            if got2 is not None:
                spans2, raws2 = got2
                j = line_after(spans2, s['target'], raws2)
            if j is None:
                x['sibling_line_lost'] += 1
                continue
            sibs.append(dict(sample=str(s['sample']), target=int(s['target']), n=int(s['n']),
                             qlines=qlines(spans2, j)))
        if not sibs:
            continue
        out.append(dict(name=r['name'], sample=str(r['sample']), target=int(r['target']),
                        n=int(r['n']), rel=float(r['rel']), qlines=qlines(spans, i0),
                        sibs=sibs))
    return out, dict(y, **x)


def phase_pairs(args):
    from transformers import AutoTokenizer
    data = Path(args.data)
    spec = dict(definition=DEFINITION, max_query=MAX_QUERY, recent=RECENT, banks={}, statements={})
    for bank in args.banks.split(','):
        cfg = BANKS[bank]
        run, split = Path(cfg['run']), cfg['split']
        names = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
        model = args.model if family_of(bank) == 'goedel' else args.deepseek_model
        tokenizer = AutoTokenizer.from_pretrained(str(model), local_files_only=True)
        tb = token_bytes(TOKENIZERS[family_of(bank)])
        statements, missing = {}, 0
        for name in sorted(names):
            st = statement_tokens(tokenizer, tb, names[name]['prompt'])
            if st is None:
                missing += 1
            else:
                statements[name] = st
        rows, y = bank_population(bank, {(bank, n): s for n, s in statements.items()})
        y['no_statement_parse'] = missing
        kind = 'descriptive' if bank == 'proofnet-test' else (
            'sealed' if bank.startswith(('goedel', 'deepseek')) and split == 'test' else 'valid')
        spec['banks'][bank] = dict(pairs=rows, yield_=y, split=split, kind=kind)
        spec['statements'][bank] = statements
        print('%s: %d failures, %d plants, %d theorems; yield %s' % (
            bank, len(rows), sum(len(r['sibs']) for r in rows), len({r['name'] for r in rows}), y),
            flush=True)
    spec['pairs_sha256'] = sha(json.dumps({'banks': spec['banks'], 'statements': spec['statements']},
                                          sort_keys=True))
    write_new(data / 'pairs.json', spec)
    print('pairs', spec['pairs_sha256'], flush=True)


# --- attention (GPU) ---------------------------------------------------------------------

class AttentionCollector:
    """Selected query rows' mass by key range; filled from inside the attention interface."""

    def __init__(self, layers, frames, ranges):
        self.layers = set(layers)
        self.frames = frames                      # [(absolute position, line start)]
        self.positions = [p for p, _ in frames]
        self.ranges = ranges                      # per frame: (groups, subs)
        self.mass, self.sub, self.entropy, self.top1 = {}, {}, {}, {}

    def add(self, layer, frame_index, rows):
        """rows [H, K] float32 attention probabilities for one query frame."""
        groups, subs = self.ranges[frame_index]
        mass = np.stack([rows[:, a:b].sum(1) for a, b in groups], axis=1)
        sub = np.stack([rows[:, a:b].sum(1) for a, b in subs], axis=1)
        p = np.clip(rows, 1e-12, None)
        for name, value in (('mass', mass), ('sub', sub), ('entropy', -(p * np.log(p)).sum(1)),
                            ('top1', rows.max(1))):
            book = self.__dict__[name]
            if layer not in book:
                book[layer] = [None] * len(self.frames)
            book[layer][frame_index] = value


_ACTIVE = None


def attention_forward(module, query, key, value, attention_mask, dropout=0.0, scaling=None,
                      **kwargs):
    """Attention interface: the standard output via the fused kernel, and the selected query
    rows' weights aggregated from the same q/k -- the full weight matrix is never built.
    Registered as ALL_ATTENTION_FUNCTIONS['ls_attention']."""
    import torch
    import torch.nn.functional as F
    group = getattr(module, 'num_key_value_groups', 1)
    k = key.repeat_interleave(group, dim=1) if group > 1 else key
    v = value.repeat_interleave(group, dim=1) if group > 1 else value
    dropout_p = 0.0 if not module.training else dropout
    mask = None if attention_mask is None else attention_mask[:, :, :, :k.shape[-2]]
    if mask is None:
        out = F.scaled_dot_product_attention(query, k, v, is_causal=True, scale=scaling,
                                             dropout_p=dropout_p)
    else:
        out = F.scaled_dot_product_attention(query, k, v, attn_mask=mask, scale=scaling,
                                             dropout_p=dropout_p)
    collector = _ACTIVE
    layer = getattr(module, 'layer_idx', None)
    if collector is not None and layer in collector.layers:
        sel = collector.positions
        for c0 in range(0, len(sel), 8):
            idx = sel[c0:c0 + 8]
            scores = torch.matmul(query[:, :, idx, :], k.transpose(2, 3)) * scaling
            if mask is not None:
                scores = scores + mask[:, :, idx, :]
            else:
                pos = torch.tensor(idx, device=scores.device)
                keys = torch.arange(scores.shape[-1], device=scores.device)
                scores = scores.masked_fill((keys[None, :] > pos[:, None])[None, None], float('-inf'))
            probs = scores.float().softmax(-1)[0].cpu().numpy()
            for i in range(probs.shape[1]):
                # c0 + i is the frame index: the same position can appear in two frames
                # (dec and a short -1 line) with different line starts and ranges.
                collector.add(layer, c0 + i, probs[:, i, :])
    return out.transpose(1, 2).contiguous(), None


def selected_layers(num_layers):
    """0-based block indices at the quarter depths (361's 1-based 9/18/27/36 for 36 layers)."""
    return [((num_layers * q + 2) // 4) - 1 for q in (1, 2, 3, 4)]


def attention_pass(model, p_ids, out_ids, frames, ranges):
    """One causal pass; returns the per-frame arrays and the block indices."""
    import torch
    global _ACTIVE
    collector = AttentionCollector(selected_layers(len(model.model.layers)), frames, ranges)
    old, _ACTIVE = _ACTIVE, collector
    try:
        ids = torch.tensor([list(p_ids) + list(out_ids)], device=next(model.parameters()).device)
        with torch.inference_mode():
            model.model(input_ids=ids, use_cache=False)
    finally:
        _ACTIVE = old
    layers = sorted(collector.layers)
    heads = collector.mass[layers[0]][0].shape[0]
    shape = (len(frames), len(layers), heads)
    out = dict(mass=np.zeros(shape + (len(GROUPS),), np.float32),
               sub=np.zeros(shape + (len(SUBS),), np.float32),
               entropy=np.zeros(shape, np.float32), top1=np.zeros(shape, np.float32))
    for li, layer in enumerate(layers):
        for fi in range(len(frames)):
            for name in out:
                value = getattr(collector, name)[layer][fi]
                if value is None:
                    raise SystemExit('attention row missing for frame %d layer %d' % (fi, layer))
                out[name][fi, li] = value
    total = out['mass'].sum(-1)
    if np.abs(total - 1).max() > 2e-3:
        raise SystemExit('group masses do not partition the keys: max |sum-1| = %.4f' % np.abs(total - 1).max())
    return out, layers


def check_freeze(path, data):
    """Refuse a module, plan, classifier, threshold, tokenizer or population that does not match.

    The freeze's own hash is recomputed over its other fields, every tokenizer file and the
    classifier are re-hashed, and the population hash is recomputed from the pairs rows rather
    than read from the pairs file's own field, so a tampered file cannot pass."""
    f = json.loads(Path(path).read_text())
    art = {k: v for k, v in f.items() if k != 'freeze_sha256'}
    if f.get('freeze_sha256') != sha(json.dumps(art, sort_keys=True)):
        raise SystemExit('freeze does not match its own hash')
    if f.get('module') != sha(Path(__file__).read_bytes()):
        raise SystemExit('module does not match the freeze')
    if f.get('plan') != sha(PLAN.read_bytes()):
        raise SystemExit('plan does not match the freeze')
    if f.get('classifier') != classifier_sha():
        raise SystemExit('classifier does not match the freeze')
    if f.get('min_class') != MIN_CLASS:
        raise SystemExit('class threshold does not match the freeze')
    for fam in ('goedel', 'deepseek'):
        if f.get('tokenizers', {}).get(fam) != sha(Path(TOKENIZERS[fam]).read_bytes()):
            raise SystemExit('tokenizer does not match the freeze')
    spec = json.loads((Path(data) / 'pairs.json').read_text())
    pairs = sha(json.dumps({'banks': spec['banks'], 'statements': spec['statements']},
                           sort_keys=True))
    if f.get('pairs') != pairs or spec.get('pairs_sha256') != pairs:
        raise SystemExit('pairs do not match the freeze')
    return f, spec


def build_work(spec, banks=None):
    """Per family, each unique attempt and the union of (position, line start) query frames."""
    work = collections.defaultdict(dict)
    for bank, v in spec['banks'].items():
        if banks and bank not in banks:
            continue
        fam = family_of(bank)
        for r in v['pairs']:
            for role in [r] + r['sibs']:
                frames = work[fam].setdefault((bank, r['name'], role['sample']), set())
                for d in role['qlines'].values():
                    for pos in range(d['q'][0], d['q'][1]):
                        frames.add((pos, d['line']))
    return {fam: {k: sorted(v) for k, v in d.items()} for fam, d in work.items()}


def block_flash_attn():
    """Keep transformers from probing the GPU image's broken flash-attn build.

    The GPU-cluster GPU image ships a flash_attn compiled against another torch; importing
    `transformers.modeling_utils` probes it through `is_flash_attn_2_available()` and the
    import aborts (PBS `1234567`, 28 s). This module uses eager attention only.
    `prefill_features.load_model` applies the same guard, but after this module's own
    `modeling_utils` import, so it must run first. A `None` entry makes
    `importlib.util.find_spec` return None, the answer the availability check reads."""
    import sys
    sys.modules.setdefault('flash_attn', None)


def phase_extract(args):
    block_flash_attn()
    import torch
    from transformers import AutoTokenizer
    from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS
    from leansignal.features.prefill_features import chat_prompt_ids, load_model
    check_freeze(args.freeze, args.data)
    spec = json.loads((Path(args.data) / 'pairs.json').read_text())
    out = Path(args.features)
    work = build_work(spec, args.banks.split(',') if args.banks else None)
    deadline = time.monotonic() + args.max_seconds
    for fam in sorted(work):
        model_dir = Path(args.model if fam == 'goedel' else args.deepseek_model)
        tokenizer = AutoTokenizer.from_pretrained(str(model_dir), local_files_only=True)
        tb = token_bytes(TOKENIZERS[fam])
        index_path = out / fam / 'index.jsonl'
        done = {(r['bank'], r['name'], str(r['sample'])) for r in read_jsonl(index_path)}
        items = [x for x in sorted(work[fam]) if x not in done]
        if args.limit:
            items = items[:args.limit]
        print('%s: %d attempts to extract (%d done)' % (fam, len(items), len(done)), flush=True)
        if not items:
            continue
        model = load_model(model_dir, args.device, 'eager')
        ALL_ATTENTION_FUNCTIONS.register('ls_attention', attention_forward)
        model.config._attn_implementation = 'ls_attention'
        banks_cache, gen_cache, stmt_cache = {}, {}, {}
        (out / fam).mkdir(parents=True, exist_ok=True)
        started, tokens, i = time.monotonic(), 0, 0
        with open(index_path, 'a') as index:
            for i, (bank, name, sample) in enumerate(items, 1):
                cfg = BANKS[bank]
                run, split = Path(cfg['run']), cfg['split']
                if bank not in banks_cache:
                    banks_cache[bank] = {t['name']: t for t in
                                         json.loads((run / 'bank.json').read_text())['theorems']}
                prompt = banks_cache[bank][name]['prompt']
                if (bank, name) not in stmt_cache:
                    st = statement_tokens(tokenizer, tb, prompt)
                    if st != spec['statements'][bank][name]:
                        raise SystemExit('statement span changed for %s/%s' % (bank, name))
                    stmt_cache[(bank, name)] = st
                st = stmt_cache[(bank, name)]
                if (bank, name) not in gen_cache:
                    gen_cache[(bank, name)] = {str(r['sample']): r for r in
                                               read_jsonl(run / 'gen' / split / (name + '.jsonl'))}
                g = gen_cache[(bank, name)].get(str(sample))
                if g is None:
                    raise SystemExit('no generation row for %s/%s/%s' % (bank, name, sample))
                p_ids = chat_prompt_ids(tokenizer, prompt)
                if len(p_ids) != g['prompt_tokens']:
                    raise SystemExit('prompt length mismatch for %s/%s' % (name, sample))
                frames_local = work[fam][(bank, name, sample)]
                cut = max(p for p, _ in frames_local) + 1
                if cut > len(g['token_ids']):
                    raise SystemExit('query position past the saved output for %s/%s' % (name, sample))
                frames = [(len(p_ids) + p, len(p_ids) + L) for p, L in frames_local]
                ranges = [frame_ranges(st, len(p_ids), L, q) for q, L in frames]
                t0 = time.monotonic()
                arrays, layers = attention_pass(model, p_ids, g['token_ids'][:cut], frames, ranges)
                if args.device != 'cpu':
                    torch.cuda.synchronize()
                path = out / fam / ('%s.%s.%s.npz' % (bank, name, sample))
                tmp = path.with_name(path.name + '.tmp.npz')
                np.savez(tmp,
                         frames=np.asarray([p for p, _ in frames_local], np.int32),
                         lines=np.asarray([L for _, L in frames_local], np.int32),
                         layers=np.asarray(layers, np.int16),
                         mass=arrays['mass'].astype(np.float16),
                         sub=arrays['sub'].astype(np.float16),
                         entropy=arrays['entropy'].astype(np.float16),
                         top1=arrays['top1'].astype(np.float16))
                tmp.replace(path)
                index.write(json.dumps(dict(bank=bank, name=name, sample=str(sample),
                                            n_frames=len(frames), file=path.name,
                                            bytes=path.stat().st_size,
                                            seconds=time.monotonic() - t0)) + '\n')
                index.flush()
                tokens += len(p_ids) + cut
                if i % 50 == 0:
                    elapsed = time.monotonic() - started
                    print('%s %d/%d tokens %d %.1f tok/s %.0fs' % (
                        fam, i, len(items), tokens, tokens / elapsed, elapsed), flush=True)
                if time.monotonic() > deadline:
                    print('wall limit reached; the rest resumes in the next job', flush=True)
                    break
        record = dict(family=fam, attempts=i, tokens=tokens, wall_seconds=time.monotonic() - started,
                      device=args.device, job=os.environ.get('PBS_JOBID'), host=os.uname().nodename)
        if args.device != 'cpu':
            record.update(gpu=torch.cuda.get_device_name(0), peak_gpu_bytes=torch.cuda.max_memory_allocated())
        write_new(out / ('extract-%s-%d.json' % (fam, time.time_ns())), record)
        print(json.dumps(record), flush=True)
        del model
        if args.device != 'cpu':
            torch.cuda.empty_cache()


# --- analysis (CPU) ----------------------------------------------------------------------

def load_features(features, fam, bank, name, sample):
    z = np.load(Path(features) / fam / ('%s.%s.%s.npz' % (bank, name, sample)))
    return dict(frames=[int(x) for x in z['frames']], lines=[int(x) for x in z['lines']],
                layers=[int(x) for x in z['layers']], mass=z['mass'].astype(np.float32),
                sub=z['sub'].astype(np.float32), entropy=z['entropy'].astype(np.float32),
                top1=z['top1'].astype(np.float32))


def attempt_values(z, qlines_):
    """[per layer, 10 metrics] means over the role's frames and heads, per query label."""
    index = {(p, L): i for i, (p, L) in enumerate(zip(z['frames'], z['lines']))}
    out = {}
    for label, d in qlines_.items():
        frames = [index.get((p, d['line'])) for p in range(d['q'][0], d['q'][1])]
        if not frames or any(f is None for f in frames):
            raise SystemExit('query frame not found for %s' % label)
        mass = z['mass'][frames].mean(0).mean(1)          # [L, 6]
        sub = z['sub'][frames].mean(0).mean(1)            # [L, 2]
        ent = z['entropy'][frames].mean(0).mean(1)[:, None]
        top = z['top1'][frames].mean(0).mean(1)[:, None]
        out[label] = np.concatenate([mass, sub, ent, top], axis=1)   # [L, 10]
    return out


def cluster_boot(names, diffs, boot=BOOT, seed=SEED):
    """Mean difference and theorem-clustered bootstrap interval, per layer and metric."""
    by = collections.defaultdict(list)
    for i, name in enumerate(names):
        by[name].append(i)
    keys = sorted(by)
    sums = np.stack([diffs[by[k]].sum(0) for k in keys])
    counts = np.asarray([len(by[k]) for k in keys], float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(keys), size=(boot, len(keys)))
    reps = sums[pick].sum(1) / counts[pick].sum(1)[:, None, None]
    lo, hi = np.percentile(reps, [2.5, 97.5], axis=0)
    return diffs.mean(0), lo, hi


def family_boot(family_names, family_diffs, boot=BOOT, seed=SEED):
    """Equal-weight mean of per-family differences; theorems resampled within each family."""
    rng = np.random.default_rng(seed)
    per = []
    for names, diffs in zip(family_names, family_diffs):
        by = collections.defaultdict(list)
        for i, name in enumerate(names):
            by[name].append(i)
        keys = sorted(by)
        sums = np.stack([diffs[by[k]].sum(0) for k in keys])
        counts = np.asarray([len(by[k]) for k in keys], float)
        pick = rng.integers(0, len(keys), size=(boot, len(keys)))
        per.append(sums[pick].sum(1) / counts[pick].sum(1)[:, None, None])
    point = np.mean([d.mean(0) for d in family_diffs], axis=0)
    lo, hi = np.percentile(np.mean(per, axis=0), [2.5, 97.5], axis=0)
    return point, lo, hi


def as_lists(mean, lo=None, hi=None):
    out = dict(mean=np.round(mean, 5).tolist())
    if lo is not None:
        out.update(lo=np.round(lo, 5).tolist(), hi=np.round(hi, 5).tolist())
    return out


def failure_classes(spec):
    """Failure class at the aligned line, for every failed attempt of the population.

    The class is the first header Lean printed, the convention the 386 class table
    reads (386c). A missing verifier row is refused rather than guessed."""
    from leansignal.analysis.failure_class_gap import class_in
    out, counts = {}, collections.Counter()
    for bank, v in spec['banks'].items():
        cfg = BANKS[bank]
        need = {(r['name'], str(r['sample'])) for r in v['pairs']}
        msgs = {}
        for p in sorted((Path(cfg['run']) / 'verify' / cfg['split']).glob('*.jsonl')):
            for r in read_jsonl(p):
                k = (p.stem, str(r['sample']))
                if k in need:
                    msgs[k] = r.get('messages') or ''
        for k in need:
            if k not in msgs:
                raise SystemExit('no verifier row for %s/%s/%s' % (bank, k[0], k[1]))
            out[(bank,) + k] = class_in(msgs[k], 'printed')
            counts[out[(bank,) + k]] += 1
    print('failure classes: %s' % dict(sorted(counts.items())), flush=True)
    return out


def own_length(d):
    """Mean generated-token index of a query label's tokens: the role's own prefix length."""
    lo, hi = d['q']
    return (lo + hi - 1) / 2.0


def paired_rows(fails, sibs, label, fails_len=None, sibs_len=None):
    """Rows for one query label: (theorem, failed values, mean plant values, class[, lengths]).

    A pair enters when the label exists for the failure and every plant -- one rule for the
    pooled, class and length cells. With `fails_len`/`sibs_len` (per-label `own_length`), each
    row also carries the failure's own prefix length and the mean of its plants'."""
    out = []
    for i, ((name, cls, vf), (_, vs)) in enumerate(zip(fails, sibs)):
        if label in vf and all(label in x for x in vs):
            row = [name, vf[label], np.mean([x[label] for x in vs], axis=0), cls]
            if fails_len is not None:
                row += [fails_len[i][label], float(np.mean([x[label] for x in sibs_len[i]]))]
            out.append(tuple(row))
    return out


def grouped_rows(fails, sibs, label):
    """class -> [(theorem, failed values, mean of the plants' values)] for one query label."""
    out = collections.defaultdict(list)
    for row in paired_rows(fails, sibs, label):
        out[row[3]].append(row[:3])
    return out


def length_matched(rows, tol):
    """The rows whose failure and mean-plant own prefix lengths agree within `tol`.

    The denominator is the larger of the two; a pair that misses is dropped, never imputed. The
    subset prices the key-count component of a mass fraction (see the module docstring)."""
    return [r for r in rows if abs(r[-2] - r[-1]) <= tol * max(r[-2], r[-1])]


def cell_of(rows):
    """One paired cell: n, both role means and the theorem-clustered failure-minus-plant."""
    names = [r[0] for r in rows]
    failed = np.stack([r[1] for r in rows])
    sibling = np.stack([r[2] for r in rows])
    mean, lo, hi = cluster_boot(names, failed - sibling)
    cell = dict(n=len(rows), failed=as_lists(failed.mean(0)), sibling=as_lists(sibling.mean(0)),
                diff=as_lists(mean, lo, hi))
    return cell, (names, failed - sibling)


def reported_classes(totals):
    """Classes with at least MIN_CLASS failures in the bank: the PLAN's reporting rule."""
    return {cls for cls, n in totals.items() if n >= MIN_CLASS}


def add_class_cells(entry, grouped, totals, label):
    """Emit the class x query-label cells for the classes the bank clears.

    The gate is the class's failure count in the bank, as the PLAN states. A cell's own n can
    be smaller -- a label needs two lines before the target, and a class can miss a label's
    rows -- and each cell reports its own n, never imputed."""
    for cls, rows in sorted(grouped.items()):
        if cls not in reported_classes(totals):
            continue
        cell, _ = cell_of(rows)
        entry.setdefault('classes', {}).setdefault(cls, {})[label] = cell


def phase_analyse(args):
    freeze, spec = check_freeze(args.freeze, args.data)
    classes = failure_classes(spec)
    features = Path(args.features)
    banks, family_rows, family_len = {}, collections.defaultdict(dict), collections.defaultdict(dict)
    for bank, v in spec['banks'].items():
        fam = family_of(bank)
        fails, sibs, fails_len, sibs_len, layers = [], [], [], [], None
        for r in v['pairs']:
            zf = load_features(features, fam, bank, r['name'], r['sample'])
            if layers is None:
                layers = zf['layers']
            elif layers != zf['layers']:
                raise SystemExit('layer sets differ inside %s' % bank)
            vs = [attempt_values(load_features(features, fam, bank, r['name'], s['sample']), s['qlines'])
                  for s in r['sibs']]
            fails.append((r['name'], classes[(bank, r['name'], str(r['sample']))],
                          attempt_values(zf, r['qlines'])))
            sibs.append((r['name'], vs))
            fails_len.append({label: own_length(d) for label, d in r['qlines'].items()})
            sibs_len.append([{label: own_length(d) for label, d in s['qlines'].items()}
                             for s in r['sibs']])
        entry = dict(theorems=len({n for n, _, _ in fails}), failures=len(fails),
                     siblings=sum(len(x) for _, x in sibs), layers=layers, query_sets={})
        totals = collections.Counter(cls for _, cls, _ in fails)
        entry['class_failures'] = dict(sorted(totals.items()))
        entry['classes_skipped'] = dict(sorted((cls, n) for cls, n in totals.items()
                                               if cls not in reported_classes(totals)))
        stored, stored_len = {}, {tol: {} for tol in LENGTH_TOLS}
        for label in QUERY_LABELS:
            rows = paired_rows(fails, sibs, label, fails_len, sibs_len)
            if not rows:
                continue
            grouped = collections.defaultdict(list)
            for row in rows:
                grouped[row[3]].append(row[:3])
            all_rows = [row for rws in grouped.values() for row in rws]
            entry['query_sets'][label], stored[label] = cell_of(all_rows)
            add_class_cells(entry, grouped, totals, label)
            lf = np.asarray([r[4] for r in rows])
            ls = np.asarray([r[5] for r in rows])
            entry.setdefault('length', {})[label] = dict(
                n=len(rows), fail_median=round(float(np.median(lf)), 1),
                sib_median=round(float(np.median(ls)), 1),
                ratio_median=round(float(np.median(lf / ls)), 4))
            for tol in LENGTH_TOLS:
                kept = length_matched(rows, tol)
                if not kept:
                    continue
                cell, pair = cell_of(kept)
                entry.setdefault('length_matched', {}).setdefault(
                    label, {})['tol_%02d' % int(tol * 100)] = cell
                stored_len[tol][label] = pair
        banks[bank] = entry
        family_rows[(v['kind'], fam)][bank] = stored
        family_len[(v['kind'], fam)][bank] = stored_len
    pooled = {}
    for kind in ('valid', 'sealed'):
        keys = [k for k in family_rows if k[0] == kind]
        if not keys:
            continue
        common = [label for label in QUERY_LABELS
                  if all(label in family_rows[k][b] for k in keys for b in family_rows[k])]
        pooled[kind] = dict(families=[k[1] for k in keys], query_sets={})
        for label in common:
            names = [[n for b in family_rows[k] for n in family_rows[k][b][label][0]] for k in keys]
            diffs = [np.concatenate([family_rows[k][b][label][1] for b in family_rows[k]]) for k in keys]
            point, lo, hi = family_boot(names, diffs)
            pooled[kind]['query_sets'][label] = as_lists(point, lo, hi)
        matched = {}
        for tol in LENGTH_TOLS:
            labels = [label for label in QUERY_LABELS
                      if all(label in family_len[k][b].get(tol, {})
                             for k in keys for b in family_len[k])]
            if not labels:
                continue
            cells = {}
            for label in labels:
                names = [[n for b in family_len[k] for n in family_len[k][b][tol][label][0]]
                         for k in keys]
                diffs = [np.concatenate([family_len[k][b][tol][label][1]
                                         for b in family_len[k]]) for k in keys]
                point, lo, hi = family_boot(names, diffs)
                cells[label] = as_lists(point, lo, hi)
            matched['tol_%02d' % int(tol * 100)] = cells
        if matched:
            pooled[kind]['length_matched'] = matched
    result = dict(definition=DEFINITION, pairs_sha256=spec['pairs_sha256'],
                  freeze_sha256=freeze['freeze_sha256'], metrics=list(METRICS),
                  query_labels=list(QUERY_LABELS), length_tols=list(LENGTH_TOLS),
                  banks=banks, pooled=pooled)
    write_new(Path(args.out), result)
    for bank, e in banks.items():
        print('%s: %d failures, %d siblings, %d theorems, sets %s, classes %s' % (
            bank, e['failures'], e['siblings'], e['theorems'], sorted(e['query_sets']),
            sorted(e.get('classes', {}))), flush=True)
    print('wrote', args.out, flush=True)


# --- freeze ------------------------------------------------------------------------------

def phase_freeze(args):
    spec = json.loads((Path(args.data) / 'pairs.json').read_text())
    art = dict(module=sha(Path(__file__).read_bytes()), plan=sha(PLAN.read_bytes()),
               classifier=classifier_sha(), min_class=MIN_CLASS,
               tokenizers={f: sha(Path(TOKENIZERS[f]).read_bytes()) for f in ('goedel', 'deepseek')},
               pairs=spec['pairs_sha256'], definition=DEFINITION, max_query=MAX_QUERY,
               recent=RECENT, groups=list(GROUPS), subs=list(SUBS), query_labels=list(QUERY_LABELS))
    art['freeze_sha256'] = sha(json.dumps(art, sort_keys=True))
    write_new(Path(args.freeze), art)
    print('freeze', art['freeze_sha256'], flush=True)


# --- self-test ---------------------------------------------------------------------------

def self_test():
    # statement parse: the binder's inner ':' is skipped, the type ':' is the depth-0 one
    rendered = 'Complete:\n```lean4\ntheorem foo (n : Nat) (h : n > 0) : n + 0 = n := by sorry```'
    sp = parse_statement(rendered)
    assert sp is not None and rendered[sp['start']:sp['start'] + 8] == 'theorem '
    assert rendered[sp['colon']] == ':' and rendered[sp['end'] - 2:sp['end']] == ':='
    assert sp['colon'] > rendered.index('(h : n > 0)')
    # byte-to-token mapping: tokens cover 1, 2, 3 and 4 bytes of 'abcdefghij'
    ends = np.cumsum([1, 2, 3, 4])
    assert char_to_tokens('abcdefghij', ends, 0, 1) == (0, 1)
    assert char_to_tokens('abcdefghij', ends, 1, 3) == (1, 2)
    assert char_to_tokens('abcdefghij', ends, 2, 4) == (1, 3)
    assert char_to_tokens('abcdefghij', ends, 4, 4) is None
    # line spans, line index and query frames on a toy line structure
    spans = [(0, 2), None, (2, 5), (5, 9), (9, 12)]
    raws = ['ab', '', 'cde', 'fghi', 'jkl']
    assert line_after(spans, 1, raws) == 2 and line_after(spans, 4, raws) == 3 and line_after(spans, 9, raws) is None
    # a whitespace-only line is skipped as the target line
    assert line_after([(0, 2), (2, 4), (4, 8)], 1, ['ab', ' ', 'cdef']) == 2
    q = qlines(spans, 4)
    assert q['dec'] == dict(q=[8, 9], line=9), q['dec']
    assert q['0'] == dict(q=[9, 12], line=9) and q['-1'] == dict(q=[5, 9], line=5)
    assert q['-2'] == dict(q=[2, 5], line=2) and '+1' not in q
    # dec comes from the line span, not from a boundary position: a line starting at 5 gives
    # dec [4, 5] even though the boundary that found it was 3; a line starting at 0 has none.
    assert qlines([(0, 3), (5, 9)], 1)['dec'] == dict(q=[4, 5], line=5)
    assert 'dec' not in qlines([(0, 3)], 0)
    assert qlines([(0, 40)], 0)['0']['q'] == [0, MAX_QUERY]
    # frame ranges: six contiguous groups cover [0, pos+1) and the statement is one of them
    st = dict(start=2, binders=[2, 3], type=[3, 5], end=5)
    groups, subs = frame_ranges(st, 6, 10, 14)
    assert [g[0] for g in groups] == [0, 2, 5, 6, 6, 10], groups
    assert groups[-1][1] == 15 and subs[0] == (2, 3) and subs[1] == (3, 5)
    dec_groups, _ = frame_ranges(st, 6, 10, 9)
    assert dec_groups[-1] == (10, 10) and dec_groups[-2] == (6, 10)
    # the attention interface against a directly materialised eager reference
    block_flash_attn()
    import torch
    from transformers.modeling_utils import ALL_ATTENTION_FUNCTIONS
    from leansignal.features.prefill_features import tiny_model
    torch.manual_seed(3)
    model = tiny_model()
    n = len(model.model.layers)
    V = model.config.vocab_size
    prompt = torch.randint(0, V, (9,)).tolist()
    out = torch.randint(0, V, (30,)).tolist()
    n_prompt = len(prompt)
    st = dict(start=2, binders=[2, 5], type=[5, 7], end=7, prompt_tokens=n_prompt)
    frames = [(n_prompt + 1, n_prompt + 1), (n_prompt + 5, n_prompt + 1),
              (n_prompt + 20, n_prompt + 20), (n_prompt + 29, n_prompt + 20)]
    ranges = [frame_ranges(st, n_prompt, L, q) for q, L in frames]
    model.config._attn_implementation = 'eager'
    with torch.no_grad():
        ref = model.model(input_ids=torch.tensor([prompt + out]), output_attentions=True)
    layers = selected_layers(n)
    assert layers == sorted(layers) and len(layers) == 4
    ALL_ATTENTION_FUNCTIONS.register('ls_attention', attention_forward)
    model.config._attn_implementation = 'ls_attention'
    arr, got = attention_pass(model, prompt, out, frames, ranges)
    with torch.no_grad():
        mine = model.model(input_ids=torch.tensor([prompt + out])).last_hidden_state
    assert got == layers
    assert torch.allclose(ref.last_hidden_state, mine, atol=2e-4, rtol=2e-4)
    for li, layer in enumerate(layers):
        w = ref.attentions[layer][0].float().numpy()
        for fi, (q, _) in enumerate(frames):
            rows = w[:, q, :]
            mass = np.stack([rows[:, a:b].sum(1) for a, b in ranges[fi][0]], 1)
            subs = np.stack([rows[:, a:b].sum(1) for a, b in ranges[fi][1]], 1)
            assert np.allclose(arr['mass'][fi, li], mass, atol=1e-5), (fi, li)
            assert np.allclose(arr['sub'][fi, li], subs, atol=1e-5)
            assert np.allclose(arr['entropy'][fi, li],
                               -(np.clip(rows, 1e-12, None) * np.log(np.clip(rows, 1e-12, None))).sum(1),
                               atol=1e-4)
            assert np.allclose(arr['top1'][fi, li], rows.max(1), atol=1e-5)
            assert np.abs(arr['mass'][fi, li].sum(1) - 1).max() < 1e-4
    # the same absolute position in two frames with different line starts fills both frames
    dup_frames = [(n_prompt + 5, n_prompt + 1), (n_prompt + 5, n_prompt + 5),
                  (n_prompt + 6, n_prompt + 5)]
    dup_ranges = [frame_ranges(st, n_prompt, L, q) for q, L in dup_frames]
    arr_d, got_d = attention_pass(model, prompt, out, dup_frames, dup_ranges)
    for fi, (qq, _ll) in enumerate(dup_frames):
        w = ref.attentions[got_d[0]][0].float().numpy()
        rows = w[:, qq, :]
        assert np.allclose(arr_d['mass'][fi, 0],
                           np.stack([rows[:, a:b].sum(1) for a, b in dup_ranges[fi][0]], 1),
                           atol=1e-5)
        assert np.abs(arr_d['mass'][fi, 0].sum(1) - 1).max() < 1e-4
    # the same interface on the Llama path (the second prover's architecture)
    from transformers import LlamaConfig, LlamaForCausalLM
    torch.manual_seed(4)
    cfg = LlamaConfig(vocab_size=V, hidden_size=32, intermediate_size=64, num_hidden_layers=4,
                      num_attention_heads=4, num_key_value_heads=4, head_dim=8,
                      max_position_embeddings=20000, torch_dtype='float32')
    llama = LlamaForCausalLM(cfg)
    llama.config._attn_implementation = 'eager'
    frames = [(n_prompt + 3, n_prompt + 1)]
    ranges = [frame_ranges(st, n_prompt, n_prompt + 1, n_prompt + 3)]
    with torch.no_grad():
        ref2 = llama.model(input_ids=torch.tensor([prompt + out]), output_attentions=True)
    llama.config._attn_implementation = 'ls_attention'
    arr2, got2 = attention_pass(llama, prompt, out, frames, ranges)
    with torch.no_grad():
        mine2 = llama.model(input_ids=torch.tensor([prompt + out])).last_hidden_state
    assert torch.allclose(ref2.last_hidden_state, mine2, atol=2e-4, rtol=2e-4)
    for li, layer in enumerate(got2):
        w = ref2.attentions[layer][0].float().numpy()
        rows = w[:, n_prompt + 3, :]
        assert np.allclose(arr2['mass'][0, li],
                           np.stack([rows[:, a:b].sum(1) for a, b in ranges[0][0]], 1), atol=1e-5)
        assert np.allclose(arr2['sub'][0, li],
                           np.stack([rows[:, a:b].sum(1) for a, b in ranges[0][1]], 1), atol=1e-5)
        assert np.allclose(arr2['entropy'][0, li],
                           -(np.clip(rows, 1e-12, None) * np.log(np.clip(rows, 1e-12, None))).sum(1),
                           atol=1e-4)
        assert np.allclose(arr2['top1'][0, li], rows.max(1), atol=1e-5)
    # the paired bootstrap recovers a planted shift and its interval excludes zero
    rng = np.random.default_rng(0)
    names = ['t%d' % i for i in range(60) for _ in range(2)]
    diffs = rng.normal(0.3, 0.2, size=(len(names), 2, len(METRICS)))
    mean, lo, hi = cluster_boot(names, diffs)
    assert np.allclose(mean, 0.3, atol=0.1) and np.all(lo > 0) and np.all(hi > lo)
    # the class split groups the labelled failures and keeps each class's own count
    vf = {'0': np.zeros((2, len(METRICS)))}
    vs = {'0': np.ones((2, len(METRICS)))}
    fails = [('t1', 'tactic-failed', vf), ('t2', 'tactic-failed', vf),
             ('t3', 'unsolved-goals', vf), ('t4', 'tactic-failed', {'dec': vf['0']})]
    sibs = [('t1', [vs]), ('t2', [vs]), ('t3', [vs]), ('t4', [vs])]
    grouped = grouped_rows(fails, sibs, '0')
    assert sorted(grouped) == ['tactic-failed', 'unsolved-goals']
    assert [row[0] for row in grouped['tactic-failed']] == ['t1', 't2']
    cell, (cnames, cdiff) = cell_of(grouped['tactic-failed'])
    assert cell['n'] == 2 and cnames == ['t1', 't2']
    assert cdiff.shape == (2, 2, len(METRICS)) and np.allclose(cdiff, -1)
    assert cell_of(grouped['unsolved-goals'])[0]['n'] == 1
    # the length control: own_length is the mean query index; the matched subset keeps the
    # pairs whose failure and mean-plant own lengths agree within the tolerance (larger side
    # the denominator), and a pair outside every tolerance is dropped, never imputed
    assert own_length(dict(q=[10, 11])) == 10 and own_length(dict(q=[10, 14])) == 11.5
    lfails = [('u%d' % i, 'tactic-failed', vf) for i in range(1, 5)]
    lsibs = [('u%d' % i, [vs]) for i in range(1, 5)]
    fl = [{'0': 100.0}, {'0': 120.0}, {'0': 100.0}, {'0': 100.0}]
    sl = [[{'0': 100.0}], [{'0': 110.0}], [{'0': 130.0}], [{'0': 120.0}]]
    lrows = paired_rows(lfails, lsibs, '0', fl, sl)
    assert len(lrows) == 4 and lrows[1][4] == 120.0 and lrows[1][5] == 110.0
    assert [r[0] for r in length_matched(lrows, 0.05)] == ['u1']
    assert [r[0] for r in length_matched(lrows, 0.10)] == ['u1', 'u2']
    assert [r[0] for r in length_matched(lrows, 0.20)] == ['u1', 'u2', 'u4']
    lcell, (lnames, ldiff) = cell_of(length_matched(lrows, 0.10))
    assert lcell['n'] == 2 and lnames == ['u1', 'u2'] and np.allclose(ldiff, -1)
    # the reporting gate is the class's failure count in the bank, not each label's row count:
    # a 20-failure class keeps a cell whose label has only 18 rows, and a 19-failure class
    # gets no cell; the skipped classes are listed with their counts, never dropped silently
    totals = collections.Counter({'tactic-failed': MIN_CLASS, 'unknown-name': MIN_CLASS - 1})
    assert reported_classes(totals) == {'tactic-failed'}
    entry = {}
    add_class_cells(entry, {'tactic-failed': [('t%d' % i, vf['0'], vs['0']) for i in range(18)],
                            'unknown-name': [('u%d' % i, vf['0'], vs['0']) for i in range(19)]},
                    totals, '0')
    assert entry['classes']['tactic-failed']['0']['n'] == 18
    assert 'unknown-name' not in entry['classes']
    # cell_of's own count is never imputed: an empty class is refused rather than reported
    try:
        cell_of([])
        raise AssertionError('an empty class produced a cell')
    except (ValueError, IndexError):
        pass
    # the freeze refuses a tampered population row, a tampered freeze hash and a changed
    # classifier (the class labels are read live, so the classifier is part of the freeze)
    import tempfile
    spec_ok = dict(banks={'b': {'pairs': [{'name': 't', 'target': 3}]}}, statements={})
    pairs_hash = sha(json.dumps(spec_ok, sort_keys=True))
    art = dict(module=sha(Path(__file__).read_bytes()), plan=sha(PLAN.read_bytes()),
               classifier=classifier_sha(), min_class=MIN_CLASS,
               tokenizers={f: sha(Path(TOKENIZERS[f]).read_bytes()) for f in ('goedel', 'deepseek')},
               pairs=pairs_hash, definition=DEFINITION, max_query=MAX_QUERY, recent=RECENT,
               groups=list(GROUPS), subs=list(SUBS), query_labels=list(QUERY_LABELS))
    art['freeze_sha256'] = sha(json.dumps(art, sort_keys=True))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / 'freeze.json').write_text(json.dumps(art))
        (td / 'pairs.json').write_text(json.dumps(
            dict(spec_ok, pairs_sha256=pairs_hash)))
        check_freeze(td / 'freeze.json', td)
        bad = json.loads((td / 'pairs.json').read_text())
        bad['banks']['b']['pairs'][0]['target'] = 4
        (td / 'pairs.json').write_text(json.dumps(bad))
        try:
            check_freeze(td / 'freeze.json', td)
            raise AssertionError('tampered pairs passed the freeze')
        except SystemExit:
            pass
        (td / 'pairs.json').write_text(json.dumps(
            dict(spec_ok, pairs_sha256=pairs_hash)))
        tampered = dict(art)
        tampered['freeze_sha256'] = '0' * 64
        (td / 'freeze.json').write_text(json.dumps(tampered))
        try:
            check_freeze(td / 'freeze.json', td)
            raise AssertionError('tampered freeze hash passed')
        except SystemExit:
            pass
        # a changed classifier must be refused even under a valid re-hashed freeze
        changed = dict(art)
        changed['classifier'] = '0' * 64
        changed['freeze_sha256'] = sha(json.dumps(
            {k: v for k, v in changed.items() if k != 'freeze_sha256'}, sort_keys=True))
        (td / 'freeze.json').write_text(json.dumps(changed))
        try:
            check_freeze(td / 'freeze.json', td)
            raise AssertionError('changed classifier passed the freeze')
        except SystemExit:
            pass
    print('self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    q = sub.add_parser('pairs')
    q.add_argument('--banks', default=','.join(BANKS))
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--model', type=Path, required=True)
    q.add_argument('--deepseek-model', type=Path, required=True)
    q = sub.add_parser('extract')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--features', type=Path, required=True)
    q.add_argument('--freeze', type=Path, required=True)
    q.add_argument('--model', type=Path, required=True)
    q.add_argument('--deepseek-model', type=Path, required=True)
    q.add_argument('--device', default='cuda')
    q.add_argument('--banks', default='')
    q.add_argument('--limit', type=int, default=0)
    q.add_argument('--max-seconds', type=float, default=16000.0)
    q = sub.add_parser('freeze')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--freeze', type=Path, required=True)
    q = sub.add_parser('analyse')
    q.add_argument('--data', type=Path, required=True)
    q.add_argument('--features', type=Path, required=True)
    q.add_argument('--freeze', type=Path, required=True)
    q.add_argument('--out', type=Path, required=True)
    sub.add_parser('self-test')
    a = p.parse_args()
    if a.phase == 'pairs':
        return phase_pairs(a)
    if a.phase == 'extract':
        return phase_extract(a)
    if a.phase == 'freeze':
        return phase_freeze(a)
    if a.phase == 'analyse':
        return phase_analyse(a)
    if a.phase == 'self-test':
        return self_test()


if __name__ == '__main__':
    main()
