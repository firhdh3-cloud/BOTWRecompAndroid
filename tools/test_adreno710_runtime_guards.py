#!/usr/bin/env python3
"""Regression guards for Android Vulkan scheduling, waits, uploads and GPU policy."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def source(path):
    return (ROOT / path).read_text(encoding="utf-8")


async_vk = source("runtime/nvn/vulkan/async.c")
exec_vk = source("runtime/nvn/vulkan/exec.c")
textures = source("runtime/nvn/vulkan/textures.c")
gpu_floor = source("runtime/nvn/vulkan/gpu_floor.c")
jobq = source("runtime/hle/jobq.c")
platform = source("runtime/platform/android.c")
overlay = source("runtime/ui/perf_overlay.mm")
menu = source("runtime/ui/menu.mm")
menu_launcher = source("runtime/ui/launcher.mm")

checks = {
    # Vulkan translation and game/render-thread handoff.
    "Android texture-alias fast path has a complete condition before its body":
        "nz == 1 && alias_make(st_, dt, s, d)) {" in exec_vk,
    "Android Vulkan translation is asynchronous by default":
        "int enabled = 1;" in async_vk and "on = enabled;" in async_vk,
    "render queue defaults to one frame of lead":
        "static int ahead = 1;" in async_vk
        and 'env_int_bounded("LARECOMP_VK_ASYNC_AHEAD", 1, 1, 3, &ahead)' in async_vk,
    "render queue blocks producers instead of overwriting queued work":
        "q_tail - q_head >= QN" in async_vk
        and "while (q_tail - q_head >= QN || (type == REQ_PRESENT && q_presents >= ahead))" in async_vk
        and "pthread_cond_wait(&q_less, &q_lock)" in async_vk,
    "queue-full and render-drain waits yield the game core":
        "kernel_blocking_begin();" in async_vk
        and "kernel_blocking_end();" in async_vk
        and "void vk_async_drain(void)" in async_vk,
    "Android frame pacing receives render work at the active target cadence":
        "plat_render_work(frame_cpu, framepace_period_ns());" in async_vk,

    # GPU completion must not serialize the render thread on Turnip's emulated timeline.
    "Turnip enables the independent GPU completion waiter by default":
        "int automatic = vk_low_ram() || vk_driver_is_turnip() || vk_driver_is_mali();" in exec_vk,
    "GPU waiter uses per-submission fences by default":
        'env_bool_cached(&seq_fences_env, "LARECOMP_SEQ_FENCES", 1)' in exec_vk
        and "vkWaitForFences(g_vk.dev, 1, &seq_fence[want % SEQ_FENCES]" in exec_vk,
    "fence slots are not reused until their previous submission completes":
        "seq_wait_done(seq - SEQ_FENCES)" in exec_vk
        and "falling back to timeline waits" in exec_vk,
    "waiter failure wakes blocked waiters and has a bounded fallback":
        "seq_thread_broken = true;" in exec_vk
        and "pthread_cond_broadcast(&done_cv);" in exec_vk
        and "pthread_cond_broadcast(&sw_cv);" in exec_vk,

    # Texture upload memory must remain bounded and GPU-owned allocations must retire safely.
    "Adreno 7xx with up to 8 GiB uses the compact transient upload ring":
        "vk_adreno_7xx(g_vk.props.deviceName) && total_mb > 0 && total_mb <= 8L * 1024" in exec_vk
        and "adreno_7xx_compact_memory() ? 32ull << 20 : 64ull << 20" in exec_vk,
    "compact upload ring retains at most two reusable chunks":
        "#define RING_KEEP ((vk_low_ram() || adreno_7xx_compact_memory()) ? 2 : 4)" in exec_vk,
    "oversized idle upload chunks retire only after age and GPU completion":
        "g_exec_s - c->used_s < 10" in exec_vk
        and "if (c->seq > done) continue;" in exec_vk
        and "ring_remove(i);" in exec_vk,
    "texture upload path preserves unchanged-content fast path":
        "texture_unchanged(b, mem, total)" in textures
        and "if (b->uploaded && h == b->data_hash && !restyle)" in textures,
    "texture diagnostics expose live allocation and upload state":
        "[tex-diag] live_vk=" in textures
        and "vk_texture_bytes(uint64_t *targets)" in textures,

    # GPU clock policy must not boost for CPU-bound or unknown-timestamp frames.
    "automatic GPU clock floor backs off during thermal pressure":
        "if (last_ns && mode == 2 && !framepace_thermal_hot())" in gpu_floor
        and "if (mode == 2 && framepace_thermal_hot()) boost = 0" in gpu_floor,
    "frame pacing exposes thermal state independently of the FPS cap":
        "bool framepace_thermal_hot(void);" in source("runtime/framepace.h")
        and "return atomic_load_explicit(&g_thermal_hot, memory_order_acquire) != 0;" in source("runtime/hle/framepace.c"),
    "thermal pressure clears automatic boost history and queued beat demand":
        "if (mode == 2 && framepace_thermal_hot()) boost = 0, win_n = win_miss = 0;" in gpu_floor
        and "atomic_store_explicit(&beat_wanted, want, memory_order_relaxed);" in gpu_floor,
    "explicit GPU floor On remains a deliberate override during thermal pressure":
        "bool want = mode == 1 || (mode == 2 && boost);" in gpu_floor
        and "if (mode == 2 && framepace_thermal_hot()) boost = 0" in gpu_floor,
    "automatic GPU boost requires measured GPU pressure":
        "gpu_ms >= ((double)period / 1000000.0) * 0.70" in gpu_floor
        and "bool miss = gpu_bound && dt > period + period / 8" in gpu_floor,
    "automatic boost requires repeated misses, not a single hitch":
        "win_n == 20" in gpu_floor and "win_miss >= 6" in gpu_floor,
    "GPU floor hold is bounded and backs off after early release":
        "hold < 4800" in gpu_floor and "hold *= 2" in gpu_floor,
    "GPU floor heartbeat interval is bounded":
        "if (value < 4) return 4;" in gpu_floor
        and "if (value > 1000) return 1000;" in gpu_floor,
    "GPU clock telemetry is available for device-side verification":
        'getenv("LARECOMP_LOG_GPU_FLOOR")' in gpu_floor
        and '"[gpufloor] clock %d MHz' in gpu_floor,

    # Android thermal and memory pressure are reported rather than guessed from GPU frame time.
    "Android reports memory pressure and process PSS":
        '"[android] memory pressure level %d:' in platform,
    "ADPF create failures do not misreport errno as an Android API code":
        "errno is not a documented failure code" in platform
        and "Android returned null; no API failure code" in platform,
    "performance overlay shows whether ADPF actually has a session":
        "plat_adpf_stats(&adpf);" in overlay
        and '"ADPF %s (%dT)"' in overlay
        and '"no session"' in overlay,
    "higher-power mode explains fan use and retains Android thermal protection":
        "cooling fan may help sustain higher clocks" in menu
        and "Android thermal protection and device limits remain in control" in menu,
    "Adreno 710 maximum-performance preset applies a real 30 fps / 720p GPU-load reduction":
        'g_settings.fps_mode = 1;' in menu
        and 'g_settings.out_lines = 720;' in menu
        and 'g_settings.dyn_min = 75;' in menu
        and 'g_settings.res_mode = RES_DYNAMIC;' in menu
        and 'g_settings.upscaler = UPSCALE_SGSR1;' in menu,
    "Adreno 710 preset disables expensive optional effects and guest core turns":
        'g_settings.shadows = false;' in menu
        and 'g_settings.ambient_occlusion = false;' in menu
        and 'g_settings.grass = false;' in menu
        and 'g_settings.core_turns = false;' in menu,
    "Adreno 710 preset enables the existing high-power GPU policy without disabling thermal protection":
        'g_settings.high_performance = true;' in menu
        and 'g_settings.gpu_floor = 1;' in menu
        and 'g_settings.thermal_cap = true;' in menu,
    "Adreno 710 ultra preset lowers the output and scene scale while retaining the 30 fps target":
        'g_settings.out_lines = 540;' in menu
        and 'g_settings.res_mode = RES_Q75;' in menu
        and 'g_settings.fps_mode = 1;' in menu
        and "about 405p" in menu,
    "high-performance pipeline prewarm only relaxes memory reserve during loading":
        "warm_mem_floor_mb(bool loading)" in source("runtime/nvn/vulkan/exec.c")
        and "loading && g_settings.high_performance" in source("runtime/nvn/vulkan/exec.c")
        and "return 896u;" in source("runtime/nvn/vulkan/exec.c")
        and "warm_mem_floor_mb(pw_loading)" in source("runtime/nvn/vulkan/pipeline_prewarm.inc"),
    "boot diagnostics identify guest initializer and first world-scene delays":
        "[boot-time] SDK module initialization" in source("runtime/main.c")
        and "[boot-time] main module initialization" in source("runtime/main.c")
        and "[boot-time] first 3D world scene" in source("runtime/nvn/vulkan/pipeline_prewarm.inc"),
    "large game-code builder assets unpack off the Activity startup path":
        "startGenUnpack(gen);" in source("android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java")
        and "public static boolean ensureGenReady()" in source("android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java")
        and "GEN_LOCK.wait();" in source("android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java")
        and 'android_call_bool("ensureGenReady")' in menu_launcher,
    "background tool unpack yields CPU priority until a rebuild actually needs it":
        "THREAD_PRIORITY_BACKGROUND" in source("android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java")
        and "THREAD_PRIORITY_DEFAULT" in source("android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java")
        and "genRequired = true;" in source("android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java"),
    "Android device stats keep unknown thermal values explicit":
        "batt_temp_c = -1, .batt_pct = -1, .thermal = -1, .headroom = -1" in platform,
    "game job-queue wait mode remains configurable and bounded":
        "value < 0 || value > 3" in jobq
        and 'getenv("LARECOMP_JOBQ_WAIT")' in jobq,
    "Android game workers use a shorter bounded initial spin with an A/B override":
        "long selected = 750;" in jobq
        and "uint64_t spin_ns = framepace_thermal_hot() ? 0 : rt_jobq_spin_ns();" in jobq
        and "if (d < spin_ns) continue;" in jobq
        and 'getenv("LARECOMP_JOBQ_SPIN_US")' in jobq
        and "parsed < 0 || parsed > 5000" in jobq,
    "Android worker busy-spin is skipped during thermal pressure":
        '#include "../framepace.h"' in jobq
        and "framepace_thermal_hot() ? 0 : rt_jobq_spin_ns()" in jobq,
}

failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} Android Vulkan runtime guards passed")
raise SystemExit(bool(failed))
