#!/usr/bin/env python3
"""Guard BC buffer upload/readback handling for CPU-decoded Vulkan images."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
textures = (root / "runtime/nvn/vulkan/textures.c").read_text()
vk = (root / "runtime/nvn/vulkan/vk.h").read_text()
exec_c = (root / "runtime/nvn/vulkan/exec.c").read_text()

assert "VkSpan vk_bc_decode_copy(" in textures
assert "bc_target_ex(b->bc_vf" in textures
assert "bc_decode(b->bc_vf" in textures
assert "bc5_unorm_to_astc_la" in textures and "bc3_to_astc" in textures and "bc1_to_astc" in textures
assert "slice_in * nz > SIZE_MAX" in textures
assert "vk_bc_decode_copy(" in vk
upload = exec_c[exec_c.index("copy_buffer_to_texture(uint64_t src"):exec_c.index("static void copy_texture_to_buffer", exec_c.index("copy_buffer_to_texture(uint64_t src"))]
assert "if (b->bc_vf)" in upload and "vk_bc_decode_copy(" in upload
readback = exec_c[exec_c.index("copy_texture_to_buffer(const TexRefRec"):exec_c.index("static void copy_texture(", exec_c.index("copy_texture_to_buffer(const TexRefRec"))]
assert "if (b->bc_vf || b->astc_bw)" in readback
assert 'f%#x)\\\\n",' not in readback
print("PASS: BC uploads decode into backend layout; compressed readback is guarded")
