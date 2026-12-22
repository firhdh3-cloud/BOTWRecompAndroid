#!/usr/bin/env python3
"""Static integration guard for integer texture sampler specialization."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
shader = (root / "runtime/nvn/maxwell/shader.h").read_text()
translate = (root / "runtime/nvn/maxwell/translate.c").read_text()
meta = (root / "runtime/nvn/vulkan/shader_meta_cache.h").read_text()
exec_c = (root / "runtime/nvn/vulkan/exec.c").read_text()

assert "uint32_t tex_uint, tex_sint;" in shader
assert "uniform %s%s t%d;" in translate
assert "BitsToFloat(%s)" in translate and "*kind == 'u' ? \"uint\" : \"int\"" in translate
assert "MW_META_VERSION 4u" in meta and "sizeof(ShaderKey) == 96" in meta
assert "tex_int_kinds(0, pr->vi" in exec_c and "tex_int_kinds(1, pr->fi" in exec_c
assert "tex_int_kinds(5, cp->si" in exec_c
assert "hash_words(h ^ 0x17, &fkey->tex_uint, 8)" in exec_c
assert "hash_words(key ^ 0x17, &slk->tex_uint, 8)" in exec_c
print("PASS: integer sampler shader keys, translation, cache, and graphics/compute wiring")
