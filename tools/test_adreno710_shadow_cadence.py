#!/usr/bin/env python3
"""Guard the opt-in two-frame BOTW sun-cascade update policy."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
start = source.index('const char *e = getenv("LARECOMP_SHADOW_INTERVAL");')
end = source.index("        {   // LARECOMP_SKIPVS", start)
body = source[start:end]
checks = {
    "default cadence remains one frame":
        'interval = e && !strcmp(e, "2") ? 2 : 1;' in body,
    "only explicit interval two enables deferral":
        'getenv("LARECOMP_SHADOW_INTERVAL")' in body and '!strcmp(e, "2")' in body,
    "only the known 896x896 three-layer sun cascades qualify":
        "depth->width == 896 && depth->height == 896 && depth->layout.layers == 3" in body,
    "only depth-only targets outside the scene qualify":
        "st.rt.ncolor == 0 && st.rt.depth && vk_texture_scale_group(st.rt.depth) != RS_SCENE" in body,
    "odd presented frames defer the shadow pass":
        "interval == 2 && sun_cascades && (renderer_present_count() & 1u)" in body,
    "existing shadows-off setting is preserved":
        "!(env >= 0 ? env : g_settings.shadows)" in body,
    "other shadow targets are not throttled":
        "sun_cascades && (renderer_present_count() & 1u)" in body,
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if not all(checks.values()):
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} shadow cadence policy checks passed")
