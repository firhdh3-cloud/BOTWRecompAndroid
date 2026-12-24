#!/usr/bin/env python3
"""Validate the optional Adreno 710 900p-output / Dynamic-scene 30 FPS profile."""
from pathlib import Path
import re

profile = Path("tools/adreno710-900p-30fps-profile.ini").read_text()
settings = Path("runtime/settings.c").read_text()
output_scale = Path("runtime/nvn/output_scale.c").read_text()
pairs = {}
for raw in profile.splitlines():
    line = raw.split("#", 1)[0].strip()
    if not line:
        continue
    key, sep, value = line.partition("=")
    assert sep, f"Malformed profile line: {raw}"
    pairs[key.strip()] = value.strip()

required = {
    "frame_rate": "30",
    "resolution": "dynamic",
    "output": "900",
    "output_scaling": "display",
    "upscaler": "sgsr1",
    "antialias": "off",
    "gpu_floor": "2",  # 2 means bounded Auto, not forced On.
    "thermal_cap": "1",
    "pipe_prewarm": "1",
    "sync_lag": "0",
    "shadows": "0",
    "bloom": "0",
    "depth_of_field": "0",
    "ambient_occlusion": "0",
    "local_lights": "0",
    "light_shafts": "0",
}
for key, value in required.items():
    assert pairs.get(key) == value, f"{key} must be {value}, got {pairs.get(key)!r}"

for key in pairs:
    assert re.search(rf'!strcmp\(key, "{re.escape(key)}"\)', settings), (
        f"Profile key {key!r} is not recognized by runtime/settings.c"
    )

assert 'g_settings.out_lines = !strcmp(val, "auto") ? OUT_AUTO : n == 1080 || n == 900 || n == 720 || n == 540 ? n : 0;' in settings
assert 'else if (!strcmp(key, "output_scaling")) g_settings.out_display = !strcmp(val, "display");' in settings
assert "static void dyn_update" in output_scale
assert "#define SCENE_LINES 900.0" in output_scale
assert "gpu_floor = 2" in profile
assert "thermal_cap = 1" in profile
print("Adreno 710 900p-output profile matches the settings parser and keeps Dynamic internal resolution and thermal protection.")
