#!/usr/bin/env python3
"""Guard motion-only physical mouse -> virtual camera-stick input."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/ui/touch_controls.mm").read_text(encoding="utf-8")
events = source.split('extern "C" bool touch_controls_event(const SDL_Event *e)', 1)[1]
drag = source.split("static void drag_frame(void)", 1)[1].split("// The direct camera", 1)[0]

checks = {
    "plain physical mouse motion hides touch controls": "e->type == SDL_EVENT_MOUSE_MOTION && e->motion.which != SDL_TOUCH_MOUSEID" in events and "hide_mouse_controls.store(true" in events,
    "plain mouse motion starts camera capture without a button event": "if (!mouse_camera_drag.load(std::memory_order_relaxed) && !menu_input_captured() && !editing)" in events and "mouse_camera_id = e->motion.which;" in events,
    "motion-only capture enables relative mouse mode": "SDL_SetWindowRelativeMouseMode(window, true);" in events,
    "relative motion feeds the shared camera drag accumulator": "drag_dx += e->motion.xrel;" in events and "drag_dy += e->motion.yrel;" in events,
    "mouse drag bypasses touch-stick and direct-camera prerequisites": "(!drag_camera() && !mouse) || (!stick[1].on && !mouse)" in drag,
    "shared drag path converts movement into right-stick axes": "g_touch_rx = (int32_t)(drag_vx * k * 32767)" in drag and "g_touch_ry = (int32_t)(drag_vy * k * 32767)" in drag,
    "motion events are tied to the captured mouse": "e->motion.which == mouse_camera_id" in events,
    "camera capture is released on focus loss": "case SDL_EVENT_WINDOW_FOCUS_LOST:" in events and "mouse_camera_drag.store(false" in events,
    "mouse removal releases relative mode and drag state": "case SDL_EVENT_MOUSE_REMOVED:" in events and "SDL_SetWindowRelativeMouseMode(window, false)" in events,
    "menus and control editing do not capture the camera": "!menu_input_captured() && !editing" in events,
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{sum(checks.values())}/{len(checks)} motion-only mouse camera assertions passed")
raise SystemExit(not all(checks.values()))
