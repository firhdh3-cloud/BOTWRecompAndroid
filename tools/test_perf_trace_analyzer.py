#!/usr/bin/env python3
"""Regression tests for performance CSV analysis and evidence labeling."""
import csv
import tempfile
import unittest
from pathlib import Path

from analyze_perf_trace import analyze

FIELDS = [
    "record_type", "wall_time_ms", "monotonic_ns", "frame_ms", "fps",
    "blocked_ms", "cpu_busy_ms", "game_ms", "render_ms", "gpu_ms",
    "target_ms", "present_interval", "steps", "pace_slow", "cause_hint",
    "evidence_level", "rss_mb", "available_mb", "cpu_pct", "cluster_mhz",
    "soc_temp_c", "battery_temp_c", "battery_pct", "power_w",
    "thermal_status", "thermal_headroom", "plugged", "dropped_records", "event",
]


class PerfTraceAnalyzerTests(unittest.TestCase):
    def make_csv(self, rows):
        tmp = tempfile.NamedTemporaryFile("w", newline="", encoding="utf-8", suffix=".csv", delete=False)
        with tmp:
            writer = csv.DictWriter(tmp, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        self.addCleanup(lambda: Path(tmp.name).unlink(missing_ok=True))
        return Path(tmp.name)

    def test_correlates_drops_without_claiming_causation(self):
        path = self.make_csv([
            {"record_type": "system", "monotonic_ns": 900_000_000, "available_mb": 220,
             "cpu_pct": 75, "soc_temp_c": 48, "thermal_status": 2, "thermal_headroom": .9,
             "dropped_records": 1},
            {"record_type": "event", "monotonic_ns": 1_350_000_000,
             "event": "[vk] fbcopy 18 (read 14, breaks 3) snapshot_image feedback"},
            {"record_type": "event", "monotonic_ns": 1_400_000_000,
             "event": "[vk] pipeline shader compile wait 45ms"},
            {"record_type": "frame", "monotonic_ns": 1_500_000_000, "frame_ms": 41,
             "target_ms": 33.33, "cause_hint": "gpu_time_high",
             "evidence_level": "strong_component_signal", "gpu_ms": 31, "game_ms": 7, "render_ms": 8,
             "blocked_ms": 4, "cpu_busy_ms": 8},
            {"record_type": "frame", "monotonic_ns": 2_500_000_000, "frame_ms": 30,
             "target_ms": 33.33, "cause_hint": "within_target", "evidence_level": "measured"},
        ])
        report = analyze(path)
        self.assertIn("Target-deadline compliance: 1/2 (50.0%)", report)
        self.assertIn("30 FPS ceiling", report)
        self.assertIn("gpu_time_high [strong_component_signal]", report)
        self.assertIn("pipeline/shader", report)
        self.assertIn("framebuffer feedback/copies", report)
        self.assertIn("Event categories observed near late frames", report)
        self.assertIn("100 ms before", report)
        self.assertIn("blocked=4.00, cpu_busy=8.00, game=7.00, render=8.00, gpu=31.00", report)
        self.assertIn("low available RAM (220 MB)", report)
        self.assertIn("Android thermal status 2", report)
        self.assertIn("correlations, not proof of causation", report)
        self.assertIn("logger-dropped records: 1", report)

    def test_30fps_metric_is_independent_of_60fps_target(self):
        path = self.make_csv([
            {"record_type": "frame", "monotonic_ns": 1, "frame_ms": 30,
             "target_ms": 16.67, "cause_hint": "game_thread_work_high", "evidence_level": "strong_component_signal"},
            {"record_type": "frame", "monotonic_ns": 2, "frame_ms": 35,
             "target_ms": 16.67, "cause_hint": "game_thread_work_high", "evidence_level": "strong_component_signal"},
        ])
        report = analyze(path)
        self.assertIn("Target-deadline compliance: 0/2 (0.0%)", report)
        self.assertIn("30 FPS ceiling (<= 34.33 ms): 1/2 (50.0%)", report)

    def test_invalid_timing_rows_are_not_in_denominator(self):
        path = self.make_csv([
            {"record_type": "frame", "monotonic_ns": 1, "frame_ms": 30, "target_ms": 33.33},
            {"record_type": "frame", "monotonic_ns": 2, "frame_ms": "", "target_ms": 33.33},
            {"record_type": "frame", "monotonic_ns": 3, "frame_ms": 0, "target_ms": 33.33},
        ])
        report = analyze(path)
        self.assertIn("valid timing samples: 1; invalid timing rows: 2", report)
        self.assertIn("Target-deadline compliance: 1/1 (100.0%)", report)

    def test_unresolved_drop_stays_unresolved(self):
        path = self.make_csv([
            {"record_type": "frame", "monotonic_ns": 2_000_000_000, "frame_ms": 50,
             "target_ms": 33.33, "cause_hint": "unresolved_frame_drop",
             "evidence_level": "unknown"},
        ])
        report = analyze(path)
        self.assertIn("unresolved_frame_drop [unknown]", report)
        self.assertIn("root cause remains unresolved", report)

    def test_missing_frames_is_clear(self):
        path = self.make_csv([{"record_type": "event", "monotonic_ns": 1, "event": "shader compile"}])
        self.assertIn("No frame records found", analyze(path))

    def test_no_valid_timing_is_clear(self):
        path = self.make_csv([{"record_type": "frame", "frame_ms": "nan", "target_ms": 33.33}])
        self.assertIn("none has valid positive frame_ms", analyze(path))


if __name__ == "__main__":
    unittest.main()
