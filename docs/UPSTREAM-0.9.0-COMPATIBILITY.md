# Upstream 0.9.0 compatibility audit

Audited against `mamcjr/BOTWRecompAndroid` after upstream PR #821 merged as 0.9.0-beta on 2026-12-22.

## Compatible 0.9.0 work already present on this branch

The following non-NPU changes are already represented in this branch; they should not be copied a second time:

- PR #816: touch-control options (shield/run toggles, auto-run, persistent D-pad, cutscene hiding, riding layout), grass toggle, 1440p/810p/630p output choices, bicubic upscalers, dynamic-resolution floor, and battery power overlay.
- PR #817: Turnip large feedback-image copies disabled by default.
- PR #818: global-memory arena write-back/synchronization race fixes.
- PR #819: waited-on driver shader/pipeline builds moved off the render thread where required, with a wait ceiling and prewarm exclusion for stuck shaders.
- The branch also has the Arabic launcher translations for the new 0.9.0 touch, grass, dynamic-resolution, power-overlay, and upscaler descriptions.

## Deliberately not ported from PR #821

- **S2NSR**: requires Qualcomm QNN and a supported Snapdragon NPU (Snapdragon 8 Gen 2 / 8 Gen 3 / 8 Elite / 8 Elite Gen 5). The target Snapdragon 6 Gen 1 / Adreno 710 is not in that supported list. Enabling or advertising it on this target would be misleading.
- **S2NFG**: experimental frame generation adds a new Vulkan compute/capture/presentation path and extra GPU work. It is not a performance fix and has not been validated on Adreno 710 or the Samsung A20. It remains excluded until it can be integrated and tested independently without destabilizing the renderer.

The app identity is now aligned with upstream 0.9.0-beta (versionCode 69). This is a release-version alignment, not a claim of full feature parity: S2NFG/S2NSR remain excluded on Adreno 710 because the required NPU support is unavailable and frame generation has not been validated on this GPU.

## Remaining crash investigation

The reported exit after about one minute is not proven fixed. The previous log showed a SIGSEGV around Vulkan shader compilation and rising GPU memory, but the available evidence does not identify a single root cause. The Adreno placed-heap safety override and its diagnostic are retained. A fresh log from a run using this branch is still needed to distinguish a driver/compiler fault from a memory-pressure or other native crash.

## Follow-up audit: upstream PR #741

The follow-up review found that PR #741 is still an open, broad Vulkan correctness change rather than a small performance patch. Its realized attachment-view-format fix is now ported: `vk_view_format()` shares the same format-resolution path as `vk_view()`, and render-pass compatibility uses that realized format. A regression assertion covers the declaration, implementation, and call site.

The integer sampler portion of PR #741 is now ported: `ShaderKey` carries unsigned/signed texture-slot masks, GLSL emits `usampler` / `isampler` declarations and converts integer texel bits back to guest register representation, graphics and compute pipelines derive the masks from the realized Vulkan view format, and the shader metadata cache is versioned to 4 for the 96-byte key. Coverage is in `tools/test_tex_int.c`, `tools/test_integer_sampler_wiring.py`, `tools/test_shader_meta_cache.c` (now explicitly checks that signed/unsigned masks produce distinct vertex and fragment metadata keys), and the updated `tools/test_soft_linear.py` layout assertions. CI compiles and runs both the native translator regression and the metadata-key regression; the latter checks signed/unsigned mask separation for both vertex and fragment keys. The BC buffer-upload path is now ported for Android CPU-decoded BC textures: guest block rows are staged safely, decoded into the backend image representation (including ASTC-transcoded BC1/BC3/BC5), and the incompatible reverse readback is guarded instead of interpreting decoded texels as guest BC blocks. `tools/test_bc_upload_wiring.py` guards the integration and size checks; this remains a host-side wiring check, not a device-level BC image test. Vulkan texture copies now handle bounded 3D depth slices and array layers for resolve, direct copy, and blit paths; the existing `copy_layout.h` slice helpers are used by the executor, and `tools/test_copy_layout.c` plus `tools/test_vk_copy_slices_wiring.py` cover helper behavior and integration. The indirect compute dispatch path is now ported as well: it uses the imported guest heap for GPU-side group-count reads when available, falls back to a checked CPU read when the heap is not GPU-imported or Android copy mode is active, writes the counts into the driver constant buffer, and disables dispatch chaining around indirect work. `tools/test_indirect_dispatch_wiring.py` checks the command registration, bounds checks, buffer usage, constant-buffer copy, and dispatch call. These static checks do not replace an Android Vulkan runtime test. No indirect dispatch performance claim is made. The Vulkan readback row/slice packing and guest-stride bounds checks are already ported and covered by `tools/test_copy_layout.c`, and the realized attachment-view-format fix is also present.

## CB3 reach regression coverage

The optional PR #757-derived CB3 reach analysis remains disabled by default (`LARECOMP_CB_REACH=1` is an explicit opt-in). Unlike the first static-only integration check, the branch CI now compiles `runtime/nvn/maxwell/translate.c` with `tools/test_cb_reach.c` and runs the synthetic regression cases. This validates the translator's bounded/unbounded decisions on the host; it does not establish performance or stability on Adreno 710, and the option stays off until device validation. The PR's own verification was performed on different hardware and does not establish safety on Adreno 710 or the Galaxy A20.


## Follow-up performance audit: upstream PR #801

The bounded NVN command-snapshot scratch buffer from PR #801 is now ported as an opt-in path. It is controlled by `LARECOMP_COPY_SCRATCH=1`, retains at most 4 MiB, and falls back to the existing allocation path when disabled, busy, unavailable, or too small. The scratch slot is exclusive and non-blocking for nested/concurrent recordings, and its allocation is released on guest reset.

The upstream measurements showed lower game-thread CPU time on an Xclipse 960 device, but also a small increase in resident memory and a 1% low regression at the higher tested resolution. That evidence does not establish a benefit on Adreno 710 or the Galaxy A20. The option is therefore OFF by default and is not enabled by the device profile. The regression harness now compiles and runs on the host in CI with the option both off and on; this checks source recycling, nested recording, reuse, overflow fallback, and reset behavior, but is not a substitute for Android gameplay testing.


## Final 0.9.0 release audit (upstream main, 2026-12-22)

The upstream 0.9.0-beta release commit is `12d51c6a89e06eceff47f15b6e46818f798452e8` (PR #821). The 17 upstream commits since the common base were reviewed against this branch. The merged changes from PRs #740, #816, #817, #818, and #819 are represented here, alongside the local Adreno 710 safety work. The remaining 0.9.0-specific additions are the S2NSR NPU path and S2NFG Vulkan frame-generation path described above.

The app now uses versionCode 69 / versionName 0.9.0-beta to match the upstream release identity. The prior versionCode 68 / versionName 0.8.2-beta is historical; excluded S2NSR/S2NFG paths are not advertised, and matching the version string does not imply those features are present. A version bump alone would falsely imply feature parity.

## Other upstream work still under review

- PR #743 (kernel fastpaths, command-buffer bulk copy, async padding, and thread names) remains open upstream. Thread names, targeted synchronization wakeups, async cache-line padding, and a bounded command-buffer bulk-copy path are present locally; the broader kernel/core scheduling fastpaths are not claimed as ported.
- PR #801 (bounded command-snapshot scratch reuse) remains open upstream. The branch has a bounded scratch reuse path and host regression coverage; it is not enabled by default.
- PR #715 (portrait playback) remains open upstream and is not part of the merged 0.9.0 release. It is not included in this branch's release scope.
- PR #751 (Xclipse 960 feedback-copy behavior) and PR #757 (Maxwell CB3 reach) remain hardware-specific/open upstream work. CB3 reach remains opt-in and is not enabled for Adreno 710.

No Android Vulkan runtime validation is implied by these host-side checks. The reported Adreno 710 crash and actual FPS still require a current device log and gameplay measurements.
