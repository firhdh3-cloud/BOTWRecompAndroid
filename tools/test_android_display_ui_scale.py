#!/usr/bin/env python3
"""Regression guard for Android Display-mode UI coordinates."""
from pathlib import Path

launcher = Path("runtime/ui/launcher.mm").read_text()
menu = Path("runtime/ui/menu.mm").read_text()
device = Path("runtime/nvn/vulkan/device.c").read_text()

# The launcher must use the actual swapchain/window ratio, not a guessed
# resolution preset. This keeps layout, fonts, and pointer input in one space.
assert "float vk_ui_scale_factor(void);" in launcher
assert "float ui_scale = vk_ui_scale_factor();" in launcher
assert "io.DisplaySize.x *= ui_scale;" in launcher
assert "io.DisplaySize.y *= ui_scale;" in launcher
assert "io.MousePos.x *= ui_scale;" in launcher
assert "io.MousePos.y *= ui_scale;" in launcher

assert "float vk_ui_scale_factor(void)" in device
assert "g_vk.sc_extent.width" in device
assert "g_vk.sc_extent.height" in device
assert "g_vk.sc_extent.width > 0" in device

# In-game menu is already rendered to the swapchain target dimensions.
# Do not multiply its font scale a second time for Display mode.
assert "io.DisplaySize = ImVec2((float)tw, (float)th);" in menu
assert "io.FontGlobalScale = scale * 1.15f;" in menu
assert "Display scaling shrinks the swapchain" not in menu
assert "scale = (float)th / (float)lines;" not in menu

print("Android Display-mode UI coordinate regression checks passed.")
