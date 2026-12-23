#!/usr/bin/env python3
"""Ensure texture hash costs are measured only when benchmark instrumentation is enabled."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
texture = (root / "runtime/nvn/vulkan/textures.c").read_text(encoding="utf-8")
perf = (root / "runtime/benchmark_perf.h").read_text(encoding="utf-8")
trace = (root / "runtime/hle/benchmark_trace.c").read_text(encoding="utf-8")

def body(signature: str) -> str:
    start = texture.index(signature)
    opening = texture.index("{", start)
    depth = 0
    for i in range(opening, len(texture)):
        if texture[i] == "{":
            depth += 1
        elif texture[i] == "}":
            depth -= 1
            if depth == 0:
                return texture[opening + 1:i]
    raise AssertionError(f"unterminated function: {signature}")

sample = body("static uint64_t fnv_sample(")
full = body("static uint64_t hash_full(")
checks = {
    "sample hash time and call count are recorded":
        "bench_elapsed(BP_TEX_SAMPLE_HASH_NS, bench_t)" in sample and "bench_add(BP_TEX_SAMPLE_HASH_CALLS, 1)" in sample,
    "full hash time and call count are recorded":
        "bench_elapsed(BP_TEX_FULL_HASH_NS, bench_t)" in full and "bench_add(BP_TEX_FULL_HASH_CALLS, 1)" in full,
    "hash clocks are benchmark-gated":
        "bench_clock()" in sample and "bench_clock()" in full and "return g_benchmark ? plat_now_ns() : 0;" in perf,
    "counter enum includes both hash paths":
        all(x in perf for x in ("BP_TEX_SAMPLE_HASH_NS", "BP_TEX_FULL_HASH_NS", "BP_TEX_SAMPLE_HASH_CALLS", "BP_TEX_FULL_HASH_CALLS")),
    "CSV and JSON report both hash paths":
        all(x in trace for x in ("texture_sample_hash_ns", "texture_sample_hash_calls", "texture_full_hash_ns", "texture_full_hash_calls")),
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if not all(checks.values()):
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} texture hash instrumentation checks passed")
