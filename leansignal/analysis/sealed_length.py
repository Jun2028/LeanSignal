#!/usr/bin/env python3
"""Sealed length baseline: how much of 268's check-budget ranking is a free prompt-length order?

268 (merged `7d6ce6c`) replicated 236's check-budget ranking on the three sealed test banks:
pooled `RANK - RR` +71.31 (95% +58.93 to +83.01) inside each bank and +71.31 (+60.08 to +84.73)
with a score fitted on the valid counterpart. 265's development-bank control found that a
difficulty-blind order on the *observed prompt length* already gets 48.4 of the 71.4 check-currency
rows, leaving the prompt-state score +23.0 (+11 to +34). The drift audit (drift-audit finding 3) asks for
that decomposition on the banks the abstract quotes. This module computes it, post hoc, on 268's
population and replay:

  S_len   round-robin over `prompt_chars` ascending: statement-only, observable before generation,
          and defined in 265's amendment (2026-11-24) before 268's outcome
  RR      verifier-only round-robin over 200 seeded theorem orders (as 268)
  RANK    268's score order: mode A out of fold on the sealed bank, mode B fitted on the valid
          counterpart (as 268)

The reading is **descriptive**: 268 already opened the sealed split, so no new gate is declared and
no policy, bank, budget or replay rule changes. The two reported contrasts are `S_len - RR` (what
the free order buys) and `RANK - S_len` (what the learned score adds over it), with
statement-clustered 95% intervals from the same shared-statement bootstrap as 268. Before any
S_len number is written, the replayed RR/RANK/ORACLE/PERFECT counts must reproduce 268's
`analysis.json` exactly.

CPU only: saved labels, prompt lengths and features. No generation, no Lean, no GPU, no API.

Commands:
  self-test      synthetic checks, no sealed bank is read
  check-inputs   verify 268's pins and the code hashes (no outcome aggregate)
  run --out F    the one analysis
"""
import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.analysis import sealed_ranking as sr  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / 'experiments' / '291-sealed-length-baseline'
REFERENCE = ROOT / 'experiments' / '268-sealed-ranking' / 'analysis.json'
REFERENCE_INPUTS = ROOT / 'experiments' / '268-sealed-ranking' / 'inputs.json'
REF_CHECK = ROOT / 'experiments' / '268-sealed-ranking' / 'check_freeze.py'

BANKS = tuple(sr.TEST_BANKS)
MODES = tuple(sr.MODES)
BUDGETS = tuple(sr.BUDGETS)
PRIMARY = sr.PRIMARY
BOOT = sr.BOOT
ORDERS = sr.ORDERS
CACHE = sr.CACHE
TOL = 1e-6


def bkey(b):
    return ca.bkey(b)


def order_len(prompt_chars):
    """Ascending stable order of the statement-only prompt length: the 265 `S_len` policy."""
    return np.argsort(np.asarray(prompt_chars, float), kind='stable')


def add_slen(ctx, prompt_chars):
    """Add the `S_len` curve and its per-budget solved counts to a 268 replay context."""
    pc = np.asarray(prompt_chars, float)
    c = ca.rr_checks_needed(ctx['Yp'])
    solvable = ctx['s'] > 0
    curve = ca.rr_curve(c, order_len(pc)[None, :], ctx['grid'], solvable)
    ctx['prompt_chars'] = pc
    ctx['curves']['S_len'] = curve
    ctx['result']['curves']['S_len'] = dict(
        budget=[round(float(g) / ctx['n'], 4) for g in ctx['grid']], solved=curve.tolist())
    ctx['result']['solved_at']['S_len'] = {
        bkey(b): float(curve[ctx['grid'].index(int(round(b * ctx['n'])))]) for b in BUDGETS}
    return ctx


def reproduce(mode, ctxs, ref):
    """The integrity gate: this run's replay must equal 268's recorded solved counts.

    268's `solved_at` is the frozen output of the same module on the same population; a mismatch
    means the population, attempt permutation or replay moved, and no S_len number may be written.
    """
    bad = []
    for n, ctx in ctxs.items():
        want = ref[mode]['banks'][n]['solved_at']
        got = ctx['result']['solved_at']
        for p in ('RR', 'RANK', 'ORACLE', 'PERFECT'):
            for b in BUDGETS:
                k = bkey(b)
                if abs(float(got[p][k]) - float(want[p][k])) > TOL:
                    bad.append('%s/%s %s b=%s: %r != %r' % (mode, n, p, k, got[p][k], want[p][k]))
    if bad:
        raise SystemExit('reproduction of 268 failed: ' + '; '.join(bad[:8]))
    return dict(status='PASS', rule='replayed RR/RANK/ORACLE/PERFECT at every budget equal 268 '
                'within %g' % TOL,
                policies=['RR', 'RANK', 'ORACLE', 'PERFECT'], budgets=list(BUDGETS),
                tolerance=TOL)


def bootstrap_len(ctxs, banks, boot_reps=BOOT):
    """268's statement-clustered paired bootstrap, with `S_len` added.

    One draw of the unique statements per replicate is shared by every bank; each bank replays at
    its own fixed check budget scaled to the replicate's row count (the 268 estimand is checks per
    theorem). RR is the 200-order average at the point estimate; the bootstrap uses the bank's first
    seeded order, exactly as 268's `bootstrap_pooled` does."""
    union, per = ca.name_maps(ctxs, banks)
    U = len(union)
    rng = np.random.default_rng(ca.seed_int('sealed-length-pooled', U))
    draws_idx = rng.integers(0, U, (boot_reps, U))
    pols = ('RR', 'RANK', 'S_len')
    vals = {p: {bkey(b): np.zeros(boot_reps) for b in BUDGETS} for p in pols}
    bank_vals = {n: {p: {bkey(b): np.zeros(boot_reps) for b in BUDGETS} for p in pols} for n in banks}
    for r in range(boot_reps):
        counts = np.bincount(draws_idx[r], minlength=U)
        for n in banks:
            m = per[n]
            rows = np.repeat(np.arange(m['n']), counts[m['idx']])
            if not len(rows):
                raise SystemExit('bootstrap replicate has no rows in %s' % n)
            ctx = ctxs[n]
            order = np.argsort(m['pos'][:, m['idx'][rows]], axis=1, kind='stable')
            c = ca.rr_checks_needed(ctx['Yp'][rows])
            so = ctx['s'][rows] > 0
            for b in BUDGETS:
                B, k = int(round(b * len(rows))), bkey(b)
                rr = ca.rr_solved(c, order, B, so)
                rank = ca.rr_solved(c, ca.rank_score_order(ctx['oof'][rows])[None, :], B, so)
                slen = ca.rr_solved(c, order_len(ctx['prompt_chars'][rows])[None, :], B, so)
                vals['RR'][k][r] += rr
                vals['RANK'][k][r] += rank
                vals['S_len'][k][r] += slen
                bank_vals[n]['RR'][k][r] = rr
                bank_vals[n]['RANK'][k][r] = rank
                bank_vals[n]['S_len'][k][r] = slen
    return dict(replicates=boot_reps, unique_statements=U,
                seed_rule="sha256('sealed-length-pooled', n_unique)[:63]",
                vals=vals, bank_vals=bank_vals)


def contrast(point, a_draws, b_draws):
    """A paired contrast with a percentile interval from the shared bootstrap draws."""
    d = np.asarray(a_draws, float) - np.asarray(b_draws, float)
    return dict(point=float(point), low95=float(np.percentile(d, 2.5)),
                high95=float(np.percentile(d, 97.5)), se=float(d.std(ddof=1)),
                draws_n=int(len(d)), interval='statement-clustered 95% percentile, paired draws')


def reading(mode, s_minus_rr, rank_minus_slen, rank_minus_rr):
    """Plain-language summary of the two contrasts; descriptive, no gate."""
    if rank_minus_slen['low95'] > 0:
        text = ('The learned score adds over the free length order: RANK - S_len %+0.2f (%+0.2f to '
                '%+0.2f).' % (rank_minus_slen['point'], rank_minus_slen['low95'],
                              rank_minus_slen['high95']))
    elif rank_minus_slen['high95'] < 0:
        text = ('The free length order beats the learned score: RANK - S_len %+0.2f (%+0.2f to '
                '%+0.2f).' % (rank_minus_slen['point'], rank_minus_slen['low95'],
                              rank_minus_slen['high95']))
    else:
        text = ('The learned score is not distinguishable from the free length order: RANK - S_len '
                '%+0.2f (%+0.2f to %+0.2f).' % (rank_minus_slen['point'],
                                                rank_minus_slen['low95'], rank_minus_slen['high95']))
    text += (' The length order itself gets %+0.2f (%+0.2f to %+0.2f) of the %+0.2f rows the score '
             'gets over RR, a share of %s.' % (
                 s_minus_rr['point'], s_minus_rr['low95'], s_minus_rr['high95'],
                 rank_minus_rr['point'],
                 ('%.1f%%' % (100.0 * s_minus_rr['point'] / rank_minus_rr['point']))
                 if abs(rank_minus_rr['point']) > 1e-9 else 'undefined'))
    return text


def analyse(banks=None, cache=CACHE, boot_reps=BOOT, out=None):
    started, cpu0 = time.monotonic(), time.process_time()
    banks = list(BANKS if banks is None else banks)
    ref = json.loads(REFERENCE.read_text())
    result = dict(script='leansignal/analysis/sealed_length.py', mode='run', split='test',
                  banks=banks, budgets=list(BUDGETS), primary=PRIMARY, orders=ORDERS,
                  boot=boot_reps, modes=list(MODES),
                  reference_268=dict(analysis_sha256=sha(REFERENCE),
                                     inputs_sha256=sha(REFERENCE_INPUTS)),
                  design='post hoc descriptive control on 268; S_len is parameter-free and was '
                         'specified in 265 before 268\'s outcome; no gate, no new policy or budget')
    tests, feats, ctxs = {}, {}, {m: {} for m in MODES}
    for n in banks:
        tests[n] = sr.load_test_bank(n)
        feats[n] = sr.test_features(tests[n], cache=cache)
        scores = dict(within=sr.within_score(tests[n], feats[n]),
                      transfer=sr.transfer_score(tests[n], feats[n], sr.TEST_BANKS[n]['dev'],
                                                 cache=cache))
        for mode in MODES:
            ctx = sr.replay(tests[n], scores[mode], mode)
            ctxs[mode][n] = add_slen(ctx, tests[n]['prompt_chars'])
    result['reproduction_268'] = {m: reproduce(m, ctxs[m], ref) for m in MODES}
    result['unique_statements'] = len(set().union(*[set(tests[n]['names']) for n in banks]))
    for mode in MODES:
        result[mode] = dict(banks={n: ctxs[mode][n]['result'] for n in banks})
        pooled = bootstrap_len(ctxs[mode], banks, boot_reps=boot_reps)
        result[mode]['pooled_bootstrap'] = dict(
            replicates=boot_reps, unique_statements=pooled['unique_statements'],
            seed_rule=pooled['seed_rule'])
        k = bkey(PRIMARY)

        def pooled_contrast(a, b):
            point = float(sum(ctxs[mode][n]['result']['solved_at'][a][k] -
                              ctxs[mode][n]['result']['solved_at'][b][k] for n in banks))
            return contrast(point, pooled['vals'][a][k], pooled['vals'][b][k])

        prim = dict(s_len_minus_rr=pooled_contrast('S_len', 'RR'),
                    rank_minus_s_len=pooled_contrast('RANK', 'S_len'),
                    rank_minus_rr=pooled_contrast('RANK', 'RR'))
        if abs(prim['rank_minus_rr']['point']) > 1e-9:
            prim['length_share_of_rank'] = prim['s_len_minus_rr']['point'] / prim['rank_minus_rr']['point']
            prim['score_unique_share_of_rank'] = prim['rank_minus_s_len']['point'] / prim['rank_minus_rr']['point']
        else:
            prim['length_share_of_rank'] = prim['score_unique_share_of_rank'] = None
        prim['reading'] = reading(mode, prim['s_len_minus_rr'], prim['rank_minus_s_len'],
                                  prim['rank_minus_rr'])
        prim['headroom_oracle'] = float(sum(
            ctxs[mode][n]['result']['solved_at']['ORACLE'][k] -
            ctxs[mode][n]['result']['solved_at']['RR'][k] for n in banks))
        result[mode]['primary'] = prim
        result[mode]['all_budgets'] = {
            bkey(b): dict(
                s_len_minus_rr=contrast(
                    float(sum(ctxs[mode][n]['result']['solved_at']['S_len'][bkey(b)] -
                              ctxs[mode][n]['result']['solved_at']['RR'][bkey(b)] for n in banks)),
                    pooled['vals']['S_len'][bkey(b)], pooled['vals']['RR'][bkey(b)]),
                rank_minus_s_len=contrast(
                    float(sum(ctxs[mode][n]['result']['solved_at']['RANK'][bkey(b)] -
                              ctxs[mode][n]['result']['solved_at']['S_len'][bkey(b)] for n in banks)),
                    pooled['vals']['RANK'][bkey(b)], pooled['vals']['S_len'][bkey(b)]))
            for b in BUDGETS}
        per_bank = {}
        for n in banks:
            at = ctxs[mode][n]['result']['solved_at']
            bv = pooled['bank_vals'][n]
            per_bank[n] = dict(
                s_len_minus_rr=contrast(float(at['S_len'][k] - at['RR'][k]),
                                        bv['S_len'][k], bv['RR'][k]),
                rank_minus_s_len=contrast(float(at['RANK'][k] - at['S_len'][k]),
                                          bv['RANK'][k], bv['S_len'][k]),
                rank_minus_rr=contrast(float(at['RANK'][k] - at['RR'][k]),
                                       bv['RANK'][k], bv['RR'][k]),
                solved_at={p: float(at[p][k]) for p in ('RR', 'S_len', 'RANK', 'ORACLE',
                                                        'PERFECT')},
                s_max=int(ctxs[mode][n]['result']['s_max']),
                n=int(ctxs[mode][n]['result']['n']))
        result[mode]['primary_per_bank'] = per_bank
        result[mode]['s_len_curve'] = dict(
            budget=[round(g / ctxs[mode][banks[0]]['n'], 4) for g in ctxs[mode][banks[0]]['grid']],
            note='S_len is the same order in both modes; per-bank curves are in each bank result')
    result['compute'] = dict(
        host=os.uname().nodename, wall_seconds=time.monotonic() - started,
        cpu_seconds=time.process_time() - cpu0,
        peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        gpu_seconds=0, lean_processes=0, api_calls=0, gpu=False, lean=False)
    if out:
        Path(out).write_text(json.dumps(result, default=float) + '\n')
    return result


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_inputs():
    """Re-verify 268's input pins and the code hashes before the run."""
    proc = subprocess.run([sys.executable, str(REF_CHECK)], capture_output=True, text=True)
    if proc.returncode != 0:
        raise SystemExit('268 check_freeze failed: %s%s' % (proc.stdout, proc.stderr))
    print(proc.stdout.strip())
    print('reference analysis.json sha256', sha(REFERENCE))
    print('reference inputs.json  sha256', sha(REFERENCE_INPUTS))
    return 0


def self_test():
    rng = np.random.default_rng(11)
    n = 14
    Y = rng.random((n, sr.POOL)) < rng.random(n)[:, None] * 0.7
    test = dict(name='self-test', n=n, names=['t%d' % i for i in range(n)], Y=Y,
                L=rng.random((n, sr.POOL)) * 100, T=np.zeros((n, sr.POOL), bool),
                prompt_chars=rng.random(n) * 100, s=Y.sum(1),
                report=dict(incomplete_excluded=[], verdict_kinds={},
                            input_sha256={'bank.json': 'x', 'protocol.json': 'y'}))
    score = test['s'].astype(float) + rng.normal(0, .3, n)
    ctx = add_slen(sr.replay(test, score, 'within'), test['prompt_chars'])
    grid = np.asarray(ctx['grid'])
    for p in ('RR', 'RANK', 'S_len'):
        assert np.all(np.diff(np.asarray(ctx['curves'][p])) >= -1e-9), p
    assert ctx['result']['solved_at']['S_len']['1'] == ctx['result']['solved_at']['RR']['1']
    boot = bootstrap_len({'self-test': ctx}, ['self-test'], boot_reps=25)
    assert boot['vals']['S_len']['0.5'].shape == (25,)
    k = bkey(PRIMARY)
    c = contrast(float(ctx['result']['solved_at']['RANK'][k] - ctx['result']['solved_at']['S_len'][k]),
                 boot['vals']['RANK'][k], boot['vals']['S_len'][k])
    assert c['draws_n'] == 25 and c['low95'] <= c['high95']
    txt = reading('within', dict(point=48.0, low95=30.0, high95=60.0),
                  dict(point=23.0, low95=11.0, high95=34.0),
                  dict(point=71.0, low95=58.0, high95=83.0))
    assert txt.startswith('The learned score adds') and '67.6%' in txt
    assert reading('within', dict(point=-5.0, low95=-9.0, high95=-1.0),
                   dict(point=-20.0, low95=-30.0, high95=-10.0),
                   dict(point=-25.0, low95=-40.0, high95=-9.0)).startswith('The free length order beats')
    assert reading('within', dict(point=10.0, low95=2.0, high95=20.0),
                   dict(point=2.0, low95=-3.0, high95=7.0),
                   dict(point=12.0, low95=4.0, high95=21.0)).startswith('The learned score is not')
    print('sealed_length self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('phase', choices=('check-inputs', 'run', 'self-test'))
    ap.add_argument('--cache', default=str(CACHE))
    ap.add_argument('--out')
    ap.add_argument('--banks', default=','.join(BANKS))
    ap.add_argument('--boot', type=int, default=BOOT)
    a = ap.parse_args()
    if a.phase == 'self-test':
        return self_test()
    if a.phase == 'check-inputs':
        return check_inputs()
    banks = [x for x in a.banks.split(',') if x]
    if any(x not in BANKS for x in banks):
        ap.error('unknown bank')
    if a.boot != BOOT:
        ap.error('run uses the frozen bootstrap count')
    res = analyse(banks, cache=a.cache, boot_reps=a.boot, out=a.out)
    print(json.dumps({m: {k: res[m]['primary'][k] for k in
                          ('s_len_minus_rr', 'rank_minus_s_len', 'rank_minus_rr', 'reading')}
                      for m in MODES}, default=float)[:3000])
    return 0


if __name__ == '__main__':
    sys.exit(main())
