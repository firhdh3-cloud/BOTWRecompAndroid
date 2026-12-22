#!/usr/bin/env python3
"""Guard render-pass attachment format selection against view/image mismatches."""
from pathlib import Path

exec_c = Path("runtime/nvn/vulkan/exec.c").read_text()
textures_c = Path("runtime/nvn/vulkan/textures.c").read_text()
vk_h = Path("runtime/nvn/vulkan/vk.h").read_text()

assert "vk_view_format(t, b, st.rt.has_cview[i] ? &st.rt.cview[i] : NULL)" in exec_c, (
    "begin_pass must use the realized vk_view format, not the requested guest format"
)
assert "VkFormat vk_view_format(const NvnTexture *t, const TexBackend *b, const NvnTextureView *v)" in textures_c
assert "return view_format(b->format, bc_vf, bc_am, b->aspect, b->fixed_fmt, b->view_alt, t, v, v != NULL, false);" in textures_c
assert "VkFormat vk_view_format(const NvnTexture *t, const TexBackend *b, const NvnTextureView *v);" in vk_h
print("PASS: render-pass format follows the realized Vulkan image view")
