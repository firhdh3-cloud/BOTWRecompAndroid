#!/usr/bin/env python3
"""Guard the Android Adreno 710 performance-oriented defaults."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
settings = (root / "runtime/settings.c").read_text(encoding="utf-8")
scale = (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")
scale_header = (root / "runtime/nvn/output_scale.h").read_text(encoding="utf-8")
header = (root / "runtime/settings.h").read_text(encoding="utf-8")
async_vk = (root / "runtime/nvn/vulkan/async.c").read_text(encoding="utf-8")
gpu_floor = (root / "runtime/nvn/vulkan/gpu_floor.c").read_text(encoding="utf-8")
android_platform = (root / "runtime/platform/android.c").read_text(encoding="utf-8")
menu = (root / "runtime/ui/menu.mm").read_text(encoding="utf-8")

checks = {

    "low-RAM devices automatically skip the expensive shadow-map pass": 
        "bool low_ram_shadow_skip = vk_low_ram() && env < 0;" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
        and "|| low_ram_shadow_skip || gpu_pressure_shadow_skip)" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8"),
    "GPU-pressure monitor uses sustained measured GPU load with hysteresis":
        "g_gpu_slow_windows >= 2" in scale and "g_gpu_good_windows >= 4" in scale
        and "avg_gpu > want * 0.82" in scale,
    "GPU-pressure fallback expires when timestamps stay unavailable":
        "g_gpu_unknown_windows >= 3" in scale
        and "GPU timing unavailable: optional effects restored" in scale,
    "GPU-pressure state resets when the 3D scene is idle":
        "g_gpu_pressure = false;" in scale
        and "g_gpu_slow_windows = g_gpu_good_windows = g_gpu_unknown_windows = 0;" in scale,
    "GPU-pressure monitoring remains active at fixed internal resolutions":
        "Monitor GPU pressure for every internal-resolution mode" in scale
        and "dyn_update(now, gpu_ms);" in scale
        and scale.index("dyn_update(now, gpu_ms);") < scale.index("double hs;"),
    "GPU-pressure state is exposed to Vulkan effect selection":
        "bool output_scale_gpu_pressure(void);" in scale_header
        and "output_scale_gpu_pressure()" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8"),
    "low-RAM devices automatically skip expensive post-processing and foliage draws":
        "const bool gpu_pressure_fx_skip = low_ram_fx_env < 0 && output_scale_gpu_pressure();" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
        and "vk_low_ram() || gpu_pressure_fx_skip" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
        and "(!g_settings.ambient_occlusion || low_ram_fx_skip)" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
        and "(!g_settings.grass || low_ram_fx_skip)" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8"),
    "Android shader compiler workers are capped for Adreno 710 and other constrained GPUs":
        "if (adreno_model == 710 && n > 1) n = 1;" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
        and "else if ((vk_low_ram() || vk_adreno_7xx(g_vk.props.deviceName)) && n > 2) n = 2;" in (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8"),
    "Android defaults to a fixed 30 fps target":
        ".fps_mode = 1," in settings,
    "Android defaults to dynamic internal resolution":
        ".res_mode = RES_DYNAMIC," in settings,
    "Android enables the performance overlay for measurement":
        ".show_fps = true," in settings,
    "the low-latency sync-lag mode remains disabled by default":
        ".sync_lag = false," in settings,
    "Snapdragon GSR 1 remains the default one-pass upscaler":
        ".upscaler = UPSCALE_SGSR1," in settings,
    "Vulkan pipeline prewarming remains enabled to reduce first-use stutter":
        ".pipe_prewarm = true," in settings,
    "dynamic resolution default floor is 85 percent":
        ".dyn_min = 85," in settings,
    "Android output defaults to device-aware Auto (720p on low-RAM devices, 1080p otherwise)":
        ".out_lines = OUT_AUTO," in settings,
    "Android output reset selects device-aware Auto":
        "enum { OUT_DEFAULT = 0 };  // (Auto: 720p on low-RAM phones, 1080p otherwise; settings.c)" in menu,
    "dynamic floor remains user-configurable from 50 to 100 percent":
        'opt_int("Lowest dynamic resolution", &g_settings.dyn_min, 50, 100, 5, 85, "%d%%",' in menu,
    "async render queue defaults to one frame ahead":
        "static int ahead = 1;" in async_vk and 'env_int_bounded("LARECOMP_VK_ASYNC_AHEAD", 1, 1, 3, &ahead)' in async_vk,
    "async render queue rejects unsafe lead values":
        'env_int_bounded("LARECOMP_VK_ASYNC_AHEAD", 1, 1, 3, &ahead)' in async_vk,
    "Turnip GPU clock floor defaults to automatic mode on Android":
        ".gpu_floor = 2," in settings,
    "automatic GPU boost requires a valid GPU timestamp near the frame budget":
        "gpu_ms >= ((double)period / 1000000.0) * 0.70" in gpu_floor,
    "CPU-bound missed frames do not trigger automatic GPU boost":
        "bool miss = gpu_bound && dt > period + period / 8" in gpu_floor,
    "high-performance mode is opt-in and persisted":
        ".high_performance = false," in settings
        and 'else if (!strcmp(key, "high_performance"))' in (root / "runtime/settings.c").read_text(encoding="utf-8")
        and 'fprintf(f, "high_performance = %d\\n"' in (root / "runtime/settings.c").read_text(encoding="utf-8"),
    "high-performance mode requests a tighter ADPF target without overriding explicit tuning":
        "g_settings.high_performance ? 45 : 20" in android_platform
        and 'adpf_env_int("LARECOMP_ADPF_MARGIN", -1, -1, 100)' in android_platform,
    "high-performance Turnip GPU floor releases on thermal pressure":
        'if (g_settings.high_performance && !getenv("LARECOMP_GPU_FLOOR") && ab < 0)' in gpu_floor
        and "mode = framepace_thermal_hot() ? 0 : 1;" in gpu_floor,
    "high-performance mode is exposed in Video settings":
        'opt_toggle("High performance mode", &g_settings.high_performance' in menu,
    "GPU clock floor help accurately states the Adreno 710 Auto default":
        "Auto (default on Android Adreno 710)" in menu
        and "Off (default)" not in menu.split('opt_choice("GPU clock floor"', 1)[1].split("g_settings.gpu_floor", 1)[0],
    "thermal protection remains enabled by default":
        ".thermal_cap = true," in settings,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)

# A saved/manual placed-heap override must never bypass the 8 GB Adreno 6xx/7xx safety guard.
device_vk = (root / "runtime/nvn/vulkan/device.c").read_text()
heap_fn = device_vk.split("bool vk_turnip_heap_on(int setting)", 1)[1].split("\n}", 1)[0]
assert heap_fn.index("if (vk_turnip_heap_ram_off())") < heap_fn.index("if (setting >= 0")
assert "placed guest heap forced off" in heap_fn
assert "atomic_exchange_explicit(&guard_logged, true, memory_order_relaxed)" in heap_fn
assert "vk_low_ram_auto(&total_mb);" in heap_fn
assert "setting=%d" in heap_fn
compat = (root / "runtime/nvn/vulkan/device_compat.h").read_text(encoding="utf-8")
assert "return n >= 600 && n < 800 && total_mb > 0 && total_mb < 9L * 1024;" in compat
# The device log reported MemTotal=7461 MB; this must be inside the guard's range.
assert 0 < 7461 < 9 * 1024

# Shader compilation must leave CPU headroom for guest execution and Vulkan translation.
# Adreno 710 additionally serializes driver pipeline creation to avoid cold-scene
# compiler bursts; the explicit environment override remains available.
vk_exec = (root / "runtime/nvn/vulkan/exec.c").read_text()
assert 'vk_adreno_7xx(g_vk.props.deviceName)' in vk_exec
assert 'vk_backend_adreno_number(g_vk.props.deviceName)' in vk_exec
assert 'if (adreno_model == 710 && n > 1) n = 1;' in vk_exec
assert 'vk_adreno_7xx(g_vk.props.deviceName) ? 500 : 10000' in vk_exec
warm_policy = (root / "runtime/nvn/vulkan/warm_cache_fastpath.h").read_text()
assert 'vk_inline_builds_on_render_thread(e != NULL, e && atoi(e) != 0,' in vk_exec
assert 'build_wait_max_ns() != 0, adreno_7xx,' in vk_exec
assert 'return !has_wait_ceiling || (!adreno_7xx && (!arm_vendor || panvk));' in warm_policy
assert 'else if (!build_helper_start(build_pipeline, pp)) run_job_ex(build_pipeline, pp, true);' in vk_exec
assert 'skipping draw instead of hanging' in vk_exec
assert 'else if ((vk_low_ram() || vk_adreno_7xx(g_vk.props.deviceName)) && n > 2) n = 2;' in vk_exec
assert 'env_int_cached(&shader_workers_env, "LARECOMP_SHADER_WORKERS", n)' in vk_exec

# Keep the 8-GB Adreno 710 transient upload ring compact without switching on
# the broad low-RAM profile (which would lower Auto output resolution to 720p).
assert "vk_adreno_7xx(g_vk.props.deviceName) && total_mb > 0 && total_mb <= 8L * 1024" in vk_exec
assert "vk_low_ram() ? 16ull << 20 : (adreno_7xx_compact_memory() ? 32ull << 20 : 64ull << 20)" in vk_exec
assert "((vk_low_ram() || adreno_7xx_compact_memory()) ? 2 : 4)" in vk_exec
assert "transient_size_aware = vk_low_ram() || adreno_7xx_compact_memory() || mali_trim;" in vk_exec
assert "size-aware transient ring trim enabled" in vk_exec
assert ".out_lines = OUT_AUTO," in settings
assert "return total_kb && total_kb < 4L * 1024 * 1024;" in vk_exec
assert 'set = g_settings.low_ram;' in vk_exec

# A slow Turnip pipeline compile must never execute on Adreno 7xx's render thread.
# Its first-use draw is bounded to 500 ms by default; explicit env overrides remain.
assert 'vk_adreno_7xx(g_vk.props.deviceName) ? 500 : 10000' in vk_exec
assert 'bool adreno_7xx = vk_adreno_7xx(g_vk.props.deviceName);' in vk_exec
assert '(!adreno_7xx && (!arm_vendor || panvk))' in warm_policy
assert 'LARECOMP_INLINE_BUILDS' in vk_exec

print(f"{len(checks) - len(failed)}/{len(checks)} Adreno 710 default checks passed")
raise SystemExit(bool(failed))
