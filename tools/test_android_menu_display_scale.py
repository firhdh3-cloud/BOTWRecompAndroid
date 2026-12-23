#!/usr/bin/env python3
"""Guard Android menu font density against reduced Display-scaling swapchains."""
from pathlib import Path

source = Path("runtime/ui/menu.mm").read_text()
expected = "g_menu_init_h = (float)(g_screen_h_px > 0 ? g_screen_h_px : target_h);"
assert expected in source, "Android menu fonts must use physical display height, with a safe fallback"
assert "const float scale = (float)(th / 1080.0);" not in source  # scale remains the existing per-frame local below
assert "float scale = (float)(th / 1080.0);" in source, "UI geometry must still scale with the reduced render target"
assert "g_screen_h_px = ph;" in source, "physical display height must be refreshed from SDL window pixels"
print("Android menu font density remains stable when Display scaling reduces the swapchain.")
