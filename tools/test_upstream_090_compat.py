#!/usr/bin/env python3
"""Regression checks for the compatible upstream 0.9.0 feature set."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
settings_h = (root / "runtime/settings.h").read_text(encoding="utf-8")
settings_c = (root / "runtime/settings.c").read_text(encoding="utf-8")
menu = (root / "runtime/ui/menu.mm").read_text(encoding="utf-8")
touch = (root / "runtime/ui/touch_controls.mm").read_text(encoding="utf-8")
scale = (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")
vk = (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
arabic = (root / "runtime/ui/i18n_ar.inc").read_text(encoding="utf-8")

# PR #816: settings and UI.
for token in ("touch_lock_toggle", "touch_run_toggle", "touch_auto_run",
              "touch_dpad", "touch_hide_events", "touch_ride",
              "UPSCALE_BICUBIC", "UPSCALE_BICUBIC_SHARP", "OVERLAY_POWER",
              "bool grass", "dyn_min"):
    assert token in settings_h, f"Missing 0.9.0 setting: {token}"
for token in ("1440", "810", "630", "bicubic", "bicubic_sharp",
              "touch_lock_toggle", "touch_run_toggle", "touch_auto_run",
              "touch_dpad", "touch_hide_events", "touch_ride", "dynamic_min", "grass"):
    assert token in settings_c, f"Setting is not persisted: {token}"
for token in ("Grass", "Bicubic", "1440p", "810p", "630p",
              "Lowest dynamic resolution", "Power draw", "Riding layout"):
    assert token in menu, f"Missing 0.9.0 menu option: {token}"
for token in ("touch_lock_toggle", "touch_run_toggle", "touch_auto_run",
              "touch_dpad", "touch_hide_events", "touch_ride"):
    assert token in touch, f"Missing touch implementation: {token}"
assert "vk_scene_frame() + 4 < renderer_present_count()" in scale
assert "fmax(floor_" in scale

# PR #817-#819: avoid unnecessary feedback copies and bound driver-build waits.
assert "snap_large = e && atoi(e) != 0;" in vk, "Turnip feedback copies must stay opt-in"
assert "build_wait_max_ns" in vk and "inline_builds_ok" in vk
assert "stuck_shader(pr->code[1])" in (root / "runtime/nvn/vulkan/pipeline_prewarm.inc").read_text(encoding="utf-8")

# Arabic launcher strings must exist for the 0.9.0 UI features.
for token in ('"Grass"', '"Bicubic, sharpened"', '"1440p"', '"810p"', '"630p"',
              '"Lowest dynamic resolution"', '"Power draw"',
              '"Tap to keep the shield up"', '"Tap to keep sprinting"',
              '"Always show the D-pad"', '"Hide in cutscenes"', '"Riding layout"'):
    assert token in arabic, f"Missing Arabic translation entry: {token}"

print("Compatible upstream 0.9.0 features are present and persisted; Arabic UI strings are present.")
