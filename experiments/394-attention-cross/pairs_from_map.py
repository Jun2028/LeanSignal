#!/usr/bin/env python3
"""394: build the attention population on the 386 map's own failure/sibling pairs.

The 386b attention read ([386b](../386b-failure-attention/README.md)) used its own sibling rule, so
its arrays are not rows of the token map. This script rebuilds the attention population from the
map's frozen pair file instead: every failure and every sibling keeps the map's line grid and the
map's target line, and the query frames are the map's own line indices. Nothing is re-aligned,
re-generated or re-labelled, and no signal value is read here.

The extraction itself is the 386b frozen method (`leansignal.features.failure_attention`): same
query sets, key partition, layers and heads, same module bytes, same 386b plan. Only the pairs
file differs, and the freeze pins that digest.

Commands (from the repository root):
    python3 experiments/394-attention-cross/pairs_from_map.py self-test
    python3 experiments/394-attention-cross/pairs_from_map.py build \
        --data work/leansignal-394/data \
        --freeze experiments/394-attention-cross/freeze.json
"""
import argparse
import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from leansignal.features import failure_attention as fa

HERE = pathlib.Path(__file__).resolve().parent
MAP = pathlib.Path('work/leansignal-386/data-printed/pairs.json')
MAP_DIGEST = '6f0b673ee1426500b5215ba4ed691a7e95e98f3679a2da649c2f7fc481b23b18'
BASE = pathlib.Path('work/leansignal-386b-attention/data-printed/pairs.json')
BASE_DIGEST = 'ce1d0292252ab6ba34275e21291d28d954798e7f354991c690056da69b3062ee'
BANKS = ('goedel-minif2f', 'goedel-minif2f-test', 'deepseek-minif2f', 'deepseek-minif2f-test')
DEFINITION = (
    'the 386 map\'s corrected first-printed pairs (1,969 failures, 3,579 passing siblings, four '
    'miniF2F banks), read by the frozen 386b attention method: per attempt, per query token of the '
    'first 16 tokens of the target line and of the two lines before and one after it (the map\'s '
    'compact non-empty line indices; `dec` is the token before the line), per quarter-depth layer '
    'and per head, the mass to six contiguous key groups (prompt_pre, statement with binder/type '
    'sub-masses, prompt_post, own_far, own_recent, own_line), attention entropy and top-1 mass. '
    'No value is read or reported here; this file only pins the population and its query frames.')


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode()).hexdigest()


def role_from_grid(name, sample, line, target, grid):
    """One role row in the 386b extraction schema, from the map's own line grid.

    The map stores `lines[key]` as [boundary, start, end] per non-empty raw-block line, so the
    compact index it calls a line is exactly the index used here; `target` is the boundary token
    before that line. The query frames are the 386b `qlines` of that compact span list.
    """
    line, target = int(line), int(target)
    spans = [(int(b), int(st), int(en)) for b, st, en in grid]
    if not 0 <= line < len(spans):
        raise ValueError('%s/%s: line %d outside a %d-line grid' % (name, sample, line, len(spans)))
    boundary, start, end = spans[line]
    if boundary != target:
        raise ValueError('%s/%s: map target %d is not grid boundary %d' % (name, sample, target, boundary))
    if not start > boundary:
        raise ValueError('%s/%s: line %d starts at or before its own boundary' % (name, sample, line))
    q = fa.qlines([(st, en) for _, st, en in spans], line)
    if '0' not in q:
        raise ValueError('%s/%s: line %d has no query frame' % (name, sample, line))
    return dict(sample=str(sample), target=target, n=None, qlines=q)


def build_spec(map_spec, base_spec):
    """386b-schema pairs file over the map's rows; exclusions are counted, never imputed."""
    banks, statements, stats = {}, {}, {}
    for bank in BANKS:
        grid = map_spec['banks'][bank]['lines']
        stmts = base_spec['statements'][bank]
        rows, y = [], {'failed': 0, 'ok': 0, 'no_statement': 0, 'no_grid': 0,
                       'sibling_lost': 0, 'no_sibling': 0}
        for f in map_spec['banks'][bank]['failures']:
            y['failed'] += 1
            name = f['name']
            if name not in stmts:
                y['no_statement'] += 1
                continue
            if (name + '#' + str(f['sample'])) not in grid:
                y['no_grid'] += 1
                continue
            try:
                fail = role_from_grid(name, f['sample'], f['line'], f['target'],
                                      grid[name + '#' + str(f['sample'])])
            except ValueError:
                y['no_grid'] += 1
                continue
            fail.update(name=name, n=int(f['n']), rel=float(f['rel']))
            sibs = []
            for s in f['sibs']:
                key = name + '#' + str(s['sample'])
                if key not in grid:
                    y['sibling_lost'] += 1
                    continue
                try:
                    sib = role_from_grid(name, s['sample'], s['line'], s['target'], grid[key])
                except ValueError:
                    y['sibling_lost'] += 1
                    continue
                sib.update(name=name, n=int(s['n']), rel=float(s['rel']))
                sibs.append(sib)
            if not sibs:
                y['no_sibling'] += 1
                continue
            fail['sibs'] = sibs
            rows.append(fail)
            y['ok'] += 1
        y['plant_roles'] = sum(len(r['sibs']) for r in rows)
        banks[bank] = dict(pairs=rows, yield_=y, split=map_spec['banks'][bank]['split'],
                           kind=('sealed' if bank.endswith('-test') else 'valid'))
        statements[bank] = stmts
        stats[bank] = y
    spec = dict(definition=DEFINITION, max_query=fa.MAX_QUERY, recent=fa.RECENT,
                banks=banks, statements=statements)
    spec['pairs_sha256'] = sha(json.dumps({'banks': banks, 'statements': statements}, sort_keys=True))
    return spec


def unique_attempts(spec):
    out = set()
    for bank, v in spec['banks'].items():
        for r in v['pairs']:
            out.add((bank, r['name'], r['sample']))
            for s in r['sibs']:
                out.add((bank, r['name'], s['sample']))
    return out


def frames(spec):
    """Distinct (attempt, position, line) query frames the extraction must cover."""
    out = set()
    for bank, v in spec['banks'].items():
        for r in v['pairs']:
            for role in [r] + r['sibs']:
                for d in role['qlines'].values():
                    for pos in range(d['q'][0], d['q'][1]):
                        out.add((bank, r['name'], role['sample'], pos, d['line']))
    return out


def make_freeze(spec, plan):
    art = dict(module=sha(pathlib.Path(fa.__file__).read_bytes()),
               plan=sha(fa.PLAN.read_bytes()), classifier=fa.classifier_sha(),
               min_class=fa.MIN_CLASS,
               tokenizers={f: sha(pathlib.Path(fa.TOKENIZERS[f]).read_bytes())
                           for f in ('goedel', 'deepseek')},
               pairs=spec['pairs_sha256'], definition=DEFINITION,
               max_query=fa.MAX_QUERY, recent=fa.RECENT, groups=list(fa.GROUPS),
               subs=list(fa.SUBS), query_labels=list(fa.QUERY_LABELS),
               record='394', record_plan=sha(plan.read_bytes()))
    art['freeze_sha256'] = sha(json.dumps(art, sort_keys=True))
    return art


def phase_build(args):
    map_spec = json.loads(MAP.read_text())
    if map_spec.get('pairs_sha256') != MAP_DIGEST:
        raise SystemExit('map pairs digest %r is not the corrected 386 map %r'
                         % (map_spec.get('pairs_sha256'), MAP_DIGEST))
    base = json.loads(BASE.read_text())
    if base.get('pairs_sha256') != BASE_DIGEST:
        raise SystemExit('386b base pairs digest %r is not the frozen 386b population %r'
                         % (base.get('pairs_sha256'), BASE_DIGEST))
    spec = build_spec(map_spec, base)
    data = pathlib.Path(args.data)
    data.mkdir(parents=True, exist_ok=True)
    try:
        fa.write_new(data / 'pairs.json', spec)
    except FileExistsError:
        raise SystemExit('%s/pairs.json already exists: build into a fresh --data directory '
                         '(the queued extraction reads the existing one)' % data)
    attempts, fr = unique_attempts(spec), frames(spec)
    print('pairs %s' % spec['pairs_sha256'], flush=True)
    for bank, v in spec['banks'].items():
        print('%s: %d failures %d plants yield %s' % (
            bank, len(v['pairs']), v['yield_']['plant_roles'], v['yield_']), flush=True)
    print('unique attempts %d; query frames %d' % (len(attempts), len(fr)), flush=True)
    freeze = make_freeze(spec, HERE / 'PLAN.md')
    fa.write_new(pathlib.Path(args.freeze), freeze)
    print('freeze %s' % freeze['freeze_sha256'], flush=True)


def self_test():
    grid = [[9, 10, 14], [14, 15, 18], [18, 19, 25], [25, 26, 30], [30, 31, 33]]
    role = role_from_grid('t', 0, 2, 18, grid)
    assert role['qlines']['0'] == dict(q=[19, 25], line=19), role['qlines']
    assert role['qlines']['-1'] == dict(q=[15, 18], line=15)
    assert role['qlines']['-2'] == dict(q=[10, 14], line=10)
    assert role['qlines']['+1'] == dict(q=[26, 30], line=26)
    assert role['qlines']['dec'] == dict(q=[18, 19], line=19)
    try:
        role_from_grid('t', 0, 2, 17, grid)
    except ValueError:
        pass
    else:
        raise AssertionError('a target that is not the grid boundary must be refused')
    # a one-line grid has no -2/-1/+1 frames but keeps the line itself and its dec token
    one = role_from_grid('t', 1, 0, 2, [[2, 3, 7]])
    assert set(one['qlines']) == {'0', 'dec'}, one['qlines']
    print('pairs_from_map self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='phase', required=True)
    b = sub.add_parser('build')
    b.add_argument('--data', type=pathlib.Path, required=True)
    b.add_argument('--freeze', type=pathlib.Path, required=True)
    sub.add_parser('self-test')
    a = p.parse_args()
    if a.phase == 'build':
        return phase_build(a)
    return self_test()


if __name__ == '__main__':
    main()
