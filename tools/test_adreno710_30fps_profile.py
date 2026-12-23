#!/usr/bin/env python3
"""Validate the optional Adreno 710 30 FPS A/B profile against settings parser semantics."""
from pathlib import Path
import re

profile = Path("tools/adreno710-30fps-profile.ini").read_text()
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
    "output": "720",
    "output_scaling": "display",
    "upscaler": "sgsr1",
    "antialias": "off",
    "gpu_floor": "2",  # settings parser: 2 = Auto, not the string "auto"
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

assert 'g_settings.gpu_floor = atoi(val) < 0 ? 0 : atoi(val) > 2 ? 2 : atoi(val);' in settings
assert 'return __system_property_get("ro.soc.model", soc) > 0 && !strcmp(soc, "SM6450");' in Path("runtime/nvn/output_scale.c").read_text()
print("Adreno 710 performance profile matches recognized settings and SM6450 output policy.")
