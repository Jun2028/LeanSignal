#!/usr/bin/env python3
"""N (214): DeepSeek-Prover-V2-7B's native non-CoT mode on held-out miniF2F-test.

F2 (178) found that 64 native non-CoT draws per theorem, followed by fresh CoT attempts at
equal generated tokens, beat blind re-formalisation (U) and Fresh sampling on miniF2F-valid, a
bank DeepSeek-Prover-V2 trained on (curriculum learning, 054). This wrapper runs F2's frozen
non-CoT arm -- its prompt, generation protocol, replay, draw order and equal-token accounting --
on the miniF2F-test bank 054 built, over F1's (176) 159 non-always-solved theorems, and
compares it with F1's Fresh and U rows, read-only. It regenerates nothing of F1 and writes
nothing in F1's folders.

The only new orchestration is the bank/split/sample switch, the frozen reading and the report.
F2's module (`reformalise_f2.py`, at the hash frozen in `freeze.json`) is imported and its
`queue`, `generate`, `verify`, `noncot_complete`, `theorem_scores`, `candidate_report`,
`lean_cost`, `gen_cost` and replay are reused unchanged through the globals patched below.

Phases (work folder holds generated text; it stays outside Git):
  freeze    (CPU) hashes, bank manifests, theorem list and the held-out argument -> freeze.json
  generate  (GPU) F2's non-CoT arm on the test bank, 64 draws per in-scope theorem
  verify    (Lean) every draw under the 016 policy, F2's order and cache
  analyse   (CPU) F2's replay, the frozen reading, reported quantities; runs once
  self-test

Frozen inputs (all read-only): F1's sample, token boundaries, text-free block rows and verdict
rows under work/f1/; 054's miniF2F-test bank and 016 verification rows under
data/054-second-prover-test-20261114.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path

from leansignal.studies import reformalise as r1
from leansignal.studies import reformalise_f2 as f2
from leansignal.harness.rollouts import read_jsonl

BANK = 'deepseek-minif2f-test'
RUN = r1.ROOT + '/054-second-prover-test-20261114'
F1 = Path('work/f1')
F1_WORK = F1 / 'work'
F1_BLOCKS = F1 / 'blocks'
F1_ANALYSIS = Path('experiments/176-f1-replication/analysis.json')
HERE = Path('experiments/214-noncot-heldout')
FREEZE = HERE / 'freeze.json'
PLAN = HERE / 'PLAN.md'
DRAWS = f2.DRAWS                      # 64, F2's frozen draw count
PRIMARY = f2.PRIMARY                  # (16, 0.3): budget 16 equivalents, prefix charge 0.3
F1_U_TOLERANCE = 1.0   # theorems; the pre-declared permutation-order offset is 0.24 (PLAN.md)
POLICIES = ('fresh', 'R', 'U', 'N')
BANK_POLICY = dict(wall_limit=3600.0, cpu_limit=300, heartbeats=400000)          # 016, as the banks store it
POLICY = dict(BANK_POLICY, silence=300)                                             # + 144 watchdog
CODE_FILES = (
    'leansignal/studies/noncot_test.py',
    'leansignal/studies/reformalise_f2.py',
    'leansignal/studies/reformalise.py',
    'leansignal/studies/splice.py',
    'leansignal/harness/rollouts.py',
    'leansignal/harness/lean.py',
    'leansignal/harness/engine.py',
    'leansignal/harness/submit.py',
    'leansignal/harness/study.pbs',
)
HELD_OUT = {
    'claim': "DeepSeek-Prover-V2-7B trained on miniF2F-valid, not on miniF2F-test, so a test "
             "result is not exposed to the curriculum contamination that F2's valid result is.",
    'evidence': [
        "054's PLAN quotes the DeepSeek-Prover-V2 paper: \"We reserve the miniF2F-test set "
        "exclusively for evaluating model performance, while the miniF2F-valid problems are "
        "incorporated into curriculum learning with subgoal decomposition\". 054 built both "
        "banks from that model and protocol, verified the test bank under 016 and sealed its "
        "verdicts; 107 opened them once, under a frozen analysis, for the within/between-signal "
        "question.",
        "The test split is not pristine. 051 lists 84 of its 244 theorems with public solutions "
        "and warns that a prover pretrained on public code may have memorised them; 131 audits "
        "statement exposure; 051, 107, 122, 131 and F1 (176) have read miniF2F-test outcomes "
        "before. F1 generated and read the Fresh and U rows reused here.",
        "What is held out is the prover's own curriculum and expert iteration -- the contamination "
        "F2's miniF2F-valid result ran into -- not pretraining exposure. A positive test result is "
        "a generalisation check against the training pipeline, not a claim of unseen statements.",
    ],
    'sources': (
        'experiments/054-second-prover/PLAN.md',
        'experiments/054-second-prover/README.md',
        'experiments/107-deepseek-test/PLAN.md',
        'experiments/107-deepseek-test/README.md',
        'experiments/051-test-confirmation/PLAN.md',
        'experiments/131-test-bank-audit/README.md',
    ),
}
FROZEN_READING = {
    'contrast': 'N - U, budget 16 fresh-sample equivalents, prefix charge 0.3 (F2 PRIMARY)',
    'rule': {
        'CONFIRMED': 'the theorem-clustered paired bootstrap 95% lower bound is > 0 pp',
        'NOT CONFIRMED': 'the 95% upper bound is < 0 pp',
        'INCONCLUSIVE': 'otherwise (the interval contains 0)',
    },
    'bootstrap': dict(replicates=f2.BOOT, orderings=f2.REPLICATES, unit='theorem', paired=True,
                      cluster='theorem', seed='sha256("n214-boot/<budget>/<charge>/<A>/<B>")[:8]'),
    'coverage': 'every one of the 159 in-scope theorems has all 64 draws generated and verified; '
                'nothing is dropped, so D = 64 is required before the analysis runs',
}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def manifest(path):
    """sha256 over `relpath<TAB>sha256<LF>` of every regular file under path, sorted by relpath."""
    path = Path(path)
    rows = sorted((p.relative_to(path).as_posix(), sha256_file(p))
                  for p in path.rglob('*') if p.is_file())
    h = hashlib.sha256()
    for name, digest in rows:
        h.update(('%s\t%s\n' % (name, digest)).encode())
    return dict(files=len(rows), manifest_sha256=h.hexdigest())


def _seed_of(*parts):
    """F2's seeds, except that F2's 'r1-replay' generator becomes F1's 'f1-replay' generator.

    Fresh and U must be replayed from F1's rows with F1's generator, not 166's; N's own order
    keeps F2's 'f2-replay' rule with the test bank name."""
    if parts and parts[0] == 'r1-replay':
        return ORIG_SEED('f1-replay', *parts[1:])
    return ORIG_SEED(*parts)


ORIG_SEED = r1.seed_of


def configure():
    """Point the frozen R1/F2 code at the test bank and F1's read-only rows."""
    r1.BANKS = {BANK: dict(run=RUN, model='deepseek')}
    r1.SPLIT = 'test'
    r1.MODELS = {'deepseek': dict(banks=[BANK], max_num_seqs=7),
                 'goedel': dict(banks=[], max_num_seqs=18)}
    f2.BANKS = [BANK]
    f2.GOEDEL = []
    f2.NONCOT_SOURCE = BANK
    f2.R1_WORK = F1_WORK
    f2.R1_BLOCKS = F1_BLOCKS
    f2.ARMS = f2.cut_arms(BANK) + [f2.NONCOT]
    f2.seed_of = _seed_of


configure()


def theorem_names():
    """The 159 miniF2F-test theorems F1 did not solve 16/16 (both strata, in scope)."""
    return sorted({r['theorem'] for r in read_jsonl(F1_WORK / 'sample.jsonl') if r['bank'] == BANK})


def strata():
    return {r['theorem']: r['stratum'] for r in read_jsonl(F1_WORK / 'sample.jsonl') if r['bank'] == BANK}


def frozen_reading(primary):
    if primary['lo_pp'] > 0:
        return 'CONFIRMED'
    if primary['hi_pp'] < 0:
        return 'NOT CONFIRMED'
    return 'INCONCLUSIVE'


def freeze(args):
    """Write freeze.json once, before any draw of this arm exists."""
    if FREEZE.exists():
        raise SystemExit(str(FREEZE) + ' exists: the plan is frozen')
    work = Path(args.work)
    if work.exists() and any(work.glob('gen-*.jsonl')):
        raise SystemExit('generated rows already exist under %s: the freeze must come first' % work)
    names = theorem_names()
    if len(names) != 159:
        raise SystemExit('expected 159 in-scope theorems, got %d' % len(names))
    st = strata()
    counts = dict(collections.Counter(st[n] for n in names))
    if counts != {'mixed': 94, 'never': 65}:
        raise SystemExit('unexpected strata: %r' % counts)
    run = Path(RUN)
    f1_inputs = {
        str(F1_WORK / 'sample.jsonl'): sha256_file(F1_WORK / 'sample.jsonl'),
        str(F1_WORK / ('boundary-%s.jsonl' % BANK)): sha256_file(F1_WORK / ('boundary-%s.jsonl' % BANK)),
        str(F1_WORK / ('verify-%s.jsonl' % BANK)): sha256_file(F1_WORK / ('verify-%s.jsonl' % BANK)),
        str(F1_BLOCKS / ('blocks-%s.jsonl' % BANK)): sha256_file(F1_BLOCKS / ('blocks-%s.jsonl' % BANK)),
        str(F1_ANALYSIS): sha256_file(F1_ANALYSIS),
    }
    rec = dict(
        experiment='214-noncot-heldout',
        issue=214,
        question="Does DeepSeek-Prover-V2-7B's native non-CoT mode still beat fresh CoT sampling "
                 "and blind re-formalisation (U) at equal generated tokens on miniF2F-test, a "
                 "split it was not trained on?",
        arm="F2's (178) frozen non-CoT arm: 64 draws per in-scope theorem, F2's non-CoT prompt "
            "and protocol, F2's replay and equal-token accounting",
        comparators="F1's (176) Fresh and U rows on DeepSeek miniF2F-test, read-only; the bank's "
                    "own 16 verified attempts are Fresh",
        held_out=HELD_OUT,
        frozen_reading=FROZEN_READING,
        code={p: sha256_file(p) for p in CODE_FILES},
        plan=sha256_file(PLAN),
        f2_record=dict(plan=sha256_file(Path('experiments/178-f2-cheap-candidates/PLAN.md')),
                       freeze=sha256_file(Path('experiments/178-f2-cheap-candidates/freeze.json')),
                       README=sha256_file(Path('experiments/178-f2-cheap-candidates/README.md'))),
        banks={
            BANK: dict(
                run=RUN,
                split='test',
                bank_json_sha256=sha256_file(run / 'bank.json'),
                protocol_sha256=sha256_file(run / 'protocol.json'),
                gen_test=manifest(run / 'gen' / 'test'),
                verify_test=manifest(run / 'verify' / 'test'),
            ),
        },
        f1_inputs=f1_inputs,
        theorem_list=dict(
            count=len(names),
            strata=counts,
            sha256=sha('\n'.join(names)),
            names=names,
        ),
        model=dict(key='deepseek', path='models/DeepSeek-Prover-V2-7B',
                   provenance='the BF16 copy 054, 107 and F1 used'),
        prompt=dict(source="F2's `noncot_prompt`: the bank's CoT prompt minus its plan instruction "
                            "(the DeepSeek-Prover-V2 paper's appendix A.1 form), rendered with the "
                            "model's chat template",
                    cot_suffix_sha256=sha(f2.COT_SUFFIX),
                    f2_function='reformalise_f2.noncot_prompt'),
        policy=POLICY,
        constants=dict(draws=DRAWS, draw_pass=f2.DRAW_PASS, budget=PRIMARY[0], charge=PRIMARY[1],
                       budgets=list(f2.BUDGETS), charges=list(f2.CHARGES),
                       max_model_len=f2.NONCOT_LEN, max_num_seqs=f2.NONCOT_SEQS,
                       temperature=1.0, top_p=0.95, prefix_caching=False,
                       replicates=f2.REPLICATES, bootstrap=f2.BOOT),
        limits=dict(gpu_hours=6, gpu_at_once=1, lean_workers=3, lean_cpu_hours=60, wall_hours=12),
        commands={
            'generate': 'python3 -m leansignal.harness.submit --job-dir <jobs> '
                        '--module leansignal.studies.noncot_test --hours <h> -- generate '
                        '--work <work> --arm noncot --model-key deepseek --model <model> '
                        '--max-seconds <h*3600-1200>',
            'verify': 'systemd-run --user --unit=<unit> --same-dir python3 -m '
                      'leansignal.studies.noncot_test verify --work <work> --project <cache> '
                      '--workers 3 --batch 200',
            'analyse': 'python3 -m leansignal.studies.noncot_test analyse --work <work> '
                       '--out experiments/214-noncot-heldout/analysis.json',
        },
        freeze_commit='the commit that adds this file; its sha is the freeze',
    )
    FREEZE.parent.mkdir(parents=True, exist_ok=True)
    FREEZE.write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps(dict(freeze=str(FREEZE), theorems=len(names), strata=counts,
                          code=rec['code']), indent=1))


def check_freeze():
    """Fail the analysis if any frozen script, bank row or F1 row changed after the freeze."""
    rec = json.loads(FREEZE.read_text())
    for path, digest in rec['code'].items():
        if sha256_file(path) != digest:
            raise SystemExit('frozen script changed after the freeze: ' + path)
    if sha256_file(PLAN) != rec['plan']:
        raise SystemExit('PLAN.md changed after the freeze')
    for path, digest in rec['f1_inputs'].items():
        if sha256_file(path) != digest:
            raise SystemExit('frozen F1 row changed after the freeze: ' + path)
    run = Path(rec['banks'][BANK]['run'])
    bank = rec['banks'][BANK]
    for name, digest in (('bank.json', bank['bank_json_sha256']),
                         ('protocol.json', bank['protocol_sha256'])):
        if sha256_file(run / name) != digest:
            raise SystemExit('frozen bank file changed: ' + name)
    for split, key in (('gen', 'gen_test'), ('verify', 'verify_test')):
        if manifest(run / split / 'test') != bank[key]:
            raise SystemExit('frozen bank rows changed: ' + split + '/test')
    names = theorem_names()
    if names != rec['theorem_list']['names']:
        raise SystemExit('the theorem list changed after the freeze')
    if sha('\n'.join(names)) != rec['theorem_list']['sha256']:
        raise SystemExit('the theorem-list hash changed after the freeze')


def generate(args):
    f2.generate(args)


def verify(args):
    f2.verify(args)


def score_theorems(work, replicates):
    """Per-theorem policy scores from F1's Fresh/U rows and this arm's draws (F2's replay)."""
    rows = r1.bank_rows(BANK)
    blocks_by = f2.r1_blocks(BANK)
    nd, ndraws = f2.noncot_complete(work)
    if nd != DRAWS:
        raise SystemExit('N is incomplete: D = %d, every theorem needs %d verified draws' % (nd, DRAWS))
    names = theorem_names()
    missing = [n for n in names if n not in ndraws]
    if missing:
        raise SystemExit('missing draws for %d theorems, first %s' % (len(missing), missing[0]))
    cuts = {a: {} for a in f2.FRACTIONS}
    scores = {}
    for name, att in sorted(rows.items()):
        c = [att[s][0]['output_tokens'] for s in range(f2.SAMPLES)]
        y = [att[s][1]['passed'] is True for s in range(f2.SAMPLES)]
        scores[name] = f2.theorem_scores(BANK, name, c, y, blocks_by.get(name, {}), {}, cuts,
                                         ndraws.get(name, []), replicates)
    return scores, ndraws


def contrasts(scores):
    out = {}
    pairs = (('N', 'U'), ('N', 'fresh'), ('U', 'fresh'), ('R', 'U'), ('R', 'fresh'))
    for b in f2.BUDGETS:
        for lam in f2.CHARGES:
            for a, b_ in pairs:
                out['%s-%s|b%d|c%g' % (a, b_, b, lam)] = f2.bootstrap(
                    {BANK: scores}, '%s|%d|%g' % (a, b, lam), '%s|%d|%g' % (b_, b, lam),
                    [BANK], r1.seed_of('n214-boot', b, lam, a, b_))
    return out


def totals(scores):
    return {'%s|%d|%g' % (p, b, lam): sum(t['%s|%d|%g' % (p, b, lam)] for t in scores.values())
            for p in POLICIES for b in f2.BUDGETS for lam in f2.CHARGES}


def strata_report(scores, st=None):
    st = strata() if st is None else st
    out = {}
    for name in ('never', 'mixed', 'always'):
        ns = [n for n in scores if (st.get(n) == name if name != 'always' else n not in st)]
        out[name] = dict(theorems=len(ns))
        for p in POLICIES:
            for lam in (0.0, 0.3):
                out[name]['%s|16|%g' % (p, lam)] = sum(scores[n]['%s|16|%g' % (p, lam)] for n in ns)
    return out


def draws_report(work):
    gens, ver = f2.load_arm(work, f2.NONCOT)
    st = strata()
    c = collections.Counter()
    by_thm = collections.defaultdict(list)
    codes = collections.Counter()
    for (name, s, k), g in gens.items():
        v = ver.get((name, s, k))
        c['n'] += 1
        c['truncated'] += g['finish_reason'] != 'stop'
        if v is None:
            c['unverified'] += 1
            continue
        ok = v['passed'] is True
        c['passed'] += ok
        c['kind|' + v['kind']] += 1
        c['n|' + str(st.get(name, '?'))] += 1
        c['pass|' + str(st.get(name, '?'))] += ok
        by_thm[name].append(ok)
        if v.get('code_sha256'):
            codes[(name, v['code_sha256'])] += 1
        cached = v.get('cached')
        c['cached|' + str(cached)] += 1
    out = dict(c)
    out['pass_rate'] = c['passed'] / c['n'] if c['n'] else None
    out['theorems_with_a_passing_draw'] = sum(any(v) for v in by_thm.values())
    out['never_theorems_with_a_passing_draw'] = sum(1 for n, v in by_thm.items() if st.get(n) == 'never' and any(v))
    out['mixed_theorems_with_a_passing_draw'] = sum(1 for n, v in by_thm.items() if st.get(n) == 'mixed' and any(v))
    out['repeated_code_across_draws'] = sum(n - 1 for n in codes.values() if n > 1)
    for name, key in (('never', 'never'), ('mixed', 'mixed')):
        out['%s|pass_rate' % name] = (c['pass|' + key] / c['n|' + key]) if c['n|' + key] else None
    return out


def gpu_per_solved(scores, work):
    """Expected generator GPU-seconds per solved theorem at 16 equivalents, charge 0 and 0.3.

    Fresh attempts are charged at the test bank's own generation rate (its generate-test-*.json);
    new candidates at this arm's job rate.  Also the marginal new-candidate GPU-seconds."""
    run = Path(RUN)
    fresh = None
    recs = [json.loads(p.read_text()) for p in run.glob('generate-test-*.json')]
    sec, tok = sum(r.get('seconds', 0) for r in recs), sum(r.get('output_tokens', 0) for r in recs)
    if sec and tok:
        fresh = sec / tok
    jobs = [json.loads(p.read_text()) for p in Path(work).glob('generate-*.json')]
    js = [j for j in jobs if j.get('arm') == 'noncot' and j.get('output_tokens')]
    new = sum(j['seconds'] for j in js) / sum(j['output_tokens'] for j in js) if js else None
    out = dict(fresh_seconds_per_token=fresh, noncot_seconds_per_token=new,
               jobs=[dict(seconds=j.get('seconds'), output_tokens=j.get('output_tokens'),
                          gpu=j.get('gpu'), job=j.get('job')) for j in jobs])
    if fresh is None or new is None:
        return out
    for p in POLICIES:
        for lam in (0.0, 0.3):
            k = '%s|16|%g' % (p, lam)
            solved = sum(t[k] for t in scores.values())
            g = sum(t[k + '|tok_fresh'] * fresh + t[k + '|tok_new'] * new for t in scores.values())
            out['%s|c%g' % (p, lam)] = dict(
                solved=solved, gpu_seconds=g, per_solved=g / solved if solved else None,
                marginal_new_gpu_seconds=sum(t[k + '|tok_new'] * new for t in scores.values()),
                marginal_new_per_solved=(sum(t[k + '|tok_new'] * new for t in scores.values()) / solved)
                if solved else None)
    return out


def lean_per_solved(scores, work):
    """Marginal Lean CPU-seconds per solved theorem: this arm's draw verification, and F1's U blocks."""
    cost = f2.lean_cost(work)
    n = cost[f2.NONCOT]
    out = dict(noncot=n)
    solved = {p: sum(t['%s|16|0.3' % p] for t in scores.values()) for p in ('U', 'N')}
    comp = [r for r in read_jsonl(Path(work) / ('verify-%s.jsonl' % f2.NONCOT)) if r.get('compiled')]
    n_cpu = sum(r.get('cpu', 0) for r in comp)
    n_wall = sum(r.get('wall', 0) for r in comp)
    out['noncot']['mean_cpu_per_compile'] = n_cpu / len(comp) if comp else None
    out['noncot']['cpu_seconds_per_solved'] = n_cpu / solved['N'] if solved['N'] else None
    out['noncot']['wall_seconds_per_solved'] = n_wall / solved['N'] if solved['N'] else None
    u = Path(F1_WORK) / ('verify-%s.jsonl' % BANK)
    urows = [r for r in read_jsonl(u) if r.get('compiled')]
    u_cpu = sum(r.get('cpu', 0) for r in urows)
    out['U'] = dict(rows=len(read_jsonl(u)), compiled=len(urows), cpu_seconds=u_cpu,
                    mean_cpu_per_compile=u_cpu / len(urows) if urows else None,
                    cpu_seconds_per_solved=u_cpu / solved['U'] if solved['U'] else None)
    run = Path(RUN)
    bank = []
    for p in (run / 'verify' / 'test').glob('*.jsonl'):
        bank += [r for r in read_jsonl(p) if r.get('policy') == BANK_POLICY]
    b_cpu = sum(r.get('cpu_seconds', r.get('cpu', 0.0)) for r in bank)
    out['fresh_bank'] = dict(rows=len(bank), cpu_seconds=b_cpu,
                             mean_cpu_per_compile=b_cpu / len(bank) if bank else None)
    out['solved'] = solved
    return out


def analyse(args):
    import time
    started = time.time()
    work = Path(args.work)
    out = Path(args.out) if args.out else None
    if out and out.exists():
        raise SystemExit(str(out) + ' exists: the analysis runs once')
    check_freeze()
    scores, ndraws = score_theorems(work, args.replicates)
    res = contrasts(scores)
    primary = res['N-U|b%d|c%g' % PRIMARY]
    f1_published = json.loads(F1_ANALYSIS.read_text())
    # Fatal guards before the reading exists (PLAN.md "Analysis gate"): the N contrast is only
    # comparable if Fresh is reproduced from F1's rows and U replays to F1's published total
    # within the pre-declared permutation-order tolerance. A mismatch is a wrapper bug.
    tot = totals(scores)
    fresh_deltas = {lam: tot['fresh|16|%g' % lam] -
                    f1_published['totals']['%s|fresh|16|%g' % (BANK, lam)] for lam in f2.CHARGES}
    if any(abs(d) > 1e-6 for d in fresh_deltas.values()):
        raise SystemExit('Fresh does not reproduce F1 at 16 equivalents (deltas %r): diagnose the '
                         'wrapper before reading N' % fresh_deltas)
    u_total_replayed = sum(t['U|16|0.3'] for t in scores.values())
    u_total_f1 = f1_published['totals']['%s|U|16|0.3' % BANK]
    u_total_delta = u_total_replayed - u_total_f1
    if abs(u_total_delta) > F1_U_TOLERANCE:
        raise SystemExit('U replays %.3f theorems from F1 (tolerance %.1f): diagnose the wrapper '
                         'before reading N' % (u_total_delta, F1_U_TOLERANCE))
    reading = frozen_reading(primary)
    f1_u = f1_published['all_differences'].get('U-fresh|%s|b16|c0.3' % BANK)
    rep = dict(
        experiment='214-noncot-heldout', bank=BANK, arm=f2.NONCOT, draw_count=DRAWS,
        theorems=len(scores), in_scope_theorems=len(theorem_names()),
        populations=dict(
            replay_theorems=len(scores),
            replay_definition='every theorem of the bank gen/test split; a theorem solved by its own '
                              '16 CoT attempts scores 1 under every policy and spends no candidate',
            draw_theorems=len(theorem_names()),
            draw_definition="F1's 159 theorems not solved 16/16, both strata; only these have N draws",
        ),
        frozen_reading=reading, primary=dict(key='N-U|b16|c0.3', **primary),
        contrasts=res, totals=tot, strata=strata_report(scores),
        draws=draws_report(work), candidates=f2.candidate_report(work),
        lean=lean_per_solved(scores, work), generation=f2.gen_cost(work),
        gpu_seconds_per_solved=gpu_per_solved(scores, work),
        checks=dict(
            freeze_verified=True,
            # Fresh at 16 equivalents is pass@16, independent of the replay's order; F1's fresh
            # totals must reproduce exactly, and the gates above already stopped the run if not.
            fresh_reproduces_f1=all(abs(d) <= 1e-6 for d in fresh_deltas.values()),
            fresh_deltas=fresh_deltas,
            f1_published_u_fresh_c03=f1_u,
            u_fresh_c03=res['U-fresh|b16|c0.3'],
            u_total_f1=u_total_f1,
            u_total_replayed=u_total_replayed,
            u_total_delta=u_total_delta,
            u_total_tolerance=F1_U_TOLERANCE,
        ),
        replicates=args.replicates, boot=f2.BOOT, seconds=time.time() - started,
    )
    text = json.dumps(rep, indent=1, default=float) + '\n'
    if out:
        out.write_text(text)
    print(json.dumps(dict(reading=reading, primary=primary,
                          u_fresh=res['U-fresh|b16|c0.3'], n_fresh=res['N-fresh|b16|c0.3'],
                          totals={p: rep['totals']['%s|16|0.3' % p] for p in POLICIES},
                          draws=dict(n=rep['draws']['n'], passed=rep['draws']['passed'],
                                     pass_rate=rep['draws']['pass_rate']),
                          seconds=rep['seconds']), indent=1))


def self_test():
    # F2's own self-test asserts its global policy list, so it is not called here; the suite runs
    # `reformalise_f2 self-test` separately, and the freeze pins both modules' hashes.
    r1.self_test()
    assert f2.BANKS == [BANK] and f2.NONCOT_SOURCE == BANK
    assert r1.SPLIT == 'test' and set(r1.BANKS) == {BANK}
    assert f2.source(f2.NONCOT) == BANK
    assert f2.source('deepseek-minif2f-test-c50') == BANK
    assert f2.seed_of('r1-replay', BANK, 't') == ORIG_SEED('f1-replay', BANK, 't')
    assert f2.seed_of('f2-replay', BANK, 't') == ORIG_SEED('f2-replay', BANK, 't')
    assert f2.seed_of('f2-order', f2.NONCOT, 't') == ORIG_SEED('f2-order', f2.NONCOT, 't')
    assert frozen_reading(dict(lo_pp=0.1, hi_pp=2.0)) == 'CONFIRMED'
    assert frozen_reading(dict(lo_pp=-3.0, hi_pp=-0.1)) == 'NOT CONFIRMED'
    assert frozen_reading(dict(lo_pp=-1.0, hi_pp=1.0)) == 'INCONCLUSIVE'
    assert DRAWS == 64 and PRIMARY == (16, 0.3)
    # strata_report: always-solved theorems are not in F1's sample and score 1 for every policy.
    sc = {'a': {'%s|16|0.3' % p: 1.0 for p in POLICIES}}
    for p in POLICIES:
        for lam in (0.0, 0.1, 0.3, 1.0):
            for b in (4, 16):
                sc['a']['%s|%d|%g' % (p, b, lam)] = 1.0
    st = strata_report(sc, st={})
    assert st['always']['theorems'] == 1 and st['never']['theorems'] == 0
    assert st['always']['N|16|0.3'] == 1.0
    # shape of the report helpers
    assert set(totals(sc)) >= {'fresh|16|0.3', 'U|16|0.3', 'N|16|0.3'}
    print('noncot_test self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('phase', choices=['freeze', 'generate', 'verify', 'analyse', 'self-test'])
    p.add_argument('--work', default='work/n214/work')
    p.add_argument('--arm', choices=['cut', 'noncot'])
    p.add_argument('--model-key', choices=list(r1.MODELS))
    p.add_argument('--model', type=Path)
    p.add_argument('--max-seconds', type=float, default=1e9)
    p.add_argument('--limit', type=int, default=0, help='generate only the first N pending (a smoke run)')
    p.add_argument('--window', type=int, default=64)
    p.add_argument('--project', type=Path)
    p.add_argument('--workers', type=int, default=3)
    p.add_argument('--batch', type=int, default=200, help='rows per verify round')
    p.add_argument('--follow', action='store_true')
    p.add_argument('--poll', type=float, default=300)
    p.add_argument('--replicates', type=int, default=f2.REPLICATES)
    p.add_argument('--out')
    a = p.parse_args()
    if a.phase == 'self-test':
        self_test()
    else:
        globals()[a.phase](a)


if __name__ == '__main__':
    main()
