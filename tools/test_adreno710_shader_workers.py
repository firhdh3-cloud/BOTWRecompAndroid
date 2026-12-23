#!/usr/bin/env python3
"""Regression guard for Adreno 710 shader-worker defaults."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
start = source.index("static void start_workers(void)")
end = source.index("\nstatic void run_translate_ex", start)
body = source[start:end]
checks = {
    "Android shader workers are derived from available CPU cores":
        "n = cores / 2;" in body,
    "Adreno 710 defaults to one background shader worker":
        "if (adreno_model == 710 && n > 1) n = 1;" in body,
    "other Adreno 7xx and low-RAM devices are capped at two workers":
        "else if ((vk_low_ram() || vk_adreno_7xx(g_vk.props.deviceName)) && n > 2) n = 2;" in body,
    "explicit worker override remains available for controlled A/B tests":
        'env_int_cached(&shader_workers_env, "LARECOMP_SHADER_WORKERS", n)' in body,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} Adreno 710 shader-worker checks passed")
raise SystemExit(bool(failed))
