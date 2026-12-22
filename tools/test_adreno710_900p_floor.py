#!/usr/bin/env python3
"""Guard the Adreno 710 900p minimum-resolution defaults."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
settings = (root / "runtime/settings.c").read_text(encoding="utf-8")
menu = (root / "runtime/ui/menu.mm").read_text(encoding="utf-8")
scale = (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")

checks = {
    "Android output defaults to 1080 lines, so the 900p scene floor is meaningful":
        ".out_lines = 1080," in settings,
    "resetting Output resolution in the Android menu selects 1080p":
        "enum { OUT_DEFAULT = 3 };  // (1080p: Adreno 710 900p scene floor; settings.c)" in menu,
    "fresh settings keep Dynamic at least 85% of the 1080-line output":
        ".dyn_min = 85," in settings,
    "resetting the dynamic floor in the menu uses the same 85% default":
        'opt_int("Lowest dynamic resolution", &g_settings.dyn_min, 50, 100, 5, 85, "%d%%",' in menu,
    "dynamic resolution still honors the configured lower bound":
        "const double floor_ = g_settings.dyn_min >= 50 && g_settings.dyn_min <= 100 ? g_settings.dyn_min / 100.0 : 0.5;" in scale,
    "dynamic scaling remains bounded by the selected floor":
        "g_dyn = fmax(floor_, g_dyn -" in scale,
    "the 1080p output and 85% floor retain at least 900 scene lines":
        1080 * 85 // 100 >= 900,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"85% of a 1080-line output = {1080 * 0.85:.0f} scene lines (above the 900-line target).")
raise SystemExit(bool(failed))
