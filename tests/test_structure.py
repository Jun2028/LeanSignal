"""Boundaries and past mistakes, checked on the source tree (stdlib only, no GPU or Lean).

Each check names the fix in its error. `python3 tests/test_structure.py <tree>` runs the checks on
another checkout, such as an old commit's `git archive`, and prints each one's failures.
"""
import ast
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

REPO = Path(__file__).resolve().parents[1]
ROOT = Path(os.environ.get('LEANSIGNAL_CHECK_ROOT', REPO))

LAYERS = ('harness', 'analysis', 'features', 'studies')
ALLOWED = {
    'harness': {'harness'},
    'analysis': {'harness', 'analysis'},
    'features': {'harness', 'analysis', 'features'},
    'studies': {'harness', 'analysis', 'features', 'studies'},
}
MACHINERY = {'leansignal.harness.engine', 'leansignal.harness.lean', 'leansignal.harness.submit'}
LEAN_LAUNCHER = 'leansignal/harness/lean.py'
ENGINE_OWNER = 'leansignal/harness/engine.py'
PROCESS_CALLS = {'run', 'Popen', 'call', 'check_call', 'check_output', 'system', 'execv', 'execvp', 'execve',
                 'spawnv', 'spawnvp'}
LEAN_WORD = re.compile(r'(^|[^\w])(lean|lake)([^\w.]|$)|\.elan|bin/lean', re.I)
DETACH = re.compile(r'\b(nohup|setsid|disown)\b|\btmux\s+new|\bscreen\s+-d')


def python_files(root=ROOT):
    """Tracked-looking Python sources: the package, tests, and any old-layout scripts/ folder."""
    for top in ('leansignal', 'scripts', 'tests'):
        yield from sorted((root / top).rglob('*.py'))


def rel(path, root=ROOT):
    return path.relative_to(root).as_posix()


def imports(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                yield node.lineno, a.name
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.lineno, node.module
            for a in node.names:
                yield node.lineno, node.module + '.' + a.name


def layer_violations(root=ROOT):
    """A layer imports only the layers ALLOWED for it; analysis never imports the GPU/Lean/PBS machinery."""
    bad = []
    for path in sorted((root / 'leansignal').glob('*/*.py')):
        layer = path.parent.name
        if layer not in LAYERS:
            bad.append('%s: unknown folder %s; use one of %s' % (rel(path, root), layer, ', '.join(LAYERS)))
            continue
        for line, name in imports(ast.parse(path.read_text())):
            parts = name.split('.')
            if parts[0] != 'leansignal' or len(parts) < 2:
                continue
            target = parts[1]
            if target in LAYERS and target not in ALLOWED[layer]:
                bad.append('%s:%d imports %s; %s may import only %s (docs/code-structure.md)'
                           % (rel(path, root), line, name, layer, ', '.join(sorted(ALLOWED[layer]))))
            if layer == 'analysis' and '.'.join(parts[:3]) in MACHINERY:
                bad.append('%s:%d imports %s; analysis runs on saved outputs only, move the step to studies/'
                           % (rel(path, root), line, name))
    return bad


def _mentions_lean(node):
    for n in ast.walk(node):
        text = n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else \
            n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None
        if text is not None and LEAN_WORD.search(text):
            return True
    return False


def lean_launch_violations(root=ROOT):
    """Lean starts only in harness/lean.py, inside a host-wide slot and under a silence and wall limit.

    Mistakes this catches: 16 unslotted workers filled login-1's file table (005, fixed by #14);
    a check bounded only by heartbeats ran for hours under aesop (144, amendment 2)."""
    bad = []
    for path in python_files(root):
        if rel(path, root) == LEAN_LAUNCHER:
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) \
                    and node.func.attr in PROCESS_CALLS and node.args and _mentions_lean(node.args[0]):
                bad.append('%s:%d starts Lean directly; call leansignal.harness.lean.run_lean (slot + watchdog)'
                           % (rel(path, root), node.lineno))
    return bad


def engine_violations(root=ROOT):
    """A vLLM engine is built only by harness/engine.py, which never enables prefix caching.

    Mistake this catches: prefix caching with RECOMPUTE preemption corrupted whole theorems' samples (005)."""
    bad = []
    for path in python_files(root):
        r = rel(path, root)
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == 'enable_prefix_caching' and not (isinstance(kw.value, ast.Constant)
                                                                  and kw.value.value is False):
                        bad.append('%s:%d sets enable_prefix_caching; generate through '
                                   'leansignal.harness.engine.generation_engine' % (r, node.lineno))
            if r == ENGINE_OWNER:
                continue
            if isinstance(node, ast.Call) and (getattr(node.func, 'id', None) == 'LLM'
                                               or getattr(node.func, 'attr', None) == 'LLM'):
                bad.append('%s:%d builds a vLLM engine; use leansignal.harness.engine.generation_engine'
                           % (r, node.lineno))
    return bad


def added_lines(root=ROOT, base='origin/main'):
    """(path, line) for lines this branch adds to shell, PBS and Python files, relative to base."""
    merge_base = subprocess.check_output(['git', '-C', str(root), 'merge-base', 'HEAD', base], text=True).strip()
    diff = subprocess.check_output(['git', '-C', str(root), 'diff', '-U0', merge_base, '--', '*.sh', '*.pbs', '*.py'],
                                   text=True)
    path = None
    for line in diff.splitlines():
        if line.startswith('+++ '):
            path = line[6:] if line.startswith('+++ b/') else None
        elif line.startswith('+') and path:
            yield path, line[1:]


def detach_violations(lines):
    """Long jobs on login-2 run as systemd user units: the host ends an ssh session's processes,
    nohup, setsid and tmux included, when the session closes (038's first verify loop died this way)."""
    return ['%s adds %r; run long jobs as `systemd-run --user --unit=<name> --same-dir <command>` '
            '(verify-harness skill)' % (path, text.strip()) for path, text in lines
            if DETACH.search(text) and not path.startswith('tests/')]


class Structure(unittest.TestCase):
    def test_layers(self):
        self.assertEqual(layer_violations(), [])

    def test_lean_only_through_harness(self):
        self.assertEqual(lean_launch_violations(), [])

    def test_engine_only_through_harness(self):
        self.assertEqual(engine_violations(), [])

    def test_no_detached_jobs_added(self):
        self.assertEqual(detach_violations(added_lines()), [])

    def test_lean_limits_are_required(self):
        import inspect
        from leansignal.harness.lean import run_lean
        params = inspect.signature(run_lean).parameters
        for name in ('silence', 'wall'):
            self.assertIs(params[name].default, inspect.Parameter.empty, name + ' must have no default')
            self.assertEqual(params[name].kind, inspect.Parameter.KEYWORD_ONLY)

    def test_checks_catch_their_mistakes(self):
        bad = {
            'unslotted.py': "import subprocess\nsubprocess.run([lean, '-j', '1', path])\n",
            'popen.py': "import subprocess\nproc = subprocess.Popen([LEAN, '-j', '1', str(p)])\n",
            'cached.py': "from vllm import LLM\nLLM(model=m, enable_prefix_caching=True)\n",
        }
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / 'scripts'
            d.mkdir()
            for name, code in bad.items():
                (d / name).write_text(code)
            self.assertEqual(len(lean_launch_violations(Path(tmp))), 2)
            self.assertEqual(len(engine_violations(Path(tmp))), 2)
        self.assertEqual(len(detach_violations([('loop.sh', 'setsid nohup ./verify_loop.sh &')])), 1)
        self.assertEqual(detach_violations([('loop.sh', 'systemd-run --user --unit=ls-verify ./verify_loop.sh')]), [])


if __name__ == '__main__':
    if len(sys.argv) == 2 and Path(sys.argv[1]).is_dir():
        tree = Path(sys.argv[1]).resolve()
        for check in (layer_violations, lean_launch_violations, engine_violations):
            found = check(tree)
            print('%s: %d' % (check.__name__, len(found)))
            for f in found:
                print('  ' + f)
    else:
        unittest.main()
