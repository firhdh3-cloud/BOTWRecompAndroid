#!/usr/bin/env python3
"""Source-level regression checks for pipeline-prewarm memory-stop diagnostics."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
prewarm = (root / "runtime/nvn/vulkan/pipeline_prewarm.inc").read_text()
exec_source = (root / "runtime/nvn/vulkan/exec.c").read_text()
start = prewarm.index("uint32_t mem_avail_mb = warm_mem_avail_mb();")
end = prewarm.index("\n    // Bound render-thread bookkeeping", start)
gate = prewarm[start:end]

checks = {
    "prewarm still pauses when available memory is below the configured floor":
        "if (mem_avail_mb < mem_floor_mb)" in gate,
    "diagnostic reports the measured available memory and configured floor":
        "MemAvailable %u MB below %u MB floor" in gate
        and "mem_avail_mb, mem_floor_mb, pw_mem_stops" in gate,
    "diagnostic is rate-limited to 30 seconds":
        "now - pw_mem_stop_report_ns >= 30000000000ull" in gate,
    "memory-stop counter remains cumulative":
        "pw_mem_stops++;" in gate,
    "default memory safety floor remains 1280 MB":
        ": 1280u;" in exec_source[exec_source.index("static uint32_t warm_mem_floor_mb"):],
}
for name, passed in checks.items():
    print(f"{'PASS' if passed else 'FAIL'}: {name}")
if not all(checks.values()):
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} pipeline prewarm memory diagnostic checks passed")
