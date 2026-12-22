#!/usr/bin/env python3
"""Guard 3D/array slice handling in Vulkan texture copies."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
exec_c = (root / "runtime/nvn/vulkan/exec.c").read_text()
layout = (root / "runtime/nvn/vulkan/copy_layout.h").read_text()
test = (root / "tools/test_copy_layout.c").read_text()

assert "copy_slice_count(sr[2], snz" in exec_c
assert "copy_slice_count(dr[2], dnz" in exec_c
assert "CopySlice a = copy_slice(s3, sly, sr[2], i)" in exec_c
assert "CopySlice a = copy_slice(s3, sly, sr[2], i), b = copy_slice(d3, dly, dr[2], i)" in exec_c
assert "a.z + 1" in exec_c and "b.z + 1" in exec_c
assert "&& !sr[2] && !dr[2] && nz == 1" in exec_c
assert "static inline uint32_t copy_slice_count" in layout
assert "static inline CopySlice copy_slice" in layout
assert "copy_slice_count(7, 3, 8) != 1" in test and "CopySlice array = copy_slice(0, 4, 2, 1)" in test
print("PASS: Vulkan texture copy uses bounded 3D slices and array layers")
