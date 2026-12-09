#!/usr/bin/env python3
"""Machine-readable health report of the study 002 miniF2F-valid rollout bank.

Reads gen/valid and verify/valid of a run directory and writes counts, length
quantiles and input hashes; no prompt, proof or model text. Valid only: the
test split is sealed and this script never opens it.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from collections import Counter

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
from rollouts import read_jsonl  # noqa: E402

SAMPLES = 16
LOOP_TAIL, LOOP_DISTINCT = 2000, 100       # a loop: < 100 distinct token ids in the last 2,000
GARBAGE_WINDOW, GARBAGE_SHARE = 600, 0.75  # garbage: a 600-char window >= 75% digits, parens, '=' or spaces


def degeneracy(g):
    """(loop, garbage onset in output tokens or None) for one generated sample."""
    ids, text = g['token_ids'], g['text']
    loop = len(ids) >= LOOP_TAIL and len(set(ids[-LOOP_TAIL:])) < LOOP_DISTINCT
    for i in range(0, max(1, len(text) - GARBAGE_WINDOW), 100):
        w = text[i:i + GARBAGE_WINDOW]
        if len(w) == GARBAGE_WINDOW and sum(c in '0123456789() =' for c in w) / GARBAGE_WINDOW >= GARBAGE_SHARE:
            return loop, round(i / len(text) * g['output_tokens'])
    return loop, None


def quantiles(xs):
    xs = sorted(xs)
    if not xs:
        return None
    pick = lambda q: xs[min(len(xs) - 1, int(q * len(xs)))]
    return dict(n=len(xs), mean=round(sum(xs) / len(xs), 1), p10=pick(.1), p25=pick(.25), p50=pick(.5),
                p75=pick(.75), p90=pick(.9), max=xs[-1])


def pass_at_k(n, c, k):
    """Unbiased pass@k from n samples with c successes (Chen et al. 2021)."""
    if n - c < k:
        return 1.0
    prob = 1.0
    for i in range(n - c + 1, n + 1):
        prob *= 1 - k / i
    return 1 - prob


def merged_labels(samples, recheck_path):
    """Labels under 016's frozen merge rule: last re-check verdict for the code hash; else a first-pass
    row with a policy field or a kind other than timeout/verified; else not yet labelled."""
    recheck = {}
    for r in read_jsonl(recheck_path):
        recheck[r['code_sha256']] = r
    labels = {}
    for r in samples:
        v = r['first_row']
        if v is None:
            lab = None
        elif v.get('code_sha256') in recheck:
            lab = recheck[v['code_sha256']]['kind']
        elif 'policy' in v or v['kind'] not in ('timeout', 'verified'):
            lab = v['kind']
        else:
            lab = None
        labels[(r['theorem'], r['sample'])] = lab
    kinds = Counter('not_yet_labelled' if k is None else k for k in labels.values())
    by_theorem = {}
    for (name, _), lab in labels.items():
        by_theorem.setdefault(name, []).append(lab)
    full = {n: ls for n, ls in by_theorem.items() if len(ls) == SAMPLES and None not in ls}
    hist = Counter(sum(k == 'verified' for k in ls) for ls in full.values())
    flips = Counter((r['first_row']['kind'], labels[(r['theorem'], r['sample'])]) for r in samples
                    if r['first_row'] and r['first_row'].get('code_sha256') in recheck)
    return dict(recheck_rows=len(recheck), recheck_sha256=hashlib.sha256(recheck_path.read_bytes()).hexdigest(),
                kinds=dict(sorted(kinds.items())),
                first_pass_to_recheck={'%s->%s' % k: v for k, v in sorted(flips.items())},
                theorems_fully_labelled=len(full),
                success_count_histogram={str(k): hist[k] for k in sorted(hist)},
                strictly_between=sum(0 < k < SAMPLES for k in (sum(x == 'verified' for x in ls) for ls in full.values())))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--recheck', type=Path, help="record 016's verify-recheck/valid/checks.jsonl (merge rule in "
                                                "experiments/016-verifier-timeouts/PLAN.md)")
    a = p.parse_args()
    bank = [t['name'] for t in json.loads((a.run / 'bank.json').read_text())['theorems'] if t['split'] == 'valid']
    hashes, theorems, samples = {}, [], []
    first_timeouts = 0
    for name in sorted(bank):
        g_path, v_path = a.run / 'gen' / 'valid' / (name + '.jsonl'), a.run / 'verify' / 'valid' / (name + '.jsonl')
        for path in (g_path, v_path):
            if path.exists():
                hashes[str(path.relative_to(a.run))] = hashlib.sha256(path.read_bytes()).hexdigest()
        vrows = read_jsonl(v_path)
        ver = {r['sample']: r for r in vrows}  # last row per sample is its verdict
        first = {}
        for r in vrows:
            first.setdefault(r['sample'], r)
        first_timeouts += sum(r['kind'] == 'timeout' for r in first.values())
        gens = read_jsonl(g_path)
        rows = []
        for g in gens:
            v = ver.get(g['sample'])
            loop, onset = degeneracy(g)
            rows.append(dict(theorem=name, sample=g['sample'], tokens=g['output_tokens'], loop=loop,
                             first_row=v,
                             garbage_onset=onset, degenerate=loop or onset is not None or g['finish_reason'] != 'stop',
                             truncated=g['finish_reason'] != 'stop',
                             verdict=None if v is None else v['kind'],
                             passed=None if v is None else v['passed'],
                             verify_seconds=None if v is None else v.get('wall_seconds')))
        samples += rows
        checked = [r for r in rows if r['passed'] is not None]
        theorems.append(dict(name=name, generated=len(rows), checked=len(checked),
                             verified=sum(r['passed'] is True for r in rows),
                             timeouts=sum(r['verdict'] == 'timeout' for r in rows),
                             truncated=sum(r['truncated'] for r in rows),
                             degenerate=sum(r['degenerate'] for r in rows)))
    complete = [t for t in theorems if t['generated'] == SAMPLES and t['checked'] + t['timeouts'] == SAMPLES]
    hist = {}
    for t in complete:
        hist[t['verified']] = hist.get(t['verified'], 0) + 1
    between = [t for t in complete if 0 < t['verified'] < SAMPLES]
    verdicts = {}
    for r in samples:
        key = 'not_checked' if r['verdict'] is None else r['verdict']
        verdicts[key] = verdicts.get(key, 0) + 1
    checked = [r for r in samples if r['passed'] is not None]
    report = dict(merged_labels=merged_labels(samples, a.recheck) if a.recheck else None,
        
        split='valid', samples_per_theorem=SAMPLES, theorems_in_bank=len(bank),
        samples_expected=len(bank) * SAMPLES, samples_generated=len(samples), samples_checked=len(checked),
        verdicts=dict(sorted(verdicts.items())), first_attempt_timeouts=first_timeouts,
        theorems_complete=len(complete),
        complete_theorems=dict(
            success_count_histogram={str(k): hist[k] for k in sorted(hist)},
            never_solved=hist.get(0, 0), always_solved=hist.get(SAMPLES, 0), strictly_between=len(between),
            between_with_2_successes_and_2_failures=sum(2 <= t['verified'] <= SAMPLES - 2 for t in between),
            samples_in_between_theorems=SAMPLES * len(between),
            failures_in_between_theorems=sum(SAMPLES - t['verified'] for t in between),
            pass_at_1=round(sum(t['verified'] for t in complete) / max(1, SAMPLES * len(complete)), 4),
            pass_at_k={str(k): round(sum(pass_at_k(SAMPLES, t['verified'], k) for t in complete)
                                     / max(1, len(complete)), 4) for k in (1, 4, 16)}),
        degeneracy=dict(
            definition='degenerate = truncated, or a loop (<%d distinct ids in the last %d tokens), or a %d-char '
                       'window >= %.0f%% digits/parens/=/spaces' % (LOOP_DISTINCT, LOOP_TAIL, GARBAGE_WINDOW,
                                                                     100 * GARBAGE_SHARE),
            samples_degenerate=sum(r['degenerate'] for r in samples),
            truncated_that_loop=sum(r['truncated'] and r['loop'] for r in samples),
            samples_with_garbage=sum(r['garbage_onset'] is not None for r in samples),
            garbage_onset_tokens=quantiles([r['garbage_onset'] for r in samples if r['garbage_onset'] is not None]),
            verified_and_degenerate=sum(r['degenerate'] and r['passed'] is True for r in samples),
            per_theorem_histogram_generation_complete={str(k): v for k, v in sorted(Counter(
                t['degenerate'] for t in theorems if t['generated'] == SAMPLES).items())}),
        truncation_rate=round(sum(r['truncated'] for r in samples) / max(1, len(samples)), 4),
        output_tokens=dict(all=quantiles([r['tokens'] for r in samples]),
                           passed=quantiles([r['tokens'] for r in checked if r['passed']]),
                           failed=quantiles([r['tokens'] for r in checked if not r['passed']]),
                           failed_not_truncated=quantiles([r['tokens'] for r in checked
                                                           if not r['passed'] and not r['truncated']]),
                           in_between_passed=quantiles([r['tokens'] for r in checked if r['passed'] and
                                                        r['theorem'] in {t['name'] for t in between}]),
                           in_between_failed=quantiles([r['tokens'] for r in checked if r['passed'] is False and
                                                        r['theorem'] in {t['name'] for t in between}])),
        verify_wall_seconds=quantiles([round(r['verify_seconds'], 1) for r in samples if r['verify_seconds']]),
        theorems=theorems, input_sha256=hashes)
    a.out.write_text(json.dumps(report, indent=1) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k not in ('theorems', 'input_sha256')}, indent=1))


if __name__ == '__main__':
    main()
