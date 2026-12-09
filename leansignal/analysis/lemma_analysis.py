#!/usr/bin/env python3
"""Stage A analysis: does agreement between attempts predict kernel-labelled lemma truth?

Phases:
  confidence (CPU) DeepConf-style token confidence over every non-trivial lemma statement's tokens
  analyse    (CPU) lemma table, labels, features, within-theorem AUROCs, the frozen decision
  self-test

Run `analyse` inside the study container (scikit-learn for the text-only model).
The rules here are the ones frozen in experiments/144-lemma-consensus/PLAN.md.
"""
import argparse
import collections
import json
from pathlib import Path
import re

import numpy as np

from leansignal.analysis.internal_signals import paired_within_diff, within_stats
from leansignal.analysis.lemma_extract import normalise, parse_haves, theorem_header_end
from leansignal.analysis.lemma_bank import BANKS, SPLIT, attempts, key_of, lemma_text, load_instances, results
from leansignal.harness.rollouts import read_jsonl

GOEDEL = ['goedel-minif2f', 'goedel-proofnet', 'goedel-leanworkbook']
REPLICATION = 'deepseek-minif2f'
TOKENIZERS = {'goedel': 'models/Goedel-LM__Goedel-Prover-V2-8B/tokenizer.json',
              'deepseek': 'work/vllm/downloads/054-dsp2-7b-tokenizer-a8d9e14/tokenizer.json'}
WINDOW = 8
BOOT = 2000
GO_AUROC, GO_LOW, GO_MARGIN = 0.65, 0.55, 0.05
REPL_AUROC, REPL_LOW = 0.60, 0.50
KILL_UNKNOWN = 0.50
STRATUM_KILL = 0.55


def bytes_to_unicode():
    bs = list(range(ord('!'), ord('~') + 1)) + list(range(ord('¡'), ord('¬') + 1)) + list(range(ord('®'), ord('ÿ') + 1))
    cs = bs[:]
    n = 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return {chr(c): b for b, c in zip(bs, cs)}


def token_bytes(tokenizer_json):
    d = json.load(open(tokenizer_json))
    dec = bytes_to_unicode()
    out = {}
    for tok, i in d['model']['vocab'].items():
        try:
            out[i] = bytes(dec[c] for c in tok)
        except KeyError:
            out[i] = None
    for t in d.get('added_tokens', []):
        out[t['id']] = t['content'].encode()
    return out


def statement_spans(text, code):
    """Char spans in the generated text of each typed have's statement in the final Lean block,
    in the order of parse_haves on the verified code; None where it cannot be aligned."""
    ms = list(re.finditer(r'```lean4\n(.*?)\n```', text, re.DOTALL)) or \
        list(re.finditer(r'```lean4\n(.*?)```', text, re.DOTALL)) or list(re.finditer(r'```lean\n(.*?)```', text, re.DOTALL))
    if not ms:
        return None
    m = ms[-1]
    raw = m.group(1)
    tm = re.search(r'((?:^|\s)theorem\s+.*?:=\s*by)', raw, re.DOTALL)
    if not tm:
        return None
    raw_body_start = m.start(1) + tm.end()
    raw_haves, raw_lines = parse_haves(raw[tm.end():])
    starts = [0]
    for x in raw_lines[:-1]:
        starts.append(starts[-1] + len(x) + 1)
    code_haves, _ = parse_haves(code[theorem_header_end(code):])
    spans, ri = {}, 0
    for ci, h in enumerate(code_haves):
        if h['statement'] is None:
            continue
        target = (h['name'], normalise(lemma_text(h)))
        while ri < len(raw_haves):
            r = raw_haves[ri]
            ri += 1
            if r['statement'] is not None and (r['name'], normalise(lemma_text(r))) == target and 'assign' in r:
                s = raw_body_start + starts[r['line']] + r['col']
                spans[ci] = (s, raw_body_start + r['assign'])
                break
    return spans


def confidence(args):
    family = 'deepseek' if args.bank.startswith('deepseek') else 'goedel'
    tb = token_bytes(TOKENIZERS[family])
    inst = collections.defaultdict(list)
    for r in load_instances(args.work, args.bank):
        if r['nontrivial']:
            inst[(r['theorem'], r['sample'])].append(r)
    run = Path(BANKS[args.bank]['run'])
    feats = Path(BANKS[args.bank]['features'])
    texts = {}
    for gen_path in sorted((run / 'gen' / SPLIT).glob('*.jsonl')):
        for g in read_jsonl(gen_path):
            if (gen_path.stem, g['sample']) in inst:
                texts[(gen_path.stem, g['sample'])] = g
    out, stats = {}, collections.Counter()
    for name, _, sample, code in attempts(args.bank):
        rows = inst.get((name, sample))
        if not rows:
            continue
        g = texts[(name, sample)]
        pieces = [tb.get(t) for t in g['token_ids']]
        npz = feats / ('%s.%d.npz' % (name, sample))
        if any(p is None for p in pieces) or not npz.exists():
            stats['no_tokens'] += len(rows)
            continue
        raw = b''.join(pieces)
        # the stop token (e.g. <|im_end|>) is in token_ids but not in the text
        if not raw.decode('utf-8', errors='replace').startswith(g['text']):
            stats['text_mismatch'] += len(rows)
            continue
        conf = -np.load(npz)['top20_mean_logprob'].astype(float)
        ends = np.cumsum([len(p) for p in pieces])
        spans = statement_spans(g['text'], code) or {}
        for r in rows:
            if r['have'] not in spans:
                stats['unaligned'] += 1
                continue
            s, e = spans[r['have']]
            bs, be = len(g['text'][:s].encode()), len(g['text'][:e].encode())
            t0 = int(np.searchsorted(ends, bs, side='right'))
            t1 = int(np.searchsorted(ends, be - 1, side='right')) + 1
            c = conf[t0:min(t1, len(conf))]
            if len(c) == 0:
                stats['empty'] += 1
                continue
            w = min(WINDOW, len(c))
            windows = np.convolve(c, np.ones(w) / w, mode='valid')
            out[key_of(args.bank, r)] = dict(lowest_window=float(windows.min()), mean=float(c.mean()),
                                             tokens=int(len(c)))
            stats['ok'] += 1
    with open(Path(args.work) / ('confidence-%s.json' % args.bank), 'w') as f:
        json.dump(dict(stats=stats, window=WINDOW, values=out), f)
    print(args.bank, dict(stats))


def instance_label(lines):
    """Label and evidence of one actively checked instance (None if not labelled)."""
    checks = collections.defaultdict(list)
    for r in lines:
        checks[r['check']].append(r)
    if not checks.get('done') or not checks['context'][0]['unambiguous']:
        return None
    own = any(r['result'] == 'ok' for r in checks.get('own', []))
    closed = next((r['tactic'] for r in checks.get('pos', []) if r['result'] == 'ok'), None)
    refuted = next((r['tactic'] for r in checks.get('neg', []) if r['result'] == 'ok'), None)
    vacuous = any(r['result'] == 'ok' for r in checks.get('vac', []))
    situ = next((r['result'] for r in checks.get('situ', [])), None)
    timeouts = sum(r['result'] == 'skipped' for r in lines if 'result' in r)
    label = 'proved' if (own or closed) else 'refuted' if refuted else 'unknown'
    return dict(label=label, own=own, closed=closed is not None, closed_by=closed, refuted_by=refuted,
                vacuous=vacuous, situ_ok=situ == 'ok', skipped_checks=timeouts)


def passing_attempts(bank):
    run = Path(BANKS[bank]['run'])
    out = set()
    for p in (run / 'verify' / SPLIT).glob('*.jsonl'):
        for r in read_jsonl(p):
            if r.get('passed'):
                out.add((p.stem, r['sample']))
    return out


def lemma_table(work, bank):
    inst = [r for r in load_instances(work, bank) if r['nontrivial']]
    res = results(work, bank)
    conf_path = Path(work) / ('confidence-%s.json' % bank)
    conf = json.load(open(conf_path))['values'] if conf_path.exists() else {}
    passing = passing_attempts(bank)
    groups = collections.defaultdict(list)
    for r in inst:
        groups[(r['theorem'], r['norm'])].append(r)
    situ = {}
    for k, lines in res.items():
        s = [x['result'] for x in lines if x['check'] == 'situ']
        if s:
            situ[k] = s[0] == 'ok'
    theorem_pass = collections.Counter(t for t, s in passing)
    rows, status = [], collections.Counter()
    for (thm, norm), rs in groups.items():
        rs.sort(key=lambda r: (r['sample'], r['have']))
        first = {}
        for r in rs:
            first.setdefault(r['sample'], r)
        rep, lab = None, None
        for r in list(first.values()):
            lab = instance_label(res.get(key_of(bank, r), []))
            if lab is not None:
                rep = r
                break
        if rep is None:
            status['unlabelled'] += 1
            continue
        status['labelled'] += 1
        samples = set(first)
        others = [first[s] for s in samples if s != rep['sample']]
        rated = [situ[key_of(bank, o)] for o in others if key_of(bank, o) in situ]
        c = conf.get(key_of(bank, rep), {})
        anchored = None
        if theorem_pass[thm] > 0:
            anchored = sum((thm, s) in passing for s in samples if s != rep['sample'])
        rows.append(dict(bank=bank, theorem=thm, group='%s/%s' % (bank, thm), norm=norm, key=key_of(bank, rep),
                         agreement=len(samples) - 1, attempts=rep['attempts'], anchored=anchored,
                         confidence=c.get('lowest_window', np.nan), confidence_mean=c.get('mean', np.nan),
                         position=rep['position'], length=len(norm.replace(' ', '')),
                         others_rate=(float(np.mean(rated)) if rated else 0.5), **lab))
    return rows, status


def text_model_scores(rows, seed=0):
    """Out-of-fold (5 folds grouped by theorem) TF-IDF char n-gram logistic scores per bank."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    out = np.full(len(rows), np.nan)
    for bank in sorted({r['bank'] for r in rows}):
        idx = np.array([i for i, r in enumerate(rows) if r['bank'] == bank])
        texts = [rows[i]['norm'] for i in idx]
        y = np.array([rows[i]['label'] == 'proved' for i in idx])
        groups = [rows[i]['theorem'] for i in idx]
        for tr, te in GroupKFold(5).split(texts, y, groups):
            if len(set(y[tr])) < 2:
                continue
            vec = TfidfVectorizer(analyzer='char_wb', ngram_range=(1, 4), min_df=2, sublinear_tf=True)
            X = vec.fit_transform([texts[i] for i in tr])
            clf = LogisticRegression(C=1.0, max_iter=2000).fit(X, y[tr])
            out[idx[te]] = clf.decision_function(vec.transform([texts[i] for i in te]))
    return out


def oriented(score, y, g):
    s = within_stats(score, y, g, boot=BOOT)
    if s['within'] is not None and s['within'] < 0.5:
        return -np.asarray(score, float), True
    return np.asarray(score, float), False


BASELINES = ['confidence', 'position', 'length', 'text_model', 'others_rate']


def block(rows, label='proved'):
    """Agreement and every baseline on the given rows: within-theorem AUROC, intervals, differences."""
    if not rows:
        return dict(rows=0)
    y = np.array([r['label'] == label for r in rows])
    g = [r['group'] for r in rows]
    agr = np.array([r['agreement'] for r in rows], float)
    out = dict(rows=len(rows), positives=int(y.sum()), agreement=within_stats(agr, y, g, boot=BOOT))
    best, best_name, best_score = -1, None, None
    for b in BASELINES + ['situ_ok', 'closed']:
        s = np.array([float(r[b]) for r in rows])
        so, flipped = oriented(s, y, g)
        st = within_stats(so, y, g, boot=BOOT)
        st['flipped'] = flipped
        out[b] = st
        if b in BASELINES and st['within'] is not None and st['within'] > best:
            best, best_name, best_score = st['within'], b, so
    out['best_baseline'] = best_name
    if best_name is not None:
        out['agreement_minus_best'] = paired_within_diff(agr, best_score, y, g, boot=BOOT)
    return out


def analyse(args):
    work = Path(args.work)
    tables, statuses = {}, {}
    for bank in GOEDEL + [REPLICATION]:
        if not (work / ('instances-%s.jsonl' % bank)).exists():
            continue
        tables[bank], statuses[bank] = lemma_table(work, bank)
    rows_all = [r for b in tables for r in tables[b]]
    tm = text_model_scores(rows_all)
    for r, s in zip(rows_all, tm):
        r['text_model'] = s
    report = dict(status={b: dict(s) for b, s in statuses.items()})
    labels = {b: dict(collections.Counter(r['label'] for r in tables[b])) for b in tables}
    report['labels'] = labels
    goedel = [r for r in rows_all if r['bank'] in GOEDEL]
    repl = [r for r in rows_all if r['bank'] == REPLICATION]
    report['primary'] = block(goedel)
    report['per_bank'] = {b: block(tables[b]) for b in tables}
    report['stratum_not_closed'] = block([r for r in goedel if not r['closed']])
    report['stratum_situ_failed'] = block([r for r in goedel if not r['situ_ok']])
    report['replication'] = block(repl)
    report['no_vacuous'] = block([r for r in goedel if not r['vacuous']])
    anc = [dict(r, agreement=r['anchored']) for r in goedel if r['anchored'] is not None]
    report['anchored'] = block(anc)
    for name, rs in (('goedel', goedel), ('deepseek', repl)):
        hi = [r for r in rs if r['agreement'] >= (r['attempts'] - 1) / 2 and r['attempts'] > 1]
        report['high_agreement_' + name] = dict(n=len(hi), refuted=sum(r['label'] == 'refuted' for r in hi),
                                                proved=sum(r['label'] == 'proved' for r in hi))
    unknown = sum(r['label'] == 'unknown' for r in goedel) / max(1, len(goedel))
    report['unknown_share_goedel'] = unknown
    report['decision'] = decide(report)
    with open(args.out, 'w') as f:
        json.dump(report, f, indent=1, default=lambda o: None if isinstance(o, float) and np.isnan(o) else o)
    # per-lemma rows hold statement text (model output): written to the work directory, outside Git
    with open(work / 'lemma-rows.jsonl', 'w') as f:
        for r in rows_all:
            f.write(json.dumps({k: (None if isinstance(v, float) and np.isnan(v) else v)
                                for k, v in r.items()}, ensure_ascii=False) + '\n')
    print(json.dumps(report['decision'], indent=1))


def decide(rep):
    p, s, d = rep['primary'], rep['stratum_not_closed'], rep['replication']
    a = p['agreement']
    reasons = []
    if rep['unknown_share_goedel'] > KILL_UNKNOWN:
        reasons.append('KILL: more than half of the labelled non-trivial lemmas are unknown')
    sa = s.get('agreement', {}) if s.get('rows') else {}
    if sa.get('within') is not None and sa['within'] <= STRATUM_KILL:
        reasons.append('KILL: agreement does not add to closability (AUROC %.3f on lemmas the portfolio '
                       'does not close)' % sa['within'])
    if reasons:
        return dict(verdict='KILL', reasons=reasons)
    go = []
    go.append(('auroc', a.get('within') is not None and a['within'] >= GO_AUROC))
    go.append(('lower', a.get('low95') is not None and a['low95'] > GO_LOW))
    diff = p.get('agreement_minus_best')
    go.append(('margin', diff is not None and diff['diff'] >= GO_MARGIN and diff['low95'] > 0))
    go.append(('stratum', sa.get('low95') is not None and sa['low95'] > 0.5))
    da = d.get('agreement', {}) if d.get('rows') else {}
    go.append(('replication', da.get('within') is not None and da['within'] >= REPL_AUROC
               and da['low95'] > REPL_LOW))
    if all(ok for _, ok in go):
        return dict(verdict='GO', checks=dict(go))
    return dict(verdict='inconclusive', checks=dict(go))


def self_test():
    assert bytes_to_unicode()['Ġ'] == 32
    text = 'plan\n```lean4\ntheorem t (x : ℝ) : x = x := by\n  -- c\n  have h₁ : x = x := by rfl\n  exact h₁\n```\n'
    code = 'theorem t (x : ℝ) : x = x := by\n  \n  have h₁ : x = x := by rfl\n  exact h₁'
    sp = statement_spans(text, code)
    assert sp and text[sp[0][0]:sp[0][1]] == 'have h₁ : x = x ', (sp, text[sp[0][0]:sp[0][1]])
    rows = [dict(label='proved', group='t', agreement=3), dict(label='unknown', group='t', agreement=1)]
    y = np.array([True, False])
    assert within_stats(np.array([3.0, 1.0]), y, ['t', 't'], boot=10)['within'] == 1.0
    lab = instance_label([dict(key='k', check='context', unambiguous=True), dict(key='k', check='own', result='error'),
                          dict(key='k', check='pos', tactic='linarith', result='ok'), dict(key='k', check='done')])
    assert lab['label'] == 'proved' and lab['closed'] and not lab['own']
    print('lemma_analysis self-test passed')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('phase', choices=['confidence', 'analyse', 'self-test'])
    p.add_argument('--bank', choices=sorted(BANKS))
    p.add_argument('--work')
    p.add_argument('--out')
    a = p.parse_args()
    if a.phase == 'confidence':
        confidence(a)
    elif a.phase == 'analyse':
        analyse(a)
    else:
        self_test()


if __name__ == '__main__':
    main()
