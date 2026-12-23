#!/usr/bin/env python3
"""Unit tests for the Adreno 710 runtime log analyzer."""
import importlib.util
import unittest
from pathlib import Path

MODULE = Path(__file__).with_name("analyze_adreno710_log.py")
SPEC = importlib.util.spec_from_file_location("adreno_log_analyzer", MODULE)
ANALYZER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANALYZER)


class AnalyzerTests(unittest.TestCase):
    def test_parses_frame_threads_and_gpu(self):
        log = (
            "[pace] period 33.33 blocked 1.00 busy 29.00 ms exec 12.00 tex 2.00 "
            "interval 1 slow 1 game 8.00 render 24.00 gpu 25.00 ab 0\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Frame samples: 1", result)
        self.assertIn("average game/render/GPU: 8.00 ms/24.00 ms/25.00 ms", result)
        self.assertIn("GPU time is near the frame budget", result)
        self.assertIn("render-thread work is near the frame budget", result)


    def test_extended_timing_is_not_hidden_by_earlier_legacy_records(self):
        log = (
            "[pace] period 33.33 blocked 1.00 busy 29.00 ms exec 12.00 tex 2.00\n"
            "[pace] period 33.33 blocked 1.00 busy 29.00 ms exec 12.00 tex 2.00 "
            "interval 1 slow 1 game 8.00 render 24.00 gpu 25.00 ab 0\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Frame samples: 2", result)
        self.assertIn("average game/render/GPU: 8.00 ms/24.00 ms/25.00 ms", result)
        self.assertIn("GPU time is near the frame budget", result)

    def test_parses_frame_pacing_trace(self):
        log = (
            "[pace-trace] n 100 one 100 late-only 24 work-over 8 forced30 0 "
            "period 20.00 blocked 3.00 game 7.00 render 8.00 max 24.00 "
            "avg-step 15.00 over 5 retry 4\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Frame pacing trace windows: 1; 100 frames, late-only 24, work-over 8", result)
        self.assertIn("forced-30 frames 0", result)
        self.assertIn("weighted period/blocked/game/render: 20.00 ms/3.00 ms/7.00 ms/8.00 ms", result)
        self.assertIn("more single-step frames were late despite low measured work", result)

    def test_parses_cpu_core_turn_mask(self):
        log = (
            "[kernel] threads take turns on cores (mask) 0x7 (LARECOMP_CORE_LOCKS)\\n"
            "[kernel] core turns by priority: a waiter of higher priority takes the turn\\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("CPU core-turn scheduling: enabled in 1 startup record(s), mask(s) 0x7", result)
        self.assertIn("serialize guest threads on cores 1-2", result)
        self.assertIn("priority handoff is enabled", result)

    def test_core_zero_only_default_is_not_flagged_as_extra_serialization(self):
        result = ANALYZER.analyze("[kernel] startup complete\\n")
        self.assertIn("core 0-only is the normal default", result)
        self.assertNotIn("serialize guest threads on cores 1-2", result)

    def test_parses_worker_queue_spin_and_wait_windows(self):
        log = (
            "[jobq] initial worker spin: 750 us\n"
            "[jobq] last 10 s (waiting without the lock): 12 waits for core 0's item, "
            "90 empty passes, 4.5 ms in all, longest 1.20 ms, 0 over 8 ms, 0 over 30 ms\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Worker queue initial spin windows: 750 us", result)
        self.assertIn("waits 12", result)
        self.assertIn("empty passes 90", result)
        self.assertIn("wait time 4.5 ms", result)
        self.assertIn("longest 1.20 ms", result)
        self.assertIn("waiting without the lock", result)

    def test_flags_vulkan_translation_pressure(self):
        log = (
            "[pace] period 33.33 blocked 1.00 busy 29.00 ms exec 25.00 tex 2.00 "
            "interval 1 slow 1 game 8.00 render 26.00 gpu 12.00 ab 0\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Vulkan command-list execution/translation is near the frame budget", result)

    def test_parses_texture_decode_categories(self):
        log = (
            "[texture-trace] window 2.00s frame 120 kind bc-cpu levels 4 "
            "source 8.00MiB staging 16.00MiB cpu-decode 6.500ms max-level 3.000ms\n"
            "[texture-trace] window 2.00s frame 120 kind native levels 2 "
            "source 2.00MiB staging 2.00MiB cpu-decode 0.000ms max-level 0.000ms\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("bc-cpu: 4 levels, 8.00 MiB source, 16.00 MiB staging, 6.50 ms CPU decode", result)
        self.assertIn("native: 2 levels", result)

    def test_parses_dynamic_resolution_and_gpu_effect_profile(self):
        log = (
            "[dynres] 1.00 -> 0.90 (frame 72.0 ms, gpu 31.0 ms)\n"
            "[dynres] 0.90 -> 0.85 (frame 68.0 ms, gpu 29.0 ms)\n"
            "[gpu-profile] sustained GPU pressure: optional effects temporarily skipped (GPU 29.0 ms / 33.3 ms budget)\n"
            "[gpu-profile] GPU headroom recovered: optional effects restored (GPU 18.0 ms / 33.3 ms budget)\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Dynamic-resolution changes: 2; latest scale 0.85, range 0.85-1.00", result)
        self.assertIn("average frame/GPU at change 70.00/30.00 ms", result)
        self.assertIn("GPU optional-effects profile events: 2", result)
        self.assertIn("optional effects temporarily skipped", result)
        self.assertIn("optional effects restored", result)

    def test_reports_vulkan_memory_copy_and_lrz_policy_without_claiming_fps_cause(self):
        log = (
            "[vk] no heap import: shader global memory through CPU copies\n"
            "[vk] Turnip LRZ off (automatic: Adreno710v1), TU_DEBUG=nolrz\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Vulkan guest-memory transport: CPU-copy path active", result)
        self.assertIn("does not prove it is the FPS bottleneck", result)
        self.assertIn("Turnip LRZ: disabled (automatic: Adreno710v1, TU_DEBUG=nolrz)", result)
        self.assertIn("controlled device A/B test", result)

    def test_parses_guest_memory_cpu_copy_trace(self):
        log = (
            "[gcopy-trace] window 2.00s calls 80 load 60 store 20 "
            "bytes 96.00 MiB cpu 18.00 ms max 1.20 ms avg 0.23 ms\\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Guest-memory CPU copy trace windows: 1; 80 calls, 60 loads, 20 stores", result)
        self.assertIn("96.00 MiB copied, 18.00 ms CPU time, max call 1.20 ms", result)
        self.assertIn("does not itself imply a bottleneck", result)

    def test_parses_power_and_gpu_floor(self):
        log = (
            "[power] 2.10 W battery 41.0 C soc 57.0 C cpu 82% mhz 1800/2200 "
            "thermal 4 headroom 0.20 frame 500 ab 0\n"
            "[gpufloor] clock 610 MHz, floor 1 (mode auto), 12 frames missed in all, 7 beats\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("battery temp avg/max 41.00 C/41.0 C", result)
        self.assertIn("SoC temp avg/max 57.00 C/57.0 C", result)
        self.assertIn("latest 610 MHz, floor 1, mode auto", result)

    def test_parses_hitch_breakdown(self):
        log = (
            "[hitch] frame 12: 75 ms = backend exec 40.0 "
            "(of which GPU waits 22.0) + present 5.0 + other 30.0; "
            "700 draws, 12 submits, compiles 2 pending\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Slow-frame hitch samples: 1", result)
        self.assertIn("average total/backend/GPU-wait/present/other 75.00 ms/40.00 ms/22.00 ms/5.00 ms/30.00 ms", result)
        self.assertIn("GPU waits are a substantial share", result)
        self.assertIn("shader compiles were pending", result)


    def test_parses_command_opcode_histogram(self):
        log = (
            "[cmdhist] 3000 lists, 120 frames: 9000 records 512.0 KB a frame "
            "(420.0 KB of it copied data, header 16 bytes)\n"
            "[cmdhist]   BIND_TEXTURES               1200 a frame, 220.0 KB a frame "
            "(data 200.0 KB), largest 4096 bytes\n"
            "[cmdhist]   DRAW_ELEMENTS                800 a frame, 80.0 KB a frame "
            "(data 64.0 KB), largest 2048 bytes\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Command-list histogram: 3000 lists over 120 frames", result)
        self.assertIn("BIND_TEXTURES: 1200/frame, 220.0 KB/frame", result)
        self.assertIn("DRAW_ELEMENTS: 800/frame, 80.0 KB/frame", result)

    def test_missing_diagnostics_is_explicit(self):
        result = ANALYZER.analyze("ordinary startup text only\n")
        self.assertIn("No recognized diagnostic records found", result)
        self.assertIn("not proof of a fix", result)


if __name__ == "__main__":
    unittest.main()
