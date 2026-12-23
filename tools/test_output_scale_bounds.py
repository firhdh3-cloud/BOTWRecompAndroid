#!/usr/bin/env python3
"""Static regression checks for finite, texture-bounded output-scale overrides."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/nvn/output_scale.c").read_text()
checks = {
    "forced scene scale rejects non-finite values": "if (!isfinite(forced) || forced <= 0) forced = 0;" in source,
    "forced scene scale is clamped before multiplication": "else forced = fmin(forced, MAX_TEX / SCENE_LINES);" in source,
    "output line override rejects non-finite values": "if (!isfinite(env_lines) || env_lines < 0) env_lines = 0;" in source,
    "output line override is initialized once": "if (env_lines < 0) {" in source,
    "final scene scale has lower and upper bounds": "hs = fmin(fmax(hs, 0.1), MAX_TEX / SCENE_LINES);" in source,
    "scene texture cap remains enforced after aspect scaling": "double scap = fmin(MAX_TEX / (1920.0 * o->scene_sx), MAX_TEX / (1080.0 * o->scene_sy));" in source,
    "invalid display dimensions still return finite fallback": "if (!(dw > 0 && dh > 0 && isfinite(dw) && isfinite(dh)))" in source,
    "invalid timestamps are ignored": "if (!isfinite(now) || now < 0) return;" in source,
    "non-monotonic timestamps reset the sample window": "if (g_dyn_have_time && now <= g_last_t)" in source,
    "dynamic downscale requires GPU evidence": "g_dyn_gpu_n * 4 >= g_dyn_n * 3" in source and "bool slow = avg_gpu >= 0 &&" in source,
    "GPU timing outliers are excluded relative to frame and target budgets": "double gpu_sample_limit = fmax(dt * 2.0, want * 2.0);" in source and "gpu_ms <= gpu_sample_limit" in source,
}
for name, ok in checks.items():
    if not ok:
        raise SystemExit(f"FAIL: {name}")
print(f"{len(checks)} output-scale bound source checks passed")
