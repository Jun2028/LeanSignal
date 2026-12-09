#!/usr/bin/env python3
"""The prover's own `sorry`'d Lean sketch as a verifier-grounded signal; plan redundancy.

No model runs. Both provers write analysis, then a Lean sketch (usually with `sorry`s), then
a final Lean block; only the final block is verified. Here the sketch is the attempt's FIRST
Lean code block when the attempt has two or more, its statement restored exactly as the
verifier restores the final block's.

Phases (the work folder holds proof text; it stays outside Git):
  plan      (CPU) label-free counts: blocks per attempt, sketches, haves, sorries
  compile   (Lean) compile each sketch under the verifier policy; one row per sketch
  analyse   (CPU) features s1-s3, within-theorem AUROCs against length and confidence,
            the frozen rule, the redundancy table
  self-test

"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time

import numpy as np

from leansignal.harness.lean import CPU_KILLED, LEAN, project_lean_path, run_lean, use_project
from leansignal.analysis.lemma_extract import normalise, parse_haves, theorem_header_end
from leansignal.analysis.lemma_bank import BANKS, SPLIT, lemma_text
from leansignal.harness.rollouts import (HEADER, axioms_ok, read_jsonl, remove_comments, return_theorem_to_prove,
                      return_theorem_to_replace, with_heartbeats)

GOEDEL = ['goedel-minif2f', 'goedel-proofnet', 'goedel-leanworkbook']
ORDER = GOEDEL + ['deepseek-minif2f']
WORK = Path(os.environ.get('S165_WORK', 'work/s165/work'))
LS144 = Path('work/ls144/work')   # 144's work files, read-only
HEARTBEATS = 400000      # the verifier policy (016)
CPU_LIMIT = 300          # CPU seconds per compile (016 backstop)
SILENCE = 300            # seconds without new output: killed, retried once alone (144 watchdog)
WALL_LIMIT = 3600
BLOCK_PATTERNS = (r'```lean4\n(.*?)\n```', r'```lean4\n(.*?)```', r'```lean\n(.*?)```')  # rollouts.extract_code
ERROR_RE = re.compile(r'Candidate\.lean:(\d+):(\d+): error')
SORRY_RE = re.compile(r'(?<![\w.])sorry(?![\w])')


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def write_line(path, row):
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o640)
    try:
        os.write(fd, (json.dumps(row, ensure_ascii=False) + '\n').encode())
    finally:
        os.close(fd)


def read_rows(path):
    out = []
    if Path(path).exists():
        for line in open(path):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def code_blocks(output):
    """All Lean code blocks of an output, under the first pattern of rollouts.extract_code that matches."""
    for pattern in BLOCK_PATTERNS:
        matches = re.findall(pattern, output, re.DOTALL)
        if matches:
            return matches
    return []


def restore(lean4_code, block):
    """rollouts.full_code applied to one given block: (code, None) or (None, reason)."""
    proof = HEADER + block
    if 'apply?' in proof or 'exact?' in proof:
        return None, 'search_tactic'
    statement = remove_comments(lean4_code.split(':= by')[0] + ':= by sorry')
    span = return_theorem_to_prove(statement)
    proof = remove_comments(proof)
    target = return_theorem_to_replace(proof)
    if span is None or target is None:
        return None, 'no_theorem'
    return statement[:span[1]].replace('sorry', '') + proof[target[1]:], None


def have_norms(code):
    """Normalised statements (144's normaliser) of the typed line-start haves of a restored code."""
    haves, _ = parse_haves(code[theorem_header_end(code):])
    return [normalise(lemma_text(h)) for h in haves if h['statement'] is not None]


def theorems_of(bank):
    run = Path(BANKS[bank]['run'])
    return {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}


def sketches(bank):
    """One row per generated sample of the development part: block structure and the sketch, label-free."""
    run = Path(BANKS[bank]['run'])
    theorems = theorems_of(bank)
    for gen_path in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        name = gen_path.stem
        if theorems[name]['split'] != SPLIT:
            raise SystemExit('refusing a non-development theorem: ' + name)
        stmt = theorems[name]['lean4_code']
        for g in read_jsonl(gen_path):
            blocks = code_blocks(g['text'])
            row = dict(bank=bank, theorem=name, decl=theorems[name].get('theorem', name), sample=g['sample'],
                       finish=g['finish_reason'], output_tokens=g['output_tokens'], blocks=len(blocks))
            if g['finish_reason'] == 'stop' and blocks:
                final, why = restore(stmt, blocks[-1])
                row['final_reason'] = why
                row['final_norms'] = have_norms(final) if final else []
            if len(blocks) >= 2:
                code, why = restore(stmt, blocks[0])
                row['sketch_reason'] = why
                row['sketch_same_as_final'] = blocks[0].strip() == blocks[-1].strip()
                if code is not None:
                    row['sketch_code'] = code
                    row['sketch_sha256'] = sha(code)
                    row['sketch_sorries'] = len(SORRY_RE.findall(remove_comments(code)))
                    row['sketch_norms'] = have_norms(code)
            yield row


def plan(args):
    WORK.mkdir(parents=True, exist_ok=True)
    for bank in args.bank:
        rows = list(sketches(bank))
        with open(WORK / ('sketches-%s.jsonl' % bank), 'w') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
        stop = [r for r in rows if r['finish'] == 'stop']
        sk = [r for r in stop if r['blocks'] >= 2]
        code = [r for r in sk if 'sketch_code' in r]
        c = collections.Counter(r['blocks'] for r in stop)
        print(bank, json.dumps(dict(
            samples=len(rows), stop=len(stop), blocks_hist={k: c[k] for k in sorted(c)},
            stop_with_sketch=len(sk), sketch_restored=len(code),
            sketch_reasons=dict(collections.Counter(r['sketch_reason'] for r in sk if r['sketch_reason'])),
            truncated_with_2plus_blocks=sum(1 for r in rows if r['finish'] != 'stop' and r['blocks'] >= 2),
            sketch_same_as_final=sum(r['sketch_same_as_final'] for r in sk),
            sketch_without_sorry=sum(1 for r in code if r['sketch_sorries'] == 0),
            sketch_with_haves=sum(1 for r in code if r['sketch_norms']),
            median_sketch_haves=float(np.median([len(r['sketch_norms']) for r in code])) if code else None,
            distinct_sketch_codes=len({r['sketch_sha256'] for r in code}),
            final_unrestored=sum(1 for r in stop if r['blocks'] and r.get('final_reason')))), flush=True)


def compile_code(code, name):
    """Compile one Candidate.lean under the verifier policy (016). A compile silent for SILENCE seconds
    is killed and retried once alone; a second silence is a failure (kind 'silence')."""
    code = with_heartbeats(code, HEARTBEATS)
    res = _compile(code, name)
    if res['kind'] == 'silence':
        again = _compile(code, name)
        again.update(retried=True, first_wall=res['wall'], first_cpu=res['cpu'])
        return again
    return res


def _compile(code, name):
    with tempfile.TemporaryDirectory(prefix='ls-sketch-') as tmp:
        path = Path(tmp) / 'Candidate.lean'
        path.write_text(code + '\n\n#print axioms ' + name + '\n')
        run = run_lean(path, project_lean_path(), silence=SILENCE, wall=WALL_LIMIT, cpu_limit=CPU_LIMIT, lean=LEAN)
    rc, out = 'silence' if run.killed else run.returncode, run.stdout
    res = dict(wall=run.wall_seconds, cpu=run.cpu_seconds)
    if rc == 'silence':
        res.update(kind='silence', rc=None)
    elif rc in CPU_KILLED:
        res.update(kind='cpu_limit', rc=rc)
    else:
        errs = len(ERROR_RE.findall(out))
        res.update(kind='elaborates' if rc == 0 and errs == 0 else 'lean_error', rc=rc, errors=errs,
                   complete=rc == 0 and errs == 0 and axioms_ok(out, name),
                   heartbeat_limit='maximum number of heartbeats' in out)
    res['elaborates'] = res['kind'] == 'elaborates'
    return res


def _run(job):
    bank, key, code, name = job
    return dict(bank=bank, sketch_sha256=key, **compile_code(code, name))


def compile_sketches(args):
    from concurrent.futures import ProcessPoolExecutor
    for bank in args.bank:
        out_path = WORK / ('compile-%s.jsonl' % bank)
        done = {r['sketch_sha256'] for r in read_rows(out_path)}
        jobs, seen = [], set()
        for r in read_rows(WORK / ('sketches-%s.jsonl' % bank)):
            k = r.get('sketch_sha256')
            if k and k not in seen and k not in done:
                seen.add(k)
                jobs.append((bank, k, r['sketch_code'], r['decl']))
        t0 = time.monotonic()
        print('%s: %d sketches to compile (%d done)' % (bank, len(jobs), len(done)), flush=True)
        with ProcessPoolExecutor(args.workers) as pool:
            for i, row in enumerate(pool.map(_run, jobs, chunksize=1), 1):
                write_line(out_path, row)
                if i % 100 == 0 or i == len(jobs):
                    print('%s %d/%d  %.0fs' % (bank, i, len(jobs), time.monotonic() - t0), flush=True)


def verdicts(bank):
    """(theorem, sample) -> passed, the bank's own verifier rows (016 policy; last row wins)."""
    run = Path(BANKS[bank]['run'])
    out = {}
    for p in (run / 'verify' / SPLIT).glob('*.jsonl'):
        for r in read_jsonl(p):
            out[(p.stem, int(r['sample']))] = bool(r.get('passed'))
    return out


def attempt_confidence(bank, theorem, sample):
    """DeepConf lowest-group confidence over the whole trace (025's primary, all output tokens)."""
    from leansignal.analysis.internal_signals import confidence_features
    npz = Path(BANKS[bank]['features']) / ('%s.%d.npz' % (theorem, sample))
    if not npz.exists():
        return float('nan')
    z = np.load(npz)
    n = len(z['top20_mean_logprob'])
    return confidence_features(z, n)['deepconf_lowest_group'] if n else float('nan')


def lemma_labels_144():
    """(bank, theorem, norm) -> 144 label (proved / refuted / unknown); read-only."""
    out = {}
    for line in open(LS144 / 'lemma-rows.jsonl'):
        r = json.loads(line)
        out[(r['bank'], r['theorem'], r['norm'])] = r['label']
    return out


def share(xs, pred):
    return float(np.mean([pred(x) for x in xs])) if xs else float('nan')


def feature_rows(bank, labels144):
    """Per attempt in the population (finish stop, two or more blocks): features and the outcome."""
    comp = {r['sketch_sha256']: r for r in read_rows(WORK / ('compile-%s.jsonl' % bank))}
    ver = verdicts(bank)
    rows = []
    for r in read_rows(WORK / ('sketches-%s.jsonl' % bank)):
        if r['finish'] != 'stop' or r['blocks'] < 2:
            continue
        k = r.get('sketch_sha256')
        c = comp.get(k) if k else None
        if k and c is None:
            raise SystemExit('sketch not compiled: %s %s %d' % (bank, r['theorem'], r['sample']))
        sk, fin = r.get('sketch_norms') or [], set(r.get('final_norms') or [])
        lab = [labels144.get((bank, r['theorem'], n)) for n in sk]
        rows.append(dict(
            bank=bank, theorem=r['theorem'], sample=r['sample'], restored=k is not None,
            compile_kind=c['kind'] if c else r['sketch_reason'],
            s1=float(c['elaborates']) if c else 0.0,
            sketch_complete=bool(c and c.get('complete')),
            sketch_haves=len(sk),
            s2=share(sk, lambda n: n in fin) if r.get('final_reason') is None else float('nan'),
            s3_proved=share(lab, lambda x: x == 'proved'),
            s3_refuted=share(lab, lambda x: x == 'refuted'),
            s3_labelled=share(lab, lambda x: x in ('proved', 'refuted')),
            neg_length=-float(r['output_tokens']),
            confidence=attempt_confidence(bank, r['theorem'], r['sample']),
            passed=ver.get((r['theorem'], r['sample']), False)))
    return rows


FEATURES = ['s1', 's2', 's3_proved', 's3_refuted', 's3_labelled']
BASELINES = ['neg_length', 'confidence']
KEEP_AUROC, KEEP_LOW = 0.60, 0.55


def block(rows):
    from leansignal.analysis.internal_signals import paired_within_diff, within_stats
    y = np.array([r['passed'] for r in rows])
    g = ['%s/%s' % (r['bank'], r['theorem']) for r in rows]
    col = {f: np.array([r[f] for r in rows], float) for f in FEATURES + BASELINES}
    out = dict(attempts=len(rows), passed=int(y.sum()))
    for f in FEATURES + BASELINES:
        out[f] = within_stats(col[f], y, g)
    for f in ('s1', 's2'):
        for b in BASELINES:
            out['%s_minus_%s' % (f, b)] = paired_within_diff(col[f], col[b], y, g)
    return out


def decide(goedel):
    kept = []
    for f in ('s1', 's2'):
        st = goedel[f]
        ok = (st.get('within') is not None and st['within'] >= KEEP_AUROC and st['low95'] > KEEP_LOW
              and all(goedel['%s_minus_%s' % (f, b)] is not None and goedel['%s_minus_%s' % (f, b)]['diff'] > 0
                      for b in BASELINES))
        if ok:
            kept.append(f)
    return dict(kept=kept, verdict='SIGNAL KEPT (%s)' % ', '.join(kept) if kept else 'SEVENTH CEILING')


def jaccard_table(bank, ver):
    """Mean pairwise Jaccard of typed-have sets (exact normalised text) among failed attempts of a theorem,
    final blocks and sketches, by stratum (never solved / mixed); pairs with both sets empty are skipped."""
    att = collections.defaultdict(list)
    for r in read_rows(WORK / ('sketches-%s.jsonl' % bank)):
        att[r['theorem']].append(r)
    out = {}
    for part in ('final_norms', 'sketch_norms'):
        per = collections.defaultdict(list)
        for t, rs in att.items():
            p = [ver.get((t, r['sample']), False) for r in rs]
            stratum = 'never' if not any(p) else 'always' if all(p) else 'mixed'
            sets = [set(r.get(part) or []) for r, ok in zip(rs, p) if not ok and r['finish'] == 'stop']
            js = [len(a & b) / len(a | b) for i, a in enumerate(sets) for b in sets[i + 1:] if a | b]
            if js:
                per[stratum].append(float(np.mean(js)))
        out[part] = {s: dict(theorems=len(v), mean=float(np.mean(v))) for s, v in per.items() if s != 'always'}
    return out


def analyse(args):
    labels144 = lemma_labels_144()
    rows = {b: feature_rows(b, labels144) for b in ORDER}
    feat_path = Path(args.features)
    import gzip
    with gzip.open(feat_path, 'wt') as f:
        for b in ORDER:
            for r in rows[b]:
                f.write(json.dumps({k: (None if isinstance(v, float) and np.isnan(v) else v)
                                    for k, v in r.items()}) + '\n')
    rep = dict(per_bank={b: block(rows[b]) for b in ORDER})
    goedel = [r for b in GOEDEL for r in rows[b]]
    rep['goedel_pooled'] = block(goedel)
    rep['decision'] = decide(rep['goedel_pooled'])
    sens = [r for r in goedel if r['restored']]
    rep['goedel_pooled_restored_only'] = block(sens)
    rep['population'] = {b: dict(
        attempts=len(rows[b]), restored=sum(r['restored'] for r in rows[b]),
        compile_kinds=dict(collections.Counter(r['compile_kind'] for r in rows[b])),
        elaborates=int(sum(r['s1'] for r in rows[b])),
        sketch_complete=sum(r['sketch_complete'] for r in rows[b]),
        s2_defined=int(sum(not np.isnan(r['s2']) for r in rows[b])),
        s3_defined=int(sum(not np.isnan(r['s3_proved']) for r in rows[b])),
        confidence_missing=int(sum(np.isnan(r['confidence']) for r in rows[b]))) for b in ORDER}
    rep['redundancy'] = {b: jaccard_table(b, verdicts(b)) for b in ORDER}
    comp = [r for b in ORDER for r in read_rows(WORK / ('compile-%s.jsonl' % b))]
    rep['lean'] = dict(compiles=len(comp), cpu_seconds=sum(r['cpu'] for r in comp),
                       wall_seconds=sum(r['wall'] for r in comp) + sum(r.get('first_wall', 0) for r in comp),
                       retried=sum(1 for r in comp if r.get('retried')))
    Path(args.out).write_text(json.dumps(rep, indent=1) + '\n')
    print(json.dumps(dict(decision=rep['decision'], goedel={f: rep['goedel_pooled'][f].get('within')
                                                             for f in FEATURES + BASELINES}), indent=1))


TOY = ('import Mathlib\nimport Aesop\n\nset_option maxHeartbeats 0\n\nopen BigOperators Real Nat Topology Rat\n\n'
       'theorem toy (x : ℝ) (h₀ : x + 1 = 3) : x = 2 := by sorry')


def self_test(args):
    out = ('Plan.\n```lean4\ntheorem toy (x : ℝ) (h₀ : x + 1 = 3) : x = 2 := by\n  have h₁ : x = 3 - 1 := by sorry\n'
           '  sorry\n```\nNow the proof.\n```lean4\ntheorem toy (x : ℝ) (h₀ : x + 1 = 3) : x = 2 := by\n'
           '  have h₁ : x = 3 - 1 := by linarith\n  have h₂ : (3:ℝ) - 1 = 2 := by norm_num\n  linarith\n```\n')
    b = code_blocks(out)
    assert len(b) == 2
    sk, why = restore(TOY, b[0])
    fin, _ = restore(TOY, b[1])
    assert why is None and 'have h₁' in sk and len(SORRY_RE.findall(sk)) == 2, sk
    assert have_norms(sk) == have_norms(fin)[:1] and len(have_norms(fin)) == 2
    assert restore(TOY, 'lemma foo : 1 = 1 := rfl')[1] == 'no_theorem'
    assert share([], bool) != share([], bool)
    if args.project:
        bad = sk.replace('linarith', 'x').replace('3 - 1 := by sorry', '3 - 1 := by exact foo_bar')
        res = [compile_code(c, 'toy') for c in (sk, fin, bad)]
        for r in res:
            print(r)
        assert res[0]['elaborates'] and not res[0]['complete']
        assert res[1]['elaborates'] and res[1]['complete']
        assert not res[2]['elaborates'] and res[2]['errors'] >= 1
    print('sketch_signal self-test passed')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('plan')
    p.add_argument('--bank', nargs='+', default=ORDER)
    p = sub.add_parser('compile')
    p.add_argument('--bank', nargs='+', default=ORDER)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--project', required=True, help='Lake project with Mathlib built (the verifier cache)')
    p = sub.add_parser('analyse')
    p.add_argument('--out', default='experiments/165-sketch-signal/analysis.json')
    p.add_argument('--features', default='experiments/165-sketch-signal/sketch_features.jsonl.gz')
    p = sub.add_parser('self-test')
    p.add_argument('--project', help='also compile three toy sketches in this Lake project')
    args = ap.parse_args()
    if getattr(args, 'project', None):
        use_project(args.project)
    dict(plan=plan, compile=compile_sketches, analyse=analyse)[args.cmd](args) if args.cmd != 'self-test' \
        else self_test(args)


if __name__ == '__main__':
    main()
