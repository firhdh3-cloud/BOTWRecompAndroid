#!/usr/bin/env python3
"""Regression guard for safe shader/pipeline build-wait configuration."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
start = source.index("static void wait_built_job(")
end = source.index("\nstatic bool rt_is_persistent", start)
body = source[start:end]
checks = {
    "Adreno 710 defaults waited-on pipeline builds to the worker queue":
        'v = e ? atoi(e) != 0 : vk_backend_adreno_number(g_vk.props.deviceName) != 710;' in source,
    "explicit urgent-shader override remains available":
        'getenv("LARECOMP_URGENT_SHADERS")' in source and "v = e ? atoi(e) != 0" in source,
    "Adreno 710 default render-thread wait ceiling is 500 ms":
        'if (vk_backend_adreno_number(g_vk.props.deviceName) == 710) ms = 500;' in source,
    "other GPUs retain the generic 10 second wait ceiling":
        "uint64_t ms = 10000;" in source,
    "shader build wait defaults to a 10 second safety ceiling":
        "uint64_t ms = 10000;" in body,
    "zero remains the explicit unlimited-wait setting":
        "max_ns = (int64_t)(ms * 1000000ull);" in body and "if (max_ns > 0)" in body,
    "environment value is parsed as a strict unsigned integer":
        'env_u64("LARECOMP_BUILD_WAIT_MAX_MS", &configured_ms, true)' in body,
    "overflow cannot wrap the nanosecond timeout":
        "configured_ms <= (uint64_t)INT64_MAX / 1000000ull" in body,
    "invalid values retain the safe default":
        "invalid LARECOMP_BUILD_WAIT_MAX_MS; using the GPU-specific safety ceiling" in body,
    "timeout still skips only the affected draw instead of blocking forever":
        "skipping draw instead of hanging" in body,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} shader build-wait safety checks passed")
raise SystemExit(bool(failed))
