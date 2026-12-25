#!/usr/bin/env python3
"""Guard motion-only mouse camera cleanup on focus loss and device removal."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/ui/touch_controls.mm").read_text(encoding="utf-8")
assert "static std::atomic<bool> mouse_camera_drag{false};" in source
assert "static SDL_MouseID mouse_camera_id;" in source
assert "static Uint32 mouse_camera_window_id;" in source
events = source.split('extern "C" bool touch_controls_event(const SDL_Event *e)', 1)[1]
motion = events.split("if (e->type == SDL_EVENT_MOUSE_MOTION && e->motion.which != SDL_TOUCH_MOUSEID)", 1)[1].split("switch (e->type)", 1)[0]
assert "mouse_camera_drag.store(true" in motion
assert "e->motion.which == mouse_camera_id" in motion
assert "SDL_SetWindowRelativeMouseMode(window, true)" in motion
assert "SDL_SetWindowRelativeMouseMode(window, false)" in motion
removed = events.split("case SDL_EVENT_MOUSE_REMOVED:", 1)[1].split("case SDL_EVENT_KEY_DOWN:", 1)[0]
assert "e->mdevice.which == mouse_camera_id" in removed
assert "SDL_GetWindowFromID(mouse_camera_window_id)" in removed
assert "mouse_camera_drag.store(false, std::memory_order_relaxed);" in removed
assert "drag_dx = drag_dy = drag_vx = drag_vy = 0;" in removed
focus = events.split("case SDL_EVENT_WINDOW_FOCUS_LOST:", 1)[1].split("case SDL_EVENT_GAMEPAD_ADDED:", 1)[0]
assert "mouse_camera_id = 0;" in focus and "mouse_camera_window_id = 0;" in focus
assert "SDL_SetWindowRelativeMouseMode(window, false)" in focus
print("PASS: motion alone captures the camera")
print("PASS: device removal releases relative mode and camera state")
print("PASS: focus loss clears capture identity and relative mode")
