#!/usr/bin/env python3
"""Regression guard for the Adreno 710 throughput A/B profile."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
profile = (root / "tools/adreno710-900p-30fps-throughput-profile.ini").read_text(encoding="utf-8")
sync = (root / "runtime/nvn/objects.c").read_text(encoding="utf-8")
checks = {
    "profile targets 30 FPS and 900-line output": "frame_rate = 30" in profile and "output = 900" in profile,
    "profile keeps dynamic scene resolution": "resolution = dynamic" in profile,
    "profile keeps thermal protection enabled": "thermal_cap = 1" in profile,
    "profile enables only the one-frame sync-lag mode": "sync_lag = 1" in profile and "sync_lag = 2" not in profile and "sync_lag = 3" not in profile,
    "runtime limits lag to the newest frame's previous fence": "uint64_t target = newest_prev < seq ? newest_prev : seq;" in sync,
    "runtime waits for async translation before applying sync lag": "vk_async_wait_id(sync_of(A(0))->lseq);" in sync,
    "runtime includes a settling period before enabling lag": "LAG_SETTLE" in sync and "nvn_sync_lag_settle_frames" in sync,
}
failed = []
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
    if not ok:
        failed.append(name)
print(f"{len(checks) - len(failed)}/{len(checks)} throughput-profile checks passed")
raise SystemExit(bool(failed))
