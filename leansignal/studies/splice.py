#!/usr/bin/env python3
"""Zero-generation splicing of kernel-checked `have` proofs between saved whole-proof attempts.

No model runs. For a failed attempt whose every Lean error lies inside the proof of a typed
`have`, the proof of such a `have` is replaced by
  F  a portfolio tactic that closed the same lifted lemma in the lemma-labelling run, or
  X  another attempt's proof of the same normalised statement that compiled in place, or
     in the lifted context (the lemma-labelling run's `situ`/`own` checks), or
  own  the attempt's own proof, kept, when every error inside it is a heartbeat timeout
     (it may only have failed because an earlier proof used up the declaration's budget),
and the whole theorem is compiled again under the verifier policy.

Phases (work folder holds proof text; it stays outside Git):
  plan     (CPU) error sites, targets and candidates per failed attempt; stage-1 test list; counts
  stage0   (Lean) re-verify failed attempts whose saved verifier messages were truncated
  stage1   (Lean) each (attempt, target, candidate) in place, every other target `sorry`, a marker
           after the target proving it was reached; passes if reached and no error in its span
  final    (Lean) whole-theorem checks of the compositions every arm and attempt subset needs
  analyse  (CPU) splice@k against pass@k and pass@2k, the frozen rule, reported counts
  self-test
"""
import argparse
import collections
import hashlib
import json
import os
from pathlib import Path
import random
import re
import tempfile
import time

from leansignal.harness.lean import CPU_KILLED, LEAN, project_lean_path, run_lean, use_project
from leansignal.analysis.lemma_extract import parse_haves, theorem_header_end
from leansignal.analysis.lemma_bank import BANKS, PORTFOLIO, SPLIT, attempts, key_of, load_instances, results
from leansignal.harness.rollouts import axioms_ok, read_jsonl, with_heartbeats

GOEDEL = ['goedel-minif2f', 'goedel-proofnet', 'goedel-leanworkbook']
ORDER = ['goedel-minif2f', 'goedel-proofnet', 'goedel-leanworkbook', 'deepseek-minif2f']
ARMS = {'F': ('F',), 'X': ('X',), 'FX': ('F', 'X')}
HEARTBEATS = 400000      # the verifier policy (016)
CPU_LIMIT = 300          # CPU seconds per compile (016 backstop)
SILENCE = 300            # seconds without new output: killed, retried once alone (144 watchdog)
WALL_LIMIT = 3600
MSG_CAP = 4000           # the bank verifier saved the last 4,000 characters of Lean's output
X_PER_TARGET = 15
TESTS_PER_ATTEMPT = 60
TESTS_PER_THEOREM = 600
SUBSETS = 200
MARK = 'LSREACH'
ERROR_RE = re.compile(r'Candidate\.lean:(\d+):(\d+): error: ?([^\n]*)')
HB_RE = re.compile(r'maximum number of heartbeats')


def sha(s):
    return hashlib.sha256(s.encode()).hexdigest()


def truthy(x):
    return x is True or x == 'True' or x == 'true'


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


def bank_data(bank):
    """Samples per theorem, verifier rows, code and theorem names of attempts with code."""
    run = Path(BANKS[bank]['run'])
    samples = collections.defaultdict(list)
    for p in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        for g in read_jsonl(p):
            samples[p.stem].append(g['sample'])
    ver = {}
    for p in (run / 'verify' / SPLIT).glob('*.jsonl'):
        for r in read_jsonl(p):
            ver[(p.stem, int(r['sample']))] = r
    codes, names = {}, {}
    for n, thm, s, c in attempts(bank):
        codes[(n, s)] = c
        names[n] = thm
    return {t: sorted(v) for t, v in samples.items()}, ver, codes, names


def errors(msg):
    """[(line, col, is_heartbeat)] of Lean errors in a Candidate.lean output."""
    return [(int(a), int(b), bool(HB_RE.search(m))) for a, b, m in ERROR_RE.findall(msg or '')]


class Layout:
    """An attempt's code split at the theorem's `:= by`; haves of the body with absolute positions."""

    def __init__(self, code):
        self.code = code
        self.end = theorem_header_end(code)
        self.head, self.body = code[:self.end], code[self.end:]
        self.first = code.count('\n', 0, self.end) + 1
        self.col0 = self.end - (code.rfind('\n', 0, self.end) + 1)
        self.haves, self.lines = parse_haves(self.body)
        self.starts = [0]
        for x in self.lines[:-1]:
            self.starts.append(self.starts[-1] + len(x) + 1)
        for h in self.haves:
            if 'assign' in h:
                h['assign_col'] = h['assign'] - self.starts[h['assign_line']]
                h['stop'] = self.starts[h['last_line']] + len(self.lines[h['last_line']])

    def enclosing(self, line, col):
        """Indices of haves whose proof (from `:=`) contains code position (line, col), innermost first."""
        li = line - self.first
        c = col - (self.col0 if li == 0 else 0)
        out = [i for i, h in enumerate(self.haves) if 'last_line' in h and
               (h['assign_line'] < li <= h['last_line'] or (li == h['assign_line'] and c >= h['assign_col']))]
        return sorted(out, key=lambda i: -self.haves[i]['line'])

    def inside(self, i, j):
        """Have j's proof span lies inside have i's proof span (j nested in i)."""
        a, b = self.haves[i], self.haves[j]
        return i != j and a['assign'] <= b['assign'] and b['stop'] <= a['stop']

    def proof(self, i):
        """Donor form of have i's proof: kind, inline text, block lines with indentation relative to the have."""
        h = self.haves[i]
        block = self.lines[h['assign_line'] + 1:h['last_line'] + 1]
        rel = [(None if not x.strip() else len(x) - len(x.lstrip(' ')) - h['col'], x.strip()) for x in block]
        return dict(kind=h['kind'], inline=h['inline'], block=rel)

    def render(self, repl, mark=None):
        """Code with have proofs replaced: repl {have index: 'sorry' | 'own' | ('tac', t) | ('proof', donor)}.
        Returns (code, span) where span = (first code line, assign col, last code line) of `mark`'s new proof;
        a `trace` marker follows that have when mark is given. Replaced haves must not nest."""
        idx = [i for i in repl if repl[i] != 'own']
        for i in idx:
            for j in idx:
                if self.inside(i, j):
                    raise ValueError('nested replacements')
        body, span = self.body, None
        new_texts = {}
        for i in idx:
            h, r = self.haves[i], repl[i]
            pad = ' ' * (h['col'] + 2)
            if r == 'sorry':
                t = ':= by sorry'
            elif r[0] == 'tac':
                t = ':= by ' + r[1]
            else:
                d = r[1]
                t = ' '.join(x for x in (':=', 'by' if d['kind'] == 'by' else '', d['inline']) if x)
                for ind, x in d['block']:
                    t += '\n' + ('' if ind is None else ' ' * max(h['col'] + 1, h['col'] + ind) + x)
            new_texts[i] = t.rstrip()
        if mark is not None and mark not in new_texts:
            h = self.haves[mark]
            new_texts[mark] = self.body[h['assign']:h['stop']]
        for i in sorted(new_texts, key=lambda i: -self.haves[i]['assign']):
            h = self.haves[i]
            t = new_texts[i]
            if i == mark:
                t += '\n' + ' ' * h['col'] + 'trace "%s"' % MARK
            body = body[:h['assign']] + t + body[h['stop']:]
        code = self.head + body
        if mark is not None:
            h = self.haves[mark]
            pos = len(self.head) + sum(len(new_texts[j]) - (self.haves[j]['stop'] - self.haves[j]['assign'])
                                       for j in new_texts if self.haves[j]['assign'] < h['assign'] and j != mark) \
                + h['assign']
            line = code.count('\n', 0, pos) + 1
            col = pos - (code.rfind('\n', 0, pos) + 1)
            last = line + new_texts[mark].count('\n')
            span = (line, col, last)
        return code, span


def proved_sources(work, bank):
    """Per (theorem, norm): F tactics (portfolio order) and X donor instances (situ or own ok)."""
    inst = load_instances(work, bank)
    res = results(work, bank)
    ftac = collections.defaultdict(set)
    donors = collections.defaultdict(list)
    for r in inst:
        lines = res.get(key_of(bank, r), [])
        ok = any(x['check'] == 'situ' and x.get('result') == 'ok' for x in lines) or \
            any(x['check'] == 'own' and x.get('result') == 'ok' for x in lines)
        if ok:
            donors[(r['theorem'], r['norm'])].append(r)
        for x in lines:
            if x['check'] == 'pos' and x.get('result') == 'ok':
                ftac[(r['theorem'], r['norm'])].add(x['tactic'])
    ftac = {k: [t for t in PORTFOLIO if t in v] for k, v in ftac.items()}
    return inst, ftac, donors


def plan(args):
    work = Path(args.work)
    out_dir = work / args.bank
    out_dir.mkdir(parents=True, exist_ok=True)
    samples, ver, codes, names = bank_data(args.bank)
    inst, ftac, donors = proved_sources(args.lemma_work, args.bank)
    rows = collections.defaultdict(dict)
    for r in inst:
        rows[(r['theorem'], r['sample'])][r['have']] = r
    stage0 = {r['sample_key']: r for r in read_rows(out_dir / 'stage0.jsonl')}
    layouts = {}

    def lay(k):
        if k not in layouts:
            layouts[k] = Layout(codes[k])
        return layouts[k]

    c = collections.Counter()
    att_plan, tests, s0_todo = [], [], []
    per_theorem = collections.Counter()
    for t in sorted(samples):
        for s in samples[t]:
            v = ver.get((t, s), {})
            if truthy(v.get('passed')):
                continue
            c['failed'] += 1
            k = (t, s)
            if k not in codes or v.get('kind') != 'lean_error':
                c['not_lean_error:' + str(v.get('kind'))] += 1
                continue
            msg = v.get('messages') or ''
            sk = '%s/%d' % (t, s)
            if len(msg) >= MSG_CAP:
                if sk not in stage0:
                    s0_todo.append(dict(sample_key=sk, theorem=t, sample=s))
                    c['stage0_pending'] += 1
                    continue
                if stage0[sk]['passed'] is not False or stage0[sk]['kind'] != 'lean_error':
                    c['stage0_not_lean_error'] += 1
                    continue
                msg = stage0[sk]['messages']
                c['messages_from_stage0'] += 1
            errs = errors(msg)
            if not errs:
                c['no_error_site'] += 1
                continue
            L = lay(k)
            targets, outside, cascade = set(), False, 0
            site_targets = []
            for ln, col, hb in errs:
                enc = [i for i in L.enclosing(ln, col) if i in rows[k]]
                if not enc:
                    # a heartbeat timeout outside every typed have may be a cascade of an earlier proof
                    # using up the declaration's budget; it needs no target, the whole check decides
                    if hb:
                        cascade += 1
                        continue
                    outside = True
                    break
                site_targets.append(dict(line=ln, col=col, heartbeat=hb, enclosing=enc))
                targets |= set(enc)
            if outside or not site_targets:
                c['error_outside_typed_haves'] += 1
                continue
            c['with_outside_heartbeat_errors'] += cascade > 0
            cands = {}
            for i in targets:
                r = rows[k][i]
                cl = []
                in_sites = [st for st in site_targets if i in st['enclosing']]
                if in_sites and all(st['heartbeat'] for st in in_sites):
                    cl.append(dict(kind='own'))
                for tac in ftac.get((t, r['norm']), []):
                    cl.append(dict(kind='F', tactic=tac))
                seen, xs = {}, []
                ds = sorted((d for d in donors.get((t, r['norm']), []) if d['sample'] != s),
                            key=lambda d: (d['sample'], d['have']))
                first = {}
                for d in ds:
                    first.setdefault(d['sample'], d)
                for ds_, d in sorted(first.items()):
                    pf = lay((t, ds_)).proof(d['have'])
                    key = json.dumps(pf, ensure_ascii=False, sort_keys=True)
                    if key in seen:
                        xs[seen[key]]['donors'].append(ds_)
                        continue
                    seen[key] = len(xs)
                    xs.append(dict(kind='X', proof=pf, donors=[ds_], donor_have=d['have']))
                cl.extend(xs[:X_PER_TARGET])
                cands[i] = cl
            coverable = all(any(cands[i] for i in st['enclosing']) for st in site_targets)
            c['all_errors_in_typed_haves'] += 1
            c['coverable'] += coverable
            att_plan.append(dict(theorem=t, sample=s, sites=site_targets, cascade=cascade, coverable=coverable,
                                 targets=sorted(targets),
                                 candidates={str(i): cl for i, cl in cands.items()}))
            if not coverable:
                continue
            # frozen test order
            depth = {i: sum(L.inside(j, i) for j in targets) for i in targets}
            order = sorted(targets, key=lambda i: (-depth[i], L.haves[i]['line']))
            n = 0
            for ci in range(max(len(cands[i]) for i in order)):
                for i in order:
                    if ci >= len(cands[i]):
                        continue
                    if n >= TESTS_PER_ATTEMPT or per_theorem[t] >= TESTS_PER_THEOREM:
                        c['tests_capped'] += 1
                        continue
                    n += 1
                    per_theorem[t] += 1
                    tests.append(dict(theorem=t, sample=s, have=i, cand=ci))
    (out_dir / 'plan.json').write_text(json.dumps(dict(attempts=att_plan, tests=tests, stage0=s0_todo,
                                                        counts=dict(c)), ensure_ascii=False))
    c['stage1_tests'] = len(tests)
    kinds = collections.Counter()
    pa = {(a['theorem'], a['sample']): a for a in att_plan}
    for x in tests:
        kinds[pa[(x['theorem'], x['sample'])]['candidates'][str(x['have'])][x['cand']]['kind']] += 1
    print(args.bank, json.dumps(dict(c)), dict(kinds), flush=True)


def compile_code(code, name):
    """Compile one Candidate.lean under the verifier policy; full output kept. A compile silent for
    SILENCE seconds is killed and retried once alone; a second silence is a failure (kind 'silence')."""
    code = with_heartbeats(code, HEARTBEATS)
    res = _compile(code, name)
    if res['kind'] == 'silence':
        again = _compile(code, name)
        again.update(retried=True, first_wall=res['wall'], first_cpu=res['cpu'])
        return again
    return res


def _compile(code, name):
    with tempfile.TemporaryDirectory(prefix='ls-splice-') as tmp:
        path = Path(tmp) / 'Candidate.lean'
        path.write_text(code + '\n\n#print axioms ' + name + '\n')
        run = run_lean(path, project_lean_path(), silence=SILENCE, wall=WALL_LIMIT, cpu_limit=CPU_LIMIT, lean=LEAN)
    rc, out = 'silence' if run.killed else run.returncode, run.stdout
    res = dict(wall=run.wall_seconds, cpu=run.cpu_seconds)
    if rc == 'silence':
        res.update(kind='silence', passed=False, rc=None, messages=out)
    elif rc in CPU_KILLED:
        res.update(kind='cpu_limit', passed=False, rc=rc, messages=out)
    else:
        stdout_only = out
        ok = rc == 0 and axioms_ok(stdout_only, name)
        res.update(kind='verified' if ok else 'lean_error', passed=ok, rc=rc, messages=out)
    return res


def _run(job):
    kind, payload = job
    res = compile_code(payload['code'], payload['name'])
    row = dict(payload['meta'], code_sha256=sha(payload['code']), **res)
    if kind == 'stage1':
        line, col, last = payload['span']
        errs = errors(res['messages'])
        bad = [e for e in errs if (line < e[0] <= last) or (e[0] == line and e[1] >= col)]
        row['reached'] = MARK in res['messages']
        row['span_errors'] = len(bad)
        row['ok'] = row['reached'] and not bad and res['kind'] in ('verified', 'lean_error')
        row.pop('messages')
    elif kind == 'final':
        row['messages'] = res['messages'][-4000:]
    return kind, row


def run_jobs(jobs, out_path, workers):
    from concurrent.futures import ProcessPoolExecutor
    t0 = time.monotonic()
    with ProcessPoolExecutor(workers) as pool:
        for i, (kind, row) in enumerate(pool.map(_run, jobs, chunksize=1), 1):
            write_line(out_path, row)
            if i % 100 == 0 or i == len(jobs):
                print('%s %d/%d  %.0fs' % (out_path.name, i, len(jobs), time.monotonic() - t0), flush=True)


def stage0(args):
    use_project(args.project)
    out_dir = Path(args.work) / args.bank
    p = json.loads((out_dir / 'plan.json').read_text())
    _, _, codes, names = bank_data(args.bank)
    done = {r['sample_key'] for r in read_rows(out_dir / 'stage0.jsonl')}
    jobs = [('stage0', dict(code=codes[(x['theorem'], x['sample'])], name=names[x['theorem']],
                            meta=dict(sample_key=x['sample_key'])))
            for x in p['stage0'] if x['sample_key'] not in done]
    print('stage0 %s: %d compiles' % (args.bank, len(jobs)), flush=True)
    run_jobs(jobs, out_dir / 'stage0.jsonl', args.workers)


def candidate_repl(c):
    if c['kind'] == 'own':
        return 'own'
    if c['kind'] == 'F':
        return ('tac', c['tactic'])
    return ('proof', c['proof'])


def stage1_job(a, x, L, name):
    """Target x['have'] gets candidate x['cand']; other targets not enclosing or inside it get `sorry`."""
    i = x['have']
    targets = a['targets']
    others = [j for j in targets if j != i and not L.inside(j, i) and not L.inside(i, j)]
    maximal = [j for j in others if not any(L.inside(k, j) for k in others)]
    repl = {j: 'sorry' for j in maximal}
    repl[i] = candidate_repl(a['candidates'][str(i)][x['cand']])
    code, span = L.render(repl, mark=i)
    return ('stage1', dict(code=code, name=name, span=span,
                           meta=dict(theorem=x['theorem'], sample=x['sample'], have=i, cand=x['cand'])))


def stage1(args):
    use_project(args.project)
    out_dir = Path(args.work) / args.bank
    p = json.loads((out_dir / 'plan.json').read_text())
    _, _, codes, names = bank_data(args.bank)
    pa = {(a['theorem'], a['sample']): a for a in p['attempts']}
    done = {(r['theorem'], r['sample'], r['have'], r['cand']) for r in read_rows(out_dir / 'stage1.jsonl')}
    jobs, layouts = [], {}
    for x in p['tests']:
        if (x['theorem'], x['sample'], x['have'], x['cand']) in done:
            continue
        k = (x['theorem'], x['sample'])
        if k not in layouts:
            layouts[k] = Layout(codes[k])
        try:
            jobs.append(stage1_job(pa[k], x, layouts[k], names[x['theorem']]))
        except ValueError as e:
            write_line(out_dir / 'stage1.jsonl', dict(theorem=x['theorem'], sample=x['sample'], have=x['have'],
                                                      cand=x['cand'], kind='render_error', ok=False,
                                                      error=str(e), cpu=0.0, wall=0.0))
    if args.limit:
        jobs = jobs[:args.limit]
    print('stage1 %s: %d compiles' % (args.bank, len(jobs)), flush=True)
    run_jobs(jobs, out_dir / 'stage1.jsonl', args.workers)


def verified_candidates(out_dir):
    ok = collections.defaultdict(set)
    for r in read_rows(out_dir / 'stage1.jsonl'):
        if r['ok']:
            ok[(r['theorem'], r['sample'], r['have'])].add(r['cand'])
    return ok


def compose(a, L, arm, allowed, ok):
    """Frozen choice for attempt a under arm and allowed donor samples: per error site, the innermost
    enclosing target with a verified candidate the arm allows (order: own, F, X by first donor);
    replacements nested in another chosen one are dropped. None if a site is uncovered or nothing changes."""
    kinds = set(ARMS[arm]) | {'own'}
    choice = {}
    for st in a['sites']:
        hit = None
        for i in st['enclosing']:
            cl = a['candidates'].get(str(i), [])
            for ci in sorted(ok.get((a['theorem'], a['sample'], i), ())):
                c = cl[ci]
                if c['kind'] not in kinds:
                    continue
                if c['kind'] == 'X' and not (set(c['donors']) & allowed):
                    continue
                hit = (i, ci)
                break
            if hit:
                break
        if hit is None:
            return None
        choice.setdefault(hit[0], hit[1])
    keep = {i: ci for i, ci in choice.items() if not any(L.inside(j, i) for j in choice)}
    if all(a['candidates'][str(i)][ci]['kind'] == 'own' for i, ci in keep.items()):
        return None
    return tuple(sorted(keep.items()))


def subsets(bank, theorem, samples, k, n=SUBSETS):
    rng = random.Random(sha('s160-subsets/%s/%s' % (bank, theorem)))
    return [frozenset(rng.sample(samples, k)) for _ in range(n)]


def needed(args, bank):
    """Every (attempt, composition) the analysis needs: all arms, all attempts, and every subset."""
    out_dir = Path(args.work) / bank
    p = json.loads((out_dir / 'plan.json').read_text())
    samples, ver, codes, names = bank_data(bank)
    ok = verified_candidates(out_dir)
    k = len(next(iter(samples.values()))) // 2
    need = {}
    by_thm = collections.defaultdict(list)
    for a in p['attempts']:
        if a['coverable']:
            by_thm[a['theorem']].append(a)
    layouts = {}
    for t, atts in by_thm.items():
        sets = [frozenset(samples[t])] + subsets(bank, t, samples[t], k)
        for a in atts:
            key = (t, a['sample'])
            if key not in layouts:
                layouts[key] = Layout(codes[key])
            for arm in ARMS:
                for S in sets:
                    if a['sample'] not in S:
                        continue
                    comp = compose(a, layouts[key], arm, S - {a['sample']}, ok)
                    if comp is not None:
                        need[(t, a['sample'], comp)] = a
    return need, layouts, names


def final(args):
    use_project(args.project)
    out_dir = Path(args.work) / args.bank
    need, layouts, names = needed(args, args.bank)
    done = {(r['theorem'], r['sample'], json.dumps(r['composition'])) for r in read_rows(out_dir / 'final.jsonl')}
    jobs = []
    for (t, s, comp), a in sorted(need.items(), key=lambda kv: (kv[0][0], kv[0][1], json.dumps(kv[0][2]))):
        if (t, s, json.dumps([list(x) for x in comp])) in done:
            continue
        L = layouts[(t, s)]
        repl = {i: candidate_repl(a['candidates'][str(i)][ci]) for i, ci in comp}
        code, _ = L.render(repl)
        jobs.append(('final', dict(code=code, name=names[t],
                                   meta=dict(theorem=t, sample=s, composition=[list(x) for x in comp]))))
    print('final %s: %d compiles' % (args.bank, len(jobs)), flush=True)
    run_jobs(jobs, out_dir / 'final.jsonl', args.workers)


def bank_outcomes(args, bank):
    """Per theorem: pass@all, splice@all per arm, and per subset pass@k and splice@k per arm."""
    out_dir = Path(args.work) / bank
    p = json.loads((out_dir / 'plan.json').read_text())
    samples, ver, codes, names = bank_data(bank)
    ok = verified_candidates(out_dir)
    fin = {(r['theorem'], r['sample'], json.dumps(r['composition'])): r for r in read_rows(out_dir / 'final.jsonl')}
    k = len(next(iter(samples.values()))) // 2
    passed = {t: {s for s in ss if truthy(ver.get((t, s), {}).get('passed'))} for t, ss in samples.items()}
    by_thm = collections.defaultdict(list)
    for a in p['attempts']:
        if a['coverable']:
            by_thm[a['theorem']].append(a)
    layouts, missing = {}, 0
    used = collections.Counter()

    def spliced(t, S, arm, record=False):
        nonlocal missing
        for a in by_thm.get(t, []):
            if a['sample'] not in S:
                continue
            key = (t, a['sample'])
            if key not in layouts:
                layouts[key] = Layout(codes[key])
            comp = compose(a, layouts[key], arm, S - {a['sample']}, ok)
            if comp is None:
                continue
            r = fin.get((t, a['sample'], json.dumps([list(x) for x in comp])))
            if r is None:
                missing += 1
                continue
            if r['passed']:
                if record:
                    for i, ci in comp:
                        c = a['candidates'][str(i)][ci]
                        used[(arm, c['kind'] + (':' + c['tactic'] if c['kind'] == 'F' else ''))] += 1
                return True
        return False
    out = {}
    for t in sorted(samples):
        full = frozenset(samples[t])
        row = dict(pass_all=bool(passed[t]))
        for arm in ARMS:
            row['splice_all_' + arm] = row['pass_all'] or spliced(t, full, arm, record=not passed[t])
        subs = subsets(bank, t, samples[t], k)
        row['pass_k'] = sum(bool(passed[t] & S) for S in subs) / len(subs)
        for arm in ARMS:
            row['splice_k_' + arm] = sum(bool(passed[t] & S) or spliced(t, S, arm) for S in subs) / len(subs)
        out[t] = row
    return out, missing, used


def residual_holes(args, bank, never, solved_fx):
    """Never-solved theorems not solved by FX: the fewest error sites without a verified candidate
    over attempts whose errors all lie inside typed haves (1, 2, 3+), and theorems with no such attempt."""
    out_dir = Path(args.work) / bank
    p = json.loads((out_dir / 'plan.json').read_text())
    ok = verified_candidates(out_dir)
    best = {}
    for a in p['attempts']:
        t = a['theorem']
        if t not in never or t in solved_fx:
            continue
        holes = set()
        for st in a['sites']:
            if not any(ok.get((t, a['sample'], i)) for i in st['enclosing']):
                holes.add(st['enclosing'][0])
        best[t] = min(best.get(t, 99), len(holes))
    return best


def bootstrap_diff(vals, reps=2000, seed=0):
    import numpy as np
    v = np.asarray(vals, dtype=float)
    rng = np.random.default_rng(seed)
    bs = [v[rng.integers(0, len(v), len(v))].sum() for _ in range(reps)]
    return float(v.sum()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def analyse(args):
    res, report = {}, {}
    for bank in ORDER:
        if not (Path(args.work) / bank / 'plan.json').exists():
            continue
        out, missing, used = bank_outcomes(args, bank)
        res[bank] = out
        never = [t for t, r in out.items() if not r['pass_all']]
        solved = {arm: sorted(t for t in never if out[t]['splice_all_' + arm]) for arm in ARMS}
        holes = residual_holes(args, bank, set(never), set(solved['FX']))
        hist = collections.Counter(min(h, 3) for h in holes.values())
        s1 = read_rows(Path(args.work) / bank / 'stage1.jsonl')
        fn = read_rows(Path(args.work) / bank / 'final.jsonl')
        s0 = read_rows(Path(args.work) / bank / 'stage0.jsonl')
        report[bank] = dict(
            theorems=len(out), pass_all=sum(r['pass_all'] for r in out.values()), never_solved=len(never),
            solved_never={arm: len(v) for arm, v in solved.items()},
            mean_pass_k=sum(r['pass_k'] for r in out.values()),
            mean_splice_k={arm: sum(r['splice_k_' + arm] for r in out.values()) for arm in ARMS},
            splice_k_minus_pass_all=bootstrap_diff([r['splice_k_FX'] - r['pass_all'] for r in out.values()]),
            splice_k_minus_pass_k=bootstrap_diff([r['splice_k_FX'] - r['pass_k'] for r in out.values()]),
            missing_final_checks=missing,
            residual_holes={str(k): v for k, v in sorted(hist.items())},
            never_without_attempt_in_haves=len(never) - len(holes) - len(solved['FX']),
            sources_in_passing={'%s %s' % k: v for k, v in sorted(used.items())},
            lean_seconds=dict(
                stage0_cpu=sum(r['cpu'] for r in s0), stage0_wall=sum(r['wall'] for r in s0),
                stage1_cpu_by_kind=_by_kind(args, bank, s1), stage1_wall=sum(r['wall'] for r in s1),
                final_cpu=sum(r['cpu'] for r in fn), final_wall=sum(r['wall'] for r in fn),
                stage1_n=len(s1), final_n=len(fn), final_passed=sum(r['passed'] for r in fn),
                bank_verify_cpu=_bank_verify_cpu(bank)),
            solved_lists=solved)
    rule = None
    if all(b in report for b in GOEDEL + ['deepseek-minif2f']):
        g = report
        fx = sum(g[b]['solved_never']['FX'] for b in GOEDEL)
        f = sum(len(set(g[b]['solved_lists']['FX']) - set(g[b]['solved_lists']['F'])) for b in GOEDEL)
        pooled = [res[b][t]['splice_k_FX'] - res[b][t]['pass_all'] for b in ('goedel-minif2f', 'goedel-proofnet')
                  for t in res[b]]
        diff = bootstrap_diff(pooled)
        ds = g['deepseek-minif2f']['splice_k_minus_pass_all'][0]
        never = sum(g[b]['never_solved'] for b in GOEDEL)
        a_ok, b_ok, c_ok = fx >= 24, f >= 10, diff[0] >= 0 and ds >= 0
        kill = fx < 10 or f < 5 or diff[0] < 0
        rule = dict(never_solved=never, fx_solves=fx, x_adds_over_f=f, splice_k_minus_pass_all_pooled=diff,
                    deepseek_splice_k_minus_pass_all=ds, a=a_ok, b=b_ok, c=c_ok,
                    verdict='GO' if a_ok and b_ok and c_ok else 'KILL' if kill else 'DESCRIPTIVE')
    for b in report:
        report[b].pop('solved_lists')
    Path(args.out).write_text(json.dumps(dict(banks=report, rule=rule), indent=1, ensure_ascii=False))
    print(json.dumps(dict(rule=rule), indent=1))


def _by_kind(args, bank, s1):
    p = json.loads((Path(args.work) / bank / 'plan.json').read_text())
    pa = {(a['theorem'], a['sample']): a for a in p['attempts']}
    out = collections.Counter()
    for r in s1:
        out[pa[(r['theorem'], r['sample'])]['candidates'][str(r['have'])][r['cand']]['kind']] += r['cpu']
    return dict(out)


def _bank_verify_cpu(bank):
    _, ver, _, _ = bank_data(bank)
    return sum(v.get('cpu_seconds') or 0 for v in ver.values())


def self_test():
    code = ('import Mathlib\nset_option maxHeartbeats 0\ntheorem t (x : ℝ) (h₀ : x = 2) : x + 1 = 3 := by\n'
            '  have h₁ : x + 1 = 3 := by\n    have h₂ : x = 2 := by\n      nlinarith\n    linarith\n'
            '  · have h₃ : x > 0 := by linarith\n    exact h₁\n')
    L = Layout(code)
    assert [h['name'] for h in L.haves] == ['h₁', 'h₂', 'h₃']
    assert L.inside(0, 1) and not L.inside(1, 0) and not L.inside(0, 2)
    assert L.enclosing(6, 6) == [1, 0], L.enclosing(6, 6)
    assert L.enclosing(4, 30) == [0] and L.enclosing(4, 4) == []
    donor = Layout('theorem t (x : ℝ) (h₀ : x = 2) : x + 1 = 3 := by\n  have h₂ : x = 2 := by\n    rw [h₀]\n  linarith')
    pf = donor.proof(0)
    assert pf == dict(kind='by', inline='', block=[(2, 'rw [h₀]')]), pf
    new, span = L.render({1: ('proof', pf)}, mark=1)
    assert '    have h₂ : x = 2 := by\n      rw [h₀]\n    trace "LSREACH"\n    linarith' in new, new
    assert span == (5, 20, 6), span
    new, span = L.render({0: 'sorry', 2: ('tac', 'positivity')}, mark=2)
    assert 'have h₁ : x + 1 = 3 := by sorry\n  · have h₃ : x > 0 := by positivity\n    trace' in new, new
    assert span == (5, 20, 5), span
    try:
        L.render({0: 'sorry', 1: 'sorry'})
        raise AssertionError('nested replacement accepted')
    except ValueError:
        pass
    a = dict(theorem='t', sample=0, sites=[dict(line=6, col=6, heartbeat=False, enclosing=[1, 0])],
             candidates={'1': [dict(kind='F', tactic='linarith'), dict(kind='X', proof=pf, donors=[3])],
                         '0': [dict(kind='X', proof=pf, donors=[5])]})
    ok = {('t', 0, 1): {1}, ('t', 0, 0): {0}}
    assert compose(a, L, 'F', {3, 5}, ok) is None
    assert compose(a, L, 'X', {3}, ok) == ((1, 1),)
    assert compose(a, L, 'X', {5}, ok) == ((0, 0),)
    assert compose(a, L, 'FX', {7}, ok) is None
    assert errors('/x/Candidate.lean:3:4: error: (deterministic) timeout at `whnf`, maximum number of heartbeats '
                  '(400000) has been reached\n/x/Candidate.lean:5:2: error: linarith failed') == [(3, 4, True),
                                                                                                   (5, 2, False)]
    s1, s2 = subsets('b', 't', list(range(16)), 8), subsets('b', 't', list(range(16)), 8)
    assert s1 == s2 and all(len(S) == 8 for S in s1)
    print('splice self-test passed')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('phase', choices=['plan', 'stage0', 'stage1', 'final', 'analyse', 'self-test'])
    ap.add_argument('--bank', choices=sorted(BANKS))
    ap.add_argument('--work', default='work/s160/work')
    ap.add_argument('--lemma-work', default='work/ls144/work')
    ap.add_argument('--project')
    ap.add_argument('--workers', type=int, default=6)
    ap.add_argument('--limit', type=int)
    ap.add_argument('--out')
    a = ap.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        {'plan': plan, 'stage0': stage0, 'stage1': stage1, 'final': final, 'analyse': analyse}[a.phase](a)


if __name__ == '__main__':
    main()
