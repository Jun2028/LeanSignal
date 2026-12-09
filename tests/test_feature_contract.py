"""The features the extractor writes are the ones the analyses accept (needs numpy)."""
import hashlib
import json
import unittest

from leansignal.analysis import dissociation_test as dt
from leansignal.analysis import internal_signals as isg
from leansignal.features import prefill_features as pf
from leansignal.features import prefill_lean_start as pl


def sha(d):
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()


class FeatureContract(unittest.TestCase):
    def test_frozen_feature_hashes(self):
        """The two frozen definitions keep their printed hash; a change needs a new version."""
        self.assertEqual(sha(pf.FEATURES)[:12], '3b05d7f2f5a4')      # prefill-v1
        self.assertEqual(pl.feature_hash(pl.features_for(36))[:12], '683d9c26f243')  # lean-start

    def test_extractor_matches_analysis(self):
        self.assertTrue(sha(pf.FEATURES).startswith(isg.FEATURE_HASH_PREFIX))
        self.assertEqual(pf.quarter_layers(30), dt.quarter_layers(30))

    def test_other_depths_need_their_own_hash(self):
        f30 = pf.features_for(30)
        self.assertTrue(dt.check_spec(dict(hash=sha(f30), features=f30)))
        self.assertTrue(dt.check_spec(dict(hash=sha(pf.FEATURES), features=pf.FEATURES)))
        self.assertFalse(dt.check_spec(dict(hash=sha(pf.FEATURES), features=f30)))
        for bad in (dict(f30, layers=[8, 15, 22, 30]), dict(f30, top_p=0.9)):
            self.assertFalse(dt.check_spec(dict(hash=sha(bad), features=bad)))


if __name__ == '__main__':
    unittest.main()
