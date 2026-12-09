"""Submit one GPU job on the GPU cluster from a committed source snapshot, and wait for jobs.

Cluster example: this is the PBS submitter the study used on its own GPU cluster.
The image, Python, queue and project names are that cluster's, and the compute
budget it reads (instructions/targets.json) is not part of the release. Adapt it
to your scheduler; nothing else in the package depends on it.

All jobs (including priority modules in instructions/targets.json
compute.priority_modules) default to the free `auto_free` (`gpu`) queue so
free GPUs are used first; `--queue auto` is paid and capped. While any priority
job is queued (Q/W/T), non-priority GPU submissions are refused.

`wait JOB_ID ...` blocks until the jobs are terminal; it is how a finish script
waits for GPU jobs. A failed `qstat -f -F json` read is retried and never ends a
job. A successful read ends a job when it shows C, F or X, and a job it showed
live that a later successful read omits ends as `dropped` with an unknown exit
(which `--expect-exit-ok` fails). Submission refuses an unreadable scheduler
rather than skipping the priority gate.
"""
import argparse
from datetime import datetime
import getpass
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import time

IMAGE = 'images/pytorch_2.6.0_cuda_12.8.sif'
PYTHON = 'work/vllm/venvs/clean-pytorch_2.6.0_cuda_12.8_vllm_0.8.5/bin/python'
QSTAT = ''  # qsub/qstat from PATH (on the GPU cluster, ~/.local/bin wraps them for systemd units)
PAID = 'auto'
FREE = 'auto_free'
PAID_LEDGER = Path('work/leansignal-paid-gpu-hours.jsonl')
TARGETS = Path(__file__).resolve().parents[2] / 'instructions/targets.json'
TERMINAL_STATES = ('C', 'F', 'X')  # PBS: completed, failed, killed/expired
WAIT_FAILURES = 5  # consecutive unreadable or job-missing answers before `wait` gives up


def reserved(jobs, owner):
    """GPUs held or requested by owner's jobs that have not finished (qstat -f -F json 'Jobs')."""
    count = 0
    for job in jobs.values():
        if not job.get('Job_Owner', '').startswith(owner + '@') or job.get('job_state') in ('F', 'X'):
            continue
        resources = job.get('Resource_List', {})
        if 'ngpus' in resources:
            count += int(resources['ngpus'])
        else:
            for chunk in resources.get('select', '').split('+'):
                g = re.search(r'(?:^|:)ngpus=(\d+)', chunk)
                if g:
                    count += int(chunk.split(':')[0]) * int(g[1])
    return count


def dependency(after):
    """PBS args that hold this job until another job leaves the queue (afterany)."""
    if not after:
        return []
    if not re.fullmatch(r'\d+(?:\.\w+)?', after):
        raise SystemExit('--after must be a PBS job id, not %r' % after)
    return ['-W', 'depend=afterany:%s' % after]


def paid_hours(entries, since_unix):
    """Paid GPU-hours requested/used by ledger entries submitted at or after since_unix."""
    return sum(e['gpu_hours'] for e in entries if e['submitted_unix'] >= since_unix)


def priority_modules(targets):
    """Modules listed under compute.priority_modules in instructions/targets.json."""
    return set((targets.get('compute') or {}).get('priority_modules') or ())


def job_module(job):
    """Extract LEANSIGNAL_MODULE from a PBS job record (qstat -f -F json)."""
    if job.get('module'):
        return job['module']
    var = job.get('Variable_List') or {}
    if isinstance(var, dict) and var.get('LEANSIGNAL_MODULE'):
        return str(var['LEANSIGNAL_MODULE'])
    if isinstance(var, str):
        m = re.search(r'(?:^|,)LEANSIGNAL_MODULE=([^,]+)', var)
        if m:
            return m.group(1)
    return ''


def queued_priority_jobs(jobs, owner, prio_mods):
    """Return [(job_id, module)] for owner's priority jobs still queued (Q/W/T)."""
    out = []
    for jid, job in sorted((jobs or {}).items()):
        if not job.get('Job_Owner', '').startswith(owner + '@'):
            continue
        if job.get('job_state') not in ('Q', 'W', 'T'):
            continue
        mod = job_module(job)
        if mod in prio_mods:
            out.append((jid, mod))
    return out


def resolve_queue_and_priority(module, queue, targets, jobs, owner):
    """Enforce priority-first GPU queueing; default all jobs to free auto_free."""
    prio_mods = priority_modules(targets)
    if module not in prio_mods:
        queued = queued_priority_jobs(jobs, owner, prio_mods)
        if queued:
            jid, pmod = queued[0]
            raise SystemExit(
                'Priority gate: priority job %s (%s) is still queued; '
                'wait for priority GPU extractions to start before submitting %s' % (jid, pmod, module)
            )
    return FREE if queue is None else queue


def live_pbs_jobs():
    """Return qstat -f -F json Jobs, {} for a successful empty answer, or None if qstat cannot be read."""
    try:
        flag = '-' + 'F'
        out = subprocess.check_output([QSTAT + 'qstat', '-f', flag, 'json'], text=True, stderr=subprocess.DEVNULL, timeout=20)
        return json.loads(out).get('Jobs') or {}
    except Exception:
        return None


def job_record(jobs, jid):
    """Return the qstat record for jid, written bare (1234567) or with its server suffix."""
    if jid in jobs:
        return jobs[jid]
    if '.' in jid:
        return None
    for key, record in jobs.items():
        if key.split('.', 1)[0] == jid:
            return record
    return None


def exit_status(record):
    """PBS Exit_status as an int, or None when the scheduler did not report a numeric one."""
    try:
        return int(record.get('Exit_status'))
    except (TypeError, ValueError):
        return None


def wait_report(job_ids, ended, expect_exit_ok, err):
    """Return 0 when every job ended as required, else 1 naming each job and its state."""
    if not expect_exit_ok:
        return 0
    failed = 0
    for jid in job_ids:
        state, code = ended[jid]
        if state == 'C' and code in (None, 0):
            continue
        failed += 1
        if state == 'dropped':
            why = 'left qstat before a successful read showed C, F or X, so its exit status is unknown'
        else:
            why = 'ended job_state=%s with Exit_status=%s' % (state, 'absent' if code is None else code)
        print('wait: %s %s (--expect-exit-ok)' % (jid, why), file=err)
    return 1 if failed else 0


_MISSING = object()


def scheduler_jobs_or_refuse(jobs=_MISSING):
    """The live job table, or SystemExit: no job is submitted without the priority check.

    A read that failed is not an empty queue; submission fails closed rather than
    skipping the priority gate that `resolve_queue_and_priority` enforces.
    """
    if jobs is _MISSING:
        jobs = live_pbs_jobs()
    if jobs is None:
        raise SystemExit('Refusing to submit: qstat -f -F json could not be read, so the '
                         'priority gate cannot be checked; retry when PBS is reachable')
    return jobs


def wait(job_ids, query=live_pbs_jobs, poll=60.0, timeout=86400.0, expect_exit_ok=False,
         clock=time.monotonic, sleep=time.sleep, out=sys.stdout, err=sys.stderr):
    """Wait for PBS jobs to end; return 0 only when every requested job did so as required.

    A failed qstat read is never terminal. A job ends when a successful read
    shows C, F or X, or when a successful read omits a job it had shown live
    (ended as `dropped` with an unknown exit; `--expect-exit-ok` fails it).
    """
    job_ids = list(dict.fromkeys(job_ids))
    deadline = clock() + timeout
    seen = {}   # jid -> last job_state from a successful read
    ended = {}  # jid -> (job_state, Exit_status or None)
    failures = 0
    while True:
        if clock() >= deadline:
            unfinished = ['%s (%s)' % (jid, 'job_state=%s' % seen[jid] if jid in seen else 'never listed')
                          for jid in job_ids if jid not in ended]
            print('wait: timed out after %gs; unfinished: %s' % (timeout, ', '.join(unfinished)), file=err)
            return 1
        jobs = query()
        missing = []
        if jobs is None:
            problem = 'qstat -f -F json could not be read'
        else:
            for jid in job_ids:
                if jid in ended:
                    continue
                record = job_record(jobs, jid)
                if record is None:
                    if jid in seen:
                        ended[jid] = ('dropped', None)
                        print('wait: %s dropped after job_state=%s (no longer in qstat)' % (jid, seen[jid]), file=out, flush=True)
                    else:
                        missing.append(jid)
                    continue
                state = str(record.get('job_state') or 'unknown')
                if seen.get(jid) != state:
                    seen[jid] = state
                    print('wait: %s job_state=%s' % (jid, state), file=out, flush=True)
                if state in TERMINAL_STATES:
                    ended[jid] = (state, exit_status(record))
            problem = ('%s not in a successful qstat answer' % ', '.join(missing)) if missing else ''
            if not missing:
                failures = 0
        if len(ended) == len(job_ids):
            return wait_report(job_ids, ended, expect_exit_ok, err)
        if problem:
            failures += 1
            print('wait: %s (attempt %d/%d)' % (problem, failures, WAIT_FAILURES), file=err)
        if failures >= WAIT_FAILURES:
            print('wait: scheduler could not be read after %d consecutive attempts; %s unconfirmed'
                  % (failures, ', '.join(jid for jid in job_ids if jid not in ended)), file=err)
            return 1
        delay = min(poll, 5.0 * 2 ** (failures - 1)) if failures else poll
        sleep(max(0.0, min(delay, deadline - clock())))


def load_targets():
    """The compute budget file; a clear error when it is absent (it is not released)."""
    if not TARGETS.exists():
        raise SystemExit(
            f'{TARGETS} is missing: it holds the compute budget of the cluster this '
            'submitter was written for and is not part of the release. Create it '
            '(compute.priority_modules; compute.budgets.gpu with window_start and window_end) or '
            'submit jobs with your own scheduler.'
        )
    return json.loads(TARGETS.read_text())


def check_paid(hours, targets=None, entries=None, now_unix=None):
    """Refuse a paid job outside the cap window or beyond its GPU-hour cap."""
    t = load_targets() if targets is None else targets
    budget = t['compute']['budgets']['gpu']
    start, end = (datetime.fromisoformat(budget[k]).timestamp() for k in ('window_start', 'window_end'))
    now_ts = time.time() if now_unix is None else now_unix
    if not start <= now_ts <= end:
        raise SystemExit('Paid queue: outside the compute window in instructions/targets.json')
    rows = ([json.loads(x) for x in PAID_LEDGER.read_text().splitlines() if x.strip()]
            if PAID_LEDGER.exists() else []) if entries is None else entries
    used = paid_hours(rows, start)
    if used + hours > budget['gpu_cap_h']:
        raise SystemExit('Paid queue: %.1f of %s GPU-hours used; use the free auto_free queue' % (used, budget['gpu_cap_h']))


def self_test():
    assert dependency('') == []
    assert dependency('1234567') == ['-W', 'depend=afterany:1234567']
    try:
        dependency('1234567; rm -rf /')
    except SystemExit:
        pass
    else:
        raise AssertionError('a non-job-id dependency must be refused')
    assert reserved({'a': dict(Job_Owner='me@host', job_state='Q', Resource_List={'ngpus': 1})}, 'me') == 1
    assert reserved({'a': dict(Job_Owner='me@host', job_state='E', Resource_List={'select': '1:ngpus=1'})}, 'me') == 1
    assert reserved({'a': dict(Job_Owner='me@host', job_state='F', Resource_List={'ngpus': 1})}, 'me') == 0
    assert reserved({'a': dict(Job_Owner='you@host', job_state='R', Resource_List={'ngpus': 1})}, 'me') == 0
    assert paid_hours([dict(submitted_unix=10, gpu_hours=3), dict(submitted_unix=1, gpu_hours=5)], 5) == 3

    fake_targets = {
        'compute': {
            'priority_modules': ['leansignal.features.failure_attention'],
            'budgets': {
                'gpu': {
                    'window_start': '2026-11-23T00:00:00+08:00',
                    'window_end': '2026-12-02T00:00:00+08:00',
                    'gpu_cap_h': 200,
                }
            },
        }
    }
    # Priority module defaults to free auto_free and allows explicit auto_free even while paid hours remain.
    assert resolve_queue_and_priority(
        'leansignal.features.failure_attention', None, fake_targets, {}, 'me'
    ) == FREE
    assert resolve_queue_and_priority(
        'leansignal.features.failure_attention', FREE, fake_targets, {}, 'me'
    ) == FREE
    # Queued priority job blocks non-priority submission.
    q_jobs = {
        '101.pbs': {
            'Job_Owner': 'me@host',
            'job_state': 'Q',
            'Variable_List': {'LEANSIGNAL_MODULE': 'leansignal.features.failure_attention'},
        }
    }
    try:
        resolve_queue_and_priority(
            'leansignal.studies.rloop', PAID, fake_targets, q_jobs, 'me'
        )
    except SystemExit:
        pass
    else:
        raise AssertionError('queued priority job must block non-priority GPU submission')
    # Once priority job is running ('R'), non-priority submission is allowed.
    q_jobs['101.pbs']['job_state'] = 'R'
    assert resolve_queue_and_priority(
        'leansignal.studies.rloop', None, fake_targets, q_jobs, 'me'
    ) == FREE

    # Submission fails closed on an unreadable scheduler; an empty table is not a failure.
    try:
        scheduler_jobs_or_refuse(None)
    except SystemExit as exc:
        assert 'could not be read' in str(exc)
    else:
        raise AssertionError('an unreadable scheduler must refuse a submission')
    assert scheduler_jobs_or_refuse({}) == {}

    # `wait` drives a scripted qstat through a fake clock, so no test sleeps.
    def wait_run(answers, job_ids=('7',), **kwargs):
        class FakeClock:
            now = 0.0

            def __call__(self):
                return self.now

            def sleep(self, seconds):
                self.now += seconds

        clock = FakeClock()
        answers = list(answers)

        def query():
            return answers.pop(0) if len(answers) > 1 else answers[0]

        out, err = io.StringIO(), io.StringIO()
        code = wait(list(job_ids), query=query, poll=60, timeout=1000, clock=clock, sleep=clock.sleep,
                    out=out, err=err, **kwargs)
        return code, out.getvalue(), err.getvalue()

    # A failed read and a successful but empty answer are not terminal.
    code, out, err = wait_run([None])
    assert code != 0 and out == '' and 'scheduler could not be read' in err
    code, out, err = wait_run([{}])
    assert code != 0 and 'not in a successful qstat answer' in err
    # Queued and running are not terminal, and a repeated state is not printed twice.
    code, out, err = wait_run([{'7.pbs': dict(job_state='Q')}])
    assert code != 0 and out.count('job_state=Q') == 1 and 'timed out' in err
    code, out, err = wait_run([{'7.pbs': dict(job_state='R')}])
    assert code != 0 and 'job_state=R' in out
    # A read that fails after the job was seen live is still not terminal.
    code, out, err = wait_run([{'7.pbs': dict(job_state='R')}, None])
    assert code != 0 and 'scheduler could not be read' in err and 'dropped' not in out
    # C is terminal, including when Exit_status is absent.
    code, out, err = wait_run([{'7.pbs': dict(job_state='C', Exit_status=0)}])
    assert code == 0 and 'job_state=C' in out
    code, out, err = wait_run([{'7.pbs': dict(job_state='C')}], expect_exit_ok=True)
    assert code == 0
    # F is terminal, but its nonzero Exit_status fails under --expect-exit-ok.
    code, out, err = wait_run([{'7.pbs': dict(job_state='F', Exit_status=1)}])
    assert code == 0
    code, out, err = wait_run([{'7.pbs': dict(job_state='F', Exit_status=1)}], expect_exit_ok=True)
    assert code != 0 and 'job_state=F' in err
    code, out, err = wait_run([{'7.pbs': dict(job_state='C', Exit_status=2)}], expect_exit_ok=True)
    assert code != 0 and 'Exit_status=2' in err
    # Seen live then dropped from a later successful answer is terminal, but its exit is unknown.
    code, out, err = wait_run([{'7.pbs': dict(job_state='R')}, {}])
    assert code == 0 and 'dropped after job_state=R' in out
    code, out, err = wait_run([{'7.pbs': dict(job_state='R')}, {}], expect_exit_ok=True)
    assert code != 0 and 'exit status is unknown' in err
    # A C job that later answers omit does not disturb the other job's wait.
    code, out, err = wait_run([{'7.pbs': dict(job_state='C'), '8.pbs': dict(job_state='R')},
                               {'8.pbs': dict(job_state='C')}], job_ids=('7', '8'))
    assert code == 0
    # A requested job never listed is not assumed done, even when another job completed.
    code, out, err = wait_run([{'7.pbs': dict(job_state='C')}], job_ids=('7', '8'))
    assert code != 0 and '8 unconfirmed' in err
    # A repeated id is waited on once.
    code, out, err = wait_run([{'7.pbs': dict(job_state='C')}], job_ids=('7', '7'))
    assert code == 0
    # Bare ids match qstat's id.server keys.
    code, out, err = wait_run([{'7.pbs-server': dict(job_state='C', Exit_status=0)}])
    assert code == 0
    print('submit self-test passed')


def wait_main(argv):
    p = argparse.ArgumentParser(
        prog='python3 -m leansignal.harness.submit wait',
        description='Block until every given PBS job is terminal. A failed qstat read is retried '
                    'and never ends a job; a job a successful read drops after showing it live ends '
                    'as dropped.',
    )
    p.add_argument('jobs', nargs='+', help='PBS job id, bare (1234567) or with its server suffix')
    p.add_argument('--poll', type=float, default=60.0, help='seconds between qstat reads (default 60)')
    p.add_argument('--timeout', type=float, default=86400.0,
                   help='seconds to wait before exiting nonzero (default 86400)')
    p.add_argument('--expect-exit-ok', action='store_true',
                   help='also require every job to be C with Exit_status 0 or absent')
    a = p.parse_args(argv)
    if a.poll <= 0:
        p.error('--poll must be positive')
    if a.timeout <= 0:
        p.error('--timeout must be positive')
    return wait(a.jobs, poll=a.poll, timeout=a.timeout, expect_exit_ok=a.expect_exit_ok)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ['wait']:
        return wait_main(argv[1:])
    if argv[:1] == ['self-test']:
        return self_test()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--job-dir', type=Path, help='new directory for this job')
    p.add_argument('--module', help='module to run, e.g. leansignal.harness.rollouts')
    p.add_argument('--hours', type=float)
    p.add_argument('--queue', choices=(FREE, PAID), default=None,
                   help='auto_free is free (default for all modules); auto is paid and capped')
    p.add_argument('--after', help='hold this job until this PBS job leaves the queue (afterany)')
    p.add_argument('args', nargs=argparse.REMAINDER)
    a = p.parse_args(argv)
    if a.job_dir is None or a.module is None or a.hours is None:
        p.error('--job-dir, --module and --hours are required')
    if not 0 < a.hours <= 72:
        p.error('walltime must be within 72 hours')
    if not re.fullmatch(r'leansignal(\.\w+)+', a.module):
        p.error('--module must name a leansignal module')
    if subprocess.check_output(['git', 'status', '--porcelain'], text=True).strip():
        raise SystemExit('Commit source before submission')
    args = [x for x in a.args if x != '--']
    if any(re.search(r'[,;\s]', x) for x in args):
        raise SystemExit('Arguments must not contain spaces, commas or semicolons')
    targets = load_targets()
    entries = [json.loads(x) for x in PAID_LEDGER.read_text().splitlines() if x.strip()] if PAID_LEDGER.exists() else []
    # Submission fails closed on an unreadable scheduler; the priority gate is never skipped.
    queue = resolve_queue_and_priority(
        a.module, a.queue, targets, scheduler_jobs_or_refuse(), getpass.getuser()
    )
    if queue == PAID:
        check_paid(a.hours, targets=targets, entries=entries)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    a.job_dir.mkdir(parents=True)
    source = a.job_dir / 'source'
    source.mkdir()
    subprocess.run(['tar', '-x', '-C', str(source)], input=subprocess.check_output(['git', 'archive', revision]),
                   check=True)
    seconds = int(a.hours * 3600)
    variables = dict(LEANSIGNAL_IMAGE=IMAGE, LEANSIGNAL_PYTHON=PYTHON, LEANSIGNAL_SOURCE=source,
                     LEANSIGNAL_MODULE=a.module, LEANSIGNAL_ARGS=';'.join(args))
    job = subprocess.check_output([QSTAT + 'qsub', '-q', queue, '-l', 'walltime=%d:%02d:00' % (seconds // 3600, seconds % 3600 // 60)]
        + dependency(a.after) + ['-v', ','.join('%s=%s' % kv for kv in variables.items()),
        '-o', str(a.job_dir / 'stdout'), '-e', str(a.job_dir / 'stderr'),
        str(source / 'leansignal/harness/study.pbs')], text=True).strip()
    record = dict(job=job, queue=queue, revision=revision, submitted_unix=time.time(), gpus=1, walltime_hours=a.hours,
                  module=a.module, args=args, after=a.after or None)
    (a.job_dir / 'submission.json').write_text(json.dumps(record, indent=1) + '\n')
    if queue == PAID:
        with PAID_LEDGER.open('a') as f:
            f.write(json.dumps(dict(job=job, submitted_unix=record['submitted_unix'], gpu_hours=a.hours)) + '\n')
    print(json.dumps(record))


if __name__ == '__main__':
    sys.exit(main())
