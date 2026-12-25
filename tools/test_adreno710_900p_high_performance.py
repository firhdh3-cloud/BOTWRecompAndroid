#!/usr/bin/env python3
"""Guard the Adreno 710 900p high-performance profile and its safety limits."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
profile = (root / "tools/adreno710-900p-high-performance-profile.ini").read_text(encoding="utf-8")
settings = (root / "runtime/settings.c").read_text(encoding="utf-8")
scale = (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")
menu = (root / "runtime/ui/menu.mm").read_text(encoding="utf-8")
floor = (root / "runtime/nvn/vulkan/gpu_floor.c").read_text(encoding="utf-8")
thermal = (root / "runtime/hle/framepace.c").read_text(encoding="utf-8")
checks = {
    "high-performance profile keeps 900-line output": "output = 900" in profile,
    "high-performance profile uses dynamic scene resolution": "resolution = dynamic" in profile,
    "high-performance profile requests the existing GPU floor On mode": "gpu_floor = 1" in profile,
    "thermal protection remains enabled": "thermal_cap = 1" in profile,
    "GPU clock floor pauses during active thermal protection": "bool thermal_hot = framepace_thermal_hot();" in floor and "bool want = !thermal_hot &&" in floor,
    "thermal-hot signal is independent of selected FPS cap": "bool framepace_thermal_hot(void)" in thermal and "return framepace_thermal_hot() && (m == 2 || m == 4 || m == 5);" in thermal,
    "experimental sync lag stays disabled by default": "sync_lag = 0" in profile,
    "Android settings default to 720-line output for SM6450": ".out_lines = 720," in settings,
    "SM6450 device default is 720-line output": "g_settings.out_lines = 720;" in scale,
    "menu exposes a high-performance choice": '"High performance mode"' in menu and '"High performance"' in menu,
    "menu warns about battery and heat": "uses more battery and produces more heat" in menu,
    "existing automatic GPU-bound policy remains selectable": '"Auto"' in menu and "g_settings.gpu_floor = fl_mode[gi]" in menu,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} high-performance profile checks passed")
raise SystemExit(bool(failed))
