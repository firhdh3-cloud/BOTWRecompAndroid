#!/usr/bin/env python3
"""Source-level regression guards for Adreno 710 pacing and latency defaults.

Run from the repository root with:
    python3 tools/test_adreno710_frame_pacing.py
These checks do not replace an Android build or on-device frame-time measurements.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
settings = (root / "runtime/settings.c").read_text(encoding="utf-8")
framepace = (root / "runtime/hle/framepace.c").read_text(encoding="utf-8")
async_vk = (root / "runtime/nvn/vulkan/async.c").read_text(encoding="utf-8")
async_vk_source = async_vk
scale = (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")

checks = {
    "30 FPS is the Android default target":
        ".fps_mode = 1," in settings,
    "frame pacing is enabled by default for supported game versions":
        'env_int("LARECOMP_FRAMEPACE", 1) != 0' in framepace,
    "the frame period is derived from the selected target without a fixed 60 FPS assumption":
        "1000000000ull / (uint64_t)(fps > 0 ? fps : FPS_CEILING)" in framepace,
    "present cadence uses the timestamp captured after the present wait":
        "real_t > prev_real ? (real_t - prev_real) / 1e9" in framepace,
    "the async Vulkan renderer defaults to one frame ahead":
        "static int ahead = 1;" in async_vk,
    "async lead is bounded to one through three frames":
        'env_int_bounded("LARECOMP_VK_ASYNC_AHEAD", 1, 1, 3, &ahead)' in async_vk,
    "the producer blocks instead of allowing an unbounded present backlog":
        "q_presents >= ahead" in async_vk,
    "dynamic resolution requires 75 percent GPU timestamp coverage":
        "g_dyn_gpu_n * 4 >= g_dyn_n * 3" in scale,
    "dynamic resolution uses hysteresis after a scale change":
        "g_dyn_cool_until = now + 1.5;" in scale,
    "Snapdragon GSR 1 remains the configured default upscaler":
        ".upscaler = UPSCALE_SGSR1," in settings,
    "render-thread ADPF target follows the selected frame pacing period":
        '"../../framepace.h"' in async_vk_source and "plat_render_work(frame_cpu, framepace_period_ns());" in async_vk_source,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} pacing/latency source checks passed")
raise SystemExit(bool(failed))
