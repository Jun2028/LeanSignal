#!/usr/bin/env python3
"""398: build the later-site state and attention specs from 386p's frozen population.

386p read only saved token log-probabilities at later error sites. This script
rebuilds the line geometry of its primary attempts (first site `tactic-failed`)
from the saved generations, asserts every included site's stored token span
against that geometry, and writes two extraction specs that reuse the frozen
386/386b extractors unchanged:

- state (`failure_state_shift` map schema): each primary site is a failure row,
  its reference lines and its pseudo-control line its sibling rows (same
  attempt), so one prefill per attempt captures the boundaries around every
  site and reference line;
- attention (`failure_attention` 386b schema): each site is a pair row,
  references and pseudo its sibling roles; statements come from the frozen
  386b pairs.

No signal value is read here. Exclusions are counted, never imputed.

Commands (from the repository root):
    python3 experiments/398-internals-cells/build_specs.py self-test
    python3 experiments/398-internals-cells/build_specs.py build \
        --attn-data work/leansignal-398/attn-data \
        --state-data work/leansignal-398/state-data \
        --freeze experiments/398-internals-cells/freeze.json
"""
import argparse
import collections
import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from leansignal.analysis.failure_map import line_records
from leansignal.analysis.lemma_analysis import TOKENIZERS, token_bytes
from leansignal.features import failure_attention as fa
from leansignal.features.error_states import BANKS
from leansignal.harness.rollouts import read_jsonl

HERE = pathlib.Path(__file__).resolve().parent
POP = pathlib.Path('work/leansignal-386p/population.json')
POP_DIGEST = '7836e6234c8c3025'
BASE = pathlib.Path('work/leansignal-386b-attention/data-printed/pairs.json')
BASE_DIGEST = 'ce1d0292252ab6ba34275e21291d28d954798e7f354991c690056da69b3062ee'
BANKS4 = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')
DEFINITION = (
    '398: 386p primary later-error sites (first site tactic-failed; first sites and later '
    'tactic-failed sites), read by the frozen 386/386b methods. State: hidden-state shift at '
    'line boundaries around each site and its reference/pseudo lines. Attention: per query '
    'token, per quarter-depth layer and head, attention mass to six contiguous key groups, '
    'entropy and top-1. No value is read or reported here; this file only pins the population '
    'and its query frames/boundaries.')


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def family_of(bank):
    return 'deepseek' if bank.startswith('deepseek') else 'goedel'


def primary_sites(attempt):
    """(site, kcell) pairs this record extracts, in print order."""
    out = []
    for s in attempt['sites']:
        if s['k'] == 1:
            out.append((s, '1'))
        elif s['cls'] == 'tactic-failed':
            out.append((s, '2' if s['k'] == 2 else '3+'))
    return out


def extra_lines(site):
    """Reference lines plus the pseudo-control line of one site, as grid indices."""
    out = [(r['j'], 'ref') for r in site.get('refs', [])]
    if site.get('pseudo') is not None:
        out.append((site['pseudo']['j'], 'pseudo'))
    return out


def role_from_grid(spans, line):
    """One 386b-schema role row from a compact line-span list (394's construction)."""
    line = int(line)
    if not 0 <= line < len(spans):
        raise ValueError('line %d outside a %d-line grid' % (line, len(spans)))
    q = fa.qlines(spans, line)
    if '0' not in q:
        raise ValueError('line %d has no query frame' % line)
    return dict(target=spans[line][0] - 1, qlines=q)


def check_span(spans, grid, start, end):
    if not 0 <= grid < len(spans):
        return False
    return spans[grid] == [int(start), int(end)]


def build(pop, base):
    """Both specs plus per-bank yields; exclusions are counted, never imputed."""
    attn_banks, state_banks, statements = {}, {}, {}
    att_y, st_y = {}, {}
    gens_cache, grid_cache = {}, {}
    tb_cache = {}

    def grid_of(bank, name, sample):
        ck = (bank, name, sample)
        if ck not in grid_cache:
            cfg = BANKS[bank]
            run, split = pathlib.Path(cfg['run']), cfg['split']
            if (bank, name) not in gens_cache:
                gens_cache[(bank, name)] = {
                    str(r['sample']): r
                    for r in read_jsonl(run / 'gen' / split / (name + '.jsonl'))}
            g = gens_cache[(bank, name)].get(str(sample))
            fam = family_of(bank)
            if fam not in tb_cache:
                tb_cache[fam] = token_bytes(TOKENIZERS[fam])
            tb = tb_cache[fam]
            recs = line_records(g, tb) if g is not None else None
            grid_cache[ck] = (g, recs)
        return grid_cache[ck]

    for bank in BANKS4:
        stmts = base['statements'][bank]
        attempts = [a for a in pop['attempts']
                    if a['bank'] == bank and a['cls_first'] == 'tactic-failed']
        att_rows, st_fail = [], []
        att_y[bank] = collections.Counter({'attempts': len(attempts), 'sites': 0, 'ok': 0,
                                           'no_gen': 0, 'no_grid': 0, 'no_statement': 0,
                                           'no_query': 0})
        st_y[bank] = collections.Counter({'attempts': len(attempts), 'sites': 0, 'ok': 0,
                                          'no_gen': 0, 'no_grid': 0})
        lines, sizes = {}, {}
        for a in attempts:
            name, sample, n = a['name'], str(a['sample']), int(a['n'])
            g, recs = grid_of(bank, name, sample)
            if recs is None:
                att_y[bank]['no_gen'] += 1
                st_y[bank]['no_gen'] += 1
                continue
            key = name + '#' + sample
            spans = [[int(r[2]), int(r[3])] for r in recs]
            lines[key] = [[int(r[1]), int(r[2]), int(r[3])] for r in recs]
            sizes[key] = [int(a['prompt_tokens']), n]
            for s, kcell in primary_sites(a):
                att_y[bank]['sites'] += 1
                st_y[bank]['sites'] += 1
                grid = int(s['grid'])
                if not check_span(spans, grid, s['span'][0], s['span'][1]):
                    att_y[bank]['no_grid'] += 1
                    st_y[bank]['no_grid'] += 1
                    continue
                extras = [(j, role) for j, role in extra_lines(s)
                          if 0 <= int(j) < len(spans)]
                if name not in stmts:
                    att_y[bank]['no_statement'] += 1
                else:
                    try:
                        site_role = role_from_grid(spans, grid)
                    except ValueError:
                        att_y[bank]['no_query'] += 1
                    else:
                        sibs = []
                        for j, _role in extras:
                            try:
                                sib = role_from_grid(spans, int(j))
                            except ValueError:
                                continue
                            sib.update(sample=sample, n=n, rel=float(s['rel']))
                            sibs.append(sib)
                        row = dict(site_role)
                        row.update(name=name, sample=sample, n=n, rel=float(s['rel']),
                                   k=int(s['k']), kcell=kcell, sibs=sibs)
                        att_rows.append(row)
                        att_y[bank]['ok'] += 1
                st_fail.append(dict(name=name, sample=sample, line=grid, k=int(s['k']),
                                    kcell=kcell, n=n, rel=float(s['rel']),
                                    sibs=[dict(sample=sample, line=int(j), role=role)
                                          for j, role in extras]))
                st_y[bank]['ok'] += 1
        att_y[bank]['extra_roles'] = sum(len(r['sibs']) for r in att_rows)
        attn_banks[bank] = dict(pairs=att_rows, yield_=dict(att_y[bank]),
                                split=('test' if bank.endswith('-test') else 'valid'),
                                kind=('sealed' if bank.endswith('-test') else 'valid'))
        state_banks[bank] = dict(failures=st_fail, lines=lines, sizes=sizes,
                                 split=('test' if bank.endswith('-test') else 'valid'))
        statements[bank] = stmts
    attn = dict(definition=DEFINITION, max_query=fa.MAX_QUERY, recent=fa.RECENT,
                banks=attn_banks, statements=statements)
    attn['pairs_sha256'] = sha(json.dumps({'banks': attn_banks, 'statements': statements},
                                          sort_keys=True))
    state = dict(definition=DEFINITION, banks=state_banks)
    state['pairs_sha256'] = sha(json.dumps({'banks': state_banks}, sort_keys=True))
    return attn, state, att_y, st_y


def unique_attempts(attn):
    out = set()
    for bank, v in attn['banks'].items():
        for r in v['pairs']:
            out.add((bank, r['name'], r['sample']))
    return out


def frames(attn):
    out = set()
    for bank, v in attn['banks'].items():
        for r in v['pairs']:
            for role in [r] + r['sibs']:
                for d in role['qlines'].values():
                    for pos in range(d['q'][0], d['q'][1]):
                        out.add((bank, r['name'], role['sample'], pos, d['line']))
    return out


def make_freeze(attn, state, plan):
    art = dict(module=sha(pathlib.Path(fa.__file__).read_bytes()),
               plan=sha(fa.PLAN.read_bytes()), classifier=fa.classifier_sha(),
               min_class=fa.MIN_CLASS,
               tokenizers={f: sha(pathlib.Path(fa.TOKENIZERS[f]).read_bytes())
                           for f in ('goedel', 'deepseek')},
               pairs=attn['pairs_sha256'], definition=DEFINITION,
               max_query=fa.MAX_QUERY, recent=fa.RECENT, groups=list(fa.GROUPS),
               subs=list(fa.SUBS), query_labels=list(fa.QUERY_LABELS),
               record='398', record_plan=sha(plan.read_bytes()),
               state_pairs=state['pairs_sha256'], population=sha(POP.read_bytes()))
    art['freeze_sha256'] = sha(json.dumps(art, sort_keys=True))
    return art


def phase_build(args):
    pop = json.loads(POP.read_text())
    if sha(POP.read_bytes())[:16] != POP_DIGEST:
        raise SystemExit('386p population digest is not the frozen %r' % POP_DIGEST)
    base = json.loads(BASE.read_text())
    if base.get('pairs_sha256') != BASE_DIGEST:
        raise SystemExit('386b base pairs digest %r is not the frozen 386b population %r'
                         % (base.get('pairs_sha256'), BASE_DIGEST))
    attn, state, att_y, st_y = build(pop, base)
    for data, spec in ((args.attn_data, attn), (args.state_data, state)):
        data.mkdir(parents=True, exist_ok=True)
        try:
            fa.write_new(data / 'pairs.json', spec)
        except FileExistsError:
            raise SystemExit('%s/pairs.json already exists: build into a fresh data '
                             'directory (the queued extraction reads the existing one)' % data)
    print('attn pairs %s; state pairs %s' % (attn['pairs_sha256'], state['pairs_sha256']),
          flush=True)
    for bank in BANKS4:
        print('%s: attn %s | state %s' % (bank, dict(att_y[bank]), dict(st_y[bank])),
              flush=True)
    print('unique attn attempts %d; query frames %d'
          % (len(unique_attempts(attn)), len(frames(attn))), flush=True)
    freeze = make_freeze(attn, state, HERE / 'PLAN.md')
    fa.write_new(pathlib.Path(args.freeze), freeze)
    print('freeze %s' % freeze['freeze_sha256'], flush=True)


def self_test():
    spans = [[10, 14], [15, 18], [19, 25], [26, 30], [31, 33]]
    role = role_from_grid(spans, 2)
    assert role['target'] == 18, role
    assert role['qlines']['0'] == dict(q=[19, 25], line=19), role['qlines']
    assert role['qlines']['dec'] == dict(q=[18, 19], line=19)
    try:
        role_from_grid(spans, 9)
    except ValueError:
        pass
    else:
        raise AssertionError('an out-of-grid line must be refused')
    assert check_span(spans, 2, 19, 25) and not check_span(spans, 2, 19, 26)
    fake = dict(cls_first='tactic-failed', sites=[
        dict(k=1, cls='tactic-failed', grid=1, refs=[dict(j=0), dict(j=2)],
             pseudo=dict(j=3), span=[15, 18]),
        dict(k=2, cls='unsolved-goals', grid=2, refs=[], pseudo=None, span=[19, 25]),
        dict(k=3, cls='tactic-failed', grid=4, refs=[], pseudo=None, span=[31, 33])])
    got = primary_sites(fake)
    assert [k for _, k in got] == ['1', '3+'], got
    assert extra_lines(fake['sites'][0]) == [(0, 'ref'), (2, 'ref'), (3, 'pseudo')]
    print('build_specs self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    b = sub.add_parser('build')
    b.add_argument('--attn-data', type=pathlib.Path, required=True)
    b.add_argument('--state-data', type=pathlib.Path, required=True)
    b.add_argument('--freeze', type=pathlib.Path, required=True)
    sub.add_parser('self-test')
    a = p.parse_args()
    if a.phase == 'build':
        return phase_build(a)
    return self_test()


if __name__ == '__main__':
    main()
