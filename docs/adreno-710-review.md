# Adreno 710 work: notes for review

Scope of commits `2c78d2e` to `a11c8a2` (the branch holds earlier work not covered here).

## Changes

- `runtime/nvn/output_scale.c`: on SM6450 only, the default Output resolution is 900 lines, and Dynamic resolution does not take the scene below 900 lines while the output reaches them. A saved setting wins. `LARECOMP_DYNRES_FLOOR900=0/1` overrides the detection.
- `WatchMapServer.java`: Arabic text for the watch-map screen (Portuguese otherwise, as before).
- Tests: fixed the Mali trim harness, the menu queue checks, the Adreno cbwin policy checks and the output-scale timestamps.

## Checked

- `sh tools/test_output_scale.sh` passes.
- `tools/test_*.py`: 74 pass, 37 fail on the build host. Not all failures have been investigated; some need tools the host lacks.
- `WatchMapServer.java`: syntax only.

## Not checked

- No Android build and no run on a device. FPS, frame pacing, input latency, heat and image quality are unmeasured.

## Risk

At 900p the scene has about 56% more pixels than at 720p. With the floor, Dynamic can no longer trade resolution for frame rate on SM6450, so GPU-bound scenes may fall below 30 FPS.

## Before merging

1. Build and run on SM6450.
2. Run `tools/benchmark-scenes-adreno710.txt` with Output 720 and 900, same settings otherwise.
3. Compare average FPS, 1% low, frame time and temperature.
