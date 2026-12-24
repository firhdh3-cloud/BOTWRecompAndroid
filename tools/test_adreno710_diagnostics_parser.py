#!/usr/bin/env python3
"""Regression tests for the Adreno 710 runtime diagnostic log parser."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("adreno_diag", ROOT / "tools/parse_adreno710_diagnostics.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class DiagnosticParserTests(unittest.TestCase):
    def test_mixed_legacy_and_detailed_pace_records(self):
        log = "\n".join([
            "[pace] period 16.67 blocked 1.0 busy 15.0 ms exec 11.0 tex 0.2",
            "[pace] period 16.67 blocked 1.0 busy 15.0 ms exec 11.0 tex 0.2 interval 4 slow 2 game 3.0 render 4.0 gpu 12.0 ab 0",
        ])
        report = MODULE.analyze(log)
        self.assertIn("Frame samples: 2", report)
        self.assertIn("average game/render/GPU: 3.00 ms/4.00 ms/12.00 ms", report)
        self.assertIn("GPU time is near the frame budget", report)

    def test_reports_30fps_compliance_and_tail_latency_with_mixed_records(self):
        log = "\n".join([
            "[pace] period 30.00 blocked 1.0 busy 29.0 ms exec 10.0 tex 0.2",
            "[pace] period 33.33 blocked 1.0 busy 32.0 ms exec 11.0 tex 0.2",
            "[pace] period 40.00 blocked 1.0 busy 39.0 ms exec 12.0 tex 0.2",
            "[pace] period 50.00 blocked 1.0 busy 49.0 ms exec 13.0 tex 0.2 interval 1 slow 1 game 8.0 render 24.0 gpu 25.0 ab 0",
        ])
        report = MODULE.analyze(log)
        self.assertIn("30 FPS pacing: 2/4 intervals (50.0%)", report)
        self.assertIn("p95/p99 50.00/50.00 ms", report)
        self.assertIn("average game/render/GPU: 8.00 ms/24.00 ms/25.00 ms", report)

    def test_timer_tolerance_matches_30fps_compliance_tool(self):
        log = "\\n".join([
            "[pace] period 34.00 blocked 1 busy 30 ms exec 20 tex 0.2",
            "[pace] period 34.34 blocked 1 busy 30 ms exec 20 tex 0.2",
        ])
        report = MODULE.analyze(log)
        self.assertIn("30 FPS pacing: 1/2 intervals (50.0%)", report)
        self.assertIn("within 34.33 ms (30 FPS deadline + 1.00 ms timer tolerance)", report)

    def test_texture_power_gpu_and_hitch_records(self):
        log = "\n".join([
            "[texture-trace] window 5.0s frame 300 kind bc-cpu levels 4 source 8.0MiB staging 4.0MiB cpu-decode 12.0ms max-level 5.0ms",
            "[power] 3.2 W battery 34.0 C soc 49.0 C cpu 82.0% mhz 1800,1400 thermal 1 headroom 0.75 frame 300 ab 0",
            "[gpufloor] clock 650 MHz, floor 1 (mode auto), 12 frames missed in all, 4 beats",
            "[hitch] frame 300: 42.0 ms = backend exec 25.0 (of which GPU waits 9.0) + present 2.0 + other 15.0; 900 draws, 4 submits, compiles 2 pending",
        ])
        report = MODULE.analyze(log)
        self.assertIn("bc-cpu: 4 levels", report)
        self.assertIn("battery temp avg/max 34.00 C/34.0 C", report)
        self.assertIn("latest 650 MHz", report)
        self.assertIn("shader compiles were pending", report)

    def test_command_histogram_records(self):
        log = "\n".join([
            "[cmdhist] 12 lists, 60 frames: 240 records 12.5 KB a frame (4.5 KB of it copied data, header 16 bytes)",
            "[cmdhist] SET_CONSTANT_BUFFER 80 a frame, 4.5 KB a frame (data 2.0 KB), largest 256 bytes",
        ])
        report = MODULE.analyze(log)
        self.assertIn("12 lists over 60 frames", report)
        self.assertIn("SET_CONSTANT_BUFFER: 80/frame", report)

    def test_empty_log_is_explicit(self):
        report = MODULE.analyze("ordinary log line without diagnostic markers")
        self.assertIn("No recognized diagnostic records found", report)
        self.assertIn("not proof of a fix", report)

    def test_writeback_pool_waits_are_reported_by_detailed_parser(self):
        log = "\n".join([
            "[vk] write-back small slots full (256 so far; slot 255/256): waiting for the GPU (submission 812)",
            "[vk] write-back large slots full (32 so far; slot 31/32): waiting for the GPU (submission 813)",
            "[vk] write-back small slots full (512 so far; slot 255/256): dropped, not waiting for the GPU (submission 814)",
        ])
        report = MODULE.analyze(log)
        self.assertIn("Write-back ring-full events: 3 log records", report)
        self.assertIn("small: latest 255/256 slots occupied, cumulative full count 512, 1 wait records, 1 drop records", report)
        self.assertIn("large: latest 31/32 slots occupied, cumulative full count 32, 1 wait records, 0 drop records", report)
        self.assertIn("compare small vs large pool", report)

    def test_texture_memory_pressure_hysteresis_transitions_are_reported(self):
        log = "\n".join([
            "[vk] texture memory pressure entered (MemAvailable 742 MB); using content-preserving page reclaim",
            "[vk] texture memory pressure cleared (MemAvailable 1104 MB); using content-preserving page reclaim",
        ])
        report = MODULE.analyze(log)
        self.assertIn("Texture memory pressure transitions: 2; 1 entered, 1 cleared", report)
        self.assertIn("lowest MemAvailable at pressure entry: 742 MB", report)

    def test_renderer_stats_expose_feedback_copy_and_wait_pressure(self):
        log = (
            "[vk] t=123.4 frame 9000 30.0 fps max 66ms level HyruleField (900 draws, 40 skipped, 12 passes, 4 dispatches (1 chained), 2 flushes, "
            "wait 956ms, compile 3 (waited 120ms), fbcopy 18 (229.0 MPix, read 9, breaks 5), "
            "upload 64.0MB, binds 22 pipe 12 sets"
        )
        report = MODULE.analyze(log)
        self.assertIn("Renderer-stat windows: 1; average GPU wait 956.0 ms", report)
        self.assertIn("feedback-copy traffic 229.0 MPix/window", report)
        self.assertIn("900 draws, 12 passes, 956 ms wait, 18 feedback copies", report)

    def test_renderer_stats_use_existing_periodic_vk_log(self):
        device = (ROOT / "runtime/nvn/vulkan/device.c").read_text(encoding="utf-8")
        self.assertIn("renderer_stats());", device)
        self.assertIn('LOG("[vk] t=%.1f frame', device)


if __name__ == "__main__":
    unittest.main()
