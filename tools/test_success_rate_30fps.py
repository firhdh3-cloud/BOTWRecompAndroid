#!/usr/bin/env python3
import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("success_rate_30fps.py")
SPEC = importlib.util.spec_from_file_location("success_rate_30fps", MODULE)
SUCCESS_RATE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SUCCESS_RATE)
summarize = SUCCESS_RATE.summarize


class SuccessRateTests(unittest.TestCase):
    def test_jitter_passes_and_slow_frames_fail(self):
        log = "".join(f"[pace] period {p} blocked 1\n" for p in (33.30, 33.40, 40.0, 50.0))
        result = summarize(log)
        self.assertEqual((result["passed"], result["samples"]), (2, 4))
        self.assertEqual(result["p99"], 50.0)

    def test_default_tolerance_matches_diagnostic_analyzers(self):
        log = "".join(f"[pace] period {p}\\n" for p in (34.00, 34.34))
        result = summarize(log)
        self.assertEqual((result["passed"], result["samples"]), (1, 2))
        self.assertEqual(SUCCESS_RATE.DEFAULT_TOLERANCE_MS, 1.0)

    def test_no_samples(self):
        self.assertIsNone(summarize("startup only\n"))

    def test_rejects_invalid_tolerance(self):
        for tolerance in (-0.1, float("nan"), float("inf")):
            with self.subTest(tolerance=tolerance):
                with self.assertRaises(ValueError):
                    summarize("[pace] period 33.0\n", tolerance)


if __name__ == "__main__":
    unittest.main()
