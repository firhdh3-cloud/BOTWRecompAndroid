#!/usr/bin/env python3
"""Validate the aggressive 540-line Adreno 710 fallback profile."""
from pathlib import Path
import re

profile = Path("tools/adreno710-30fps-aggressive-profile.ini").read_text()
settings = Path("runtime/settings.c").read_text()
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
    "output": "540",
    "output_scaling": "display",
    "upscaler": "sgsr1",
    "antialias": "off",
    "gpu_floor": "2",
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
    assert re.search(rf'!strcmp\\(key, "{re.escape(key)}"\\)', settings), (
        f"Profile key {key!r} is not recognized by runtime/settings.c"
    )

assert 'g_settings.out_lines = !strcmp(val, "auto") ? OUT_AUTO : n == 1080 || n == 900 || n == 720 || n == 540 ? n : 0;' in settings
assert 'else if (!strcmp(key, "output_scaling")) g_settings.out_display = !strcmp(val, "display");' in settings
print("Aggressive Adreno 710 540-line profile matches recognized settings.")
