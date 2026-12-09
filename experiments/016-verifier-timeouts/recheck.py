#!/usr/bin/env python3
"""Re-check first-pass valid verdicts under the amended verifier policy (experiment 016).

  select  freeze the lean_error stability sample (hashes only) from the rows present now
  run     re-check every first-pass `timeout` and `verified` row without a policy, plus the
          frozen sample; resumable, appends to <run>/verify-recheck/valid/checks.jsonl
  report  flip table and CPU quantiles (no proof text), and the merged-label counts
  merge   write <run>/verify-merged/valid/<name>.jsonl under the PLAN's merge rule (same row
          format as verify/; refuses while any timeout/verified row is un-rechecked)

Never reads or writes the test split; never edits <run>/verify/valid/.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
import os
from pathlib import Path
import resource
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from rollouts import check_one, full_code, lean_libraries, read_jsonl, sha  # noqa: E402

POLICY = dict(heartbeats=400000, cpu_limit=300, wall_limit=3600)
SALT = 'verifier-recheck-stability/'
SAMPLE_SIZE = 50
USER_SLICE = Path('/sys/fs/cgroup/user.slice/user-%d.slice' % os.getuid())


def first_pass(run):
    """{(file, sample): row} of every first-pass valid verdict."""
    rows = {}
    for path in sorted((run / 'verify' / 'valid').glob('*.jsonl')):
        for r in read_jsonl(path):
            rows[(path.stem, r['sample'])] = r
    return rows


def candidates(run, wanted):
    """{code_sha256: (code, theorem)} for the wanted hashes, rebuilt from gen/valid exactly as verify does."""
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    out = {}
    for gen_path in sorted((run / 'gen' / 'valid').glob('*.jsonl')):
        t = theorems[gen_path.stem]
        for g in read_jsonl(gen_path):
            if g['finish_reason'] != 'stop':
                continue
            code, _ = full_code(t['lean4_code'], g['text'])
            if code is not None and sha(code) in wanted:
                out[sha(code)] = (code, t.get('theorem', t['name']))
    return out


def select(args):
    rows = first_pass(args.run)
    errors = sorted({r['code_sha256'] for r in rows.values() if r['kind'] == 'lean_error' and 'policy' not in r},
                    key=lambda h: sha(SALT + h))
    with open(args.selection, 'x') as f:
        json.dump(dict(rule="lean_error code hashes ranked by sha256('%s' + code_sha256), first %d"
                       % (SALT, SAMPLE_SIZE), frozen_at=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
                       first_pass_rows=len(rows), lean_error_hashes=len(errors),
                       sample=errors[:SAMPLE_SIZE]), f, indent=1)
        f.write('\n')
    print('froze %d of %d lean_error hashes' % (min(SAMPLE_SIZE, len(errors)), len(errors)))


def throttled():
    try:
        stat = dict(l.split() for l in (USER_SLICE / 'cpu.stat').read_text().splitlines())
        return dict(cpu_max=(USER_SLICE / 'cpu.max').read_text().strip(),
                    usage_usec=int(stat['usage_usec']), throttled_usec=int(stat['throttled_usec']))
    except (OSError, KeyError, ValueError):
        return None


def run(args):
    out_dir = args.run / 'verify-recheck' / 'valid'
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / 'checks.jsonl'
    sample = set(json.loads(args.selection.read_text())['sample'])
    rows = first_pass(args.run)
    reason = {}
    for (f, s), r in rows.items():
        if 'code_sha256' not in r or 'policy' in r:
            continue
        h = r['code_sha256']
        if r['kind'] in ('timeout', 'verified'):
            reason.setdefault(h, dict(set=r['kind'], first_kind=r['kind'], samples=[]))
        elif h in sample:
            reason.setdefault(h, dict(set='stability', first_kind=r['kind'], samples=[]))
        if h in reason:
            reason[h]['samples'].append([f, s])
            reason[h].setdefault('first_cpu', round(r['cpu_seconds'], 2))
            reason[h].setdefault('first_wall', round(r['wall_seconds'], 2))
    if args.per_set:  # reduced scope: the first N hashes of each set under the frozen salt ranking
        keep = set()
        for name in ('timeout', 'verified', 'stability'):
            hs = sorted((h for h, r in reason.items() if r['set'] == name), key=lambda h: sha(SALT + h))
            keep.update(hs[:args.per_set])
        reason = {h: r for h, r in reason.items() if h in keep}
    # A wall-backstop hit (kind timeout) is retried once in a later pass, alone (--workers 1).
    done = {}
    for c in read_jsonl(out_path):
        done.setdefault(c['code_sha256'], []).append(c)
    todo = [h for h in reason if h not in done or (args.retry_timeouts and len(done[h]) == 1
                                                     and done[h][0]['kind'] == 'timeout')]
    code = candidates(args.run, set(todo))
    missing = [h for h in todo if h not in code]
    if missing:
        raise SystemExit('%d hashes not rebuilt from gen/valid' % len(missing))
    lean_path = lean_libraries(args.project)
    print('to re-check %d (already %d)' % (len(todo), len(done)), flush=True)
    meter0, started, before = throttled(), time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)
    jobs = [(code[h][0], code[h][1], str(args.lean), lean_path, POLICY['wall_limit'], POLICY['cpu_limit'],
             POLICY['heartbeats']) for h in todo]
    with ProcessPoolExecutor(args.workers) as pool, open(out_path, 'a') as out:
        for i, (h, res) in enumerate(zip(todo, pool.map(check_one, jobs, chunksize=1)), 1):
            row = dict(code_sha256=h, attempt=len(done.get(h, [])) + 1, **reason[h],
                       **{k: v for k, v in res.items() if k != 'messages'},
                       messages_tail=res.get('messages', '')[-600:])
            out.write(json.dumps(row) + '\n')
            out.flush()
            print('%d/%d %s -> %s cpu %.1f wall %.1f' % (i, len(todo), reason[h]['first_kind'], res['kind'],
                  res['cpu_seconds'], res['wall_seconds']), flush=True)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    with open(out_dir / 'passes.jsonl', 'a') as f:
        f.write(json.dumps(dict(at=time.strftime('%Y-%m-%dT%H:%M:%S%z'), checked=len(todo), workers=args.workers,
                                wall_seconds=time.monotonic() - started, policy=POLICY,
                                children_cpu_seconds=after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime,
                                user_slice_before=meter0, user_slice_after=throttled(),
                                host=os.uname().nodename, gpu_seconds=0)) + '\n')


def quantiles(xs):
    xs = sorted(xs)
    return [round(xs[int(q * (len(xs) - 1))], 1) for q in (0, .25, .5, .75, .9, 1)] if xs else []


def final(checks):
    """Last attempt per hash; a second wall-backstop hit is a failure (kind wall_limit)."""
    last = {}
    for c in checks:
        last[c['code_sha256']] = c
    for h, c in last.items():
        if c['kind'] == 'timeout' and c['attempt'] >= 2:
            last[h] = dict(c, kind='wall_limit', passed=False)
    return last


def merged_row(r, last):
    """The amended-policy label of one first-pass row, or None when it still needs a re-check."""
    h = r.get('code_sha256')
    if h in last:
        c = last[h]
        return dict(r, kind=c['kind'], passed=c['kind'] == 'verified', cpu_seconds=c['cpu_seconds'],
                    wall_seconds=c['wall_seconds'], heartbeat_limit=c.get('heartbeat_limit'),
                    policy=c.get('policy'), first_pass_kind=r['kind'], messages=None)
    if 'policy' in r or r['kind'] not in ('timeout', 'verified'):
        return r
    return None


def merge(args):
    last = final(read_jsonl(args.run / 'verify-recheck' / 'valid' / 'checks.jsonl'))
    if any(c['kind'] == 'timeout' for c in last.values()):
        raise SystemExit('A wall-backstop hit awaits its retry: run `recheck.py run --retry-timeouts --workers 1`')
    out_dir = args.run / 'verify-merged' / 'valid'
    merged = {}
    for path in sorted((args.run / 'verify' / 'valid').glob('*.jsonl')):
        rows = [merged_row(r, last) for r in read_jsonl(path)]
        if any(r is None for r in rows):
            raise SystemExit('%s has un-rechecked timeout/verified rows: run `recheck.py run` first' % path.name)
        merged[path.name] = rows
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, rows in merged.items():
        tmp = out_dir / (name + '.tmp')
        tmp.write_text(''.join(json.dumps({k: v for k, v in r.items() if v is not None}) + '\n' for r in rows))
        tmp.replace(out_dir / name)
    print('merged %d files, %d rows into %s' % (len(merged), sum(map(len, merged.values())), out_dir))


def report(args):
    checks = read_jsonl(args.run / 'verify-recheck' / 'valid' / 'checks.jsonl')
    last = final(checks)
    flips = {}
    for c in last.values():
        key = '%s -> %s%s' % (c['first_kind'], c['kind'], ' (heartbeats)' if c.get('heartbeat_limit') else '')
        e = flips.setdefault(c['set'], {}).setdefault(key, dict(hashes=0, samples=0, cpu=[], wall=[]))
        e['hashes'] += 1
        e['samples'] += len(c['samples'])
        e['cpu'].append(c['cpu_seconds'])
        e['wall'].append(c['wall_seconds'])
    for by_set in flips.values():
        for e in by_set.values():
            e['cpu_quantiles_0_25_50_75_90_100'] = quantiles(e.pop('cpu'))
            e['wall_quantiles_0_25_50_75_90_100'] = quantiles(e.pop('wall'))
    # Merged labels over every first-pass sample present now.
    merged, rows = {}, first_pass(args.run)
    for r in rows.values():
        m = merged_row(r, last)
        kind = m['kind'] if m is not None else 'unrechecked_' + r['kind']
        merged[kind] = merged.get(kind, 0) + 1
    passes = read_jsonl(args.run / 'verify-recheck' / 'valid' / 'passes.jsonl')
    rep = dict(policy=POLICY, first_pass_rows=len(rows),
               first_pass_kinds={k: sum(r['kind'] == k for r in rows.values())
                                 for k in sorted({r['kind'] for r in rows.values()})},
               flips=flips, merged_kinds=merged,
               compute=dict(passes=len(passes), wall_seconds=round(sum(p['wall_seconds'] for p in passes), 1),
                            children_cpu_seconds=round(sum(p['children_cpu_seconds'] for p in passes), 1),
                            checks=len(checks)))
    text = json.dumps(rep, indent=1)
    print(text)
    if args.out:
        args.out.write_text(text + '\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['select', 'run', 'report', 'merge'])
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--selection', type=Path, default=Path(__file__).resolve().parent / 'selection.json')
    p.add_argument('--project', type=Path)
    p.add_argument('--lean', type=Path)
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--per-set', type=int, help='re-check only the first N hashes of each set (salt ranking)')
    p.add_argument('--retry-timeouts', action='store_true', help='retry hashes whose only attempt hit the wall backstop')
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    globals()[a.phase](a)
