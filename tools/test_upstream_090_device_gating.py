#!/usr/bin/env python3
"""Prevent advertising upstream 0.9 NPU/frame-generation features without their runtime."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
settings_h = (root / "runtime/settings.h").read_text(encoding="utf-8")
menu = (root / "runtime/ui/menu.mm").read_text(encoding="utf-8")
gradle = (root / "android/botwrecompandroid/app/build.gradle.kts").read_text(encoding="utf-8")
manifest = (root / "android/botwrecompandroid/app/src/main/AndroidManifest.xml").read_text(encoding="utf-8")
audit = (root / "docs/UPSTREAM-0.9.0-COMPATIBILITY.md").read_text(encoding="utf-8")

# This target is Snapdragon 6 Gen 1 / Adreno 710, not one of the Snapdragon 8
# NPU generations supported by upstream S2NSR. Do not expose dead menu choices.
assert "UPSCALE_S2NSR" not in settings_h
assert "FG_S2NFG" not in settings_h
assert "vk_nsr_offered" not in menu
assert "S2NSR" not in menu and "S2NFG" not in menu
assert "S2nsrService" not in manifest
assert "QNN_SDK_ROOT" not in gradle
assert "versionCode = 69" in gradle
assert 'versionName = "0.9.0-beta"' in gradle

# Keep the hardware/feature decision documented alongside the upstream release audit.
for token in ("Snapdragon 6 Gen 1", "S2NSR", "S2NFG",
              "versionCode 68 / versionName 0.8.2-beta",
              "not been validated on Adreno 710"):
    assert token in audit, f"Missing 0.9.0 compatibility decision: {token}"

print("PASS: unsupported upstream 0.9 NPU/frame-generation features are not advertised; upstream 0.9.0-beta version identity is retained")
