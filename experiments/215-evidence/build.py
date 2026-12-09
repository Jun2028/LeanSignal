#!/usr/bin/env python3
"""Rebuild the evidence pack from the merged records and the read-only reduced rows.

usage (from the repository root): python3 experiments/215-evidence/build.py
Writes evidence.json and evidence.md beside this file. CPU only; no GPU and no Lean.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from leansignal.analysis import evidence  # noqa: E402

if __name__ == '__main__':
    sys.exit(evidence.main(['build', '--out', str(HERE / 'evidence.json'),
                            '--md', str(HERE / 'evidence.md')]))
