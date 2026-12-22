#!/usr/bin/env python3
"""Guard indirect compute dispatch buffer, bounds, and driver-constant wiring."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
exec_c = (root / "runtime/nvn/vulkan/exec.c").read_text()
nvn_h = (root / "runtime/nvn/nvn.h").read_text()
cmdbuf = (root / "runtime/nvn/cmdbuf.c").read_text()

assert "CMD_DISPATCH_INDIRECT" in nvn_h
assert "PLAIN(nvnCommandBufferDispatchComputeIndirect, CMD_DISPATCH_INDIRECT)" in cmdbuf
assert "VK_BUFFER_USAGE_INDIRECT_BUFFER_BIT" in exec_c
assert "indirect - HEAP_BASE <= gmem_size" in exec_c
assert "heap_size - (indirect - HEAP_BASE) < 12" in exec_c
assert "memcpy(groups, (const void *)(uintptr_t)indirect, sizeof groups)" in exec_c
assert "cs_drv_out = indirect ? &drv : NULL" in exec_c
assert "VkBufferCopy bc = {indirect - HEAP_BASE, drv.offset + 0x200, 12}" in exec_c
assert "vkCmdDispatchIndirect(cb, gmem_buf, indirect - HEAP_BASE)" in exec_c
assert "case CMD_DISPATCH_INDIRECT: dispatch_compute(0, 0, 0, r->x[0]);" in exec_c
assert "bool chained = !indirect && dchain" in exec_c
assert "dchain = !indirect && !gfast_n" in exec_c
print("PASS: indirect compute dispatch has checked CPU fallback and imported-heap GPU path")
