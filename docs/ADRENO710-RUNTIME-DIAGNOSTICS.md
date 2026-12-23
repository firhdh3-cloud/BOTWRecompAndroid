# Adreno 710 runtime diagnostics

This procedure is for diagnosing slow frames on Snapdragon 6 Gen 1 / Adreno 710.
It does not change performance settings and does not prove an FPS improvement by itself.

## Capture

Use the same game scene and camera position for each comparison. Let the game run for
about 2–3 minutes after loading, then save the complete `botwrecomp-log.txt` from
that run. Avoid comparing different scenes or a cold run against a hot run.

Enable these diagnostic environment flags for a diagnostic run:

| Flag | What it records |
| --- | --- |
| `LARECOMP_LOG_PACE=1` | Per-frame period, blocked time, busy time, command-list execution, texture checks, and Android game/render/GPU timings |
| `LARECOMP_PACE_TRACE=1` | Low-volume two-second summaries separating late presentation from measured game/render work |
| `LARECOMP_VK_PROF=1` | Detailed Vulkan render-thread categories and slow-frame breakdowns, including GPU waits and pending shader compiles |
| `LARECOMP_TEXTURE_TRACE=1` | Two-second texture upload windows, source/staging bytes, CPU decode time, and maximum decode time |
| `LARECOMP_LOG_POWER=1` | Battery/SoC temperatures, CPU load and cluster clocks, thermal status and headroom; power readings are intended for battery operation |
| `LARECOMP_LOG_GPU_FLOOR=1` | GPU clock, requested floor, missed-frame count and keep-alive beats |
| `LARECOMP_CMD_HIST=1` | Vulkan command-list record counts and byte totals by opcode |

These are opt-in diagnostics. Do not leave all profiling flags enabled for ordinary play:
they add logging overhead and can affect frame pacing. In particular, do not force a
permanent maximum GPU clock or change queue wait policy just to collect a log.

## Analyze on a computer or Python-capable environment

From the repository root, run:

```sh
python3 tools/analyze_adreno710_log.py /path/to/botwrecomp-log.txt
```

The analyzer reports averages and points to likely areas to inspect:
- `pace-trace` windows distinguish frames that missed presentation despite low measured work from frames whose game/render work exceeded the budget.
- GPU time near the frame budget: GPU-bound effects and clock telemetry.
- Game-thread time near the budget: game CPU work and scheduling.
- Render-thread time or Vulkan execution near the budget: command translation and waits.
- A high GPU-wait share in slow frames: fence/queue completion.
- Pending shader compiles during slow frames: pipeline prewarming and compile scheduling.
- BC/ASTC CPU decode and staging volume: texture conversion/upload pressure.
- Temperature, thermal status and clock readings: whether heat or power policy correlates
  with the slowdown.

## CPU core-turn scheduling

The analyzer also reads `[kernel] threads take turns on cores (mask) ...`.
Mask `0x1` is the normal core-0-only policy; masks such as `0x7` additionally
serialize guest threads on cores 1 and 2 to preserve Switch-style per-core
execution. This can protect games that rely on per-core thread-local state,
but it can also increase CPU-side waiting on a phone with a different core
layout and scheduling behavior.

If a capture reports mask `0x7`, compare the same save and scene with
**Settings > Switch-style core turns (experimental)** disabled, restarting
the game between runs. Do not change the core-turn setting and worker spin
policy in the same comparison. A mask is a configuration fact, not proof
that it caused a hitch; use game/render timings and repeated A/B samples.

## Game-worker queue wait comparison

The runtime reports the selected initial worker spin window once as
`[jobq] initial worker spin: ... us`, then reports empty-pass and wait statistics
periodically as `[jobq]` lines. Android defaults to 750 microseconds; other platforms
keep 2 milliseconds. When Android reports thermal pressure, workers skip the initial
busy-spin and yield immediately; the thermal state is sampled once per wait, outside the
polling loop. For a controlled cool-device A/B run, `LARECOMP_JOBQ_SPIN_US=2000` restores
the previous 2 ms window on Android. Compare both runs in the same scene, with the same
FPS target and similar device temperature. Do not change `LARECOMP_JOBQ_WAIT` at the
same time: it changes the wait strategy itself and would confound the comparison.

## Interpretation limits

The analyzer does not infer a thermal-throttling event from temperature alone, does not
assume that a requested GPU floor was granted, and does not predict FPS. A static test
passing on CI is not a substitute for a real-device run. Keep the raw log with the summary
so individual samples can be checked before changing synchronization, memory, or clock
policies.
