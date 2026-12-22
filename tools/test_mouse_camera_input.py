#!/usr/bin/env python3
"""Regression checks for mouse-driven camera input without a mouse button."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "runtime/hle/input.c").read_text()

event_loop = source.index("void input_handle_event(")
start = source.index("case SDL_EVENT_MOUSE_MOTION:", event_loop)
end = source.index("case SDL_EVENT_SENSOR_UPDATE", start)
mouse_case = source[start:end]
assert "menu_input_captured()" in mouse_case, "menus must retain pointer ownership"
assert "e->motion.xrel" in mouse_case and "e->motion.yrel" in mouse_case, "camera must use relative mouse motion"
assert "SDL_EVENT_MOUSE_BUTTON_DOWN" not in mouse_case, "camera movement must not wait for a button press"
assert "mouse_camera_add(&mouse_camera_x" in mouse_case
assert "mouse_camera_add(&mouse_camera_y" in mouse_case

poll = source.index("Consume relative mouse deltas once per Npad poll")
poll_end = source.index("// stick directions also appear as buttons", poll)
camera_poll = source[poll:poll_end]
assert "atomic_exchange_explicit(&mouse_camera_x, 0" in camera_poll
assert "atomic_exchange_explicit(&mouse_camera_y, 0" in camera_poll
assert "TOUCH_RX + mx" in camera_poll and "TOUCH_RY - my" in camera_poll

print("Mouse camera regression checks passed: relative movement works without pressing a mouse button, overlays retain input, and deltas feed the right stick.")
