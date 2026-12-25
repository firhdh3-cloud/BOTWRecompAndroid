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


    def test_mixed_legacy_then_detailed_records_keep_thread_metrics(self):
        log = (
            "[pace] period 33.0 blocked 1 busy 30 ms exec 20 tex 0.2\n"
            "[pace] period 34.0 blocked 1 busy 30 ms exec 20 tex 0.2 "
            "interval 1 slow 1 game 8 render 24 gpu 25 ab 0\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("average game/render/GPU: 8.00 ms/24.00 ms/25.00 ms", result)
        self.assertIn("30 FPS pacing: 2/2 intervals (100.0%)", result)

    def test_reports_30fps_deadline_compliance_and_tail(self):
        log = chr(10).join([
            "[pace] period 30.00 blocked 1.0 busy 29.0 ms exec 10.0 tex 0.2",
            "[pace] period 33.33 blocked 1.0 busy 32.0 ms exec 11.0 tex 0.2",
            "[pace] period 40.00 blocked 1.0 busy 39.0 ms exec 12.0 tex 0.2",
            "[pace] period 50.00 blocked 1.0 busy 49.0 ms exec 13.0 tex 0.2",
        ])
        result = ANALYZER.analyze(log)
        self.assertIn("30 FPS pacing: 2/4 intervals (50.0%)", result)
        self.assertIn("p95/p99 50.00/50.00 ms", result)

    def test_missing_diagnostics_is_explicit(self):
        result = ANALYZER.analyze("ordinary startup text only\n")
        self.assertIn("No recognized diagnostic records found", result)
        self.assertIn("not proof of a fix", result)

    def test_parses_writeback_pool_pressure(self):
        log = (
            "[vk] write-back small slots full (256 so far; slot 255/256): waiting for the GPU (submission 812)\n"
            "[vk] write-back large slots full (32 so far; slot 31/32): waiting for the GPU (submission 813)\n"
            "[vk] write-back small slots full (512 so far; slot 255/256): dropped, not waiting for the GPU (submission 814)\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Write-back ring-full events: 3 log records", result)
        self.assertIn("small: latest 255/256 slots occupied, cumulative full count 512, 1 wait records, 1 drop records", result)
        self.assertIn("large: latest 31/32 slots occupied, cumulative full count 32, 1 wait records, 0 drop records", result)
        self.assertIn("compare small vs large pool", result)

    def test_parses_memory_pressure_transitions(self):
        log = (
            "[vk] texture memory pressure entered (MemAvailable 742 MB); using content-preserving page reclaim\n"
            "[vk] texture memory pressure cleared (MemAvailable 1104 MB); using content-preserving page reclaim\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Texture memory pressure transitions: 2; 1 entered, 1 cleared", result)
        self.assertIn("lowest MemAvailable at pressure entry: 742 MB", result)

    def test_parses_renderer_feedback_copy_and_wait_counters(self):
        log = (
            "[vk] t=123.4 frame 9000 30.0 fps max 66ms level HyruleField (900 draws, 40 skipped, 12 passes, 4 dispatches (1 chained), 2 flushes, "
            "wait 956ms, compile 3 (waited 120ms), fbcopy 18 (229.0 MPix, read 9, breaks 5), "
            "upload 64.0MB, binds 22 pipe 12 sets"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Renderer-stat windows: 1; average GPU wait 956.0 ms", result)
        self.assertIn("feedback-copy traffic 229.0 MPix/window", result)
        self.assertIn("900 draws, 12 passes, 956 ms wait, 18 feedback copies", result)


    def test_ranks_gpu_profile_rows_and_aggregates_repeated_passes(self):
        log = (
            "[gpuprof] 8 marks, 24.00 ms first to last (rows: the work after each mark, until the next)\n"
            "[gpuprof] 9.000 ms  37.5%  pass: 2 color 1600x900 fmt 0x1, depth yes\n"
            "[gpuprof] 4.000 ms  16.7%  draw vs abc fs def n 3 inst 1, 120 draws\n"
            "[gpuprof] 6.000 ms  25.0%  pass: 2 color 1600x900 fmt 0x1, depth yes\n"
            "[gpuprof] (last mark: present end)\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("GPU pass/draw profile rows: 3", result)
        self.assertNotIn("No recognized diagnostic records found", result)
        self.assertIn("15.000 ms, 0 draws: pass: 2 color 1600x900 fmt 0x1, depth yes", result)
        self.assertIn("4.000 ms, 120 draws: draw vs abc fs def n 3 inst 1", result)


    def test_reports_attachment_masks_and_unreadable_gpu_clock(self):
        log = (
            "[gpufloor] clock -1 MHz, floor 1 (mode auto), 12 frames missed in all, 40 beats\n"
            "[gp-attachments] mark=3 area=1600x900 samples=1 slots=2 dropped=0 active=3 load=1 clear=2 store=3 folded=1 full=1 partial=2 formats=37,44\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("latest clock unreadable (-1)", result)
        self.assertIn("this does not prove whether the hardware clock rose", result)
        self.assertIn("GPU attachment samples: 1", result)
        self.assertIn("load=0x1 clear=0x2 store=0x3", result)
        self.assertIn("folded=1 full=0x1 partial=0x2", result)


    def test_summarizes_constant_buffer_copy_traffic(self):
        log = (
            "[cbuf] fixed 100 x 4.0 KB, dynamic 20 x 2.0 KB; copied 50.0 MB; in place, patched 400\n"
            "[cbuf] fixed 80 x 4.0 KB, dynamic 10 x 2.0 KB; copied 30.0 MB; in place, patched 300\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("Constant-buffer copy windows: 2", result)
        self.assertIn("average copied 40.00 MB/window", result)
        self.assertIn("in-place patched 700", result)


    def test_groups_draw_gpu_cost_by_shader_pair(self):
        log = (
            "[gpuprof] 8.000 ms  80.0%  draw vs a1 fs b2 n 300 inst 2, 4 draws\n"
            "[gpuprof] 2.000 ms  20.0%  draw vs c3 fs d4 n 100 inst 1, 2 draws\n"
            "[gpuprof] 5.000 ms  50.0%  draw vs a1 fs b2 n 300 inst 2, 3 draws\n"
            "[gpuprof] (last mark: present end)\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("draw shader pairs by GPU time", result)
        self.assertIn("13.000 ms, 7 draws, 4200 elements: VS a1 / FS b2", result)


    def test_reports_internal_resolution_output_resolution_and_effect_shaders(self):
        log = (
            "[dynres] 1.00 -> 0.90 (frame 76.4 ms, gpu 54.0 ms)\n"
            "[post] scene 1440x810 -> fsr1 1600x900 (format 64)\n"
            "[post] scene 1280x720 -> fsr1 1600x900 (format 64)\n"
            "[fx] grass: its draws found (fs 5f1310553db386a0)\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("internal scene sizes: 1280x720, 1440x810", result)
        self.assertIn("output sizes: 1600x900", result)
        self.assertIn("Dynamic-resolution changes: 1", result)
        self.assertIn("grass=5f1310553db386a0", result)


    def test_reports_gpu_floor_policy_separately_from_clock_reading(self):
        log = (
            "[gpufloor] mode off, floor off (frame 1)\\n"
            "[gpufloor] clock -1 MHz, floor 0 (mode off), 0 frames missed in all, 0 beats\\n"
        )
        result = ANALYZER.analyze(log)
        self.assertIn("GPU floor policy: mode off, floor off", result)
        self.assertIn("this is policy state, not measured GPU frequency", result)
        self.assertIn("latest clock unreadable (-1)", result)


if __name__ == "__main__":
    unittest.main()
