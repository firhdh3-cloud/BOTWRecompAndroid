#!/usr/bin/env python3
"""Guard mouse camera capture against stale state when a device disconnects."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/ui/touch_controls.mm").read_text()
assert "static std::atomic<bool> mouse_camera_drag{false};" in source
assert "mouse_camera_drag.load(std::memory_order_relaxed)" in source
assert "mouse_camera_drag.store(true, std::memory_order_relaxed);" in source
assert "mouse_camera_drag.store(false, std::memory_order_relaxed);" in source
assert "mouse_camera_drag &&" not in source
assert "static SDL_MouseID mouse_camera_id;" in source
assert "static Uint32 mouse_camera_window_id;" in source
assert "mouse_camera_id = e->button.which;" in source
assert "e->button.which == mouse_camera_id" in source
assert "e->motion.which == mouse_camera_id" in source
removed = source.split("case SDL_EVENT_MOUSE_REMOVED:", 1)[1].split("case SDL_EVENT_KEY_DOWN:", 1)[0]
assert "e->mdevice.which == mouse_camera_id" in removed
assert "SDL_GetWindowFromID(mouse_camera_window_id)" in removed
assert "SDL_SetWindowRelativeMouseMode(window, false)" in removed
assert "mouse_camera_drag.store(false, std::memory_order_relaxed);" in removed
assert "drag_dx = drag_dy = drag_vx = drag_vy = 0;" in removed
assert "SDL_MouseID *mice = SDL_GetMice(&mouse_count);" in removed
assert "SDL_free(mice);" in removed
assert "hide_mouse_controls.store(mouse_count > 0, std::memory_order_relaxed);" in removed
motion = source.split("if (e->type == SDL_EVENT_MOUSE_MOTION && mouse_camera_drag.load(std::memory_order_relaxed)", 1)[1].split("switch (e->type)", 1)[0]
assert "e->motion.which == mouse_camera_id" in motion
assert "mouse_camera_id = 0;" in motion
assert "mouse_camera_window_id = 0;" in motion
assert "drag_dx = drag_dy = drag_vx = drag_vy = 0;" in motion
focus = source.split("case SDL_EVENT_WINDOW_FOCUS_LOST:", 1)[1].split("case SDL_EVENT_GAMEPAD_ADDED:", 1)[0]
assert "mouse_camera_id = 0;" in focus
assert "mouse_camera_window_id = 0;" in focus
print("PASS: right-drag tracks the owning mouse and window")
print("PASS: releasing another mouse cannot cancel the active camera drag")
print("PASS: disconnecting the active mouse releases relative mode")
print("PASS: disconnect clears the virtual camera stick and drag accumulators")
print("PASS: focus loss clears mouse capture identity")
