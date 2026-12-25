#!/usr/bin/env python3
"""Guard the physical-mouse motion-only -> virtual camera-stick path."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/ui/touch_controls.mm").read_text(encoding="utf-8")
drag = source.split("static void drag_frame(void)", 1)[1].split("// The direct camera", 1)[0]
events = source.split('extern "C" bool touch_controls_event(const SDL_Event *e)', 1)[1]
motion = events.split("if (e->type == SDL_EVENT_MOUSE_MOTION && e->motion.which != SDL_TOUCH_MOUSEID)", 1)[1].split("switch (e->type)", 1)[0]

checks = {
    "physical mouse motion starts camera capture without a button event": "mouse_camera_drag.store(true" in motion and "SDL_EVENT_MOUSE_BUTTON_DOWN" not in motion,
    "relative mode is enabled from the motion event window": "SDL_GetWindowFromID(mouse_camera_window_id)" in motion and "SDL_SetWindowRelativeMouseMode(window, true)" in motion,
    "relative x/y travel feeds the camera accumulator": "drag_dx += e->motion.xrel;" in motion and "drag_dy += e->motion.yrel;" in motion,
    "touch-generated mouse events are ignored": "e->motion.which != SDL_TOUCH_MOUSEID" in events,
    "menu/edit mode leaves pointer behavior available": "if (menu_input_captured() || editing)" in motion and "return false;" in motion,
    "motion is consumed during gameplay camera capture": "return true;" in motion,
    "mouse motion bypasses touch-stick prerequisites": "(!drag_camera() && !mouse) || (!stick[1].on && !mouse)" in drag,
    "the shared drag path converts movement into right-stick axes": "g_touch_rx = (int32_t)(drag_vx * k * 32767)" in drag and "g_touch_ry = (int32_t)(drag_vy * k * 32767)" in drag,
    "camera capture is released on focus loss and device removal": "case SDL_EVENT_WINDOW_FOCUS_LOST:" in events and "case SDL_EVENT_MOUSE_REMOVED:" in events and "SDL_SetWindowRelativeMouseMode(window, false)" in events,
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{sum(checks.values())}/{len(checks)} motion-only camera assertions passed")
raise SystemExit(not all(checks.values()))
