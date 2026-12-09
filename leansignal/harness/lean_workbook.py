#!/usr/bin/env python3
"""A Lean Workbook statement bank for rollouts.py: outcome-blind pool, hash order, Lean compile check.

Phases:
  pool      (CPU) every Lean Workbook statement that passes the frozen outcome-blind rules, in hash order
  bank      (CPU, Lean) take pool entries in hash order from a start rank, compile each with sorry under
            the pinned verifier, keep the first N that compile, and write a rollouts.py bank.json
  self-test (CPU)

Rules (fixed before any model outcome on this source exists):
  - statement: the row's formal_statement, whose ':= by sorry' end becomes ':= by' after the bank header
    (rollouts.HEADER); the natural-language statement, answer, tags and reference proofs never enter a prompt
  - excluded: rows marked 'disproved' in Lean Workbook's own wkbk_1009 status file (false statements);
    rows whose statement the official pipeline cannot restore; exact duplicates of another row's statement
    body (theorem name removed, whitespace collapsed), keeping the row first in hash order
  - order: sha256('lw-order/' + name); the bank phase walks this order from --start, so disjoint rank ranges
    give disjoint banks (the pilot and the main bank)
  - split (main bank only): sha256('lw-split/' + name)[:8] as an integer, mod 1000, below --sealed-permille
    -> 'test' (sealed), otherwise 'valid' (reader training); rollouts.py's split names, so 'test' stays sealed
    by `summary`
"""
import argparse
import json
from pathlib import Path
import re

from leansignal.harness import rollouts as ro
from leansignal.harness.lean import LEAN, lean_path

END = re.compile(r':=\s*by\s*sorry\s*$')


def order_key(name):
    return ro.sha('lw-order/' + name)


def split_of(name, sealed_permille):
    return 'test' if int(ro.sha('lw-split/' + name)[:8], 16) % 1000 < sealed_permille else 'valid'


def statement_code(formal_statement):
    """Bank lean4_code for one formal statement, or None if its end is not ':= by sorry'."""
    if not END.search(formal_statement):
        return None
    return ro.HEADER + END.sub(':= by\n', formal_statement.rstrip())


def body_key(code, name):
    """Statement body without the theorem name, whitespace collapsed (exact-duplicate key)."""
    body = code[len(ro.HEADER):].replace('theorem ' + name, 'theorem _', 1)
    return ' '.join(body.split())


def restorable(code, name):
    statement = ro.remove_comments(code.split(':= by')[0] + ':= by sorry')
    span = ro.return_theorem_to_prove(statement)
    return span is not None and span[1] == len(statement) and \
        re.search(r'theorem\s+' + re.escape(name) + r'\b', statement[span[0]:]) is not None


def build_pool(rows, status):
    """rows: Lean Workbook JSON rows; status: id -> list of wkbk_1009 statuses. Returns (pool, dropped counts)."""
    seen, pool, dropped = {}, [], dict(disproved=0, not_restorable=0, duplicate=0, bad_name=0)
    cands = []
    for r in rows:
        m = re.match(r'\s*theorem\s+(\S+)', r['formal_statement'])
        name = m.group(1) if m else None
        if name is None or not re.fullmatch(r'[\w.]+', name):
            dropped['bad_name'] += 1
            continue
        if 'disproved' in status.get(name, ()):
            dropped['disproved'] += 1
            continue
        code = statement_code(r['formal_statement'])
        if code is None or not restorable(code, name):
            dropped['not_restorable'] += 1
            continue
        cands.append((order_key(name), name, code, r['split'], bool(r.get('proof')), 'proved' in status.get(name, ())))
    cands.sort()
    for key, name, code, source, has_proof, marked_proved in cands:
        b = body_key(code, name)
        if b in seen:
            dropped['duplicate'] += 1
            continue
        seen[b] = name
        pool.append(dict(name=name, order=key, source=source, lean4_code=code,
                         public_proof=has_proof or marked_proved))
    return pool, dropped


def load_sources(args):
    data = args.workbook.read_bytes()
    st = ro.read_jsonl(args.status)
    sources = dict(workbook=dict(file=str(args.workbook), sha256=ro.sha(data),
                                 origin='internlm/Lean-Workbook@2e066e310b2c6d2c27616927ae131f82901c8f1c lean_workbook.json'),
                   status=dict(file=str(args.status), sha256=ro.sha(args.status.read_bytes()),
                               origin='internlm/Lean-Workbook@2e066e3 wkbk_1009.parquet (id and status columns, as JSONL)'))
    return json.loads(data), {r['id']: r['status'] for r in st}, sources


def pool(args):
    rows, status, sources = load_sources(args)
    p, dropped = build_pool(rows, status)
    out = dict(sources=sources, rows=len(rows), eligible=len(p), dropped=dropped,
               public_proof=sum(r['public_proof'] for r in p),
               by_source={s: sum(r['source'] == s for r in p) for s in sorted({r['source'] for r in p})},
               first=[r['name'] for r in p[:5]], pool_sha256=ro.sha(json.dumps([r['name'] for r in p])))
    print(json.dumps(out, indent=1))
    if args.out:
        ro.write_new(args.out, out)


def bank(args):
    """Compile pool entries from rank --start on, in order, until --n compile; write bank.json."""
    from concurrent.futures import ProcessPoolExecutor
    import time
    rows, status, sources = load_sources(args)
    p, dropped = build_pool(rows, status)
    lib_path = lean_path(args.project)
    args.run.mkdir(parents=True, exist_ok=True)
    cache_path = args.run / 'statement-check.jsonl'
    cache = {(c['code_sha256'], c['name']): c for c in ro.read_jsonl(cache_path)}
    kept, failed, rank = [], [], args.start
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as ex, open(cache_path, 'a') as out:
        while len(kept) < args.n:
            batch = p[rank:rank + max(args.workers * 4, (args.n - len(kept)) * 11 // 10)]
            if not batch:
                raise SystemExit('Pool exhausted at rank %d' % rank)
            stmts = [ro.remove_comments(r['lean4_code'].split(':= by')[0] + ':= by sorry') for r in batch]
            todo = [(s, r['name'], str(args.lean), lib_path) for s, r in zip(stmts, batch)
                    if (ro.sha(s), r['name']) not in cache]
            for j, res in zip(todo, ex.map(ro.check_statement, todo, chunksize=1)):
                c = dict(code_sha256=ro.sha(j[0]), name=j[1], passed=res['passed'], kind=res['kind'],
                         wall_seconds=round(res['wall_seconds'], 2), cpu_seconds=round(res['cpu_seconds'], 2),
                         messages=res.get('messages', '')[-1500:])
                out.write(json.dumps(c) + '\n')
                out.flush()
                cache[(c['code_sha256'], c['name'])] = c
            for s, r in zip(stmts, batch):
                rank += 1
                if cache[(ro.sha(s), r['name'])]['passed']:
                    kept.append(r)
                    if len(kept) == args.n:
                        break
                else:
                    failed.append(dict(name=r['name'], rank=rank - 1, kind=cache[(ro.sha(s), r['name'])]['kind']))
            print('ranks %d-%d: kept %d, failed %d, %.0fs' % (args.start, rank - 1, len(kept), len(failed),
                                                             time.monotonic() - started), flush=True)
    theorems = []
    for r in kept:
        statement = r['lean4_code'].split(':= by')[0] + ':= by sorry'
        split = 'valid' if args.sealed_permille is None else split_of(r['name'], args.sealed_permille)
        theorems.append(dict(name=r['name'], split=split, theorem=r['name'], family='lean_workbook',
                             source=r['source'], public_proof=r['public_proof'], order=r['order'],
                             lean4_code=r['lean4_code'], prompt=ro.GOEDEL_PROMPT.format(statement=statement),
                             statement_sha256=ro.sha(r['lean4_code'])))
    checks = [cache[(ro.sha(ro.remove_comments(r['lean4_code'].split(':= by')[0] + ':= by sorry')), r['name'])]
              for r in p[args.start:rank]]
    ro.write_new(args.run / 'bank.json', dict(
        sources=sources, theorems=theorems, compile_failed=failed,
        ranks=[args.start, rank], pool_eligible=len(p), pool_dropped=dropped,
        rule=__doc__.split('Rules')[1].strip(),
        split_rule=('all valid (pilot)' if args.sealed_permille is None else
                    "sha256('lw-split/'+name)[:8] mod 1000 < %d -> test (sealed), else valid" % args.sealed_permille)))
    ro.write_new(args.run / ('statement-check-%d.json' % time.time_ns()), dict(
        checked=len(checks), lean_cpu_seconds=sum(c['cpu_seconds'] for c in checks),
        lean_wall_seconds=sum(c['wall_seconds'] for c in checks), wall_seconds=time.monotonic() - started,
        workers=args.workers, gpu_seconds=0, host=__import__('os').uname().nodename))
    print(json.dumps({s: sum(t['split'] == s for t in theorems) for s in ('valid', 'test')}), 'failed', len(failed))


def self_test():
    rows = [dict(formal_statement='theorem b (x : ℕ) : x = x  :=  by sorry', split='lean_workbook', proof=[]),
            dict(formal_statement='theorem a (x : ℕ) :  x = x := by sorry', split='lean_workbook_plus', proof=['rfl']),
            dict(formal_statement='theorem c : 1 = 2 := by sorry', split='lean_workbook_plus', proof=[]),
            dict(formal_statement='theorem d : 1 = 1 := by\n  sorry', split='lean_workbook', proof=[]),
            dict(formal_statement='theorem e : 1 = 1 := by simp', split='lean_workbook', proof=[])]
    p, dropped = build_pool(rows, {'c': ['disproved']})
    assert dropped == dict(disproved=1, not_restorable=1, duplicate=1, bad_name=0), dropped
    names = [r['name'] for r in p]
    assert set(names) <= {'a', 'b', 'd'} and 'd' in names and len(names) == 2, names
    first_ab = min(('a', 'b'), key=order_key)
    assert first_ab in names, (first_ab, names)
    assert [r['order'] for r in p] == sorted(r['order'] for r in p)
    code = statement_code('theorem d : 1 = 1 := by\n  sorry')
    assert code == ro.HEADER + 'theorem d : 1 = 1 := by\n', repr(code)
    out = 'x\n```lean4\ntheorem d : 1 = 1 := by\n  rfl\n```'
    full, why = ro.full_code(code, out)
    assert why is None and full.endswith('theorem d : 1 = 1 := by \n  rfl'), full
    assert ro.with_heartbeats(full, 400000).count('maxHeartbeats 400000') == 1
    sp = [split_of('t%d' % i, 600) for i in range(2000)]
    assert 0.55 < sp.count('test') / 2000 < 0.65 and split_of('t1', 600) == split_of('t1', 600)
    print('lean_workbook self-test passed')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('phase', choices=['pool', 'bank', 'self-test'])
    ap.add_argument('--workbook', type=Path)
    ap.add_argument('--status', type=Path)
    ap.add_argument('--run', type=Path)
    ap.add_argument('--out', type=Path)
    ap.add_argument('--start', type=int, default=0, help='bank: first pool rank to try')
    ap.add_argument('--n', type=int, help='bank: statements to keep')
    ap.add_argument('--sealed-permille', type=int, help='bank: sealed share in permille (omit for the pilot)')
    ap.add_argument('--project', type=Path)
    ap.add_argument('--lean', type=Path, default=LEAN)
    ap.add_argument('--workers', type=int, default=6)
    a = ap.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        globals()[a.phase](a)
