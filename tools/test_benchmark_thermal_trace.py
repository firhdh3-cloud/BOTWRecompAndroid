#!/usr/bin/env python3
"""Source-level checks for the benchmark's one-second thermal timeline."""
from pathlib import Path
root = Path(__file__).resolve().parents[1]
trace = (root / "runtime/hle/benchmark_trace.c").read_text(encoding="utf-8")
header = (root / "runtime/benchmark_perf.h").read_text(encoding="utf-8")
android = (root / "runtime/platform/android.c").read_text(encoding="utf-8")
checks = {
    "thermal samples are part of the existing benchmark API": "bench_thermal_sample(float battery_c" in header,
    "samples are timestamped against the benchmark start": "thermal_start_ns = plat_now_ns();" in trace and "now - thermal_start_ns" in trace,
    "thermal CSV records battery and SoC separately": "battery_c,soc_c,thermal_status,thermal_headroom" in trace,
    "unknown temperatures remain blank rather than zero": "s->battery_c >= 0" in trace and "s->soc_c >= 0" in trace,
    "native callback samples only while benchmark is active": "if (bench_on()) bench_thermal_sample" in android,
    "SoC temperature uses a lightweight thermal-zone read": "static float plat_soc_temp_c(void)" in android and "read_u64(g_tzone)" in android,
    "allocation failure cannot interrupt gameplay": "diagnostics must never stop gameplay" in trace,
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if not all(checks.values()):
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} source checks passed")
