#!/usr/bin/env python3
"""Guard the Adreno 710 900p minimum-resolution default on a 1080-line output."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
settings = (root / "runtime/settings.c").read_text(encoding="utf-8")
menu = (root / "runtime/ui/menu.mm").read_text(encoding="utf-8")
scale = (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")

checks = {
    "fresh settings default to an 85% dynamic-resolution floor":
        ".dyn_min = 85," in settings,
    "resetting the dynamic floor in the menu uses the same 85% default":
        'opt_int("Lowest dynamic resolution", &g_settings.dyn_min, 50, 100, 5, 85, "%d%%",' in menu,
    "dynamic resolution still honors the configured lower bound":
        "const double floor_ = g_settings.dyn_min >= 50 && g_settings.dyn_min <= 100 ? g_settings.dyn_min / 100.0 : 0.5;" in scale,
    "dynamic scaling remains bounded by the selected floor":
        "g_dyn = fmax(floor_, g_dyn -" in scale,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print("85% of a 1080-line output = 918 lines (above the 900-line target).")
raise SystemExit(bool(failed))
