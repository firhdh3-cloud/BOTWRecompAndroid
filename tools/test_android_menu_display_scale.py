#!/usr/bin/env python3
"""Guard Android menu font density against reduced Display-scaling swapchains."""
from pathlib import Path

source = Path("runtime/ui/menu.mm").read_text()
expected = "g_menu_init_h = (float)(g_screen_h_px > 0 ? g_screen_h_px : target_h);"
assert expected in source, "Android menu fonts must use physical display height, with a safe fallback"
assert "const float scale = (float)(th / 1080.0);" not in source  # scale remains the existing per-frame local below
assert "float scale = (float)(th / 1080.0);" in source, "UI geometry must still scale with the reduced render target"
assert "g_screen_w_px = pw;" in source, "physical display width must be refreshed from SDL window pixels"
assert "g_screen_h_px = ph;" in source, "physical display height must be refreshed from SDL window pixels"
assert "io.DisplaySize.x / (float)g_screen_w_px" in source, "horizontal pointer coordinates must use the horizontal swapchain ratio"
assert "io.DisplaySize.y / (float)g_screen_h_px" in source, "vertical pointer coordinates must use the vertical swapchain ratio"
assert "io.AddMousePosEvent(q.x * kx, q.y * ky);" in source, "mouse/touch input must scale each axis independently"
assert "float k = g_screen_h_px > 0 && io.DisplaySize.y > 0" not in source, "do not reuse a height-only ratio for both axes"
print("Android menu font density remains stable when Display scaling reduces the swapchain.")
