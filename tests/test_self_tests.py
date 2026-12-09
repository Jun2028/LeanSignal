"""Run every module's built-in self-test in a fresh process (needs the study container's packages)."""
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SELF_TESTS = {
    'leansignal.harness.lean': ['self-test'],
    'leansignal.harness.rollouts': ['self-test'],
    'leansignal.harness.lean_workbook': ['self-test'],
    'leansignal.harness.submit': ['self-test'],
    'leansignal.analysis.early_abort': ['--self-test'],
    'leansignal.analysis.internal_signals': ['--self-test'],
    'leansignal.analysis.allocation': ['--self-test'],
    'leansignal.analysis.dissociation': ['--self-test'],
    'leansignal.analysis.dissociation_test': ['--self-test'],
    'leansignal.analysis.prompt_truth': ['self-test'],
    'leansignal.analysis.lemma_analysis': ['self-test'],
    'leansignal.analysis.lemma_extract': ['self-test'],
    'leansignal.analysis.evidence': ['self-test'],
    'leansignal.analysis.check_allocation': ['--self-test'],
    'leansignal.analysis.allocation_currency': ['--self-test'],
    'leansignal.analysis.generation_cap': ['--self-test'],
    'leansignal.analysis.verdict_allocation': ['--self-test'],
    'leansignal.analysis.check_budget': ['--self-test'],
    'leansignal.analysis.check_price': ['--self-test'],
    'leansignal.analysis.wall_price': ['--self-test'],
    'leansignal.analysis.charge_curve': ['--self-test'],
    'leansignal.analysis.sealed_ranking': ['self-test'],
    'leansignal.analysis.sealed_length': ['self-test'],
    'leansignal.analysis.misformalised': ['self-test'],
    'leansignal.analysis.pool_vote': ['self-test'],
    'leansignal.analysis.pool_vote_run': ['self-test'],
    'leansignal.analysis.pool_stopping': ['self-test'],
    'leansignal.analysis.fail_path': ['self-test'],
    'leansignal.analysis.attempt_consensus': ['self-test'],
    'leansignal.analysis.body_confidence': ['self-test'],
    'leansignal.analysis.resample_forecast': ['self-test'],
    'leansignal.analysis.depth_curve': ['--self-test'],
    'leansignal.analysis.check_cost': ['self-test'],
    'leansignal.analysis.refutation_allocation': ['self-test'],
    'leansignal.analysis.refutation_reach': ['self-test'],
    'leansignal.analysis.refutation_census': ['--self-test'],
    'leansignal.analysis.formalisation_tax': ['--self-test'],
    'leansignal.analysis.disproof_price': ['--self-test'],
    'leansignal.analysis.refutation_confidence': ['self-test'],
    'leansignal.analysis.attempt_shape': ['self-test'],
    'leansignal.analysis.sibling_budget': ['self-test'],
    'leansignal.analysis.attempt_shape_clean': ['self-test'],
    'leansignal.analysis.attempt_shape_lw': ['self-test'],
    'leansignal.analysis.attempt_shape_pn': ['self-test'],
    'leansignal.analysis.attempt_ablation': ['self-test'],
    'leansignal.analysis.attempt_mechanism': ['self-test'],
    'leansignal.analysis.attempt_cheap': ['self-test'],
    'leansignal.analysis.pool_controls': ['self-test'],
    'leansignal.analysis.two_level': ['self-test'],
    'leansignal.analysis.two_level_lw': ['self-test'],
    'leansignal.analysis.retry_loop': ['self-test'],
    'leansignal.analysis.eight_pool': ['self-test'],
    'leansignal.analysis.eight_length': ['self-test'],
    'leansignal.analysis.base_allocation': ['self-test'],
    'leansignal.analysis.eight_statement': ['self-test'],
    'leansignal.analysis.cross_pool': ['self-test'],
    'leansignal.analysis.error_localisation': ['self-test'],
    'leansignal.analysis.error_order': ['self-test'],
    'leansignal.analysis.failure_map': ['self-test'],
    'leansignal.analysis.failure_map_scope': ['self-test'],
    'leansignal.analysis.map_realign': ['self-test'],
    'leansignal.analysis.error_localisation_strata': ['self-test'],
    'leansignal.analysis.failure_line_shape': ['--self-test'],
    'leansignal.analysis.failure_within_attempt': ['--self-test'],
    'leansignal.analysis.band_unpaired': ['--self-test'],
    'leansignal.analysis.failure_own_lines': ['self-test'],
    'leansignal.analysis.failure_later_errors': ['self-test'],
    'leansignal.analysis.trace_token_control': ['self-test'],
    'leansignal.analysis.failure_class_gap': ['--self-test'],
    'leansignal.analysis.failure_choice_mark': ['self-test'],
    'leansignal.analysis.paired_estimand': ['self-test'],
    'leansignal.analysis.failure_same_word': ['self-test'],
    'leansignal.analysis.marks_32b': ['self-test'],
    'leansignal.features.error_states': ['self-test'],
    'leansignal.features.failure_state_shift': ['self-test'],
    'leansignal.features.failure_attention': ['self-test'],
    'leansignal.features.prefill_features': ['self-test'],
    'leansignal.features.prefill_lean_start': ['self-test'],
    'leansignal.features.prompt_states': ['--self-test'],
    'leansignal.features.engine_timing': ['self-test'],
    'leansignal.studies.lemma_labels': ['self-test'],
    'leansignal.studies.splice': ['self-test'],
    'leansignal.studies.sketch_signal': ['self-test'],
    'leansignal.studies.reformalise': ['self-test'],
    'leansignal.studies.reformalise_f1': ['self-test'],
    'leansignal.studies.reformalise_f2': ['self-test'],
    'leansignal.studies.e_revision': ['self-test'],
    'leansignal.studies.g4prime': ['self-test'],
    'leansignal.studies.rloop': ['self-test'],
    'leansignal.studies.noncot_test': ['self-test'],
    'leansignal.studies.gpu_currency': ['self-test'],
    'leansignal.studies.measured_currency': ['self-test'],
    'leansignal.studies.plan_revision': ['self-test'],
    'leansignal.studies.negation': ['self-test'],
    'leansignal.studies.current_false': ['self-test'],
    'leansignal.studies.resample_refute': ['self-test'],
    'leansignal.studies.resample_population': ['self-test'],
    'leansignal.studies.mobench_retest': ['self-test'],
    'leansignal.studies.test_diagnostic': ['self-test'],
    'leansignal.studies.prefix_resample': ['self-test'],
}


class SelfTests(unittest.TestCase):
    def test_every_module_has_one(self):
        modules = {'leansignal.%s.%s' % (p.parent.name, p.stem) for p in (REPO / 'leansignal').glob('*/*.py')
                   if p.stem not in ('__init__', 'engine', 'lemma_bank')}
        self.assertEqual(modules - set(SELF_TESTS), set(), 'add the new module to SELF_TESTS')
        self.assertEqual(set(SELF_TESTS) - modules, set(), 'remove the stale entry from SELF_TESTS')

    def test_self_tests(self):
        # The loop is about seven minutes: five analysis self-tests take 30-60 s each, and
        # unittest prints no dot until the whole method returns. Name each module so a slow run
        # is not mistaken for a wedge (two turns killed it at 50 s and 200 s).
        for module, args in SELF_TESTS.items():
            print(module, file=sys.stderr, flush=True)
            with self.subTest(module=module):
                proc = subprocess.run([sys.executable, '-m', module] + args, cwd=REPO, capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stdout[-2000:] + proc.stderr[-2000:])


if __name__ == '__main__':
    unittest.main()
