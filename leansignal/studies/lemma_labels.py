#!/usr/bin/env python3
"""Kernel labels for intermediate `have` lemmas of saved whole-proof attempts.

Phases:
  extract  (CPU) every `have` of every attempt with code, normalised, filtered, with agreement counts
  label    (Lean) instrument attempts with `ls_run` (lemma_harness.lean) and run them;
           one round labels each unlabelled lemma's next instance
  collect  (CPU) per-instance check results -> labels.jsonl
  self-test

Labels (per lifted lemma, from one representative instance):
  proved   the attempt's own proof compiles in the lifted context, or the portfolio closes it;
  refuted  otherwise, the portfolio closes the lifted negation;
  unknown  otherwise.
Every success is kernel-checked as a closed theorem over the lifted context, axioms
limited to propext, Classical.choice and Quot.sound.
"""
import argparse
import collections
import glob
import hashlib
import json
import os
from pathlib import Path
import re
import time
import resource

from leansignal.harness.lean import project_lean_path, run_lean, use_project
from leansignal.analysis.lemma_bank import BANKS, PORTFOLIO, attempts, key_of, lemma_text, load_instances, results
from leansignal.analysis.lemma_extract import (MIN_CHARS, compact_len, in_scope, mentions, normalise,
                           parse_haves, parse_header, proof_text, theorem_header_end)

HARNESS = Path(__file__).resolve().parent / 'lemma_harness.lean'
VACUITY = ['norm_num at *', 'linarith', 'omega']
BUDGET = 400000          # heartbeats per check (the 016 policy's per-declaration limit)
ATTEMPT_HEARTBEATS = 400000  # the attempt's own main-thread budget, as in 016
MAX_INSTANCES = 3
FILE_WALL_PER_ATTEMPT = 900
DROP_HEADER = re.compile(r'^\s*(import\b|set_option\s+maxHeartbeats\b)')


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def extract(args):
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rows, att_rows = [], []
    for name, thm, sample, code in attempts(args.bank):
        end = theorem_header_end(code)
        binders, concl = parse_header(code)
        hyp_norms = {normalise(ty) for names, ty in binders if names}
        goal = normalise(concl)
        haves, lines = parse_haves(code[end:])
        typed = [i for i, h in enumerate(haves) if h['statement'] is not None and 'last_line' in h]
        att_rows.append(dict(bank=args.bank, theorem=name, sample=sample, code_sha256=sha(code),
                             haves=len(haves), typed=len(typed)))
        for rank, i in enumerate(typed):
            h = haves[i]
            norm = normalise(lemma_text(h))
            reason = ('short' if compact_len(norm) <= MIN_CHARS else 'hypothesis' if norm in hyp_norms
                      else 'goal' if norm == goal else None)
            rows.append(dict(bank=args.bank, theorem=name, sample=sample, have=i, name=h['name'],
                             norm=norm, nontrivial=reason is None, trivial_reason=reason,
                             position=rank / max(1, len(typed) - 1) if len(typed) > 1 else 0.0,
                             rank=rank, typed=len(typed), kind=h['kind'], code_sha256=sha(code)))
    stating = collections.defaultdict(set)
    for r in rows:
        if r['nontrivial']:
            stating[(r['theorem'], r['norm'])].add(r['sample'])
    n_att = collections.Counter(a['theorem'] for a in att_rows)
    for r in rows:
        r['agreement'] = len(stating[(r['theorem'], r['norm'])] - {r['sample']}) if r['nontrivial'] else None
        r['attempts'] = n_att[r['theorem']]
    with open(out / ('instances-%s.jsonl' % args.bank), 'w') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    with open(out / ('attempts-%s.jsonl' % args.bank), 'w') as f:
        for r in att_rows:
            f.write(json.dumps(r) + '\n')
    nt = [r for r in rows if r['nontrivial']]
    print('%s: %d attempts, %d typed haves, %d non-trivial, %d unique non-trivial lemmas' % (
        args.bank, len(att_rows), len(rows), len(nt), len({(r['theorem'], r['norm']) for r in nt})))


def clear_specs(haves, lines, binders, k):
    """Earlier in-scope haves not mentioned by have k's statement or proof: name/nb/nh/idx."""
    hk = haves[k]
    text = lemma_text(hk) + '\n' + proof_text(hk, lines) if hk['statement'] else proof_text(hk, lines)
    scope = [j for j in range(k) if in_scope(haves, lines, j, k)]
    by_name = collections.defaultdict(list)
    for j in scope:
        by_name[haves[j]['name']].append(j)
    nb = collections.Counter(n for names, _ in binders for n in names)
    specs = []
    for n, js in by_name.items():
        if mentions(text, n):
            continue
        for idx, j in enumerate(js):
            specs.append('%s/%d/%d/%d' % (n, nb[n], len(js), idx))
    return ';'.join(specs)


def instrument(code, wrap, keyfmt, skips):
    """Wrap the proofs of haves in `wrap` ({have index: mode}); returns (head, body) of the attempt
    with header lines dropped. Edits are insertions keyed on original line numbers, so nested
    wrapped haves compose; the body is cut after the last wrapped have when no bracket is open."""
    end = theorem_header_end(code)
    head, body = code[:end], code[end:]
    binders, _ = parse_header(code)
    haves, lines = parse_haves(body)
    replace, after = {}, collections.defaultdict(list)
    closers = collections.defaultdict(list)
    line_starts = [0]
    for x in lines[:-1]:
        line_starts.append(line_starts[-1] + len(x) + 1)
    for i in sorted(wrap):
        h = haves[i]
        a, last, col = h['assign_line'], h['last_line'], h['col']
        if a in replace:
            raise ValueError('two wrapped haves assign on one line')
        a_col = h['assign'] - line_starts[a]
        key = keyfmt(i)
        spec = '%s|%s|%s|%s' % (key, clear_specs(haves, lines, binders, i), ','.join(skips.get(key, [])), wrap[i])
        block = lines[a + 1:last + 1]
        first_ind = next((len(x) - len(x.lstrip(' ')) for x in block if x.strip()), col + 2)
        replace[a] = lines[a][:a_col] + ':= by ls_run "%s" => (' % spec
        if h['kind'] == 'by':
            if h['inline']:
                after[a].append(' ' * first_ind + h['inline'])
            closers[last].append((h['line'], ' ' * (col + 2) + ')'))
        else:
            after[a].append(' ' * (col + 2) + 'exact (')
            if h['inline']:
                after[a].append(' ' * (col + 4) + h['inline'])
            closers[last].append((h['line'], ' ' * (col + 2) + '))'))
    cut = max(haves[i]['last_line'] for i in wrap)
    depth = 0
    for ch in '\n'.join(lines[:cut + 1]):
        depth += ch in '([{⟨⦃'
        depth -= ch in ')]}⟩⦄'
    stop = cut if depth == 0 else len(lines) - 1
    new = []
    for li in range(stop + 1):
        new.append(replace.get(li, lines[li]))
        new.extend(after[li])
        new.extend(t for _, t in sorted(closers[li], reverse=True))
    head_lines = [x for x in head.split('\n') if not DROP_HEADER.match(x)]
    return '\n'.join(head_lines), '\n'.join(new)


def batch_file(attempt_texts, out_path, budget=BUDGET):
    pre = HARNESS.read_text()
    pre = (pre.replace('__OUT__', str(out_path)).replace('__BUDGET__', str(budget))
           .replace('__PORTFOLIO__', json.dumps(PORTFOLIO)).replace('__VACUITY__', json.dumps(VACUITY)))
    parts = [pre]
    for ns, (head, body) in attempt_texts:
        m = re.search(r'(?:^|\n)(\s*)theorem\s', head)
        head = head[:m.start() + 1] + 'set_option maxHeartbeats %d in\n' % ATTEMPT_HEARTBEATS + head[m.start() + 1:] \
            if m else head
        parts.append('namespace %s\n%s%s\nend %s\n' % (ns, head, body, ns))
    return '\n\n'.join(parts)


def instance_status(lines):
    """'labelled' if the active checks finished; otherwise why not."""
    checks = {r['check'] for r in lines}
    if 'done' in checks:
        ctx = next(r for r in lines if r['check'] == 'context')
        return 'labelled' if ctx['unambiguous'] else 'ambiguous'
    if 'context' in checks:
        return 'interrupted'
    return 'unreached'


def planned_keys(work, bank):
    keys = set()
    for p in glob.glob(str(Path(work) / ('planned-%s-round*.json' % bank))):
        keys |= set(json.load(open(p)))
    return keys


def plan_round(work, bank):
    """Next representative instance for every non-trivial unique lemma without a label yet."""
    inst = [r for r in load_instances(work, bank) if r['nontrivial']]
    res = results(work, bank)
    tried_keys = planned_keys(work, bank)
    groups = collections.defaultdict(list)
    for r in inst:
        groups[(r['theorem'], r['norm'])].append(r)
    todo = []
    for g, rs in groups.items():
        rs.sort(key=lambda r: (r['sample'], r['have']))
        seen, cands = set(), []
        for r in rs:
            if r['sample'] not in seen:
                seen.add(r['sample'])
                cands.append(r)
        for r in cands[:MAX_INSTANCES]:
            k = key_of(bank, r)
            if instance_status(res.get(k, [])) == 'labelled':
                break
            if k not in tried_keys:
                todo.append(r)
                break
    return todo


STALL_SECONDS = 300  # amendments 1-2: a batch that writes no result line for 300 s counts as timed out (016 backstop)


def run_file(path, out_path, timeout):
    """Run one batch; 'timeout' if it exceeds `timeout` or writes nothing to out_path for STALL_SECONDS."""
    run = run_lean(path, project_lean_path(), silence=STALL_SECONDS, wall=timeout, watch=out_path, poll=5)
    return dict(rc='timeout' if run.killed else run.returncode, wall=run.wall_seconds, cpu=run.cpu_seconds), run.stdout


def label_theorem(job):
    """One theorem: build the batch file for its round, run it, retry after a timeout."""
    work, bank, theorem, rnd, wraps = job
    d = Path(work) / 'lean' / bank / ('round%d' % rnd)
    d.mkdir(parents=True, exist_ok=True)
    stem = sha(theorem)[:16]
    out_path = d / ('out-%s.jsonl' % stem)
    codes = {s: c for n, _, s, c in attempts_cache(bank, theorem)}
    skips = collections.defaultdict(list)
    excluded = set()
    meta = dict(theorem=theorem, runs=[])
    for attempt_no in range(40):
        done_keys = set()
        if out_path.exists():
            for line in open(out_path):
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if r['check'] in ('done', 'situ'):
                    done_keys.add(r['key'])
        texts, keymap = [], {}
        for sample, wrap in sorted(wraps.items()):
            if sample in excluded:
                continue
            keys = {i: '%s/%s/%d/%d' % (bank, theorem, sample, i) for i in wrap}
            if all(k in done_keys for k in keys.values()):
                continue
            try:
                head, body = instrument(codes[sample], wrap, lambda i, s=sample: '%s/%s/%d/%d' % (bank, theorem, s, i),
                                        skips)
            except Exception as e:  # noqa: BLE001
                meta.setdefault('instrument_failed', []).append([sample, repr(e)[:200]])
                excluded.add(sample)
                continue
            texts.append(('LsA%d' % sample, (head, body)))
            keymap[sample] = keys
        if not texts:
            break
        lean_file = d / ('batch-%s-%d.lean' % (stem, attempt_no))
        lean_file.write_text(batch_file(texts, out_path))
        info, log = run_file(lean_file, out_path, 120 + FILE_WALL_PER_ATTEMPT * len(texts))
        (d / ('log-%s-%d.txt' % (stem, attempt_no))).write_text(log[-200000:])
        info['attempts'] = len(texts)
        meta['runs'].append(info)
        if info['rc'] != 'timeout':
            break
        last = None
        for line in open(out_path):
            try:
                last = json.loads(line)
            except json.JSONDecodeError:
                pass
        if last is None:
            break
        if last['check'] == 'start':
            skips[last['key']].append(last['tactic'])
            meta.setdefault('timeouts', []).append([last['key'], last['tactic']])
        else:
            s = int(last['key'].split('/')[-2])
            excluded.add(s)
            meta.setdefault('main_timeouts', []).append(last['key'])
    with open(d / ('meta-%s.json' % stem), 'w') as f:
        json.dump(meta, f)
    return meta


_CACHE = {}


def attempts_cache(bank, theorem):
    if bank not in _CACHE:
        _CACHE[bank] = collections.defaultdict(list)
        for row in attempts(bank):
            _CACHE[bank][row[0]].append(row)
    return _CACHE[bank][theorem]


def label(args):
    from concurrent.futures import ProcessPoolExecutor
    use_project(args.project)
    work = Path(args.work)
    inst = load_instances(work, args.bank)
    rnd = args.round
    plan_file = work / ('planned-%s-round%d.json' % (args.bank, rnd))
    if args.resume:
        keys = set(json.loads(plan_file.read_text()))
        finished = {json.load(open(m))['theorem']
                    for m in glob.glob(str(work / 'lean' / args.bank / ('round%d' % rnd) / 'meta-*.json'))}
        todo = [r for r in inst if r['nontrivial'] and key_of(args.bank, r) in keys and r['theorem'] not in finished]
    else:
        todo = plan_round(work, args.bank)
    if args.theorems:
        keep = set(args.theorems.split(','))
        todo = [r for r in todo if r['theorem'] in keep]
    if args.limit:
        names = sorted({r['theorem'] for r in todo}, key=lambda n: sha(n))[:args.limit]
        todo = [r for r in todo if r['theorem'] in set(names)]
    if plan_file.exists() and not args.resume:
        raise SystemExit('round already planned: ' + str(plan_file))
    by_thm = collections.defaultdict(lambda: collections.defaultdict(dict))
    for r in todo:
        by_thm[r['theorem']][r['sample']][r['have']] = 'a'
    if rnd == 1:
        for r in inst:
            if r['nontrivial'] and r['theorem'] in by_thm and r['have'] not in by_thm[r['theorem']][r['sample']]:
                by_thm[r['theorem']][r['sample']][r['have']] = 's'
    jobs = [(str(work), args.bank, t, rnd, {s: dict(w) for s, w in ws.items()})
            for t, ws in sorted(by_thm.items(), key=lambda kv: sha(kv[0]))]
    if not args.resume:
        plan_file.write_text(json.dumps(sorted(key_of(args.bank, r) for r in todo)))
    print('round %d: %d theorems, %d active instances' % (rnd, len(jobs), len(todo)), flush=True)
    t0 = time.monotonic()
    with ProcessPoolExecutor(args.workers) as pool:
        for i, meta in enumerate(pool.map(label_theorem, jobs), 1):
            if i % 10 == 0 or i == len(jobs):
                print('%d/%d theorems  %.0fs' % (i, len(jobs), time.monotonic() - t0), flush=True)
    own = resource.getrusage(resource.RUSAGE_CHILDREN)
    with open(work / ('label-%s-round%d-%d.json' % (args.bank, rnd, time.time_ns())), 'w') as f:
        json.dump(dict(bank=args.bank, round=rnd, theorems=len(jobs), active=len(todo),
                       wall_seconds=time.monotonic() - t0, children_cpu_seconds=own.ru_utime + own.ru_stime,
                       host=os.uname().nodename, workers=args.workers, gpu_seconds=0), f)


def self_test():
    code = ('import Mathlib\nset_option maxHeartbeats 0\ntheorem t (x : ℝ) (h₀ : x = 2) : x + 1 = 3 := by\n'
            '  have h₁ : x + 1 = 3 := by\n    have h₂ : x = 2 := by\n      linarith\n    linarith\n'
            '  have h₃ : x > 0 := by linarith\n  have h₄ : x < 5 := lt_of_le_of_lt (le_of_eq h₀)\n'
            '    (by norm_num)\n  linarith\n')
    head, body = instrument(code, {0: 'a', 1: 's', 2: 'a', 3: 'a'}, lambda i: 'k%d' % i, {})
    assert 'import' not in head and 'maxHeartbeats' not in head
    assert 'ls_run "k2|h₁/0/1/0||a" => (' in body and 'ls_run "k1|||s"' in body
    assert body.count('(') - body.count(')') == 0 and body.rstrip().endswith('))')
    assert '  linarith' != body.split('\n')[-1]
    print('lemma_labels self-test passed')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('phase', choices=['extract', 'label', 'self-test'])
    p.add_argument('--bank', choices=sorted(BANKS))
    p.add_argument('--out')
    p.add_argument('--work')
    p.add_argument('--project')
    p.add_argument('--round', type=int, default=1)
    p.add_argument('--workers', type=int, default=6)
    p.add_argument('--limit', type=int)
    p.add_argument('--theorems')
    p.add_argument('--resume', action='store_true', help='continue the planned round (amendment 1)')
    a = p.parse_args()
    if a.phase == 'extract':
        extract(a)
    elif a.phase == 'label':
        label(a)
    else:
        self_test()


if __name__ == '__main__':
    main()
