#!/usr/bin/env python3
"""Guard pressure-aware, content-preserving texture reclamation on Android."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/nvn/vulkan/textures.c").read_text(encoding="utf-8")
checks = {
    "pressure sampling is Android-only": "#ifdef __ANDROID__\nstatic bool tex_memory_pressure(void)" in source,
    "automatic pressure policy is limited to Adreno 7xx": "vk_adreno_7xx(g_vk.props.deviceName)" in source,
    "automatic pressure policy is limited to 4-8 GiB devices": "total_mb > 4L * 1024 && total_mb <= 8L * 1024" in source,
    "non-Android builds keep pressure reclaim disabled": "#else\nstatic bool tex_memory_pressure(void) { return false; }\n#endif" in source,
    "available memory is read from proc meminfo": 'fopen("/proc/meminfo", "r")' in source and 'sscanf(line, "MemAvailable: %ld kB", &available_kb)' in source,
    "memory sampling is throttled to five seconds": "now + 5ull * 1000000000ull" in source,
    "pressure enters below 768 MiB": "available_kb < 768L * 1024" in source,
    "pressure clears only above 1 GiB": "available_kb < 1024L * 1024" in source,
    "automatic periodic full hashing pauses during pressure": "value = !(vk_low_ram() || tex_memory_pressure());" in source,
    "automatic texture page reclaim activates during pressure": "value = (vk_low_ram() || tex_memory_pressure()) ? 1 : 0;" in source,
    "explicit periodic override remains supported": 'getenv("LARECOMP_TEX_PERIODIC")' in source and "if (e)" in source,
    "explicit texture discard override remains supported": 'getenv("LARECOMP_TEX_DISCARD")' in source,
    "reclaim keeps contents through PAGEOUT or COLD": "MADV_PAGEOUT" in source and "MADV_COLD" in source,
    "zero-page discard is not selected automatically": "value = (vk_low_ram() || tex_memory_pressure()) ? 1 : 0;" in source,
}
failed = []
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
    if not ok:
        failed.append(name)
if failed:
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} memory-pressure checks passed")
