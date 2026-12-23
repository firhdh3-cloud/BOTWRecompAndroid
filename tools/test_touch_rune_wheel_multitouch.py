#!/usr/bin/env python3
"""Regression checks for the 0.9.1 rune-wheel multitouch fix."""
from pathlib import Path

source = Path("runtime/ui/touch_controls.mm").read_text(encoding="utf-8")
checks = {
    "wheel tracks which finger currently controls it":
        "static bool wheel_right;" in source and "bool right, bool start" in source,
    "switching to the right-half finger resets its drag origin":
        "if (start || right != wheel_right) wheel_base = x, wheel_right = right;" in source,
    "right-half stick takes priority while the d-pad holds the wheel open":
        "wheel_steps(stick[1].on ? stick[1].kx : fingers[wheel].x, stick[1].on, wheel_start, now);" in source,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} source assertions passed")
raise SystemExit(bool(failed))
