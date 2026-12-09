#!/usr/bin/env python3
"""Lean candidates other than the extracted one, in clean study 002 valid traces (valid split only).

miniF2F-valid by default (record 052); --family proofnet for the ProofNet# valid bank.

  count   (CPU, no Lean) every closed fenced block of every sample, under each of the protocol's three
          fence patterns, restored into the bank statement exactly as rollouts.full_code restores the
          block it chooses. Writes <out>/snapshot.json (input hashes) and <out>/samples.jsonl
          (per-sample hashes and counts; no proof text).
  select  (CPU) the frozen verification set: distinct non-extracted candidates, without sorry/admit, from
          failed samples of never-solved and mixed theorems, not already labelled under the frozen policy;
          uniform sample by a salted hash when above --cap. Writes <out>/selection.json.
  verify  (CPU, Lean) check the selection under the frozen 016 policy, only through the host-wide Lean
          slots. Writes <out>/checks.jsonl; resumable.
  report  counts by theorem class, extra proofs, flipped samples and theorems. Writes --json.

A block's candidate is the protocol's restoration of that block (search tactics reject it, comments are
removed, the bank statement replaces the block's first `theorem ... := by`). The extracted candidate is
rollouts.full_code on the whole text, which the frozen labels already checked (completed traces only;
truncated traces are labelled `truncated` without extraction). The test split is refused, and so is any bank
row whose own split is not valid. count refuses to run until every generated sample has a label.
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import sys
import time

sys.path.insert(0, os.environ.get('LEANSIGNAL_SCRIPTS', str(Path(__file__).resolve().parents[2] / 'scripts')))
import rollouts  # noqa: E402

PATTERNS = (r'```lean4\n(.*?)\n```', r'```lean4\n(.*?)```', r'```lean\n(.*?)```')
POLICY = dict(heartbeats=400000, cpu_limit=300, wall_limit=3600.0)
SALT = 'leansignal-052'
PLACEHOLDER = re.compile(r'\b(sorry|admit)\b')


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def restore(lean4_code, block):
    """rollouts.full_code's restoration, applied to one block: (code, None) or (None, reason)."""
    if 'apply?' in block or 'exact?' in block:
        return None, 'search_tactic'
    statement = rollouts.remove_comments(lean4_code.split(':= by')[0] + ':= by sorry')
    span = rollouts.return_theorem_to_prove(statement)
    proof = rollouts.remove_comments(block)
    target = rollouts.return_theorem_to_replace(proof)
    if span is None or target is None:
        return None, 'no_theorem'
    return statement[:span[1]].replace('sorry', '') + proof[target[1]:], None


def candidates(lean4_code, text):
    """Distinct restored candidates of a text: {sha: dict(code, first_end, placeholder, patterns)}."""
    out, reasons = {}, collections.Counter()
    for k, pat in enumerate(PATTERNS):
        for m in re.finditer(pat, text, re.DOTALL):
            code, reason = restore(lean4_code, m.group(1))
            if code is None:
                reasons[reason] += 1
                continue
            h = rollouts.sha(code)
            c = out.setdefault(h, dict(code=code, first_end=m.end(), patterns=set(),
                                       placeholder=bool(PLACEHOLDER.search(code.split(':= by', 1)[-1]))))
            c['first_end'] = min(c['first_end'], m.end())
            c['patterns'].add(k)
    return out, reasons


def load_labels(run):
    labels = {}
    for p in (run / 'verify' / 'valid').glob('*.jsonl'):
        for r in rollouts.read_jsonl(p):
            labels[(p.stem, r['sample'])] = r
    return labels


def theorem_class(kinds):
    solved = sum(k == 'verified' for k in kinds)
    return 'never' if solved == 0 else 'always' if solved == len(kinds) else 'mixed'


def bank_rows(run, family):
    """Bank rows of the run's generated valid theorems; every one must be in the requested family and valid."""
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    for gen_path in (run / 'gen' / 'valid').glob('*.jsonl'):
        t = theorems[gen_path.stem]
        if t.get('family') != family or t.get('split', 'valid') != 'valid':
            raise SystemExit('%s: family %s split %s, expected family %s split valid'
                             % (gen_path.stem, t.get('family'), t.get('split'), family))
    return theorems


def iter_samples(run, files, family=None):
    theorems = bank_rows(run, family)
    for gen_path in sorted((run / 'gen' / 'valid').glob('*.jsonl')):
        if files is not None:
            files[str(gen_path.relative_to(run))] = sha_file(gen_path)
        for g in rollouts.gen_samples(gen_path):
            yield gen_path.stem, theorems[gen_path.stem], g


def count(args):
    run, out = args.run, args.out
    if (out / 'samples.jsonl').exists():
        raise SystemExit('samples.jsonl exists; count runs once per output directory')
    labels = load_labels(run)
    samples = list(iter_samples(run, None, args.family))
    missing = sum((name, g['sample']) not in labels for name, _, g in samples)
    if missing or len(samples) < args.expect_samples:
        raise SystemExit('%d samples, %d unlabelled (expected at least %d): the bank is not complete and labelled'
                         % (len(samples), missing, args.expect_samples))
    out.mkdir(parents=True, exist_ok=True)
    files, rows = {}, []
    for name, thm, g in iter_samples(run, files, args.family):
        lab = labels[(name, g['sample'])]
        cands, reasons = candidates(thm['lean4_code'], g['text'])
        ext_code, ext_reason = rollouts.full_code(thm['lean4_code'], g['text'])
        ext = rollouts.sha(ext_code) if ext_code is not None else None
        if g['finish_reason'] == 'stop':
            assert lab.get('code_sha256') == ext, (name, g['sample'])  # the labels came from this extractor
        else:
            ext = None  # truncated traces were labelled without extraction
        ext_end = cands[ext]['first_end'] if ext in cands else None
        other = {h: c for h, c in cands.items() if h != ext}
        rows.append(dict(
            name=name, sample=g['sample'], finish_reason=g['finish_reason'], kind=lab['kind'],
            extracted=ext, extract_reason=ext_reason, n_candidates=len(cands), rejected_blocks=dict(reasons),
            others=[dict(sha=h, placeholder=c['placeholder'], patterns=sorted(c['patterns']),
                         before_extracted=None if ext_end is None else c['first_end'] < ext_end,
                         pos_frac=round(c['first_end'] / max(1, len(g['text'])), 4))
                    for h, c in sorted(other.items())]))
    with open(out / 'samples.jsonl', 'w') as f:
        for r in rows:
            f.write(json.dumps(r) + '\n')
    rollouts.write_new(out / 'snapshot.json', dict(
        run=str(run), split='valid', family=args.family, taken_unix=time.time(), host=os.uname().nodename,
        bank_sha256=sha_file(run / 'bank.json'), files=files, samples=len(rows),
        label_files={p.name: sha_file(p) for p in sorted((run / 'verify' / 'valid').glob('*.jsonl'))},
        script_sha256=sha_file(__file__)))
    print(json.dumps(summary(rows, labels_by_hash(run)), indent=1))


def labels_by_hash(run):
    """Existing verdicts under the frozen policy, by candidate hash."""
    known = {}
    for p in (run / 'verify' / 'valid').glob('*.jsonl'):
        for r in rollouts.read_jsonl(p):
            if r.get('code_sha256') and r.get('policy') == POLICY and r['kind'] != 'timeout':
                known[r['code_sha256']] = r['kind']
    return known


def classes(rows):
    by = collections.defaultdict(list)
    for r in rows:
        by[r['name']].append(r['kind'])
    return {n: theorem_class(k) for n, k in by.items()}


def summary(rows, known):
    cls = classes(rows)
    table = collections.defaultdict(collections.Counter)
    for r in rows:
        t = table[cls[r['name']]]
        failed = r['kind'] != 'verified'
        others = r['others']
        real = [o for o in others if not o['placeholder']]
        t['samples'] += 1
        t['failed_samples'] += failed
        t['candidates_total'] += r['n_candidates']
        t['samples_with_other'] += bool(others)
        t['samples_with_other_no_placeholder'] += bool(real)
        if failed:
            t['failed_with_other'] += bool(others)
            t['failed_with_other_no_placeholder'] += bool(real)
            t['failed_other_candidates'] += len(others)
            t['failed_other_no_placeholder'] += len(real)
            t['failed_other_known_verified'] += sum(known.get(o['sha']) == 'verified' for o in real)
            t['failed_other_before_extracted'] += sum(o['before_extracted'] is True for o in real)
            t['failed_other_after_extracted'] += sum(o['before_extracted'] is False for o in real)
            t['failed_other_truncated_trace'] += sum(r['finish_reason'] != 'stop' for _ in real)
    dist = collections.Counter(min(r['n_candidates'], 5) for r in rows)
    return dict(by_class={k: dict(v) for k, v in sorted(table.items())},
                candidates_per_sample={('%d+' % k if k == 5 else str(k)): v for k, v in sorted(dist.items())},
                theorems={k: v for k, v in collections.Counter(cls.values()).items()})


def selection_pool(rows, known):
    cls = classes(rows)
    pool = {}
    for r in rows:
        if r['kind'] == 'verified' or cls[r['name']] == 'always':
            continue
        for o in r['others']:
            if not o['placeholder'] and o['sha'] not in known:
                pool.setdefault(o['sha'], (r['name'], r['sample']))
    return pool


def select(args):
    rows = rollouts.read_jsonl(args.out / 'samples.jsonl')
    known = labels_by_hash(args.run)
    pool = selection_pool(rows, known)
    order = sorted(pool, key=lambda h: rollouts.sha(SALT + h))
    chosen = sorted(order[:args.cap])
    rollouts.write_new(args.out / 'selection.json', dict(
        pool=len(pool), cap=args.cap, chosen=len(chosen), salt=SALT, sampled=len(pool) > args.cap,
        candidates=[dict(sha=h, name=pool[h][0], sample=pool[h][1]) for h in chosen]))
    print('pool %d, chosen %d (cap %d)' % (len(pool), len(chosen), args.cap))


def verify(args):
    from concurrent.futures import ProcessPoolExecutor
    run, out = args.run, args.out
    snap = json.loads((out / 'snapshot.json').read_text())
    for rel, h in snap['files'].items():
        if sha_file(run / rel) != h:
            raise SystemExit('%s changed since the snapshot' % rel)
    sel = json.loads((out / 'selection.json').read_text())['candidates']
    done = {r['code_sha256'] for r in rollouts.read_jsonl(out / 'checks.jsonl') if r['kind'] != 'timeout'}
    want = {c['sha']: c for c in sel if c['sha'] not in done}
    if snap.get('family') != args.family:
        raise SystemExit('--family differs from the snapshot')
    theorems = bank_rows(run, args.family)
    codes = {}
    for name, thm, g in iter_samples(run, None, args.family):
        if not any(c['name'] == name for c in want.values()):
            continue
        for h, c in candidates(thm['lean4_code'], g['text'])[0].items():
            if h in want:
                codes[h] = c['code']
    pending = sorted(want)
    assert set(codes) == set(pending), 'selected candidates not found in the texts'
    print('selected %d, done %d, pending %d' % (len(sel), len(done), len(pending)), flush=True)
    lean_path = rollouts.lean_libraries(args.project)
    jobs = [(codes[h], theorems[want[h]['name']].get('theorem', want[h]['name']), str(args.lean), lean_path,
             POLICY['wall_limit'], POLICY['cpu_limit'], POLICY['heartbeats']) for h in pending]
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        for i, (h, res) in enumerate(zip(pending, pool.map(rollouts.check_one, jobs, chunksize=1)), 1):
            res = dict(code_sha256=h, name=want[h]['name'], **res)
            rollouts.write_row(out, 'checks', res)
            print(i, h[:12], res['kind'], '%.0f cpu s %.0f wall s' % (res['cpu_seconds'], res['wall_seconds']),
                  flush=True)
    own = resource.getrusage(resource.RUSAGE_CHILDREN)
    rollouts.write_row(out, 'passes', dict(checked=len(pending), workers=args.workers, host=os.uname().nodename,
                                           wall_seconds=time.monotonic() - started,
                                           children_cpu_seconds=own.ru_utime + own.ru_stime, gpu_seconds=0))


def report(args):
    out = args.out
    rows = rollouts.read_jsonl(out / 'samples.jsonl')
    known = labels_by_hash(args.run)
    checks = {r['code_sha256']: r for r in rollouts.read_jsonl(out / 'checks.jsonl')}
    sel = json.loads((out / 'selection.json').read_text())
    verdict = dict(known)
    verdict.update({h: r['kind'] for h, r in checks.items()})
    cls = classes(rows)
    failed = [r for r in rows if r['kind'] != 'verified']
    flips = [r for r in failed if any(verdict.get(o['sha']) == 'verified' for o in r['others'] if not o['placeholder'])]
    flipped_names = {r['name'] for r in flips}
    passes = rollouts.read_jsonl(out / 'passes.jsonl')
    res = dict(
        summary=summary(rows, known),
        selection=dict(pool=sel['pool'], cap=sel['cap'], chosen=sel['chosen'], sampled=sel['sampled'],
                       checked=len(checks), kinds=dict(collections.Counter(r['kind'] for r in checks.values()))),
        extra_verified_candidates=sorted(h for h, r in checks.items() if r['kind'] == 'verified'),
        failed_samples=len(failed), flipped_samples=len(flips),
        flipped_fraction_of_failed=len(flips) / max(1, len(failed)),
        flipped_by_class=dict(collections.Counter(cls[r['name']] for r in flips)),
        flips=[dict(name=r['name'], sample=r['sample'], kind=r['kind'], cls=cls[r['name']]) for r in flips],
        never_to_solved=sorted(n for n in flipped_names if cls[n] == 'never'),
        lean=dict(checks=len(checks), cpu_seconds=sum(r['cpu_seconds'] for r in checks.values()),
                  check_wall_seconds=sum(r['wall_seconds'] for r in checks.values()),
                  passes=passes))
    if sel['sampled']:  # cap bound (PLAN addendum): scale flips by pool / checked candidates
        res['flipped_samples_estimate'] = len(flips) * sel['pool'] / max(1, len(checks))
        res['flipped_fraction_estimate'] = res['flipped_samples_estimate'] / max(1, len(failed))
    res['material'] = bool(res['never_to_solved']) or max(
        res['flipped_fraction_of_failed'], res.get('flipped_fraction_estimate', 0)) > 0.01
    text = json.dumps(res, indent=1)
    print(text)
    if args.json:
        Path(args.json).write_text(text + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['count', 'select', 'verify', 'report'])
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--split', default='valid')
    p.add_argument('--family', choices=['proofnet'], help='hard-bank family of the run (default: miniF2F)')
    p.add_argument('--expect-samples', type=int, default=0, help='count: refuse fewer generated samples')
    p.add_argument('--cap', type=int, default=400)
    p.add_argument('--project', type=Path)
    p.add_argument('--lean', type=Path)
    p.add_argument('--workers', type=int, default=2, help='Lean also waits for a host-wide slot')
    p.add_argument('--json')
    a = p.parse_args()
    if a.split != 'valid':
        raise SystemExit('valid only: the test split is sealed')
    dict(count=count, select=select, verify=verify, report=report)[a.phase](a)
