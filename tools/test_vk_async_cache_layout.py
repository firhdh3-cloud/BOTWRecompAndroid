#!/usr/bin/env python3
"""Guard cache-line separation of hot Vulkan async queue state."""
from pathlib import Path
import re

source = (Path(__file__).resolve().parents[1] / "runtime/nvn/vulkan/async.c").read_text(encoding="utf-8")
checks = {
    "queue storage": r"static\\s+_Alignas\\(64\\)\\s+Req\\s+q\\[QN\\]",
    "consumer cursors": r"static\\s+_Alignas\\(64\\)\\s+uint64_t\\s+q_head,\\s*q_done",
    "producer cursor": r"static\\s+_Alignas\\(64\\)\\s+uint64_t\\s+q_tail",
    "present counter": r"static\\s+_Alignas\\(64\\)\\s+int\\s+q_presents",
    "queue mutex": r"static\\s+_Alignas\\(64\\)\\s+pthread_mutex_t\\s+q_lock",
    "producer mutex": r"static\\s+_Alignas\\(64\\)\\s+pthread_mutex_t\\s+p_lock",
    "render thread handle": r"_Alignas\\(64\\)\\s+pthread_t\\s+g_vk_render_thread",
    "frame timing accumulators": r"static\\s+_Alignas\\(64\\)\\s+uint64_t\\s+frame_work,\\s*frame_cpu",
    "published frame timings": r"static\\s+_Alignas\\(64\\)\\s+uint64_t\\s+last_frame_work,\\s*last_frame_cpu",
}
failed = []
for name, pattern in checks.items():
    ok = re.search(pattern, source) is not None
    print(("PASS" if ok else "FAIL") + ": " + name)
    if not ok:
        failed.append(name)
if failed:
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} cache-line layout checks passed")
