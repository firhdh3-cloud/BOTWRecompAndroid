# Android performance diagnostics

The launcher setting **Save full performance diagnostics** writes the independent
`botwrecomp-performance.csv` trace. It is separate from `botwrecomp-log.txt`.
The trace is written by a background worker; do not disable the setting until
the game has returned to the launcher so the final queued records can be flushed.

## Analyze the normal gameplay trace

Run:

```sh
python3 tools/analyze_perf_trace.py botwrecomp-performance.csv
```

The report includes:
- valid frame sample count and invalid timing rows;
- target-deadline compliance and an independent 30 FPS ceiling check;
- p50/p95/p99 frame times;
- the runtime's measured component hint (game, render, GPU, blocked/scheduler, or unresolved);
- nearby diagnostic events and the most recent system sample (RAM, CPU, SoC temperature and Android thermal status);
- records dropped by the bounded logger queue.

A nearby event or system warning is a correlation, not proof that it caused that frame.
The runtime component hint is based on measured frame components; it is not a
driver-level root-cause trace. If the CSV reports dropped records, missing samples,
or unavailable GPU timing, treat the diagnosis as incomplete.

## Analyze detailed benchmark counter deltas

The built-in benchmark harness can additionally produce `frames.csv` with
per-frame counter deltas. This is a separate, more instrumented benchmark run;
it is not silently enabled by the normal launcher logging option. Follow
[the benchmark setup and scene instructions](BENCHMARK.md), then run:

```sh
python3 tools/analyze_benchmark_frames.py /path/to/benchmark/frames.csv
```

This analyzer restricts its frame-rate statistics to `window=1` measured rows,
summarizes the benchmark's `likely_cause` labels, and ranks counter totals such as
pipeline build waits, GPU waits, texture decoding/upload, file reads, pipeline
eviction, render-queue waits and texture hashing. It also displays per-slow-frame
counter evidence and thermal/presentation fields when present.

Benchmark `likely_cause` is a heuristic selected from the largest measured stall
counter. Counters may overlap and must not be summed as if they were independent
parts of the frame. A counter that is absent or zero does not prove that the
corresponding subsystem is not responsible.

## Reading the result correctly

- **Measured component signal:** the frame timing shows a component consuming a
  large share of the available frame budget.
- **Correlated event/system signal:** a diagnostic event or device warning is
  close in time to the slow frame; it is supporting context only.
- **Unresolved:** the trace lacks enough evidence to name a cause. Do not turn an
  unresolved frame into a guessed GPU, CPU, thermal, or memory diagnosis.

For a 30 FPS target, a frame period around 33.33 ms is the budget. The analyzer
uses a 1 ms tolerance to avoid classifying tiny timer jitter as a missed frame.
Real-world stability still needs a trace captured on the target phone in the
same game scene and settings.
