#!/usr/bin/env python3
"""Guard Adreno 8xx-only automatic Vulkan paths from leaking onto Adreno 710."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
device = (root / "runtime/nvn/vulkan/device.c").read_text(encoding="utf-8")
exec_c = (root / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")

def body(source: str, signature: str) -> str:
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for i in range(opening, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return source[opening + 1:i]
    raise AssertionError(f"unterminated function: {signature}")

adreno8 = body(device, "bool vk_adreno_8xx(const char *name) {")
turnip_path = body(device, "bool vk_turnip_path_on(int setting) {")
heap = body(device, "bool vk_turnip_heap_on(int setting) {")
checks = {
    "8xx detection is restricted to 800-899":
        "n >= 800 && n < 900" in adreno8,
    "automatic Turnip paths require an 8xx GPU":
        "setting < 0 ? vk_adreno_8xx(g_vk.props.deviceName) : setting != 0" in turnip_path,
    "explicit user override remains possible":
        "setting != 0" in turnip_path,
    "automatic heap path does not treat 7xx as 8xx":
        "setting >= 0 || vk_adreno_8xx(g_vk.props.deviceName)" in heap,
    "7xx heap path retains low-memory guard":
        "if (vk_turnip_heap_ram_off()) return false;" in heap,
    "in-place feedback path goes through the 8xx-gated helper":
        "vk_driver_is_turnip() && vk_turnip_path_on(ir_set)" in exec_c,
    "Turnip LRZ automatic policy checks 8xx model":
        "if (lrz < 0) lrz = !model[0] || vk_adreno_8xx(model);" in device,
    "Adreno 840+ shader workaround is restricted to 840-899 and respects user override":
        "if (n >= 840 && n < 900 && !getenv(\"IR3_SHADER_DEBUG\"))" in device,
}
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
if not all(checks.values()):
    raise SystemExit(1)
print(f"{len(checks)}/{len(checks)} Adreno compatibility guards passed")
