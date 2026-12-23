# Adreno 710 work: notes for review

Covers commits from `2c78d2e` on (the branch holds earlier work not covered here).

## Changes

- `runtime/nvn/output_scale.c`: Android's default Output resolution is 720 lines; on SM6450, Dynamic resolution can lower the 3D scene to 720 lines when GPU timings identify a GPU bottleneck. A saved setting wins. `LARECOMP_DYNRES_FLOOR900=0/1` remains a legacy A/B override. The SM6450 constructor also selects the bounded GPU-bound-only clock policy (`Auto`) unless a saved setting overrides it.
- `WatchMapServer.java`: Arabic text for the watch-map screen (Portuguese otherwise, as before).
- `tools/benchmark_compare.py`: per-scene comparison of two benchmark `report.csv` files.
- Tests: updated the Mali trim, Mali tile split, hot/cold build, menu queue, Adreno cbwin, pipeline prewarm and output-scale tests to match the current code.

## Checked

- `sh tools/test_output_scale.sh` passes.
- `tools/test_*.py` with `CC=clang`: 78 pass, 33 fail on the build host.
- The remaining failures: tests that need the Android NDK or a game file as arguments, a SIMD harness that no longer compiles (`fnprof_hit` signature), and source assertions that look for older code shapes. The source assertions were compared with the code and no runtime bug was found; those tests are not updated.
- `WatchMapServer.java`: syntax only.

## Not checked

- No Android build and no run on a device. FPS, frame pacing, input latency, heat and image quality are unmeasured. Source-level review is not evidence of 30 FPS on a specific phone.

## Risk

At 900p the scene has about 56% more pixels than at 720p. The current 720-line output default reduces composition cost, but a saved higher output setting can restore that cost. Dynamic resolution cannot reduce the final output target; for an A/B quality/performance comparison, use the optional 540-line profile. A GPU clock floor can increase heat and power, so Auto is gated on measured GPU-bound misses and still requires device validation.

## Before merging

1. Build and run on SM6450.
2. Run `tools/benchmark-scenes-adreno710.txt` with Output 720 and 900, same settings otherwise.
3. Compare the two reports with `tools/benchmark_compare.py`.
