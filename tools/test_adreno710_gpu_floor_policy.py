#!/usr/bin/env python3
"""Regression guard: Auto GPU clock floor must not boost on CPU-bound misses."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "runtime/nvn/vulkan/gpu_floor.c").read_text(encoding="utf-8")
checks = {
    "SM6450 defaults to guarded Auto GPU clock policy while saved settings can override it":
        "if (floor900_detect()) {" in (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")
        and "g_settings.gpu_floor = 2;  // Auto" in (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8"),
    "SM6450 defaults to 720-line output while saved settings can override it":
        "g_settings.out_lines = 720;" in (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8"),
    "GPU timing is read from the completed Vulkan frame": "extern double vk_frame_gpu_ms(void);" in source
        and "double gpu_ms = vk_frame_gpu_ms();" in source,
    "unknown or invalid GPU timing cannot request an automatic boost":
        "isfinite(gpu_ms)" in source and "gpu_ms >= (double)period * 0.65 / 1e6" in source,
    "Auto requires both a missed deadline and GPU-bound work":
        "dt > period + period / 8 && dt < 250000000ull && gpu_bound" in source,
    "manual On mode remains available but yields to thermal protection":
        "bool want = !thermal_hot && (mode == 1 || (mode == 2 && boost));" in source
        and "bool thermal_hot = framepace_thermal_hot();" in source,
    "Auto still uses a bounded 20-frame miss window":
        "if (win_n == 20)" in source and "win_miss >= 6" in source,
    "boost remains temporary and releases after its hold window":
        "if (boost && frame >= hold_until) boost = 0" in source,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} GPU-floor policy checks passed")
raise SystemExit(bool(failed))
