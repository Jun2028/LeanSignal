#!/usr/bin/env python3
"""Run 325's frozen probe: re-verify the sample at two Lean worker counts and time every check.

The sample (`probe-sample.json`) is frozen before this runs. For each arm the script compiles exactly
the frozen code under 254's policy (400,000 heartbeats, 300 CPU-s, 3,600 s wall, 300 s silence) with
`--workers` concurrent Lean processes, reading the code from the bank and refusing a code whose
sha256 differs from the frozen one. Per check it records the Lean wall and CPU seconds, the time the
worker spent before the Lean slot was held (`wait_seconds` = enqueue to slot), and whether the
verdict agrees with the bank row. Runs as a systemd user unit on login-2 (see PLAN.md).

Usage (from the checkout root, with a staged verifier cache):
  python3 experiments/325-wall-price/probe.py --sample experiments/325-wall-price/probe-sample.json \
      --project /var/tmp/leansignal-lean49-XXXX --out work/probe.json --workers 1 6
"""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from concurrent.futures import ProcessPoolExecutor  # noqa: E402

from leansignal.analysis import check_allocation as ca  # noqa: E402
from leansignal.harness import rollouts  # noqa: E402
from leansignal.harness.lean import LEAN, project_lean_path, use_project  # noqa: E402

POLICY = dict(wall_limit=3600.0, cpu_limit=300, heartbeats=400000)


def sha(data):
    return rollouts.sha(data)


def code_for(row):
    """The frozen row's exact candidate code, rebuilt from the bank's gen row."""
    run = ca.BASE / ca.BANKS[row['bank']]['run']
    theorems = {t['name']: t for t in json.loads((run / 'bank.json').read_text())['theorems']}
    gen_path = run / 'gen' / 'valid' / (row['theorem'] + '.jsonl')
    for line in open(gen_path):
        g = json.loads(line)
        if int(g['sample']) == row['sample']:
            if g.get('finish_reason') != 'stop':
                raise SystemExit('frozen row %s/%d is not a completed generation' % (row['theorem'], row['sample']))
            code, why = rollouts.full_code(theorems[row['theorem']]['lean4_code'], g['text'])
            if code is None:
                raise SystemExit('%s/%d no longer extracts: %s' % (row['theorem'], row['sample'], why))
            if sha(code) != row['code_sha256']:
                raise SystemExit('%s/%d code drifted from the frozen sha256' % (row['theorem'], row['sample']))
            return code
    raise SystemExit('missing gen row %s/%d' % (row['theorem'], row['sample']))


def timed(job):
    """One check: Lean's own wall/CPU, the worker's pre-slot wait, and its agreement."""
    row, code, lib = job
    started = time.monotonic()
    res = rollouts.check_one((code, row['theorem'], str(LEAN), lib, POLICY['wall_limit'],
                              POLICY['cpu_limit'], POLICY['heartbeats']))
    elapsed = time.monotonic() - started
    return dict(theorem=row['theorem'], sample=row['sample'], bank=row['bank'],
                kind=res['kind'], passed=res['passed'], expected_passed=row['expected_passed'],
                agrees=(bool(res['passed']) == bool(row['expected_passed'])),
                wall_seconds=res['wall_seconds'], cpu_seconds=res['cpu_seconds'],
                wait_seconds=max(0.0, elapsed - res['wall_seconds']), elapsed_seconds=elapsed,
                heartbeat_limit=bool(res.get('heartbeat_limit')), retried=bool(res.get('retried')))


def loadavg():
    return [float(x) for x in Path('/proc/loadavg').read_text().split()[:3]]


def file_table():
    return int(Path('/proc/sys/fs/file-nr').read_text().split()[0])


def run_arm(rows, workers, project):
    use_project(project)
    lib = project_lean_path()
    jobs = [(row, code_for(row), lib) for row in rows]
    before_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    before_load, before_ft = loadavg(), file_table()
    started = time.monotonic()
    with ProcessPoolExecutor(workers) as pool:
        checks = list(pool.map(timed, jobs, chunksize=1))
    wall = time.monotonic() - started
    after_cpu = resource.getrusage(resource.RUSAGE_CHILDREN)
    children = ((after_cpu.ru_utime + after_cpu.ru_stime) - (before_cpu.ru_utime + before_cpu.ru_stime))
    return dict(workers=workers, started=time.strftime('%Y-%m-%dT%H:%M:%S%z'), wall_seconds=wall,
                children_cpu_seconds=children, effective_parallelism=children / wall if wall else None,
                loadavg_before=before_load, loadavg_after=loadavg(),
                file_table_before=before_ft, file_table_after=file_table(), checks=checks)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sample', required=True)
    ap.add_argument('--project', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--workers', type=int, nargs='+', default=[1, 6])
    ap.add_argument('--host', default=os.uname().nodename)
    a = ap.parse_args()
    if not Path(a.project).is_dir():
        raise SystemExit('no Lean project at %s' % a.project)
    sample = json.loads(Path(a.sample).read_text())
    doc = dict(task='325', host=a.host, started=time.strftime('%Y-%m-%dT%H:%M:%S%z'),
               revision=os.popen('git rev-parse HEAD').read().strip(), project=a.project,
               policy=POLICY, sample_digest=sample['digest'], arms=[])
    for workers in a.workers:
        arm = run_arm(sample['rows'], workers, a.project)
        doc['arms'].append(arm)
        Path(a.out).write_text(json.dumps(doc, indent=1) + '\n')
        print(json.dumps(dict(workers=workers, wall=arm['wall_seconds'], cpu=arm['children_cpu_seconds'],
                              eff=arm['effective_parallelism'],
                              agree=sum(1 for c in arm['checks'] if c['agrees']),
                              n=len(arm['checks'])), default=float), flush=True)
    print('probe done: %s' % a.out)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
