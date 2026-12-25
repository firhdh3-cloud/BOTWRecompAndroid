#!/usr/bin/env python3
"""Guard the complete physical-mouse right-drag -> virtual camera-stick path."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/ui/touch_controls.mm").read_text(encoding="utf-8")
drag = source.split("static void drag_frame(void)", 1)[1].split("// The direct camera", 1)[0]
events = source.split('extern "C" bool touch_controls_event(const SDL_Event *e)', 1)[1]

checks = {
    "right-button down starts a mouse-owned camera drag": "e->button.button == SDL_BUTTON_RIGHT" in events and "mouse_camera_drag.store(true" in events,
    "drag identity is tied to the initiating mouse": "mouse_camera_id = e->button.which;" in events and "e->motion.which == mouse_camera_id" in events,
    "relative mode allows camera travel beyond window edges": "SDL_SetWindowRelativeMouseMode(SDL_GetWindowFromID(e->button.windowID), true)" in events,
    "physical relative motion feeds the shared drag accumulator": "drag_dx += e->motion.xrel;" in events and "drag_dy += e->motion.yrel;" in events,
    "mouse drag bypasses touch-stick and direct-camera prerequisites": "(!drag_camera() && !mouse) || (!stick[1].on && !mouse)" in drag,
    "the shared drag path converts movement into right-stick axes": "g_touch_rx = (int32_t)(drag_vx * k * 32767)" in drag and "g_touch_ry = (int32_t)(drag_vy * k * 32767)" in drag,
    "right-button release ends the matching mouse drag": "e->button.which == mouse_camera_id" in events and "mouse_camera_drag.store(false" in events,
    "relative mode is released on button-up": "SDL_SetWindowRelativeMouseMode(SDL_GetWindowFromID(mouse_camera_window_id), false)" in events,
    "motion is consumed while the camera drag is active": "if (e->motion.xrel != 0.0f || e->motion.yrel != 0.0f)" in events and "return true;" in events,
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{sum(checks.values())}/{len(checks)} physical mouse camera assertions passed")
raise SystemExit(not all(checks.values()))
