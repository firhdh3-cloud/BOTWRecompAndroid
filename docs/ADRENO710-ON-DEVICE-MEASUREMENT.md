# Adreno 710 on-device performance measurement

Target device: Motorola moto g stylus 5G (2024), Snapdragon 6 Gen 1 / SM6450,
Adreno 710, Android 15, 2400 x 1080 display, 8 GB RAM. Keep the same driver,
game build, game version (1.9.0), save, location and graphics settings across
comparison runs. Do not compare results from different drivers as if they were
the same test.

## What source checks can and cannot prove

The Python checks in `tools/test_adreno710_*.py`, `tools/test_menu_event_coalescing.py`
and `tools/test_i18n_ar.py` are source-level regression checks. They can detect
some accidental changes to defaults and invariants; they do not compile the
Android app, execute Vulkan, prove visual correctness, or measure FPS.

A successful APK build proves compilation and packaging only. Stable 30 FPS,
input latency, thermal behaviour and absence of visual corruption require the
actual Adreno 710 device.

## Fixed baseline

For the first baseline, retain the project defaults rather than stacking
experimental overrides:

- Frame rate: 30 FPS.
- Resolution: Dynamic, output 1080 lines, dynamic minimum 85%.
- Upscaler: SGSR1.
- Vulkan async render queue: enabled, one frame ahead.
- Pipeline prewarming: enabled.
- Sync lag: disabled.
- GPU clock floor: Auto on Turnip; it may boost only after repeated missed frames with GPU time at least 70% of the frame budget. It does not activate on non-Turnip drivers.
- Frame generation: disabled for baseline measurements.
- High performance mode: Off for the baseline; test it separately as described below.
- Keep the same graphics options and driver for every run.

The 1080-line output and 85% floor are intended to keep the internal scene
near or above 900 lines (subject to the renderer's actual scaling path). This
is a configured target, not a measured guarantee.

## Test scene and run procedure

1. Install the same debug APK and use the same legally obtained game data.
2. Start from the same save and reach a repeatable outdoor scene. Avoid menus,
   cutscenes, loading screens, weather changes and combat for the baseline.
3. Let the scene run for 2 minutes to warm shaders and reach a repeatable
   thermal state. Do not record this warm-up as the result.
4. Open the performance overlay and select its detailed view. Keep the overlay
   settings unchanged for all runs.
5. Record a 60-second sample. Repeat it three times, returning to the same
   scene and allowing the same warm-up each time.
6. Record the displayed game FPS, frame time, 1% low, GPU time (when available),
   app RAM/RSS, free RAM and thermal state/temperature.
7. Note any visible hitch, shader compilation pause, audio interruption,
   touch-control delay or graphics corruption with an approximate point in the
   60-second sample.
8. Repeat only one changed setting at a time. Restore the baseline before
   testing another variable.

### High-performance and cooling A/B check

The new **Video > High performance mode** is opt-in. It requests an earlier
Android ADPF performance target and, on Turnip/Adreno, the highest supported
GPU clock floor while Android reports the device as thermally cool. It can
increase power draw and temperature. The runtime releases its forced GPU
floor when thermal pressure is detected; Android's own thermal governor and
device limits remain in control. A cooling fan may help the phone sustain
higher clocks, but cannot guarantee a higher frame rate.

After the baseline, repeat the same three 60-second samples with only High
performance mode enabled. If an external cooler is used, keep its placement
and operating setting unchanged across all three runs and record that it was
used. Compare average FPS, 1% low, frame-time spikes, temperature/headroom,
and battery/power observations when available. If the device becomes hotter
and frame times worsen, turn the mode off. Do not disable Android thermal
protection or use CPU/GPU overclocking or voltage modifications.

### CPU core-turn A/B check

The 2026-12-23 target-device log had `LARECOMP_CORE_LOCKS=7` (Switch-style
core turns on guest cores 0-2). Its core-0 telemetry included 0.38-4.18 s of
cumulative waiting per 30-second window, with occasional long individual
waits, while the job-queue's separate wait totals were much smaller. This is
a credible CPU scheduling contention candidate, not proof that core turns
caused every missed frame.

For one controlled A/B run, keep the same save, scene, driver, frame-rate and
graphics settings, then turn **Settings > Switch-style core turns
(experimental)** off and restart the game. Confirm the startup log no longer
reports mask 0x7 (the normal core-0-only behavior is mask 0x1). Compare FPS,
1% low, frame-time spikes, and stability over the same three 60-second
samples. If disabling it causes freezes or other game-state problems, restore
the setting; the option exists to preserve Switch-like per-core scheduling for
games that depend on it. Do not disable core 0 scheduling or alter thread
affinity as a shortcut.


## Reading the measurements

- At 30 FPS, the frame budget is about 33.3 ms. A stable result should keep
  frame times close to that cadence rather than merely showing a 30 FPS average.
- Use 1% low and the frame-time history to expose spikes hidden by the average.
- GPU time near or above the frame budget suggests a GPU-bound scene. If GPU
  time is comfortably below the budget while frames miss cadence, investigate
  CPU work, queue waits, scheduling and thermal limits instead.
- A rising RSS across identical repeated runs may indicate retained allocations;
  compare after the same warm-up and scene duration.
- Thermal throttling can make later runs slower. Record thermal state and do
  not compare a cool first run with a hot later run.
- The overlay's FPS and frame time are not a direct measurement of touch-to-
  photon latency. Do not label them as input-latency measurements.

## Touch response check

Use the same control layout and repeat a simple, safe in-game action sequence
in the same scene. Record whether a press is missed, delayed, repeated or
continues after release. Repeat with the menu closed and then separately test
menu taps and scrolling. Keep the observations separate from FPS results.
For a more objective touch-to-display estimate, use an external high-frame-rate
recording that captures the finger and the visible game response in the same
shot; report the recording frame rate and uncertainty. Do not infer millisecond
precision from ordinary screen recording.

## Source checks to run before transferring the branch

Run from the repository root in a Python 3 environment:

```sh
python3 tools/test_adreno710_defaults.py
python3 tools/test_adreno710_900p_floor.py
python3 tools/test_adreno710_frame_pacing.py
python3 tools/test_adreno710_async_queue.py
python3 tools/test_menu_event_coalescing.py
python3 tools/test_i18n_ar.py
```

The C++ Arabic shaping check additionally needs Android JNI headers and
`clang++`:

```sh
sh tools/test_i18n_ar_cpp.sh
```

Record each command's actual exit status. Do not report a source check as
passed unless it was executed successfully. The Android build and device
measurements are intentionally performed in the destination GitHub account,
not in this repository account.

## Results sheet

Copy and fill this for each run:

| Field | Result |
|---|---|
| APK commit / version | |
| Android build | |
| GPU driver name/version | |
| Game version / save / scene | |
| Frame-rate target | |
| Resolution / dynamic minimum | |
| Upscaler / other graphics settings | |
| Warm-up duration | |
| Sample duration | |
| Average game FPS | |
| 1% low | |
| Typical frame time / worst observed spike | |
| GPU time | |
| App RSS / free RAM | |
| Thermal state / temperature | |
| Touch observations | |
| Visible graphics/audio issues | |

A claim of stable 30 FPS should be made only after repeated device runs show
consistent frame pacing in the target scenes and no material thermal collapse.
