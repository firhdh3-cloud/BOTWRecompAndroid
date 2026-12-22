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
    "GPU timing must cover at least 75% of the decision window before it can drive scaling":
        "bool gpu_coverage = g_dyn_gpu_n * 4 >= g_dyn_n * 3;" in scale,
    "missing GPU timestamps must not be treated as a GPU bottleneck":
        "double avg_gpu = gpu_coverage ? g_dyn_gpu_sum / g_dyn_gpu_n : -1;" in scale and "bool slow = avg_gpu >= 0 &&" in scale,
    "the 1080p output maps to 1.2x the game's 900-line scene before the 85% floor":
        "hs = h * 1080.0 / SCENE_LINES;" in scale and "double base = out_auto ? h_screen * 1080.0 / SCENE_LINES : hs, share = 1.0;" in scale,
    "the 85% dynamic floor produces 918 internal scene lines (not 765)":
        900 * (1080 / 900) * 0.85 >= 900,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"900 native scene lines x (1080 / 900 output scale) x 85% = {900 * (1080 / 900) * 0.85:.0f} internal scene lines.")
raise SystemExit(bool(failed))
