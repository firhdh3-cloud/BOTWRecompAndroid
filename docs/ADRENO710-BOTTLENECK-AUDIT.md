# Adreno 710 / Low-End Android Bottleneck Audit

Audit branch: `contrib/adreno710-launcher-arabic-only`
Audit basis: source tree at commit `5a7c9158cf05cbf4926d0312697367488d21c2aa`
Scope: Android runtime, Vulkan backend, frame pacing, shader compilation, guest CPU execution, texture upload, memory policy, and existing benchmark tooling.

## Executive conclusion

The source contains several credible performance limits, but the repository does not contain an on-device Adreno 710 capture for the current build. Therefore no single root cause can honestly be called proven for the user's phone yet. The most important candidates, in priority order, are:

1. **CPU-side guest execution and Vulkan command translation.** The generated guest library normally uses `-O2`, but build-time generated C files with a function above 15,000 labels are forced to `-O0`; if such a function is hot, it can be costly on a mid-range CPU. The guest game, a dedicated Maxwell shader translator, the Vulkan render thread, and shader compiler workers all compete for a mid-range mobile CPU. The translator is intentionally single-threaded because its translation state is not re-entrant. The source documents historical area-entry translation spikes of up to about 90 ms per frame; that is a cold/scene-entry observation, not a steady-state Adreno 710 measurement.
2. **Per-draw constant-buffer copying.** The normal fallback copies guest constant-buffer ranges into transient Vulkan memory and caches repeated ranges only within a submission. The opt-in `LARECOMP_UBO_DIRECT=1` path can bind eligible buffers directly when the guest heap is placed in GPU memory and update-marked ranges are excluded. Existing notes report about 8,000 copies / roughly 3 ms per 60-FPS frame in a BOTW 1.8.2 test on a different Adreno device. This is a high-value Adreno 710 experiment, not yet a safe default change.
3. **CPU/GPU serialization and fence waits.** The asynchronous render queue defaults to one frame ahead, but game synchronization and guest fence waits can still prevent full overlap. The renderer uses a separate GPU-progress waiter on Turnip, avoiding a blocking timeline query on the render thread, but this does not remove all guest-visible GPU waits.
4. **GPU workload / bandwidth.** BOTW's deferred G-buffer, shadow, upscale and final composition passes can be expensive. Historical Adreno 8xx measurements show thousands of draws and significant G-buffer work. Those values must not be transferred to Adreno 710 as if measured there.
5. **Shader/pipeline compilation bursts.** The shader translator is one thread; Vulkan pipeline compilation is parallel. Android worker count is normally half the logical core count, capped at four. The new two-worker cap only applies when `vk_low_ram()` is true, so it is not automatically active on an 8-GB phone. It matters mainly during shader/pipeline creation, not necessarily after a warm cache.
6. **Thermal and memory pressure.** Thermal status is sampled from Android and can cap higher frame-rate modes. The current default is 30 FPS, so the thermal cap is not a general explanation for low steady-state 30-FPS performance. The low-RAM classification uses total `MemTotal < 4 GiB`, not current `MemAvailable`; it is a device-class profile, not a live memory-pressure detector.

## Findings by subsystem

### A. Frame pacing and presentation

- Android defaults to a fixed 30-FPS mode. A 30-FPS frame budget is about 33.3 ms.
- The pacer tracks game-thread busy time, render-thread work (when async rendering is enabled), and GPU work separately. It uses the longest of these as the effective work estimate.
- Dynamic resolution only lowers the scale when GPU timestamps are sufficiently available and indicate GPU pressure. If timestamp samples are missing, it deliberately does not lower resolution based on total frame time alone, because that could soften the image without fixing a CPU bottleneck.
- Output Auto is 1080 lines when RAM-saving mode is off and 720 lines when it is on. The Adreno 710 default dynamic floor is 85%; the 900p floor is a configured policy, not proof that the GPU can sustain it at 30 FPS.

**Interpretation:** if GPU time is well below 33.3 ms while the frame misses cadence, resolution reductions are unlikely to fix the primary bottleneck. The game thread, render thread, synchronization, or thermal scheduling must be investigated.

### B. Generated game code optimization

- The generated guest game library is normally compiled with `-O2`.
- The Android build generator identifies generated C files containing a function with more than 15,000 labels and compiles those files at `-O0`. The build comments explain that Clang previously took hours to compile those very large functions at `-O1/-O2`.
- The list of heavy files is generated from the player's game files at build time, so the exact functions in a particular build are not known from the source repository alone.
- This can be a material CPU cost if one of those large functions is hot during normal gameplay. It is not proof that the current slow scene spends time in one of them.

**Interpretation:** capture guest function-entry counts with `LARECOMP_FNPROF`, then map hot addresses and compare them with the generated heavy-file list. The safe long-term fix would be a measured code-generation / function-splitting improvement that allows hot portions to compile at `-O1/-O2`, not simply changing every heavy file to `-O2` and risking multi-hour builds or compiler failure.

### Presentation mode on Adreno 7xx

- The automatic present-mode policy selects FIFO on Adreno 7xx. The source records a previous Adreno 730 issue where MAILBOX could freeze the displayed image for seconds while the game and audio continued.
- FIFO can expose swapchain/presentation backpressure, but switching to MAILBOX blindly is not a safe performance fix for this GPU family.

**Interpretation:** use the presentation-stage benchmark to determine whether slot wait, acquire, submit, or actual presentation is stretching frames. Do not force MAILBOX without target-device visual and pacing validation.

### C. Vulkan submission and GPU completion

- Android uses up to 16 submission slots; non-Android uses 8.
- Turnip, Mali, and low-RAM devices default to a dedicated GPU-progress waiter. It waits on per-submission fences, so the render thread can read cached completion state without repeatedly querying an emulated/blocking timeline.
- The asynchronous queue defaults to one frame ahead and allows a maximum of three. Its producer waits when the queue is full or the configured present lead is reached.
- Every Vulkan submission still performs command-buffer finalization, optional upload submission, synchronization, queue submission, retirement, and cache/pipeline cleanup. The code includes timing hooks for submit and GPU waits.

**Interpretation:** increasing queue depth is not a free fix; it can add input-to-display latency and may not help if a guest fence or per-frame dependency serializes the workload.

### D. Guest heap placement, constant buffers and draw submission CPU cost

- The default constant-buffer path copies guest ranges to transient Vulkan memory. Repeated identical ranges can share a copy within the current submission.
- Automatic placed-heap policy is conservative on Adreno 6xx/7xx: it requires more than 8 GB of total RAM. On an 8-GB device such as the target Motorola, the normal automatic choice is therefore copy mode. This guard exists because placing the full BOTW heap can leave insufficient device memory for driver pipelines on 8-GB phones; a previous Adreno 640 report saw out-of-device-memory failures with the placed heap.
- Copy mode uses dirty-page tracking and GPU-visible copies for guest memory. The exact cost depends on how many guest pages are dirtied each frame; it cannot be inferred from the total heap size alone.
- The constant-buffer window path is selected by default for Adreno 7xx in copy mode. It snapshots a base range and patches the changing rows, reducing repeated full-range copies.
- Direct UBO binding is opt-in and only eligible when the guest heap is actually placed as a GPU buffer, the range meets Vulkan alignment/size constraints, and the affected 256-byte blocks were not modified by an in-list update. It is therefore not the normal automatic path on an 8-GB Adreno 710.

**Interpretation:** the first check is the startup log: confirm whether the heap is placed or copy mode and whether the constant-buffer window is active. Do not force placed-heap mode merely to enable direct UBO binding; memory stability and glyph correctness take priority until a controlled A/B run proves otherwise.

### E. Android guest-memory write tracking

- In copy mode, the Android host layer uses page write tracking because copying every guest vertex/index page every frame was measured in the source comments at roughly 90 MB and 7 ms of render-thread work.
- The tracking marks guest pages read-only; the first write faults, records the page as dirty and reopens a run of nearby pages with `mprotect`. This reduces repeated bulk copies but introduces signal-handler, atomic-spin-lock and memory-protection work on first writes.
- The default fault run is 1 MiB each way. The runtime also tracks mapping pressure and can reopen the guest window if Android's mapping limit is approached.
- This is a deliberate CPU-versus-copy-bandwidth trade-off. The 90 MB / 7 ms figure is a historical source note, not a measurement on the target Adreno 710.

**Interpretation:** if CPU profiling shows time in the fault handler / `mprotect`, or the runtime reports many write-tracking faults, this path needs attention. Disabling write tracking blindly is not a fix: it can restore the much larger per-frame copy cost.

### F. Shader translation and pipeline compilation

- Maxwell translation is serialized through one dedicated translator because its internal translation state is not re-entrant.
- SPIR-V disk caching avoids repeating GLSL compilation for known shaders; the Vulkan pipeline cache covers the later driver compilation stage.
- Pipeline prewarming learns pipelines and schedules work on a lower-priority warm lane, subject to memory availability.
- Normal Android compiler workers are `logical_cores / 2`, capped at four. Low-RAM devices are capped at two by the recent change. `LARECOMP_SHADER_WORKERS` can override the count for controlled experiments.
- A cold shader cache or first entry into an area can cause stalls that should not be confused with steady-state frame cost.

**Interpretation:** test both a cold run and a warmed repeat. If only the cold run stutters, prioritize cache/prewarm behavior. If warm runs remain slow, worker count is unlikely to be the whole cause.

### G. Textures, memory and uploads

- BC texture CPU decoding is only relevant on drivers where BC textures are unavailable/disabled. Adreno's supported BC path should avoid this decode path when the driver reports BC support.
- Texture upload/decode time, upload bytes, guest file reads and pipeline waits are already tracked by the benchmark counters.
- The low-RAM profile is decided once from total system RAM or an explicit setting/environment override. It is not dynamically switched on when Android reports low free memory.
- The low-RAM profile reduces transient chunk size/ring retention and skips selected expensive graphics passes. These choices can reduce memory pressure and GPU work on low-memory devices, but do not automatically optimize an 8-GB device.

**Interpretation:** inspect the startup log's RAM-saving line and Vulkan capability line. Do not assume the profile is active merely because the phone has limited free memory.

### H. Guest CPU and job scheduling

- Guest code executes on host threads; indirect dispatch has a per-thread cache, while guest HLE calls and kernel synchronization cross into runtime code.
- Core 0 has a Switch-style cooperative turn mechanism to preserve guest scheduling semantics. Optional core-turn settings can extend this to other cores, but they are not enabled by default.
- The game's job queue has a spin-lock contention mitigation path with telemetry. The source includes measurements on another device showing substantial 1% low improvements, but those results are not an Adreno 710 result.
- Android thread scheduling and CPU affinity can change the observed bottleneck. The repository includes a `threadstat.sh` helper for run-time runnable/waiting percentages.

**Interpretation:** if the game thread or render thread spends much of the interval runnable-but-waiting-to-run, CPU contention or thermal frequency limits are likely. If it is actively running and consumes the frame budget, guest execution or translation is the stronger suspect.

## Required target-device measurements

The project already has the necessary diagnostic harness. A valid diagnosis needs the same game version, save, scene, driver and settings for each run.

1. Warm the same outdoor scene for two minutes.
2. Capture three 60-second repeats with the normal overlay.
3. Run the benchmark scene harness with `LARECOMP_BENCHMARK=<scene-file>` and collect `report.json`, `report.csv`, and `frames.csv`.
4. Compare frame period, CPU, game-thread, render-thread and GPU percentiles, 1% low, long-frame causes, pipeline waits, GPU waits, texture decode/upload, file reads, and thermal state.
5. If display intervals are the issue, run the separate presentation-stage capture with `LARECOMP_BENCHMARK_PRESENT_STAGES=1`. This adds clock reads to the presentation path, so compare against a baseline without it.
6. If CPU contention is suspected, collect `/proc/<pid>/task/*/schedstat` using the supplied `android/threadstat.sh` helper.
7. Test `LARECOMP_UBO_DIRECT=1` as a separate A/B run only if the startup log confirms the guest heap is placed. Keep all other variables unchanged and inspect for rendering corruption.

At 30 FPS, classify a frame as CPU-bound only when GPU time has headroom but CPU/game/render work or scheduling prevents the frame from meeting 33.3 ms. Classify it as GPU-bound only when GPU busy time approaches/exceeds the frame budget. If neither accounts for the hitch, inspect queue waits, presentation stages, file I/O, compilation and thermal changes.

## Changes deliberately not made during this audit

No speculative change was made to queue depth, fence lifetime, command submission order, memory placement, direct UBO binding, shader compiler worker policy for all Adreno devices, or internal resolution. These can affect correctness, latency, or stability. They require the target-device A/B data above before being promoted to defaults.

## Current validation status

- The launcher regression workflow passed at the audit base commit.
- The Android native and Java compile-only workflow passed at an earlier commit before the last launcher-language-only commits.
- No APK was assembled.
- No current Adreno 710 on-device FPS or frame-time capture was available during this source audit.

## Follow-up: transient Vulkan ring on 8-GB Adreno 7xx

The branch now uses a separate transient-memory policy for Adreno 7xx devices with at most 8 GiB of reported RAM. This is deliberately separate from `vk_low_ram()`: the latter also changes graphics effects and Auto output resolution, so enabling it on the 8-GB Motorola would silently reduce Auto output to 720p.

- Adreno 7xx with 8 GiB RAM or less: 32 MiB transient chunks, retain two regular chunks, and use size-aware retirement after the buffers are no longer referenced by submitted GPU work.
- Existing low-RAM profile: unchanged 16 MiB chunks and two retained chunks.
- Other devices: unchanged 64 MiB chunks and four retained chunks.
- Mali's explicit `LARECOMP_MALI_TRANSIENT_TRIM` behavior remains supported.

The renderer logs the selected chunk size and retention count at startup. This is a bounded residency reduction intended to reduce memory pressure during long sessions; it is not yet an on-device-confirmed fix for the reported SIGSEGV. It does not force a lower output resolution, change the 30-FPS target, enable the placed guest heap, or enable experimental frame generation.

## Findings from the 2026-12-23 Adreno 710 runtime log

The uploaded botwrecomp-log-previous.txt was inspected in addition to the source audit. It is useful evidence, but it does not contain the detailed [pace], [power], [hitch], or GPU-clock samples needed to attribute every slow frame. The following observations are supported by the available records:

- The run is on Android 15, Snapdragon 6 Gen 1 / Adreno 710, Turnip v4.8-sw, game version 1.9.0, with a 2400x1080 surface and a 1920x1080 game output. The selected RAM-saving profile is active.
- Gameplay is predominantly paced at 30 FPS. Many two-second summaries show 30.0 FPS and 34-56 ms maximum frame time. This log therefore does not demonstrate a sustained sub-30 FPS problem in the sampled sections; it does show intermittent long-frame spikes.
- Cold/new-scene pipeline compilation is a confirmed source of spikes: one sample reports 61 compiles and 304 ms waited, with a 232 ms maximum frame; another reports 63 compiles and 53 ms waited. Later samples show 0 compiles and return to 30 FPS. This points to pipeline warm coverage / memory gating as a target for measurement, not a reason to disable compile synchronization.
- Pipeline prewarming loaded 384 recorded pipelines, but the exit report shows 0 built by workers and 8153 memory stops. The newer source now logs MemAvailable and the configured floor beside this count. The old log does not include those values, so lowering the 1280 MB gate without a fresh measurement would be unsafe.
- The GPU clock-floor policy logged mode off, floor off at frame 1. The GPU clock itself was unreadable due to permission denial. This run therefore did not exercise the GPU floor, and it cannot tell us whether the Adreno was GPU-bound.
- Android performance-hint session creation failed three times and was then stopped for the session (performance hint session not created, error 0). The runtime reported API-35 GPU-duration support, but ADPF did not become active in this run. This is a concrete limitation for the new high-performance mode: its stronger ADPF target can only work when Android accepts the hint session.
- The experimental core-turn scheduler was enabled through LARECOMP_CORE_LOCKS (mask 0x7). A 30-second report shows core 0 wait time of 4176 ms, a longest wait of 168.3 ms, and the lock held 34% of the interval. This is a plausible CPU scheduling contention source, but it needs a controlled A/B run with core-turn overrides disabled before changing scheduler semantics. The job-queue wait report in the same period is comparatively small (single-digit milliseconds over ten seconds).
- The 97 ms GPU wait recorded at the final 27.5 FPS sample coincides with the app stopping at present / entering the background. Treat it as a lifecycle/presentation stall, not evidence of a normal gameplay GPU bottleneck.
- The log contains no usable power or thermal samples. It cannot establish whether heat caused throttling or whether a cooling fan would improve sustained clocks.

### Safe changes made after this log review

- Added the opt-in Video setting High performance mode: Android ADPF receives a more aggressive target (35% headroom instead of the normal 20%), and Turnip on Adreno requests the highest GPU floor while the thermal monitor reports the phone cool. The GPU floor is released on thermal pressure. The setting is off by default, is persisted, and does not change CPU affinity or disable Android thermal protection.
- Corrected the GPU clock-floor help text: Auto is the actual Adreno 710 default, not Off. Auto only raises the floor after repeated missed deadlines coincide with GPU time near the frame budget.
- These changes are source- and CI-validated only. They are not yet an on-device FPS improvement claim. A/B measurements are still required to determine whether the high-performance profile helps this specific phone and whether it increases sustained frame time before/after cooling.