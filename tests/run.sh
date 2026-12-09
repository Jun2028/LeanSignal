#!/usr/bin/env bash
# Run release, structure, feature-contract, and self-test registry checks on CPU.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m unittest \
  tests/test_release.py \
  tests/test_structure.py \
  tests/test_feature_contract.py \
  tests.test_self_tests.SelfTests.test_every_module_has_one \
  -v
