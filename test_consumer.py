"""Representative existing smoke checks, independent of the tracer and case oracle."""

import unittest

import numpy as np

from fixtures import CASES


class ConsumerSmokeTests(unittest.TestCase):
    def test_meter_readings_are_in_range(self):
        for case in ("promotion", "promotion-control"):
            with self.subTest(case=case):
                self.assertTrue(16_000_000 < CASES[case]() < 17_000_000)

    def test_signals_are_positive_and_finite(self):
        for case in ("solve", "solve-control"):
            with self.subTest(case=case):
                signals = CASES[case]()
                self.assertTrue(np.isfinite(signals).all())
                self.assertTrue((signals > 0).all())

    def test_ingestion_preserves_readings(self):
        for case in ("copy", "copy-control"):
            with self.subTest(case=case):
                self.assertEqual(CASES[case]()["readings"].tolist(), [2, 4, 8])
