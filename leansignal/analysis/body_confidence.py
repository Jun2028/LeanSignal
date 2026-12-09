#!/usr/bin/env python3
"""Does the prover's token confidence rank attempts inside a theorem when it is read on the proof?

The question asks for a signal from the numbers the model itself emits; an open puzzle found the
whole-output mean chosen-token log-probability at chance within a theorem (0.478 Goedel / 0.505
DeepSeek development) but the mean over the *exact Lean proof body* at 0.571 / 0.549 / 0.558 on
three development banks. The difference between the two regions is untested on sealed data. This
module freezes the body-restricted statistic and reads it once on the sealed test banks, beside
the free structural baselines computed from the same attempts (proof-body length, code share of
the output, output length) and 340's sibling agreement (`text5`).

The free baseline that decides the read is `body_tokens`: the proof body's token count, oriented
so that a shorter body is more likely to pass. On the development banks it is the strongest free
baseline (0.624 / 0.583 / 0.580), so a parameter read that does not beat it is length structure
wearing a log-probability.

Commands:
  pilot  --banks B1[,B2]        plumbing only: alignment yield and score spreads, no AUROC
  freeze --banks B1[,B2] --out F  hashes of this module, the plan and every file the read uses
  analyse --banks B1[,B2] --freeze F --out O   the one frozen read; refuses without the freeze
  self-test                     synthetic checks with hand-computed answers

Requires Python 3.9+ and numpy. Reads saved generations, verifier verdicts and the `prefill-v1`
per-token arrays: no GPU, Lean, generation or model call.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from leansignal.analysis.attempt_consensus import auroc_stats, paired_gain
from leansignal.analysis.error_localisation import raw_block
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.analysis.lemma_extract import theorem_header_end
from leansignal.harness.rollouts import full_code, read_jsonl

ROOT = 'data'
# bank -> run folder, feature folder, split, prover tokenizer
BANKS = {
    'goedel-minif2f': (ROOT + '/002-rollouts-v2-20261114', ROOT + '/002-features-v2-20261114/bank/valid', 'valid', 'goedel'),
    'deepseek-minif2f': (ROOT + '/054-second-prover-valid-20261114', ROOT + '/054-features-20261114/valid/bank/valid', 'valid', 'deepseek'),
    'goedel-proofnet': (ROOT + '/038-proofnet-valid-20261114', ROOT + '/038-features-20261114/bank/valid', 'valid', 'goedel'),
    'goedel-minif2f-test': (ROOT + '/002-rollouts-v2-20261114', ROOT + '/002-features-v2-20261114/bank/test', 'test', 'goedel'),
    'deepseek-minif2f-test': (ROOT + '/054-second-prover-test-20261114', ROOT + '/054-features-20261114/test/bank/test', 'test', 'deepseek'),
    'proofnet-test': (ROOT + '/145-proofnet-test', ROOT + '/145-features/bank/test', 'test', 'goedel'),
}
DEV = ('goedel-minif2f', 'deepseek-minif2f', 'goedel-proofnet')
SEALED = ('goedel-minif2f-test', 'deepseek-minif2f-test')
THIRD = ('proofnet-test',)
PRIMARY = 'confidence_body'
# Free baselines, with the direction fixed in advance: shorter bodies pass more, a larger code
# share of the output passes more, and more model confidence on the body passes more.
FREE = {'body_tokens': -1.0, 'code_frac': 1.0, 'output_tokens': -1.0}
DECIDING = 'body_tokens'
KEYS = (PRIMARY, 'confidence_early', 'confidence_tail', 'confidence_whole', 'confidence_chatter',
        'body_tokens', 'code_frac', 'output_tokens', 'text5')
MIN_BODY = 20               # body tokens below this read the statement, not the proof
BAR = 0.55                  # a usable parameter ranker: the dev point, rounded down
PLAN = Path(__file__).resolve().parents[2] / 'experiments' / '365-body-confidence' / 'PLAN.md'
DEFINITION = (
    'confidence_body = mean chosen-token log-probability over the tokens of the final Lean block '
    'from just after the main theorem\'s `:= by` to the end of the block, aligned to the generated '
    'token ids through the tokenizer\'s byte pieces; confidence_early = the same mean over the '
    'first max(20, 20%) body tokens; confidence_tail = the last 512 output tokens; '
    'confidence_whole = the whole output; confidence_chatter = the tokens before the fenced Lean '
    'block; body_tokens = the body\'s token count; code_frac = the fenced Lean block\'s share of '
    'output tokens; '
    'output_tokens = the generation\'s token count; text5 = mean Jaccard of the proof body\'s '
    '5-word shingles with each sibling attempt. AUROC is within a theorem over pass/fail pairs, '
    'theorem-clustered bootstrap.')


def sha_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def body_span(text, token_ids, tb):
    """Token index range [t0, t1) of the proof body inside one generated output, or None.

    The last fenced Lean block is the code the verifier compiled; its main theorem's `:= by`
    splits statement from proof. Byte offsets of both are mapped to token boundaries with the
    tokenizer's own byte pieces, so no re-tokenisation is involved."""
    rb = raw_block(text)
    if rb is None:
        return None
    start, raw = rb
    end = theorem_header_end(raw)
    if end is None:
        return None
    pieces = [tb.get(int(t)) for t in token_ids]
    if any(p is None for p in pieces):
        return None
    ends = np.cumsum([len(p) for p in pieces])
    b0 = len(text[:start + end].encode())      # first byte of the proof body
    b1 = len(text[:start + len(raw)].encode())  # one past its last byte
    # first token whose last byte is past b0, and one past the token holding byte b1-1: the
    # half-open token range that covers exactly the body's bytes, including a straddling token.
    t0 = int(np.searchsorted(ends, b0, side='right'))
    t1 = int(np.searchsorted(ends, b1 - 1, side='right')) + 1
    return max(1, t0), max(t0 + 1, min(t1, len(pieces)))


def block_span(text, token_ids, tb):
    """Token index range [k0, k1) of the fenced Lean block, or None.

    Same byte-to-token mapping as body_span; the block is the compiled code, so its share is the
    output tokens that are Lean code rather than commentary."""
    rb = raw_block(text)
    if rb is None:
        return None
    start, raw = rb
    pieces = [tb.get(int(t)) for t in token_ids]
    if any(p is None for p in pieces):
        return None
    ends = np.cumsum([len(p) for p in pieces])
    b0 = len(text[:start].encode())
    b1 = len(text[:start + len(raw)].encode())
    k0 = int(np.searchsorted(ends, b0, side='right'))
    k1 = int(np.searchsorted(ends, b1 - 1, side='right')) + 1
    return max(0, k0), max(k0 + 1, min(k1, len(pieces)))


def attempt_rows(bank, limit=None):
    """Per-theorem attempt rows of one bank with the aligned confidence signals and the verdict."""
    run, feat, split, prover = BANKS[bank]
    run, feat = Path(run), Path(feat)
    tb = token_bytes(TOKENIZERS[prover])
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    verdict = {}
    for p in sorted((run / 'verify' / split).glob('*.jsonl')):
        for r in read_jsonl(p):
            verdict[(p.stem, str(r['sample']))] = r
    rows, skip = {}, dict(not_stop=0, no_verdict=0, no_code=0, hash=0, no_feat=0, no_align=0,
                          short_body=0, mismatch=0)
    for gi, gen_path in enumerate(sorted((run / 'gen' / split).glob('*.jsonl'))):
        if limit is not None and gi >= limit:
            break
        name = gen_path.stem
        lean4 = theorems[name]['lean4_code']
        if theorems[name]['split'] != split:
            raise SystemExit('refusing a non-%s theorem: %s' % (split, name))
        for g in read_jsonl(gen_path):
            s = str(g['sample'])
            if g['finish_reason'] != 'stop':
                skip['not_stop'] += 1
                continue
            v = verdict.get((name, s))
            if v is None:
                skip['no_verdict'] += 1
                continue
            code, _ = full_code(lean4, g['text'])
            if code is None:
                skip['no_code'] += 1
                continue
            if v.get('code_sha256') and v['code_sha256'] != sha_text(code):
                skip['hash'] += 1
                continue
            fp = feat / ('%s.%s.npz' % (name, s))
            if not fp.exists():
                skip['no_feat'] += 1
                continue
            z = np.load(fp)
            lp = np.asarray(z['logprob'], dtype=float)
            ids = list(g['token_ids'])
            if len(lp) != int(g['output_tokens']) or len(lp) != len(ids):
                skip['mismatch'] += 1
                continue
            span = body_span(g['text'], ids, tb)
            kspan = block_span(g['text'], ids, tb)
            if span is None or kspan is None:
                skip['no_align'] += 1
                continue
            t0, t1 = span
            k0, k1 = kspan
            if t1 - t0 < MIN_BODY:
                skip['short_body'] += 1
                continue
            body = lp[t0:t1]
            early = body[:max(MIN_BODY, len(body) // 5)]
            rows.setdefault(name, []).append(dict(
                sample=s, passed=v.get('passed') is True,
                confidence_body=float(body.mean()),
                confidence_early=float(early.mean()),
                confidence_tail=float(lp[-512:].mean()),
                confidence_whole=float(lp.mean()),
                confidence_chatter=float(lp[:max(1, k0)].mean()),
                body_tokens=float(t1 - t0), output_tokens=float(len(lp)),
                code_frac=float((k1 - k0) / len(lp)), code=code))
    return rows, skip


def theorems_by_name(rows):
    return {name: [dict(r) for r in rs] for name, rs in rows.items()
            if 0 < sum(r['passed'] for r in rs) < len(rs)}


def add_text5(rows):
    """Sibling agreement: mean Jaccard of 5-word body shingles with the theorem's other attempts.

    Both the body region (340's `shingles` strips the theorem header) and the aggregation
    (mean of per-peer Jaccards, as 340 computes it) match 340."""
    def sh(code):
        end = theorem_header_end(code)
        w = (code[end:] if end is not None else code).split()
        return {tuple(w[i:i + 5]) for i in range(max(0, len(w) - 4))}

    def jaccard(a, b):
        return len(a & b) / len(a | b) if a and b else 0.0

    for rs in rows.values():
        sets = [sh(r['code']) for r in rs]
        for i, r in enumerate(rs):
            peers = [sets[j] for j in range(len(rs)) if j != i]
            r['text5'] = sum(jaccard(sets[i], q) for q in peers) / len(peers) if peers else 0.0
    return rows


def table_of(bank, limit=None):
    rows, skip = attempt_rows(bank, limit=limit)
    return {bank: add_text5(theorems_by_name(rows))}, skip


def verdict(auroc):
    """Pre-registered: the claim under test is the synthesis's "every model-internal read is at
    chance within a theorem"; the free-baseline gain and the 0.55 bar are reported beside it."""
    return 'ABOVE CHANCE' if auroc['ci95'][0] > 0.5 else 'NOT DETECTED'


def bank_digests(banks):
    out = {}
    for bank in banks:
        run, feat, split, _ = BANKS[bank]
        run, feat = Path(run), Path(feat)
        files = sorted((run / 'bank.json',))
        files += sorted((run / 'verify' / split).glob('*.jsonl'))
        files += sorted((run / 'gen' / split).glob('*.jsonl'))
        h = hashlib.sha256()
        for p in files:
            h.update(p.name.encode() + b'\0' + sha_file(p).encode())
        n_feat = len(list(feat.glob('*.npz')))
        fh = hashlib.sha256()
        for p in sorted(feat.glob('*.npz')):
            fh.update(p.name.encode() + b'\0' + sha_file(p).encode())
        out[bank] = dict(run_files=len(files), run_digest=h.hexdigest(),
                         feature_files=n_feat, feature_digest=fh.hexdigest())
    return out


def freeze(args):
    free = dict(module=sha_file(Path(__file__)), plan=sha_file(PLAN),
                banks=list(args.banks.split(',')), inputs=bank_digests(args.banks.split(',')))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(free, indent=2) + '\n')
    print(json.dumps(free, indent=2))
    return 0


def check_freeze(path, banks):
    got = json.loads(Path(path).read_text())
    if got.get('banks') != list(banks):
        raise SystemExit('freeze banks %r != requested %r' % (got.get('banks'), list(banks)))
    if got.get('module') != sha_file(Path(__file__)):
        raise SystemExit('module changed since the freeze; a sealed read needs a fresh freeze')
    if got.get('plan') != sha_file(PLAN):
        raise SystemExit('plan changed since the freeze')
    if got.get('inputs') != bank_digests(banks):
        raise SystemExit('bank inputs changed since the freeze')
    return got


def analyse(args):
    banks = args.banks.split(',')
    check_freeze(args.freeze, banks)
    out, tables = {}, {}
    for bank in banks:
        table, got = table_of(bank)
        tables[bank] = table[bank]
        out[bank] = got
    # Pooled read as one pseudo-bank; theorem keys are bank-qualified so two banks' same-named
    # theorems never collide (360's pooled_primary bug).
    pooled = {}
    for bank in banks:
        for name, rows in tables[bank].items():
            pooled['%s/%s' % (bank, name)] = rows
    pooled_table = {'pooled': pooled}
    def read(table, names, decide=True):
        a = auroc_stats(table, names, PRIMARY)
        g = paired_gain(table, names, PRIMARY, DECIDING, FREE[DECIDING])
        th = [t for n in names for t in table[n].values()]
        out = dict(primary=a, gain_over_body_tokens=g, usable_bar=BAR,
                   gain_over_text5=paired_gain(table, names, PRIMARY, 'text5', 1.0),
                   opening_over_code_share=paired_gain(
                       table, names, 'confidence_early', 'code_frac', FREE['code_frac']),
                   mixed_theorems=len(th), attempts=sum(len(v) for v in th),
                   pass_pairs=int(sum(sum(1 for r in v if r['passed'])
                                      * sum(1 for r in v if not r['passed']) for v in th)),
                   keys={k: auroc_stats(table, names, k) for k in KEYS})
        if decide:
            out.update(verdict=verdict(a), clears_bar=bool(a['point'] >= BAR),
                       beyond_free_structure=bool(g['ci95'][0] > 0.0))
        return out
    decide = not args.descriptive
    result = dict(definition=DEFINITION, banks=banks, descriptive=bool(args.descriptive),
                  rule=dict(above_chance='primary 95% lower > 0.50', usable_bar=BAR,
                            beyond_free='paired gain over {} 95% lower > 0'.format(DECIDING)),
                  per_bank={bank: read({bank: tables[bank]}, [bank], decide) for bank in banks},
                  pooled=read(pooled_table, ['pooled'], decide))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0


def pilot(args):
    out = {}
    for bank in args.banks.split(','):
        table, skip = table_of(bank)
        rs = [r for th in table.values() for v in th.values() for r in v]
        out[bank] = dict(mixed_theorems=len(table[bank]), attempts=len(rs),
                         skip={k: v for k, v in skip.items() if v},
                         spread={k: [round(float(np.mean([r[k] for r in rs])), 4),
                                     round(float(np.std([r[k] for r in rs])), 4)] for k in KEYS})
    print(json.dumps(out, indent=2))
    return 0


def self_test():
    """Hand-computed answers, plus the alignment and the clustered bootstrap's own failure mode."""
    # Alignment: one generated output whose code block is easy to follow by hand.
    text = 'analysis chatter\n```lean4\ntheorem foo : 1 = 1 := by\n  rfl\n```\n'
    ids = list(range(len(text)))
    tb = {i: ch.encode() for i, ch in enumerate(text)}
    # every token is one character, so the body must be the characters after ':= by'
    span = body_span(text, ids, tb)
    assert span is not None
    t0, t1 = span
    assert text[t0:t1] == '\n  rfl', (t0, t1, text[t0:t1])
    # A missing theorem header or a truncated fence is refused, never guessed.
    assert body_span('no fence at all', ids, tb) is None
    assert body_span(text, ids, {i: (None if i == 30 else 'x'.encode()) for i in ids}) is None
    # a second fixture whose body is unambiguous by content, not by index
    t2 = 'CHAT\n```lean4\ntheorem t : True := by\n  exact trivial\n```\nEND'
    ids2 = list(range(len(t2)))
    got2 = body_span(t2, ids2, {i: ch.encode() for i, ch in enumerate(t2)})
    assert got2 == (36, 52), got2
    assert t2[got2[0]:got2[1]] == '\n  exact trivial', t2[got2[0]:got2[1]]
    assert body_span('```lean4\nby\n```', ids, tb) is None
    # The block span is the fenced block itself, and the body text starts after ':= by'.
    ks = block_span(text, ids, tb)
    assert ks is not None and text[ks[0]:ks[1]] == 'theorem foo : 1 = 1 := by\n  rfl', (ks, text)
    # AUROC helper: two positives above two negatives is 1.0; reversed is 0.0; ties are 1/2.
    t = {'b': {'x': [dict(passed=True, s=2.0), dict(passed=True, s=1.0),
                     dict(passed=False, s=0.0), dict(passed=False, s=-1.0)]}}
    a = auroc_stats(t, ['b'], 's')
    assert a['point'] == 1.0 and a['theorems'] == 1 and a['pairs'] == 4, a
    # The bootstrap must resample theorems, so a single theorem has a degenerate interval.
    lo, hi = a['ci95']
    assert lo == hi == 1.0, a['ci95']
    # Two theorems, one at 1.0 and one at 0.5: the pooled point weights them by pass/fail pairs
    # (4 and 4 -> 0.75, not the mean of 1.0 and 0.5), and resampling theorems must widen the
    # interval to [0.5, 1.0] -- the failure mode of a bootstrap that only resamples attempts.
    t['c'] = {'y': [dict(passed=True, s=1.0), dict(passed=False, s=2.0),
                    dict(passed=True, s=0.0), dict(passed=False, s=-1.0)]}
    a2 = auroc_stats(t, ['b', 'c'], 's')
    assert a2['point'] == 0.75 and a2['ci95'] == [0.5, 1.0], a2
    # A free baseline is read in its declared direction: -body_tokens must flip a length signal.
    t2 = {'b': {'x': [dict(passed=True, body_tokens=10.0), dict(passed=False, body_tokens=100.0)]}}
    assert auroc_stats(t2, ['b'], 'body_tokens')['point'] == 0.0
    # 5-word shingles: identical bodies agree at 1.0, disjoint bodies at 0.0.
    rows = {'x': [dict(passed=True, code='a b c d e'), dict(passed=False, code='a b c d e'),
                  dict(passed=False, code='v w x y z')]}
    add_text5(rows)
    got = sorted(r['text5'] for r in rows['x'])
    # a body agrees with its twin (1 shared of 1+2 union) and not at all with the disjoint one
    assert abs(got[0]) < 1e-12 and abs(got[1] - 0.5) < 1e-12 and abs(got[2] - 0.5) < 1e-12, got
    print('body_confidence self-test passed')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    q = sub.add_parser('pilot')
    q.add_argument('--banks', required=True)
    q = sub.add_parser('freeze')
    q.add_argument('--banks', required=True)
    q.add_argument('--out', type=Path, required=True)
    q = sub.add_parser('analyse')
    q.add_argument('--banks', required=True)
    q.add_argument('--freeze', type=Path, required=True)
    q.add_argument('--out', type=Path, required=True)
    q.add_argument('--descriptive', action='store_true',
                   help='no pre-declared decision: report the points and intervals only')
    sub.add_parser('self-test')
    args = ap.parse_args()
    if args.cmd == 'pilot':
        return pilot(args)
    if args.cmd == 'freeze':
        return freeze(args)
    if args.cmd == 'analyse':
        return analyse(args)
    self_test()
    return 0


if __name__ == '__main__':
    sys.exit(main())
