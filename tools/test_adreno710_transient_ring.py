#!/usr/bin/env python3
"""Guard the compact transient Vulkan ring policy for 8-GB Adreno 7xx Android devices."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
checks = {
    "compact policy is Android-only": "#ifdef __ANDROID__\n// Keep transient upload-buffer residency modest" in source,
    "policy identifies Adreno 7xx": "vk_adreno_7xx(g_vk.props.deviceName)" in source,
    "policy is limited to devices with at most 8 GB physical RAM":
        "total_mb > 0 && total_mb <= 8L * 1024" in source,
    "compact ring chunks are 32 MiB":
        "#define CHUNK_SIZE (vk_low_ram() ? 16ull << 20 : (adreno_7xx_compact_memory() ? 32ull << 20 : 64ull << 20))" in source,
    "compact policy keeps at most two reusable chunks":
        "#define RING_KEEP ((vk_low_ram() || adreno_7xx_compact_memory()) ? 2 : 4)" in source,
    "size-aware trimming is enabled for compact Adreno devices":
        "transient_size_aware = vk_low_ram() || adreno_7xx_compact_memory() || mali_trim;" in source,
    "retirement waits for GPU completion before freeing chunks":
        "if (c->seq > done) continue;" in source,
    "retirement keeps two regular chunks and ages idle chunks":
        "g_exec_s - c->used_s < 10 || (usual_size && regular <= 2)" in source,
    "allocation reuses the smallest suitable completed chunk":
        "if (pick < 0 || chunks[i].size < chunks[pick].size) pick = i;" in source,
    "Adreno trimming is not tied to the Mali-only switch":
        "if (mali_transient_trim)" not in source,
}
failed = []
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
    if not ok:
        failed.append(name)
if failed:
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} transient-ring checks passed")
