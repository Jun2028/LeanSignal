"""122: compare the independent recomputation with the frozen outputs.

usage: python3 compare.py WORK_DIR REPO_ROOT OUT.json OUT.md [REPRO_JSON ALLOC_SUFFIX]

Tolerance. Points are deterministic given the inputs (except allocation,
whose 500 replay orders come from a different random stream here, and B3,
whose baseline implementation is independent): they must agree to 1e-3.
Interval bounds come from 2,000 bootstrap resamples drawn from another
random stream: they must agree within 3 Monte Carlo standard errors of a
percentile, se_q = SE * sqrt(p(1-p)/B) / phi(z_p), with SE = width / (2 z).
Allocation points must agree within 3 standard deviations of the
order-sampling spread (three order seeds here), plus the bound tolerance.
"""
import json
import math
import sys

import numpy as np

B = 2000


def phi(z):
    return math.exp(-z * z / 2) / math.sqrt(2 * math.pi)


def bound_tol(lo, hi, level):
    z = {0.90: 1.6449, 0.95: 1.96}[level]
    p = (1 - level) / 2
    se = (hi - lo) / (2 * z)
    return 3 * se * math.sqrt(p * (1 - p) / B) / phi(z)


rows = []


def add(prover, item, frozen, mine, tol, note=''):
    diff = mine - frozen
    ok = abs(diff) <= tol + 1e-12
    rows.append(dict(prover=prover, item=item, frozen=frozen, mine=mine, diff=diff, tol=tol,
                     status='reproduced' if ok else 'DIFFERS', note=note))


def add_interval(prover, item, f_point, f_lo, f_hi, m_point, m_lo, m_hi, level=0.95, point_tol=1e-3, note=''):
    add(prover, item, f_point, m_point, point_tol, note)
    t = bound_tol(f_lo, f_hi, level)
    add(prover, item + ' lower %d%%' % round(level * 100), f_lo, m_lo, t + (point_tol if point_tol > 1e-3 else 0), note)
    add(prover, item + ' upper %d%%' % round(level * 100), f_hi, m_hi, t + (point_tol if point_tol > 1e-3 else 0), note)


def main(work, repo, out_json, out_md, repro='repro3.json', suffix=''):
    r = json.load(open(f'{work}/{repro}'))
    alloc = {p: [json.load(open(f'{work}/alloc-{p}{x}.json')) for x in (suffix, '-s1', '-s2')]
             for p in ('goedel', 'deepseek')}
    g = json.load(open(f'{repo}/experiments/051-test-confirmation/test.json'))
    d = json.load(open(f'{repo}/experiments/107-deepseek-test/test.json'))
    e = json.load(open(f'{repo}/experiments/107-deepseek-test/test-extension.json'))
    for prover, F, M in (('Goedel', g, r['goedel']), ('DeepSeek', d, r['deepseek'])):
        c = M['counts_eval']
        fb = F['between']
        add(prover, 'never solved', fb['never'], c['never'], 0)
        add(prover, 'always solved', fb['always'], c['always'], 0)
        add(prover, 'mixed', 244 - fb['never'] - fb['always'], c['mixed'], 0)
        add(prover, 'pass@16', fb['solvable'] / 244, c['pass@16'], 1e-9)
        for part, FF, MM in (('', F, M), ('unlisted 160: ', F['public'], M['public'])):
            for k in ('confidence', 'probe'):
                fs, ms = FF['within'][k]['stats'], MM['within'][k]
                lab = part + ('DeepConf lowest group' if k == 'confidence' else 'centred probe')
                add(prover, lab + ': mixed theorems at risk', fs['mixed_theorems'], ms['mixed_theorems'], 0)
                add(prover, lab + ': pairs', fs['pairs'], ms['pairs'], 0)
                add(prover, lab + ': at-risk samples', fs['samples'], ms['samples'], 0)
                add_interval(prover, lab + ' within AUROC', fs['within'], fs['low90'], fs['high90'],
                             ms['within'], ms['ci90'][0], ms['ci90'][1], level=0.90)
            fb, mb = FF['between'], MM['between']
            keys = [('prompt', 'prompt'), ('statement', 'statement'),
                    ('statement_text', 'statement_text_aligned'),
                    ('prompt_minus_statement', 'prompt-statement'),
                    ('prompt_minus_statement_text', 'prompt-statement_text_aligned')]
            if prover == 'Goedel':
                keys += [('base', 'base'), ('prompt_minus_base', 'prompt-base'),
                         ('base_minus_statement_text', 'base-statement_text')]
            for fk, mk in keys:
                note = ''
                if 'statement_text' in fk:
                    note = 'aligned STE (frozen text rule and token regex)'
                if fk == 'base_minus_statement_text':
                    note = 'independent STE'
                fv, mv = fb[fk], mb[mk]
                ptol = 1e-3 if fk != 'base_minus_statement_text' else 0.005
                add_interval(prover, part + 'between ' + fk, fv['point'], fv['low95'], fv['high95'],
                             mv['point'], mv['ci95'][0], mv['ci95'][1], point_tol=ptol, note=note)
            if not part:
                for fk, mk in (('statement_text', 'statement_text'), ('prompt_minus_statement_text', 'prompt-statement_text')):
                    fv, mv = fb[fk], mb[mk]
                    add_interval(prover, 'between ' + fk + ' (independent STE)', fv['point'], fv['low95'], fv['high95'],
                                 mv['point'], mv['ci95'][0], mv['ci95'][1], point_tol=1e-3,
                                 note='my own reading of the plan text')
                for k in ('prompt', 'statement'):
                    v = fb['never_vs_mixed'][k]
                    add(prover, 'never vs mixed ' + k, v['point'] if isinstance(v, dict) else v,
                        mb['never_vs_mixed'][k], 1e-3)
                wf, mw = fb['within_family'], mb['within_family']
                for fk, mk in (('prompt', 'prompt'), ('prompt_minus_statement', 'prompt-statement'),
                               ('prompt_minus_statement_text', 'prompt-statement_text_aligned')):
                    add_interval(prover, 'within family ' + fk, wf[fk]['point'], wf[fk]['low95'], wf[fk]['high95'],
                                 mw[mk]['point'], mw[mk]['ci95'][0], mw[mk]['ci95'][1])
        # allocation
        A = alloc[prover.lower()]
        fa = F['alloc']['comparisons']
        m1 = [k for k in F['alloc']['solved'] if k.startswith('M1')][0]
        add(prover, 'allocation all-16 cost (M tokens)', F['alloc']['all16_cost'] / 1e6,
            A[0]['all16_cost'] / 1e6, 3 * np.std([a['all16_cost'] for a in A], ddof=1) / 1e6 + 0.02,
            'order stream differs')
        for fr in ('0.1', '0.2', '0.3'):
            for a, b, key in (('M1', 'U', f'{m1}_over_U@{fr}'), ('M1', 'S+L', f'{m1}_over_S+L@{fr}')):
                vals = [x['comparisons'][f'{a}-{b}@{fr}'] for x in A]
                pts = [v['point'] for v in vals]
                sd = np.std(pts, ddof=1)
                fv = fa[key]
                lab = f'allocation {a} minus {b} at {int(float(fr) * 100)}%'
                add(prover, lab, fv['point'], pts[0], 3 * sd, 'seed-0 orders; tol = 3 x SD over 3 order seeds')
                for i, side in ((0, 'lower'), (1, 'upper')):
                    t = bound_tol(fv['low95'], fv['high95'], 0.95) + 3 * sd
                    add(prover, lab + f' {side} 95%', fv['low95' if i == 0 else 'high95'],
                        vals[0]['ci95'][i], t, 'seed-0 orders')
    # cross-prover rows (107 extension)
    cp, mb = e['cross_prover']['rows'], r['deepseek']['between']
    for fk, mk in (('goedel', 'goedel_state'), ('prompt_minus_goedel', 'prompt-goedel_state'),
                   ('qwen', 'qwen_state'), ('prompt_minus_qwen', 'prompt-qwen_state'),
                   ('goedel_pass_rate', 'goedel_pass_rate'),
                   ('prompt_minus_goedel_pass_rate', 'prompt-goedel_pass_rate')):
        add_interval('DeepSeek', 'cross-prover ' + fk, cp[fk]['point'], cp[fk]['low95'], cp[fk]['high95'],
                     mb[mk]['point'], mb[mk]['ci95'][0], mb[mk]['ci95'][1])
    ov, mo = e['cross_prover']['never_overlap'], r['deepseek']['never_overlap']
    add('DeepSeek', 'never solved by both provers', ov['both'], mo['both'], 0)
    n_ok = sum(x['status'] == 'reproduced' for x in rows)
    json.dump(dict(rows=rows, reproduced=n_ok, total=len(rows)), open(out_json, 'w'), indent=1)
    with open(out_md, 'w') as f:
        f.write('| prover | number | frozen | recomputed | difference | tolerance | status | note |\n')
        f.write('| --- | --- | ---: | ---: | ---: | ---: | --- | --- |\n')
        for x in rows:
            f.write('| %s | %s | %.4f | %.4f | %+.4f | %.4f | %s | %s |\n' % (
                x['prover'], x['item'], x['frozen'], x['mine'], x['diff'], x['tol'], x['status'], x['note']))
    print(n_ok, 'of', len(rows), 'reproduced')
    for x in rows:
        if x['status'] != 'reproduced':
            print(x)


if __name__ == '__main__':
    main(*sys.argv[1:7])
