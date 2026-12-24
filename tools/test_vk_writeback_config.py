#!/usr/bin/env python3
"""Source and arithmetic guards for bounded Vulkan write-back slot sizing."""
from pathlib import Path

s = (Path(__file__).resolve().parents[1] / "runtime/nvn/vulkan/exec.c").read_text(encoding="utf-8")
start = s.index("static pthread_once_t wb_max_once")
end = s.index("#define WB_MAX wb_max()", start)
body = s[start:end]
checks = {
    "write-back configuration is initialized with pthread_once": "pthread_once(&wb_max_once, wb_max_init)" in body,
    "default slot size remains 4096 bytes": "static uint64_t wb_max_value = 4096;" in body,
    "small write-back ring can hold eight frames of common targets": "#define WB_SMALL_MAX 256" in s and "static int wb_small_count(void)" in s,
    "large custom slots reduce the small-ring count": "WB_MAX > 512u * 1024u ? WB_SMALL_MAX / 2 : WB_SMALL_MAX" in s,
    "buffer allocation uses the effective small-ring count": "(VkDeviceSize)WB_MAX * wb_small_count()" in s,
    "large-ring base and offset use the same effective count": "base = small ? 0 : small_count" in s and "(uint64_t)WB_MAX * small_count" in s,
    "pool ceiling is documented": "160 MiB" in s,
    "full-slot diagnostic identifies the exhausted pool": 'write-back %s slots full' in s and 'small ? "small" : "large"' in s,
    "environment parsing checks ERANGE": "errno != ERANGE" in body,
    "environment parsing rejects empty and trailing junk": "end != e && end && !*end" in body,
    "environment parsing accepts trailing whitespace": "isspace((unsigned char)*end)" in body,
    "zero-sized slots are rejected": "value >= 1" in body,
    "write-back slot size is bounded to one MiB": "value <= 1024u * 1024u" in body,
    "invalid values retain the safe default": "using 4096\\n" in body and "wb_max_value = (uint64_t)value" in body,
    "pool sizing continues to use the guarded accessor": "#define WB_MAX wb_max()" in s,
    "the old racy lazy static parser is gone": 'if (!m) { const char *e = getenv("LARECOMP_WRITEBACK_MAX")' not in s,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)

# Mirror the two legal pool configurations at the boundaries of the count switch.
for max_slot in (4096, 512 * 1024, 512 * 1024 + 1, 1024 * 1024):
    small_count = 128 if max_slot > 512 * 1024 else 256
    large_slot = max(max_slot, 1024 * 1024)
    allocated = max_slot * small_count + large_slot * 32
    if allocated > 160 * 1024 * 1024:
        failed.append(f"pool exceeds 160 MiB at WB_MAX={max_slot}")
        print(f"FAIL: {failed[-1]}")
    else:
        print(f"PASS: pool uses {allocated / 1048576:.1f} MiB at WB_MAX={max_slot}")

print(f"{len(checks) + 4 - len(failed)}/{len(checks) + 4} source and pool-budget checks passed")
raise SystemExit(bool(failed))
