# Adreno 710 full source audit — 2026-12-23

Target: Snapdragon 6 Gen 1 (SM6450), Adreno 710, Android 15, BOTW 1.9.0.
Scope: source review on `performance/adreno-710`. No APK build, device run, or CI workflow was started for this audit.

## Executive result

This pass reviewed the runtime's frame submission/wait path, asynchronous render queue, texture upload/change detection, shader/pipeline path, guest job queue, Android thread scheduling/thermal reporting, GPU clock-floor policy, frame pacing, swapchain sizing, and launcher scaling/input.

No new unconditional correctness defect was established in the reviewed hot paths from source inspection alone. Several mechanisms already exist to address known stalls (asynchronous command translation, bounded render lead, fence-based completion tracking, page-write-aware texture checks, helper-thread texture sampling, pipeline prewarming, and GPU-bound-only clock-floor policy). Changing synchronization, upload barriers, guest worker scheduling, or shader cache behavior without measurements would risk regressions.

## Areas checked and conclusions

| Area | Source paths | Review conclusion |
|---|---|---|
| Vulkan submit / completion | `runtime/nvn/vulkan/exec.c` | Submission uses a bounded in-flight ring and completion tracking. Waits are attributable; no safe unconditional removal of waits was identified. |
| Async renderer | `runtime/nvn/vulkan/async.c` | Render queue is bounded by both request capacity and present lead. Queue-full waits release the guest core while blocked. Do not increase frame lead without latency measurements. |
| Texture upload / cache | `runtime/nvn/vulkan/textures.c` | Uploads use staging copies and a reusable conversion scratch buffer; stable texture checks use page tracking, sampled helper checks and periodic full-hash safety nets. Dynamic or CPU-written textures can still cost CPU time; actual `[texture-trace]` and `[pace]` data is needed before changing correctness-sensitive checks. |
| Shader / pipeline | `runtime/nvn/vulkan/shaders.c`, `runtime/nvn/vulkan/exec.c` | Pipeline prewarming and cache logic exist. No evidence from source alone that compiling or cache misses dominate this device's frame time. |
| Guest job queue | `runtime/hle/jobq.c`, `runtime/kernel.c` | Empty-pass handling avoids repeated lock traffic and uses bounded backoff. Aggressive core pinning is intentionally avoided because it can make guest workers outrun each other and expose races. |
| Android CPU scheduling | `runtime/platform/android.c` | Render-thread placement is restricted to the fastest allowed CPUs; guest main-thread pinning remains opt-in due documented race risk. |
| Thermal / pacing | `runtime/hle/framepace.c`, `runtime/platform/android.c` | Thermal reporting and thermal cap exist. A sustained 30 FPS target is not guaranteed by the pacing layer if CPU/GPU work exceeds 33.33 ms. |
| GPU floor | `runtime/nvn/vulkan/gpu_floor.c` | Auto is gated by both missed frame deadlines and GPU busy time. It can raise heat/power and must be compared on-device against Off. |
| Display scaling / launcher | `runtime/nvn/output_scale.c`, `runtime/nvn/vulkan/device.c`, `runtime/ui/menu.mm` | Existing 720-line default, optional 540-line A/B profile, independent X/Y pointer scaling, and physical-height font sizing were reviewed. Device validation remains outstanding. |

## Confirmed changes carried into this branch

- SM6450 default output resolution is 720 lines; saved user settings remain authoritative.
- SM6450 selects the bounded Auto GPU-floor policy by default unless a saved setting overrides it.
- Optional 540-line aggressive profile remains opt-in for A/B testing; it is not asserted to guarantee 30 FPS.
- Launcher pointer coordinates use independent horizontal and vertical ratios.
- Launcher font density is based on physical display height rather than the reduced swapchain height.
- Review notes in `docs/adreno-710-review.md` were corrected to describe the current 720-line default and the remaining device-validation risks.

## Remaining performance questions that require phone measurements

1. **CPU translation vs GPU execution:** compare render-thread `exec/draw/submit` time with GPU busy time. If CPU translation dominates, reducing resolution will have limited benefit.
2. **Texture hashing / decode:** inspect `[texture-trace]` source bytes, staging bytes, CPU decode and max-level time; inspect `[pace]` texture/hash counters.
3. **GPU clock behavior:** compare `[gpufloor]` clock and frame misses with Auto versus Off, while monitoring `[power]` thermal/headroom. Do not leave forced On as a default.
4. **Queue pressure:** inspect render queue wait and present lead. A full queue indicates render translation or GPU back-pressure; raising queue depth would add latency rather than create throughput.
5. **Frame pacing:** use the analyzer's <=33.33 ms compliance and p95/p99 intervals, not only average FPS.

## Diagnostic run to collect next

Use the same save, location, camera path, graphics settings and phone temperature for each A/B run. Keep the optional heavy tracing off for the baseline; enable only the requested diagnostic flags for a short capture because profiling itself adds overhead.

- Baseline: default settings, then repeat with GPU clock floor Off.
- Short diagnostic capture: `LARECOMP_LOG_PACE=1`, `LARECOMP_TEXTURE_TRACE=1`, `LARECOMP_LOG_POWER=1`, `LARECOMP_LOG_GPU_FLOOR=1`.
- If command translation is suspected: `LARECOMP_VK_PROF=1` for a short capture.
- Parse the resulting log with `tools/analyze_adreno710_log.py` and `tools/parse_adreno710_diagnostics.py`.

A passing source test or a successful desktop test is not proof of performance on the SM6450. The 30 FPS objective needs sustained device captures with stable thermals and no recurring frame-time spikes above 33.33 ms.


## Android 0.9.1 native build follow-up (2026-12-24)

The first standard debug APK attempt exposed three source-level issues in the Vulkan backend: an extra closing brace in `seq_thread_init`, use of GCC `__atomic_load_n` with the C11 `_Atomic int` A/B cache, and a call to an undefined `adreno_number` helper in Android driver setup. The follow-up changes remove the unmatched brace, use `atomic_load_explicit(..., memory_order_relaxed)` for the C11 atomic, and add a bounded Adreno model-number parser based on the model string. These are compile-correctness fixes; they do not claim a runtime FPS improvement. The next Android CI build is the validation gate.
