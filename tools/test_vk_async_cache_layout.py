#!/usr/bin/env python3
"""Guard the Vulkan async queue's cache-line separation against accidental regressions."""
from pathlib import Path
import re
import sys

source = Path("runtime/nvn/vulkan/async.c").read_text(encoding="utf-8")
checks = {
    "queue storage": r"static\s+_Alignas\(64\)\s+Req\s+q\[QN\]",
    "consumer cursors": r"static\s+_Alignas\(64\)\s+uint64_t\s+q_head,\s*q_done",
    "producer cursor": r"static\s+_Alignas\(64\)\s+uint64_t\s+q_tail",
    "present counter": r"static\s+_Alignas\(64\)\s+int\s+q_presents",
    "queue mutex": r"static\s+_Alignas\(64\)\s+pthread_mutex_t\s+q_lock",
    "producer mutex": r"static\s+_Alignas\(64\)\s+pthread_mutex_t\s+p_lock",
    "render thread handle": r"_Alignas\(64\)\s+pthread_t\s+g_vk_render_thread",
    "frame timing accumulators": r"static\s+_Alignas\(64\)\s+uint64_t\s+frame_work,\s*frame_cpu",
    "published frame timings": r"static\s+_Alignas\(64\)\s+uint64_t\s+last_frame_work,\s*last_frame_cpu",
}
failed = []
for name, pattern in checks.items():
    if not re.search(pattern, source):
        failed.append(name)
        print(f"FAIL: {name} is not cache-line aligned as expected")
    else:
        print(f"ok: {name}")
if failed:
    print(f"test_vk_async_cache_layout: {len(failed)} failure(s)")
    sys.exit(1)
print("test_vk_async_cache_layout: all checks passed")
