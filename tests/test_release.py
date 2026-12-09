"""Release sanity checks (stdlib only, cross-platform)."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD_LINK = re.compile(r'\[[^\]]*\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
FENCE = re.compile(r'^```.*?^```', re.M | re.S)
TOP_DOCS = (
    'README.md',
    'docs/code-structure.md',
    'talk/README.md',
    'talk/refutations.md',
    'talk/slides/README.md',
)
DISALLOWED_PATHS = (
    'AGENTS.md',
    'instructions',
    '.agents',
    '.claude',
    'talk/email.md',
    'talk/packet.md',
    'talk/packet-verdict.md',
    'talk/packet_gate.py',
    'tests/local_check.sh',
    'tests/gate_targets.py',
)


class ReleaseChecks(unittest.TestCase):
    def test_refutation_certificates_match_index(self):
        proc = subprocess.run(
            [sys.executable, 'talk/refutations.py', '--check'],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_top_level_docs_have_no_broken_links(self):
        broken = []
        for name in TOP_DOCS:
            path = ROOT / name
            self.assertTrue(path.is_file(), f'missing doc: {name}')
            text = path.read_text(encoding='utf-8')
            for target in MD_LINK.findall(FENCE.sub('', text)):
                if target.startswith(('http://', 'https://', 'mailto:', '#', '/')):
                    continue
                url = target.split('#', 1)[0]
                if url and not path.parent.joinpath(url).exists():
                    broken.append(f'{name} -> {target}')
        self.assertEqual(broken, [])

    def test_no_internal_agent_or_cluster_scaffolding(self):
        present = [p for p in DISALLOWED_PATHS if (ROOT / p).exists()]
        self.assertEqual(present, [])

    def test_no_work_logs_or_intermediate_artifacts(self):
        bad = []
        for path in (ROOT / 'experiments').rglob('*'):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT).as_posix()
            name = path.name
            if (
                name in ('dev_log.md', 'CRITIC_FIXES.md', 'related_work_log.md', 'mock.json', 'engine-check.json')
                or name.startswith(('dry-run', 'pilot'))
                or path.suffix in ('.log', '.pbs', '.sh')
            ):
                bad.append(rel)
        self.assertEqual(bad, [])


if __name__ == '__main__':
    unittest.main()
