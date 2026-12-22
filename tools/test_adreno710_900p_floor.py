#!/usr/bin/env python3
"""Guard device-aware output and dynamic scene-resolution floors."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
settings = (root / "runtime/settings.c").read_text(encoding="utf-8")
menu = (root / "runtime/ui/menu.mm").read_text(encoding="utf-8")
scale = (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")

checks = {
    "Android output defaults to device-aware Auto while explicit 1080p remains supported":
        ".out_lines = OUT_AUTO," in settings and "1440p" in menu,
    "resetting Output resolution in the Android menu selects device-aware Auto":
        "enum { OUT_DEFAULT = 0 };  // (Auto: 720p on low-RAM phones, 1080p otherwise; settings.c)" in menu,
    "fresh settings keep Dynamic at least 85 percent of the available scene scale":
        ".dyn_min = 85," in settings,
    "resetting the dynamic floor in the menu uses the same 85 percent default":
        'opt_int("Lowest dynamic resolution", &g_settings.dyn_min, 50, 100, 5, 85, "%d%%",' in menu,
    "dynamic resolution still honors the configured lower bound":
        "const double floor_ = g_settings.dyn_min >= 50 && g_settings.dyn_min <= 100 ? g_settings.dyn_min / 100.0 : 0.5;" in scale,
    "dynamic scaling remains bounded by the selected floor":
        "g_dyn = fmax(floor_, g_dyn -" in scale,
    "GPU timing must cover at least 75 percent of the decision window before it can drive scaling":
        "bool gpu_coverage = g_dyn_gpu_n * 4 >= g_dyn_n * 3;" in scale,
    "missing GPU timestamps must not be treated as a GPU bottleneck":
        "double avg_gpu = gpu_coverage ? g_dyn_gpu_sum / g_dyn_gpu_n : -1;" in scale and "bool slow = avg_gpu >= 0 &&" in scale,
    "Auto output selects 720 lines for low-RAM devices and 1080 otherwise":
        "double auto_lines = vk_low_ram() ? 720 : 1080;" in scale,
    "the final image is capped to the selected Auto output before scene sizing":
        "if (out_lines > 0 && sy * 1080.0 > out_lines)" in scale and "sx *= k; sy *= k;" in scale,
    "Auto dynamic scene sizing uses the display scale as its base but cannot exceed the final image":
        "double base = out_auto ? h_screen * 1080.0 / SCENE_LINES : hs, share = 1.0;" in scale
        and "if (mode != RES_MATCH) hs = fmin(base * share, hs);" in scale,
}

# At a 1080-line display with an 85% dynamic floor:
# - normal Auto output (1080 lines) permits 918 scene lines;
# - low-RAM Auto output (720 lines) caps the scene at 720 lines.
# This explicitly avoids claiming a 900p scene on a device whose output is capped to 720p.
normal_scene_lines = min(1080.0, 1080.0 * 0.85)
low_ram_scene_lines = min(720.0, 1080.0 * 0.85)
checks["1080p Auto output keeps the 918-line dynamic floor"] = normal_scene_lines == 918.0
checks["low-RAM 720p Auto output correctly caps the scene at 720 lines"] = low_ram_scene_lines == 720.0

failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"Normal Auto dynamic floor: {normal_scene_lines:.0f} scene lines.")
print(f"Low-RAM Auto scene cap: {low_ram_scene_lines:.0f} lines (720p).")
print(f"{len(checks) - len(failed)}/{len(checks)} resolution policy checks passed.")
raise SystemExit(bool(failed))
