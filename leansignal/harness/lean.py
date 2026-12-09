"""The one way to launch Lean: `run_lean` compiles a file inside a host-wide slot under a watchdog.

A Lean process importing Mathlib keeps ~5,500 .olean files mapped, and each mapping holds an entry
in the host's file table (131,072 on the login nodes, shared by every user). When the table
fills, every process on the host fails with "Too many open files in system". `--workers` is chosen
per run, so the bound is enforced here: each launch holds an exclusive flock on one of SLOTS lock
files for the lifetime of the process, and waits while the table is above FILE_TABLE_LIMIT. Six
slots cap all agents together at ~33k entries. The kernel releases a lock when its holder exits.

Some tactics (aesop) do not check maxHeartbeats, so only a wall-clock watchdog ends them: every
launch has a silence limit and a wall limit.
"""
import argparse
import contextlib
try:
    import fcntl
except ImportError:
    fcntl = None
import hashlib
import json
import os
from pathlib import Path
try:
    import resource
except ImportError:
    resource = None
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
from typing import NamedTuple, Optional, Union

LEAN = Path(os.environ.get('LEANSIGNAL_LEAN_BIN') or shutil.which('lean')
            or Path('~/.elan/toolchains/leanprover--lean4---v4.9.0/bin/lean').expanduser())
SLOT_DIR = Path(os.environ.get('LEANSIGNAL_LEAN_SLOT_DIR', '/var/tmp/leansignal-lean-slots'))
SLOTS = 6
FILE_TABLE_LIMIT = 100000  # entries in use (all users) above which a new Lean process waits
CPU_KILLED = (-getattr(signal, 'SIGXCPU', 24), -getattr(signal, 'SIGKILL', 9))
ARCHIVE = Path(os.environ.get('LEANSIGNAL_LEAN_ARCHIVE', '/var/tmp/lean49-mathlib-f0957a7.tar'))
ARCHIVE_SHA256 = 'd48db361bccb3696799de620aec8588fb0afc33308ee34ec76541deb5406985e'
CACHE_LIMIT = 4 * 1024 ** 3


def lean_path(project):
    """LEAN_PATH for a Lake project whose packages are built."""
    path = ':'.join(str(p) for p in sorted(Path(project).glob('.lake/packages/*/.lake/build/lib')))
    if not path:
        raise ValueError('No Lean package libraries under %s' % project)
    return path


PROJECT_ENV = 'LEANSIGNAL_LEAN_PROJECT'


def use_project(project):
    """Set the Lake project for project_lean_path in this process and the worker processes it starts."""
    os.environ[PROJECT_ENV] = str(project)


def project_lean_path():
    return lean_path(os.environ[PROJECT_ENV])


def try_slot(slot_dir=SLOT_DIR, slots=SLOTS):
    """Return an open descriptor holding a free slot's lock, or None if all are taken."""
    slot_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    for i in range(slots):
        fd = os.open(slot_dir / ('slot-%d' % i), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fd
        except BlockingIOError:
            os.close(fd)
    return None


def file_table_full(limit=FILE_TABLE_LIMIT):
    try:
        return int(Path('/proc/sys/fs/file-nr').read_text().split()[0]) > limit
    except (OSError, ValueError, IndexError):
        return False


@contextlib.contextmanager
def lean_slot(slot_dir=SLOT_DIR, slots=SLOTS, poll=2.0):
    """Block until a slot is free and the host's file table has room; hold the slot inside."""
    while True:
        fd = None if file_table_full() else try_slot(slot_dir, slots)
        if fd is not None:
            break
        time.sleep(poll)
    try:
        yield
    finally:
        os.close(fd)


class LeanRun(NamedTuple):
    """returncode is None when the watchdog killed the process; killed says which limit did."""
    returncode: Optional[int]
    killed: Optional[str]
    stdout: str
    stderr: str
    wall_seconds: float
    cpu_seconds: float


def run_lean(path, lib_path, *, silence: float, wall: float, cpu_limit: Optional[int] = None,
             watch: Union[Path, None] = None, merge_output: bool = True, lean=LEAN, poll: float = 2.0,
             slot_dir=None) -> LeanRun:
    """Compile `path` with `lean -j 1` and LEAN_PATH=lib_path, inside a host-wide slot.

    The process is killed (killed='silence') when `watch` (default: its own output) has not grown
    for `silence` seconds, or (killed='wall') after `wall` seconds. cpu_limit sets RLIMIT_CPU; a
    process it ends has returncode -SIGXCPU or -SIGKILL. With merge_output, stderr is in stdout.
    Wall time starts when the slot is held; CPU time is the child's own.
    """
    preexec = None
    if cpu_limit is not None:
        lim = int(cpu_limit)
        preexec = lambda: resource.setrlimit(resource.RLIMIT_CPU, (lim, lim + 5))  # noqa: E731
    slot = lean_slot() if slot_dir is None else lean_slot(Path(slot_dir))
    with slot, tempfile.TemporaryDirectory(prefix='ls-lean-') as tmp:
        out_path, err_path = Path(tmp) / 'stdout', Path(tmp) / 'stderr'
        start = time.monotonic()
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        with open(out_path, 'w') as out_f, open(err_path, 'w') as err_f:
            proc = subprocess.Popen([str(lean), '-j', '1', str(path)], env=dict(os.environ, LEAN_PATH=lib_path),
                                    stdout=out_f, stderr=subprocess.STDOUT if merge_output else err_f,
                                    text=True, preexec_fn=preexec)
            watched = [Path(watch)] if watch is not None else [out_path, err_path]
            size, last, killed = -1, start, None
            while True:
                try:
                    proc.wait(timeout=poll)
                    break
                except subprocess.TimeoutExpired:
                    pass
                now = time.monotonic()
                cur = sum(p.stat().st_size for p in watched if p.exists())
                if cur != size:
                    size, last = cur, now
                if now - start > wall or now - last > silence:
                    killed = 'wall' if now - start > wall else 'silence'
                    proc.kill()
                    proc.wait()
                    break
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        return LeanRun(returncode=None if killed else proc.returncode, killed=killed,
                       stdout=out_path.read_text(errors='replace'), stderr=err_path.read_text(errors='replace'),
                       wall_seconds=time.monotonic() - start,
                       cpu_seconds=after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime)


def stage(archive=ARCHIVE, parent=Path('/var/tmp')):
    """Unpack the pinned Lean 4.9.0 / Mathlib f0957a7 build into a new disposable project on this host.

    Network file I/O makes Mathlib imports from shared storage slow, so Lean reads a local copy. Only .olean
    files and the manifests are extracted; the archive is left unchanged. Returns the record."""
    h = hashlib.sha256()
    with open(archive, 'rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    if h.hexdigest() != ARCHIVE_SHA256:
        raise ValueError('Lean archive hash mismatch')
    dest = Path(tempfile.mkdtemp(prefix='leansignal-lean49-', dir=parent))
    total, count = 0, 0
    with tarfile.open(archive) as tf:
        for member in tf:
            path = Path(member.name)
            if path.is_absolute() or '..' in path.parts:
                raise ValueError('Invalid archive path')
            if not member.isfile() or not (path.suffix == '.olean'
                                           or member.name in ('lean-toolchain', 'lake-manifest.json')):
                continue
            total += member.size
            count += 1
            if total > CACHE_LIMIT:
                raise ValueError('Cache size limit exceeded')
            target = dest / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with tf.extractfile(member) as source, target.open('xb') as out:
                shutil.copyfileobj(source, out)
    return dict(project=str(dest), archive_sha256=ARCHIVE_SHA256, bytes=total, files=count, host=os.uname().nodename,
                retention='disposable: remove it (rm -r) when the task that staged it ends its Lean work')


def self_test():
    with tempfile.TemporaryDirectory(dir=Path.home()) as tmp:  # /tmp is mounted noexec on the login nodes
        d = Path(tmp)
        a, b = try_slot(d, 2), try_slot(d, 2)
        assert a is not None and b is not None and try_slot(d, 2) is None, 'two slots, third must wait'
        os.close(a)
        c = try_slot(d, 2)
        assert c is not None, 'a released slot is reusable'
        os.close(b)
        os.close(c)
        holder = subprocess.Popen([sys.executable, '-c', 'import fcntl,os,sys,time\n'
                                   'fd=os.open(sys.argv[1],os.O_RDWR|os.O_CREAT)\n'
                                   'fcntl.flock(fd,fcntl.LOCK_EX)\nprint(1,flush=True)\ntime.sleep(60)',
                                   str(d / 'slot-0')], stdout=subprocess.PIPE, text=True)
        holder.stdout.readline()
        fd = try_slot(d, 1)
        assert fd is None, 'a slot locked by another process is taken'
        holder.kill()
        holder.wait()
        fd = try_slot(d, 1)
        assert fd is not None, 'a killed holder releases its slot'
        os.close(fd)
        fake = d / 'lean'
        fake.write_text('#!%s\nimport sys, time\nprint("elaborating", flush=True)\n'
                        'time.sleep(float(open(sys.argv[3]).read()))\nprint("done")\n' % sys.executable)
        fake.chmod(0o755)
        (d / 'hang.lean').write_text('30')
        (d / 'quick.lean').write_text('0')
        slots = d / 'slots'
        r = run_lean(d / 'hang.lean', '', silence=1, wall=20, lean=fake, poll=0.2, slot_dir=slots)
        assert r.killed == 'silence' and r.returncode is None and r.wall_seconds < 5, r
        assert r.stdout == 'elaborating\n', r
        r = run_lean(d / 'hang.lean', '', silence=20, wall=1, lean=fake, poll=0.2, slot_dir=slots)
        assert r.killed == 'wall' and r.wall_seconds < 5, r
        r = run_lean(d / 'quick.lean', '', silence=5, wall=5, lean=fake, poll=0.2, slot_dir=slots)
        assert r.killed is None and r.returncode == 0 and r.stdout == 'elaborating\ndone\n', r
    print('lean self-test passed')


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('command', choices=['stage', 'self-test'])
    p.add_argument('--record', type=Path, help='stage: write the cache record (JSON) here; it must not exist')
    a = p.parse_args()
    if a.command == 'self-test':
        return self_test()
    if a.record is None or a.record.exists():
        p.error('stage needs a new --record path')
    record = stage()
    a.record.parent.mkdir(parents=True, exist_ok=True)
    a.record.write_text(json.dumps(record, indent=1) + '\n')
    print(json.dumps(record))


if __name__ == '__main__':
    main()
