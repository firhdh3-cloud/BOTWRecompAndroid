#!/usr/bin/env python3
"""Regression guard for Android Display upscaling UI geometry."""
from pathlib import Path

launcher = Path("runtime/ui/launcher.mm").read_text()
menu = Path("runtime/ui/menu.mm").read_text()

assert "static float launcher_ui_scale(float drawable_h)" in launcher
assert "g_settings.out_display" in launcher
assert "g_settings.out_lines == OUT_AUTO ? (vk_low_ram() ? 720 : 1080)" in launcher
assert "float sc = launcher_ui_scale(ds.y);" in launcher
assert "ui::frame_begin(launcher_ui_scale(ds.y) * 1080.0f);" in launcher

assert "if (g_settings.out_display)" in menu
assert "scale = (float)th / (float)lines;" in menu
assert "io.FontGlobalScale = scale;" in menu

# The correction must not mutate the actual SDL window dimensions or the
# game's image viewport; it only changes the UI's logical scale.
assert "SDL_SetWindowSize" not in launcher
assert "SDL_SetWindowSize" not in menu
print("Android Display-upscaling UI scale regression checks passed.")
