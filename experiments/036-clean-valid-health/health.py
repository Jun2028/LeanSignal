#!/usr/bin/env python3
"""Clean miniF2F-valid bank: text-only corruption screen, health report and frozen decision rules.

  screen --run R --out F                    text only: reads gen/valid, never verify/ (no outcome)
  report --run R --simulation S --out F     every sample labelled: acceptance, primary-bank rule,
                                            samples-per-theorem rule (theorem-level bootstrap)
  --self-test                               synthetic checks of the rules

Rules and thresholds are frozen in PLAN.md beside this file. Writes counts, rates and hashes;
no prompt, proof or model text. Valid only: the test split is sealed and never opened.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
from collections import Counter

for _var in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(_var, '2')

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'experiments' / '005-valid-bank'))
import early_abort as ea  # noqa: E402
from bank_report import degeneracy, pass_at_k, quantiles  # noqa: E402  (005's frozen definitions)

SAMPLES = 16
PREFIX = 4096
# Corruption screen (text only)
SCREEN = dict(truncation_rate=0.10, loop_rate=0.05, garbage_rate=0.05, duplicate_rate=0.05,
              clustered_theorem_share=0.05)
CLUSTER_MIN = 8            # a theorem is "clustered" with >= 8 of 16 samples looping or with a garbage window
# Acceptance (with verdicts)
PASS16_MIN = 0.70
TRIVIAL = ('mathd_numbertheory_132', 'mathd_numbertheory_188', 'mathd_algebra_73',
           'induction_divisibility_3divnto3m2n')   # 0/16 in the corrupted bank (005 dev log)
TRIVIAL_MIN_SOLVED = 3
# Primary-bank rule (on internal_signals.py simulate output)
FLOOR_MAX = 0.90
POWER_MIN = 0.80
MODEST_AUROC = 0.70
# Samples-per-theorem rule
BOOT, SEED = 2000, 0
HEADROOM_HALF_WIDTH_MAX = 0.15


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_rows(path):
    """Complete JSONL rows (a file may still be growing: a partial last line is ignored)."""
    data = path.read_bytes()
    data = data[:data.rfind(b'\n') + 1]
    return [json.loads(x) for x in data.splitlines() if x.strip()], hashlib.sha256(data).hexdigest()


def valid_names(run):
    return sorted(t['name'] for t in json.loads((run / 'bank.json').read_text())['theorems'] if t['split'] == 'valid')


# ------------------------------------------------------------------ screen
def screen_rows(run):
    """Per-sample text measures from gen/valid only."""
    rows, hashes = [], {}
    for name in valid_names(run):
        path = run / 'gen' / 'valid' / (name + '.jsonl')
        if not path.exists():
            continue
        gens, h = read_rows(path)
        hashes['gen/valid/%s.jsonl' % name] = h
        seen = set()
        for g in sorted(gens, key=lambda g: g['sample']):
            loop, onset = degeneracy(g)
            key = hashlib.sha256(json.dumps(g['token_ids']).encode()).hexdigest()
            rows.append(dict(theorem=name, sample=g['sample'], tokens=g['output_tokens'],
                             truncated=g['finish_reason'] != 'stop', loop=loop, garbage_onset=onset,
                             duplicate=key in seen))
            seen.add(key)
    return rows, hashes


def screen_verdict(rows, n_theorems_bank):
    n = len(rows)
    by = {}
    for r in rows:
        by.setdefault(r['theorem'], []).append(r)
    complete = {k: v for k, v in by.items() if len(v) == SAMPLES}
    flagged = {k: sum(r['loop'] or r['garbage_onset'] is not None for r in v) for k, v in complete.items()}
    total_tok = sum(r['tokens'] for r in rows)
    m = dict(samples=n, theorems_started=len(by), theorems_complete=len(complete),
             theorems_in_bank=n_theorems_bank,
             truncation_rate=sum(r['truncated'] for r in rows) / max(1, n),
             loop_rate=sum(r['loop'] for r in rows) / max(1, n),
             garbage_rate=sum(r['garbage_onset'] is not None for r in rows) / max(1, n),
             duplicate_rate=sum(r['duplicate'] for r in rows) / max(1, n),
             clustered_theorems=sum(v >= CLUSTER_MIN for v in flagged.values()),
             clustered_theorem_share=sum(v >= CLUSTER_MIN for v in flagged.values()) / max(1, len(complete)),
             flagged_per_complete_theorem_histogram={str(k): v for k, v in sorted(Counter(flagged.values()).items())},
             garbage_onset_tokens=quantiles([r['garbage_onset'] for r in rows if r['garbage_onset'] is not None]),
             output_tokens=quantiles([r['tokens'] for r in rows]),
             truncated_token_share=sum(r['tokens'] for r in rows if r['truncated']) / max(1, total_tok),
             token_share_beyond_prefix=sum(max(0, r['tokens'] - PREFIX) for r in rows) / max(1, total_tok),
             samples_reaching_prefix=sum(r['tokens'] > PREFIX for r in rows))
    checks = {k: dict(value=m[k], max=v, ok=m[k] <= v) for k, v in SCREEN.items()}
    return m, checks, all(c['ok'] for c in checks.values())


# ------------------------------------------------------------------ report
def labels(run):
    """Final label per sample: the last verify row (frozen 016 policy). Missing rows are an error."""
    out, hashes = {}, {}
    for name in valid_names(run):
        rows, h = read_rows(run / 'verify' / 'valid' / (name + '.jsonl'))
        hashes['verify/valid/%s.jsonl' % name] = h
        for r in rows:
            out[(name, r['sample'])] = r
    return out, hashes


def acceptance(theorems, screen_ok):
    succ = {t.name: sum(s.success for s in t.samples) for t in theorems}
    p16 = sum(pass_at_k(SAMPLES, c, 16) for c in succ.values()) / len(succ)
    trivial = {n: succ.get(n) for n in TRIVIAL}
    checks = dict(screen=dict(ok=screen_ok),
                  pass_at_16=dict(value=p16, min=PASS16_MIN, ok=p16 >= PASS16_MIN),
                  trivial_solved=dict(successes=trivial, solved=sum(bool(c) for c in trivial.values()),
                                      min=TRIVIAL_MIN_SOLVED,
                                      ok=sum(bool(c) for c in trivial.values()) >= TRIVIAL_MIN_SOLVED))
    hist = Counter(succ.values())
    desc = dict(pass_at_k={str(k): sum(pass_at_k(SAMPLES, c, k) for c in succ.values()) / len(succ)
                           for k in (1, 4, 16)},
                success_count_histogram={str(k): hist[k] for k in sorted(hist)},
                never=hist[0], always=hist[SAMPLES], strictly_between=sum(0 < c < SAMPLES for c in succ.values()))
    return checks, all(c['ok'] for c in checks.values()), desc


def nearest_power(sim, a, m):
    row = sim['power'].get('%.2f' % a)
    if not row:
        return None, None
    sizes = sorted(int(k) for k in row)
    k = min(sizes, key=lambda s: abs(s - m))  # 025's lookup (ties go to the smaller size)
    return row[str(k)]['power'], k


def primary_rule(sim, accepted, m):
    floor = sim['floor']['auroc']
    p_floor, k_floor = nearest_power(sim, floor, m) if floor is not None else (None, None)
    p_mod, k_mod = nearest_power(sim, MODEST_AUROC, m)
    checks = dict(accepted=dict(ok=accepted),
                  floor=dict(value=floor, max=FLOOR_MAX, ok=floor is not None and floor <= FLOOR_MAX),
                  power_at_floor=dict(value=p_floor, simulated_size=k_floor, min=POWER_MIN,
                                      ok=p_floor is not None and p_floor >= POWER_MIN),
                  power_at_modest=dict(auroc=MODEST_AUROC, value=p_mod, simulated_size=k_mod, min=POWER_MIN,
                                       ok=p_mod is not None and p_mod >= POWER_MIN))
    ok = all(c['ok'] for c in checks.values())
    return dict(mixed_at_risk=m, checks=checks, minif2f_stays_primary=ok,
                verdict='miniF2F-valid stays primary' if ok else
                'miniF2F-valid is not primary: ProofNet# valid becomes primary if it passes the same rule')


def mixed_at_risk(theorems, idx=None, p=PREFIX):
    idx = range(len(theorems)) if idx is None else idx
    out = 0
    for i in idx:
        ys = [s.success for s in theorems[i].samples if s.length > p]
        out += 0 < sum(ys) < len(ys)
    return out


def samples_rule(theorems, sim, boot=BOOT, seed=SEED):
    hr = ea.headroom(theorems, boot=boot, seed=seed, random_seeds=1)
    iv = hr['bootstrap']['headroom'][PREFIX]
    half = (iv['high'] - iv['low']) / 2
    rng = np.random.default_rng(seed)
    n = len(theorems)
    ms = [mixed_at_risk(theorems, rng.integers(0, n, n)) for _ in range(boot)]
    m_low = float(np.percentile(ms, 2.5))
    p_low, k = nearest_power(sim, MODEST_AUROC, m_low)
    checks = dict(headroom_interval=dict(low=iv['low'], high=iv['high'], half_width=half,
                                         max=HEADROOM_HALF_WIDTH_MAX, ok=half <= HEADROOM_HALF_WIDTH_MAX),
                  power_at_low_mixed=dict(mixed_low=m_low, mixed_point=mixed_at_risk(theorems),
                                          auroc=MODEST_AUROC, value=p_low, simulated_size=k, min=POWER_MIN,
                                          ok=p_low is not None and p_low >= POWER_MIN))
    ok = all(c['ok'] for c in checks.values())
    return dict(resamples=boot, seed=seed, checks=checks, sixteen_suffice=ok,
                verdict='16 samples per theorem suffice' if ok else '16 samples per theorem do not suffice')


def report(a):
    names = valid_names(a.run)
    srows, ghash = screen_rows(a.run)
    smetrics, schecks, sok = screen_verdict(srows, len(names))
    lab, vhash = labels(a.run)
    missing = [(r['theorem'], r['sample']) for r in srows if (r['theorem'], r['sample']) not in lab]
    if len(srows) != len(names) * SAMPLES or missing:
        raise SystemExit('bank incomplete: %d of %d generated, %d without a verdict'
                         % (len(srows), len(names) * SAMPLES, len(missing)))
    theorems, bank = ea.load_bank(a.run, 'valid', SAMPLES)
    sim_doc = json.loads(a.simulation.read_text())
    sim = sim_doc['simulation']
    if sim_doc['bank']['input_sha256'] != bank['input_sha256']:
        raise SystemExit('the simulation was run on different inputs')
    acc_checks, accepted, desc = acceptance(theorems, sok)
    m = mixed_at_risk(theorems)
    if m != sim['pool_mixed_theorems']:
        raise SystemExit('mixed at-risk count differs from the simulation')
    kinds = Counter(lab[(r['theorem'], r['sample'])]['kind'] for r in srows)
    passed = {(r['theorem'], r['sample']): lab[(r['theorem'], r['sample'])].get('passed') is True for r in srows}
    tok = lambda f: quantiles([r['tokens'] for r in srows if f(r)])  # noqa: E731
    trunc = [r for r in srows if r['truncated']]
    out = dict(
        split='valid', theorems=len(names), samples=len(srows),
        screen=dict(metrics=smetrics, checks=schecks, passed=sok),
        verdict_kinds=dict(sorted(kinds.items())),
        acceptance=dict(checks=acc_checks, accepted=accepted, **desc),
        output_tokens=dict(passed=tok(lambda r: passed[(r['theorem'], r['sample'])]),
                           failed_not_truncated=tok(lambda r: not passed[(r['theorem'], r['sample'])]
                                                    and not r['truncated'])),
        verified_and_degenerate=sum(passed[(r['theorem'], r['sample'])] and
                                    (r['loop'] or r['garbage_onset'] is not None) for r in srows),
        truncated=dict(count=len(trunc), rate=len(trunc) / len(srows),
                       token_share=smetrics['truncated_token_share'],
                       looping=sum(r['loop'] for r in trunc),
                       loop_rate=sum(r['loop'] for r in trunc) / max(1, len(trunc)),
                       with_garbage=sum(r['garbage_onset'] is not None for r in trunc)),
        reference_4096=sim['reference'],
        simulation_floor=sim['floor'],
        primary_bank=primary_rule(sim, accepted, m),
        samples_per_theorem=samples_rule(theorems, sim, boot=a.boot),
        inputs=dict(bank_sha256=sha_file(a.run / 'bank.json'), simulation_sha256=sha_file(a.simulation),
                    files_sha256=dict(sorted({**ghash, **vhash}.items()))))
    return out


# ------------------------------------------------------------------ self-test
def self_test():
    S = ea.Sample
    mk = lambda name, spec: ea.Theorem(name, [S(i, L, y, 'verified' if y else 'lean_error', None, 0, 0., 0.)  # noqa
                                              for i, (L, y) in enumerate(spec)], 10)
    t1 = mk('a', [(5000, True)] * 8 + [(6000, False)] * 8)     # mixed at risk
    t2 = mk('b', [(1000, True)] * 16)                          # nothing at risk
    t3 = mk('c', [(5000, False)] * 16)                         # at risk, never
    assert mixed_at_risk([t1, t2, t3]) == 1
    sim = dict(floor=dict(auroc=0.85), power={'0.85': {'6': dict(power=0.9), '18': dict(power=1.0)},
                                              '0.70': {'6': dict(power=0.5), '18': dict(power=0.95)}})
    assert nearest_power(sim, 0.70, 12) == (0.5, 6) and nearest_power(sim, 0.70, 13) == (0.95, 18)
    r = primary_rule(sim, True, 20)
    assert r['minif2f_stays_primary'] and r['checks']['power_at_floor']['simulated_size'] == 18
    assert not primary_rule(sim, True, 5)['minif2f_stays_primary']       # power at 0.70 too low
    assert not primary_rule(sim, False, 20)['minif2f_stays_primary']     # bank not accepted
    sim2 = dict(sim, floor=dict(auroc=0.95))
    assert not primary_rule(sim2, True, 20)['minif2f_stays_primary']     # floor above 0.90
    sim3 = dict(sim, floor=dict(auroc=None))
    assert not primary_rule(sim3, True, 20)['minif2f_stays_primary']     # no floor
    # screen on synthetic rows
    rows = [dict(theorem='x', sample=i, tokens=100, truncated=i == 0, loop=False, garbage_onset=None,
                 duplicate=i == 1) for i in range(16)]
    m, c, ok = screen_verdict(rows, 1)
    assert abs(m['truncation_rate'] - 1 / 16) < 1e-12 and m['duplicate_rate'] == 1 / 16
    assert not ok and not c['duplicate_rate']['ok'] and c['truncation_rate']['ok']
    rows = [dict(r, loop=r['sample'] < 8, duplicate=False, truncated=False) for r in rows]
    m, c, ok = screen_verdict(rows, 1)
    assert m['clustered_theorems'] == 1 and not c['clustered_theorem_share']['ok']
    # acceptance: pass@16 and the trivial theorems
    ths = [mk(n, [(100, True)] + [(100, False)] * 15) for n in TRIVIAL] + [mk('z', [(100, False)] * 16)]
    checks, acc, desc = acceptance(ths, True)
    assert abs(checks['pass_at_16']['value'] - 0.8) < 1e-12 and checks['trivial_solved']['solved'] == 4 and acc
    ths[0] = mk(TRIVIAL[0], [(100, False)] * 16)
    ths[1] = mk(TRIVIAL[1], [(100, False)] * 16)
    checks, acc, _ = acceptance(ths, True)
    assert not acc and not checks['trivial_solved']['ok'] and not checks['pass_at_16']['ok']
    print('self-test passed')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', nargs='?', choices=('screen', 'report'))
    ap.add_argument('--self-test', action='store_true')
    ap.add_argument('--run', type=Path)
    ap.add_argument('--simulation', type=Path)
    ap.add_argument('--out', type=Path)
    ap.add_argument('--boot', type=int, default=BOOT)
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not (a.command and a.run and a.out):
        ap.error('a command, --run and --out are required')
    t0, c0 = time.monotonic(), time.process_time()
    if a.command == 'screen':
        rows, hashes = screen_rows(a.run)
        m, checks, ok = screen_verdict(rows, len(valid_names(a.run)))
        out = dict(split='valid', reads='gen/valid only (no verify file opened)', metrics=m, checks=checks,
                   passed=ok, inputs=dict(bank_sha256=sha_file(a.run / 'bank.json'),
                                          files_sha256=dict(sorted(hashes.items()))))
    else:
        out = report(a)
    out = dict(script='experiments/036-clean-valid-health/health.py', command=a.command, run=str(a.run), **out)
    out['compute'] = dict(host=os.uname().nodename, wall_seconds=time.monotonic() - t0,
                          cpu_seconds=time.process_time() - c0,
                          peak_rss_mb=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                          gpu_seconds=0, lean_processes=0, api_calls=0)
    a.out.write_text(json.dumps(out, indent=1, default=float) + '\n')
    brief = {k: v for k, v in out.items() if k not in ('inputs',)}
    if a.command == 'report':
        brief = {k: out[k] for k in ('screen', 'acceptance', 'primary_bank', 'samples_per_theorem', 'truncated')}
        brief['screen'] = dict(passed=out['screen']['passed'])
    print(json.dumps(brief, indent=1, default=float))


if __name__ == '__main__':
    sys.exit(main())
