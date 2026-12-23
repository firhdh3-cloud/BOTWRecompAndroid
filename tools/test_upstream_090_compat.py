#!/usr/bin/env python3
"""Regression checks for the compatible upstream 0.9.0 feature set."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]

# Keep the Android app/launcher release identity aligned with upstream v0.9.0-beta.
app_gradle = (root / "android/botwrecompandroid/app/build.gradle.kts").read_text(encoding="utf-8")
assert "versionCode = 69" in app_gradle, "Android versionCode must match upstream 0.9.0-beta"
assert 'versionName = "0.9.0-beta"' in app_gradle, "Android versionName must match upstream 0.9.0-beta"
settings_h = (root / "runtime/settings.h").read_text(encoding="utf-8")
settings_c = (root / "runtime/settings.c").read_text(encoding="utf-8")
menu = (root / "runtime/ui/menu.mm").read_text(encoding="utf-8")
controls_ui = (root / "runtime/ui/controls_ui.mm").read_text(encoding="utf-8")
touch = (root / "runtime/ui/touch_controls.mm").read_text(encoding="utf-8")
scale = (root / "runtime/nvn/output_scale.c").read_text(encoding="utf-8")
vk = (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
arabic = (root / "runtime/ui/i18n_ar.inc").read_text(encoding="utf-8")

# PR #816: settings and UI.
for token in ("touch_lock_toggle", "touch_run_toggle", "touch_auto_run",
              "touch_dpad", "touch_hide_events", "touch_ride",
              "UPSCALE_BICUBIC", "UPSCALE_BICUBIC_SHARP", "OVERLAY_POWER",
              "bool grass", "dyn_min"):
    assert token in settings_h, f"Missing 0.9.0 setting: {token}"
for token in ("1440", "810", "630"):
    assert token in settings_h, f"Output resolution option is missing: {token}"
for token in ("bicubic", "bicubic_sharp", "touch_lock_toggle", "touch_run_toggle",
              "touch_auto_run", "touch_dpad", "touch_hide_events", "touch_ride",
              "dynamic_min", "grass"):
    assert token in settings_c, f"Setting is not persisted: {token}"
# Resolution choices are represented by the numeric output field, not by
# hard-coded textual labels in the settings parser/writer.
assert 'else if (!strcmp(key, "output"))' in settings_c
assert 'fprintf(f, "output = %d\\n", g_settings.out_lines)' in settings_c
for token in ("Grass", "Bicubic", "1440p", "810p", "630p",
              "Lowest dynamic resolution", "Power draw"):
    assert token in menu, f"Missing 0.9.0 menu option: {token}"
assert '"Riding layout"' in controls_ui, "Missing 0.9.0 riding layout control"
for token in ("touch_lock_toggle", "touch_run_toggle", "touch_auto_run",
              "touch_dpad", "touch_hide_events", "touch_ride"):
    assert token in touch, f"Missing touch implementation: {token}"
assert "vk_scene_frame() + 4 < renderer_present_count()" in scale
assert "fmax(floor_" in scale

# PR #740: placed-heap GMap windows must include high guest-memory ranges and
# compute-stage uniform-buffer pointers (rain / nn::vfx on heaps larger than 2 GB).
assert '#include "gfast_win.h"' in vk
assert "gwin_collect_bank(st.sbuf[5], 16, 0, wr, &wn);" in vk
assert "gwin_collect_bank(st.ubuf[5], 18, 0, wr, &wn);" in vk
assert "gfast_win_build(wr, wm, gmem_size" in vk
assert "gfast_win_build(r, m, gmem_size" in vk
gfast_header = (root / "runtime/nvn/vulkan/gfast_win.h").read_text(encoding="utf-8")
assert "ranges[i].hi > full_reach" in gfast_header
assert "if (!complete || k == 0)" in gfast_header

# PR #741: render-pass compatibility must use the exact realized attachment-view format,
# including fixed-format fallbacks and Android BC/ASTC-decoded views.
textures = (root / "runtime/nvn/vulkan/textures.c").read_text(encoding="utf-8")
vk_header = (root / "runtime/nvn/vulkan/vk.h").read_text(encoding="utf-8")
assert "VkFormat vk_view_format(const NvnTexture *t, const TexBackend *b, const NvnTextureView *v)" in textures
assert "return view_format(b->format, bc_vf, bc_am, b->aspect, b->fixed_fmt, b->view_alt, t, v, v != NULL, false);" in textures
assert "VkFormat vk_view_format(const NvnTexture *t, const TexBackend *b, const NvnTextureView *v);" in vk_header
assert "vf = vk_view_format(t, b, st.rt.has_cview[i] ? &st.rt.cview[i] : NULL);" in vk

# PR #741: readbacks must pack Vulkan staging rows, then scatter only requested
# bytes into guest row/image strides without overwriting padding.
copy_layout = (root / "runtime/nvn/vulkan/copy_layout.h").read_text(encoding="utf-8")
copy_test = (root / "tools/test_copy_layout.c").read_text(encoding="utf-8")
assert '#include "copy_layout.h"' in vk
assert "ReadbackLayout rl = readback_layout(packed_row, hb, nz);" in vk
assert "readback_to_guest((uint8_t *)(uintptr_t)dst, out.ptr, rl" in vk
assert "uint64_t)z * rl.slice" in vk and "uint64_t)y * rl.row" in vk
assert "typedef struct { uint64_t row, slice, size; } ReadbackLayout;" in copy_layout
assert "guest_row" in copy_layout and "guest_slice" in copy_layout
assert "guest strides, padding, overflow, and copy slices passed" in copy_test
assert "row_bytes > UINT64_MAX / rows" in copy_layout
assert "slice > UINT64_MAX / slices" in copy_layout
assert "!readback_size || !readback_guest_span(guest_row_bytes, hb, nz, row, img, &guest_span)" in vk
assert "guest_span > UINTPTR_MAX" in vk
assert "invalid or overflowing guest layout" in vk
assert "readback_guest_span" in copy_layout
assert "return 0;" in copy_layout
assert "overflow, and copy slices passed" in copy_test
assert "copy_slice_count" in copy_layout and "copy_slice(" in copy_layout
assert "if (depth < 0 || z0 < 0" in copy_layout
assert "#define DL_N 4096" in vk
assert "#define DL_DUMP 400" in vk
assert "GPU operations from submission" in vk
assert r"oldest first):\\n" not in vk
assert r'LOG("[vk]   %llu %s\\n"' not in vk
assert r'level %d region %d %d %d %d %d %d\\n"' not in vk
readback_fn = vk[vk.index("static void copy_texture_to_buffer"): ]
assert readback_fn.index("invalid or overflowing guest layout") < readback_fn.index("VkCommandBuffer cb = vk_cmd();")
assert "vmaDestroyImage(g_vk.vma, srcimg, small_mem)" not in readback_fn[:readback_fn.index("VkSpan out = vk_readback(readback_size);")]


# PR #817: Turnip feedback copies remain opt-in.
assert "snap_large = e && atoi(e) != 0;" in vk, "Turnip feedback copies must stay opt-in"

# PR #818: guard every global-arena write-back against CPU/GPU races and slot reuse.
for token in (
    "_Alignas(8) uint8_t now[256]",
    "VkSpan sp = vk_transient(b - s0, 256)",
    "pthread_mutex_lock(&gc_lock);",
    "!ga_res[i].stored",
    "if (at != ~0ull && ga_nres <= slot) ga_nres = slot + 1;",
    "memcpy(ga_ptr + n->off, shadow, len);",
    "gc_back[q].shadow = shadow + at_n + d;",
    "if (r[i].store) gres_get(r[i].lo, r[i].hi, true)",
):
    assert token in vk, f"Missing global-memory race guard: {token}"

# PR #819 plus Adreno-specific guard: never wait for a cold Adreno 7xx compile
# inside the render thread; cap the first-use wait and use helper builds.
assert "build_wait_max_ns" in vk and "inline_builds_ok" in vk
assert "vk_adreno_7xx(g_vk.props.deviceName) ? 500 : 10000" in vk
warm_policy = (root / "runtime/nvn/vulkan/warm_cache_fastpath.h").read_text(encoding="utf-8")
assert "vk_inline_builds_on_render_thread" in vk
assert "return !has_wait_ceiling || (!adreno_7xx && (!arm_vendor || panvk));" in warm_policy
assert "stuck_shader(pr->code[1])" in (root / "runtime/nvn/vulkan/pipeline_prewarm.inc").read_text(encoding="utf-8")

# Arabic launcher strings must exist for the 0.9.0 UI features.
for token in ('"Grass"', '"Bicubic, sharpened"',
              '"Lowest dynamic resolution"', '"Power draw"',
              '"Tap to keep the shield up"', '"Tap to keep sprinting"',
              '"Always show the D-pad"', '"Hide in cutscenes"', '"Riding layout"'):
    assert token in arabic, f"Missing Arabic translation entry: {token}"

print("Compatible upstream 0.9.0 features are present and persisted; Arabic UI strings are present.")

# PR #757: conservative, opt-in indexed vertex CB3 reach analysis.
cb_reach = (root / "runtime/nvn/maxwell/cbuf_reach.inc").read_text(encoding="utf-8")
cb_test = (root / "tools/test_cb_reach.c").read_text(encoding="utf-8")
shader_h = (root / "runtime/nvn/maxwell/shader.h").read_text(encoding="utf-8")
meta_h = (root / "runtime/nvn/vulkan/shader_meta_cache.h").read_text(encoding="utf-8")
translate_c = (root / "runtime/nvn/maxwell/translate.c").read_text(encoding="utf-8")
assert 'trans_cb_reach = reach && !strcmp(reach, "1");' in vk
assert "MW_TF_CB_REACH         = 1u << 25" in meta_h
assert "maxwell_cb_reach = (vs_tf & MW_TF_CB_REACH) != 0;" in vk
assert "if (!ok || (whole & (1u << 3)) || !reach[3]) return;" in cb_reach
assert "end <= 8192 && stage == STAGE_VERTEX && maxwell_cb_reach" in translate_c
assert "extern bool maxwell_cb_reach;" in shader_h
for token in ("known bound plus an unknown index", "65536", "0xe24000000100000f", "check(false"):
    assert token in cb_test
assert "bit <= 25" in (root / "tools/test_shader_meta_cache.c").read_text(encoding="utf-8")
