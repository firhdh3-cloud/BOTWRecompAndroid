#!/usr/bin/env python3
"""Source-level regression checks for bounded Vulkan async submission."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
async_c = (root / "runtime/nvn/vulkan/async.c").read_text()
framepace = (root / "runtime/hle/framepace.c").read_text()

# The async lead is deliberately small: one present by default, with a hard 1..3 bound.
assert 'env_int_bounded("LARECOMP_VK_ASYNC_AHEAD", 1, 1, 3, &ahead)' in async_c
assert "q_presents >= ahead" in async_c
assert "while (q_tail - q_head >= QN || (type == REQ_PRESENT && q_presents >= ahead))" in async_c

# A producer blocked by backpressure must release the mutex while sleeping and
# mark the wait as blocking so Android scheduling can run other game threads.
push = async_c[async_c.index("static uint64_t push("):]
assert "pthread_mutex_unlock(&q_lock);" in push
assert "kernel_blocking_begin();" in push
assert "pthread_cond_wait(&q_less, &q_lock);" in push
assert "kernel_blocking_end();" in push

# The render consumer decrements present backlog and wakes blocked producers.
assert "q_presents--;" in async_c
assert "pthread_cond_broadcast(&q_less);" in async_c

# Render-thread startup failure must not publish a non-existent consumer.
assert "if (create_rc != 0)" in async_c
assert "atomic_store_explicit(&g_vk_render_started, true" in async_c

# Reusable command-list buffers must remain bounded so a large scene/load
# cannot permanently retain an unbounded amount of native memory.
assert "#define SNAP_KEEP_MAX (8u << 20)" in async_c
assert "static uint8_t *snap_pool[4];" in async_c
assert "snap_npool < (int)(sizeof snap_pool / sizeof *snap_pool)" in async_c
assert "snap_hint = need >= SNAP_KEEP_MAX - SNAP_KEEP_MAX / 4 ? SNAP_KEEP_MAX : need + need / 4;" in async_c
assert "if (want > SIZE_MAX - SNAP_HDR)" in async_c
assert "if (!h) FATAL(\"[vk] out of memory for a command list copy\\n\");" in async_c

print("Vulkan async queue backpressure checks passed")
