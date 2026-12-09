#!/usr/bin/env python3
"""Proof blocks inside truncated study 002 traces (valid split only).

  count   (CPU, no Lean) freeze a snapshot of the finished valid samples and count, per trace,
          the closed Lean code blocks, the block the protocol's extractor would take, and the
          output-token position where it closes. Writes <out>/snapshot.json and blocks.jsonl.
  verify  (CPU, Lean) check the extracted candidates of truncated traces in the snapshot under
          the amended verifier policy (heartbeats 400000, RLIMIT_CPU 300 s, wall 3600 s), only
          through the host-wide Lean slots. Writes <out>/checks.jsonl; resumable.
  report  per-theorem-class table from blocks.jsonl, checks.jsonl and the first-pass labels.

The extraction rule is the protocol's, unchanged (scripts/rollouts.py full_code): the last match
of the first fence pattern that matches anywhere in the text, restored into the bank statement.
A trace cut at the token cap is treated exactly like a completed one. The test split is refused.
"""
import argparse
import collections
import hashlib
import io
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

# LEANSIGNAL_SCRIPTS points at another scripts/ checkout (verify needs the amended-policy check_one).
sys.path.insert(0, os.environ.get('LEANSIGNAL_SCRIPTS', str(Path(__file__).resolve().parents[2] / 'scripts')))
import rollouts  # noqa: E402

PATTERNS = (r'```lean4\n(.*?)\n```', r'```lean4\n(.*?)```', r'```lean\n(.*?)```')
POLICY = dict(heartbeats=400000, cpu_limit=300, wall_limit=3600)


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def byte_decoder():
    """GPT-2 byte-level BPE alphabet, inverted (unicode char -> byte)."""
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


def token_bytes(model):
    dec = byte_decoder()
    vocab = json.loads((model / 'vocab.json').read_text())
    table = {i: bytes(dec[ch] for ch in tok) for tok, i in vocab.items()}
    for tok, i in json.loads((model / 'added_tokens.json').read_text()).items():
        table[i] = tok.encode()
    return table


def blocks(text):
    """Every match of each fence pattern: (pattern index, start, end of closing fence)."""
    out = []
    for k, pat in enumerate(PATTERNS):
        for m in re.finditer(pat, text, re.DOTALL):
            out.append((k, m.start(), m.end()))
    return out


def chosen(text):
    """The block rollouts.extract_code takes: last match of the first pattern with any match."""
    for k, pat in enumerate(PATTERNS):
        ms = list(re.finditer(pat, text, re.DOTALL))
        if ms:
            return k, ms[-1], len(ms)
    return None, None, 0


def char_to_token(text, ids, table, pos):
    """Number of output tokens needed for the decoded text to reach character position pos."""
    target = len(text[:pos].encode())
    total = 0
    for i, t in enumerate(ids, 1):
        total += len(table.get(t, b''))
        if total >= target:
            return i
    return len(ids)


def snapshot_rows(run, path, files, size=None):
    """Complete JSONL rows of a file that may still be growing; the hash covers exactly those bytes."""
    data = path.read_bytes()
    data = data[:data.rfind(b'\n') + 1] if size is None else data[:size]
    files[str(path.relative_to(run))] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
    return [json.loads(line) for line in io.BytesIO(data)]


def count(args):
    if args.split != 'valid':
        raise SystemExit('valid only: the test split is sealed')
    run, out = args.run, args.out
    out.mkdir(parents=True, exist_ok=True)
    if (out / 'snapshot.json').exists():
        raise SystemExit('snapshot exists; count runs once per output directory')
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    table = token_bytes(args.model)
    files, rows = {}, []
    for gen_path in sorted((run / 'gen' / 'valid').glob('*.jsonl')):
        name = gen_path.stem
        ver_path = run / 'verify' / 'valid' / gen_path.name
        first = {r['sample']: r for r in snapshot_rows(run, ver_path, files)} if ver_path.exists() else {}
        for g in snapshot_rows(run, gen_path, files):
            text, ids = g['text'], g['token_ids']
            decoded = b''.join(table.get(t, b'') for t in ids).decode('utf-8', 'replace')
            decoded_ok = decoded == text + ('<|im_end|>' if g['finish_reason'] == 'stop' else '')
            k, m, n_chosen = chosen(text)
            code, reason = rollouts.full_code(theorems[name]['lean4_code'], text)
            row = dict(name=name, sample=g['sample'], finish_reason=g['finish_reason'],
                       output_tokens=g['output_tokens'], first_pass=first.get(g['sample'], {}).get('kind'),
                       n_blocks=dict(collections.Counter('p%d' % b[0] for b in blocks(text))),
                       chosen_pattern=k, chosen_matches=n_chosen, decoded_matches_text=decoded_ok,
                       opens_unclosed=text.rfind('```lean4\n') > (m.end() - 3 if m else -1),
                       extract_reason=reason)
            if m is not None:
                row['close_token'] = char_to_token(text, ids, table, m.end())
                row['close_frac'] = row['close_token'] / max(1, len(ids))
                # a later fence (any pattern) closing after the chosen one means the chosen is not the last block
                row['later_block'] = any(b[2] > m.end() for b in blocks(text))
                row['has_sorry'] = bool(re.search(r'\bsorry\b', m.group(1)))
            if code is not None:
                row['code_sha256'] = rollouts.sha(code)
            rows.append(row)
    with open(out / 'blocks.jsonl', 'w') as f:
        for r in rows:
            f.write(json.dumps(r) + '\n')
    snap = dict(run=str(run), split='valid', taken_unix=time.time(), host=os.uname().nodename,
                model_vocab_sha256=sha_file(args.model / 'vocab.json'),
                bank_sha256=sha_file(run / 'bank.json'), files=files, samples=len(rows),
                script_sha256=sha_file(__file__))
    rollouts.write_new(out / 'snapshot.json', snap)
    summarize(rows)


def summarize(rows):
    trunc = [r for r in rows if r['finish_reason'] != 'stop']
    stop = [r for r in rows if r['finish_reason'] == 'stop']
    any_block = [r for r in trunc if r['chosen_pattern'] is not None]
    cand = [r for r in trunc if r.get('code_sha256')]
    q = lambda xs, p: sorted(xs)[int(p * (len(xs) - 1))] if xs else None  # noqa: E731
    pos = [r['close_token'] for r in any_block]
    print(json.dumps(dict(
        samples=len(rows), theorems=len({r['name'] for r in rows}),
        decoded_mismatch=sum(not r['decoded_matches_text'] for r in rows),
        truncated=len(trunc), truncated_with_closed_block=len(any_block),
        truncated_candidates=len(cand), truncated_candidates_unique=len({r['code_sha256'] for r in cand}),
        truncated_candidate_with_sorry=sum(r.get('has_sorry', False) for r in cand),
        truncated_extract_reasons=dict(collections.Counter(r['extract_reason'] for r in trunc)),
        truncated_blocks_per_trace=dict(sorted(collections.Counter(r['chosen_matches'] for r in trunc).items())),
        truncated_close_token_q10_50_90=[q(pos, 0.1), q(pos, 0.5), q(pos, 0.9)],
        truncated_opens_unclosed_after_chosen=sum(r['opens_unclosed'] for r in any_block),
        stop=len(stop), stop_chosen_not_last=sum(r.get('later_block', False) for r in stop),
        stop_chosen_pattern=dict(collections.Counter(str(r['chosen_pattern']) for r in stop)),
    ), indent=1))


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    if args.split != 'valid':
        raise SystemExit('valid only: the test split is sealed')
    run, out = args.run, args.out
    snap = json.loads((out / 'snapshot.json').read_text())
    for rel, f in snap['files'].items():
        with open(run / rel, 'rb') as fh:
            if hashlib.sha256(fh.read(f['bytes'])).hexdigest() != f['sha256']:
                raise SystemExit('%s changed inside its snapshot prefix' % rel)
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    want = {}
    for r in rollouts.read_jsonl(out / 'blocks.jsonl'):
        if r['finish_reason'] != 'stop' and r.get('code_sha256'):
            want.setdefault(r['code_sha256'], (r['name'], r['sample']))
    done = {r['code_sha256'] for r in rollouts.read_jsonl(out / 'checks.jsonl') if r['kind'] != 'timeout'}
    codes = {}
    for rel in sorted(r for r in snap['files'] if r.startswith('gen/')):
        for g in snapshot_rows(run, run / rel, {}, snap['files'][rel]['bytes']):
            if g['finish_reason'] == 'stop':
                continue
            code, _ = rollouts.full_code(theorems[Path(rel).stem]['lean4_code'], g['text'])
            if code is not None:
                h = rollouts.sha(code)
                if h in want and h not in done:
                    codes[h] = code
    pending = sorted(codes)
    print('candidates %d, done %d, pending %d' % (len(want), len(done), len(pending)), flush=True)
    lean_path = rollouts.lean_libraries(args.project)
    jobs = [(codes[h], theorems[want[h][0]].get('theorem', want[h][0]), str(args.lean), lean_path,
             POLICY['wall_limit'], POLICY['cpu_limit'], POLICY['heartbeats']) for h in pending]
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        for h, res in zip(pending, pool.map(rollouts.check_one, jobs, chunksize=1)):
            res = dict(code_sha256=h, name=want[h][0], **res)  # check_one records the policy
            rollouts.write_row(out, 'checks', res)
            print(h[:12], res['kind'], '%.0f cpu s' % res['cpu_seconds'], flush=True)
    own = resource.getrusage(resource.RUSAGE_CHILDREN)
    rollouts.write_row(out, 'passes', dict(checked=len(pending), workers=args.workers, host=os.uname().nodename,
                                           wall_seconds=time.monotonic() - started,
                                           children_cpu_seconds=own.ru_utime + own.ru_stime, gpu_seconds=0))


def report(args):
    out = args.out
    rows = rollouts.read_jsonl(out / 'blocks.jsonl')
    checks = {}
    for r in rollouts.read_jsonl(out / 'checks.jsonl'):
        checks[r['code_sha256']] = r
    by = collections.defaultdict(list)
    for r in rows:
        by[r['name']].append(r)
    table = collections.defaultdict(collections.Counter)
    for name, rs in by.items():
        solved = sum(r['first_pass'] == 'verified' for r in rs)
        cls = 'never' if solved == 0 else 'always' if solved == len(rs) else 'mixed'
        t = table[cls]
        t['theorems'] += 1
        t['samples'] += len(rs)
        tr = [r for r in rs if r['finish_reason'] != 'stop']
        t['truncated'] += len(tr)
        t['truncated_candidates'] += sum(bool(r.get('code_sha256')) for r in tr)
        kinds = [checks.get(r.get('code_sha256'), {}).get('kind') for r in tr if r.get('code_sha256')]
        t['checked'] += sum(k is not None for k in kinds)
        t['truncated_verified'] += kinds.count('verified')
        t['newly_solved'] += int(solved == 0 and 'verified' in kinds)
    print(json.dumps({k: dict(v) for k, v in sorted(table.items())}, indent=1))
    print(json.dumps(dict(collections.Counter(c['kind'] for c in checks.values())), indent=1))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['count', 'verify', 'report'])
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--split', default='valid')
    p.add_argument('--model', type=Path)
    p.add_argument('--project', type=Path)
    p.add_argument('--lean', type=Path)
    p.add_argument('--workers', type=int, default=2, help='Lean also waits for a host-wide slot')
    a = p.parse_args()
    dict(count=count, verify=verify, report=report)[a.phase](a)
