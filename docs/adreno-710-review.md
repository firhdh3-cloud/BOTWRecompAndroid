# Adreno 710 work: notes for review

Covers commits from `2c78d2e` on (the branch holds earlier work not covered here).

## Changes

- `runtime/nvn/output_scale.c`: on SM6450 only, the default Output resolution is 900 lines, and Dynamic resolution does not take the scene below 900 lines while the output reaches them. A saved setting wins. `LARECOMP_DYNRES_FLOOR900=0/1` overrides the detection.
- `WatchMapServer.java`: Arabic text for the watch-map screen (Portuguese otherwise, as before).
- `tools/benchmark_compare.py`: per-scene comparison of two benchmark `report.csv` files.
- Tests: updated the Mali trim, Mali tile split, hot/cold build, menu queue, Adreno cbwin, pipeline prewarm and output-scale tests to match the current code.

## Checked

- `sh tools/test_output_scale.sh` passes.
- `tools/test_*.py` with `CC=clang`: 78 pass, 33 fail on the build host.
- The remaining failures: tests that need the Android NDK or a game file as arguments, a SIMD harness that no longer compiles (`fnprof_hit` signature), and source assertions that look for older code shapes. The source assertions were compared with the code and no runtime bug was found; those tests are not updated.
- `WatchMapServer.java`: syntax only.

## Not checked

- No Android build and no run on a device. FPS, frame pacing, input latency, heat and image quality are unmeasured.

## Risk

At 900p the scene has about 56% more pixels than at 720p. With the floor, Dynamic can no longer trade resolution for frame rate on SM6450, so GPU-bound scenes may fall below 30 FPS.

## Before merging

1. Build and run on SM6450.
2. Run `tools/benchmark-scenes-adreno710.txt` with Output 720 and 900, same settings otherwise.
3. Compare the two reports with `tools/benchmark_compare.py`.
