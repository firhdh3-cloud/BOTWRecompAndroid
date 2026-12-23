#!/usr/bin/env python3
"""Regression guard for benchmark-only render queue backpressure timing."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/nvn/vulkan/async.c").read_text(encoding="utf-8")
perf = (Path(__file__).resolve().parents[1] / "runtime/benchmark_perf.h").read_text(encoding="utf-8")
trace = (Path(__file__).resolve().parents[1] / "runtime/hle/benchmark_trace.c").read_text(encoding="utf-8")
checks = {
    "queue-full path captures a benchmark clock before releasing the queue lock":
        "uint64_t queue_wait_t = bench_clock();" in source,
    "queue-full wait records elapsed time after the condition wait":
        source.index("uint64_t queue_wait_t = bench_clock();") < source.index("bench_elapsed(BP_QUEUE_WAIT_NS, queue_wait_t);"),
    "queue wait is measured with the benchmark-only counter":
        "BP_QUEUE_WAIT_NS" in perf and "render_queue_wait_ns" in trace,
    "queue wait has a distinct long-frame cause":
        '"render_queue_wait"' in trace and "best == 6 ? 8 : best == 7 ? 10 : best" in trace,
    "measurement remains zero-cost of clock reads when benchmark is off":
        "return g_benchmark ? plat_now_ns() : 0;" in perf,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} queue-wait instrumentation checks passed")
raise SystemExit(bool(failed))
