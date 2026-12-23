#!/usr/bin/env python3
"""Ensure Vulkan render-thread ADPF uses the actual frame pacing interval."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "runtime/nvn/vulkan/async.c").read_text(encoding="utf-8")
header = (root / "runtime/framepace.h").read_text(encoding="utf-8")

checks = {
    "async renderer includes the frame pacing API":
        '#include "../../framepace.h"' in source,
    "frame pacing exports the actual target period":
        "uint64_t framepace_period_ns(void);" in header,
    "ADPF receives the current frame period":
        "plat_render_work(frame_cpu, framepace_period_ns());" in source,
    "obsolete hard-coded 60/120 Hz ADPF budget is absent":
        "fps_mode_now() == 5 ? 8333333ull : 16666667ull" not in source,
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if not all(checks.values()):
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} ADPF cadence checks passed")
