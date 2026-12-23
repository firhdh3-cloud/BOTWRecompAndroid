#!/usr/bin/env python3
"""Ensure shader translation and Vulkan pipeline stages are separately benchmarked."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
perf = (root / "runtime/benchmark_perf.h").read_text(encoding="utf-8")
trace = (root / "runtime/hle/benchmark_trace.c").read_text(encoding="utf-8")
exec_c = (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")

names = {
    "Maxwell translation": ("BP_MAXWELL_TRANSLATE_NS", "maxwell_translate_ns"),
    "GLSL to SPIR-V compilation": ("BP_SPIRV_COMPILE_NS", "spirv_compile_ns"),
    "Vulkan graphics pipeline creation": ("BP_PIPELINE_CREATE_NS", "pipeline_create_ns"),
}
for label, (enum_name, csv_name) in names.items():
    if enum_name not in perf or f'"{csv_name}"' not in trace:
        raise SystemExit(f"FAIL: {label} counter is missing from the enum or report")
    if f"bench_elapsed({enum_name}," not in exec_c:
        raise SystemExit(f"FAIL: {label} timing is not recorded")
    print(f"PASS: {label} timing is exported")

if "uint64_t translate_t0 = bench_clock();" not in exec_c:
    raise SystemExit("FAIL: Maxwell timing does not use the benchmark-gated clock")
if "uint64_t spirv_t0 = bench_clock();" not in exec_c:
    raise SystemExit("FAIL: SPIR-V timing does not use the benchmark-gated clock")
if "uint64_t pipeline_t0 = bench_clock();" not in exec_c:
    raise SystemExit("FAIL: pipeline timing does not use the benchmark-gated clock")
if "must not be added together" not in (root / "docs/BENCHMARK.md").read_text(encoding="utf-8"):
    raise SystemExit("FAIL: overlapping sub-stage timing limitation is undocumented")
print("3/3 shader build stage instrumentation checks passed")
