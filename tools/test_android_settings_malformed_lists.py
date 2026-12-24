#!/usr/bin/env python3
"""Regression checks for malformed persisted Android settings."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "runtime/settings.c").read_text(encoding="utf-8")
helper_start = source.index("static bool settings_parse_float_list(")
helper_end = source.index("\n}\n", helper_start) + 3
helper = source[helper_start:helper_end]
load_start = source.index("void settings_load(void) {")
load_end = source.index("\nstatic void settings_save_locked", load_start)
load = source[load_start:load_end]

checks = {
    "float-list parser detects a token that consumes no input": "end == p" in helper,
    "float-list parser rejects NaN and infinity": "!isfinite(value)" in helper,
    "float-list parser commits values only after the full list validates": "memcpy(values, parsed, n * sizeof *values);" in helper and "if (*p) return false;" in helper,
    "touch layout uses the bounded parser": "settings_parse_float_list(val, &g_settings.touch_pos[0][0], TOUCH_NCTL * 2);" in load,
    "touch icon layout uses the bounded parser": "settings_parse_float_list(val, &g_settings.touch_pos2[0][0], TOUCH_NCTL2 * 2);" in load,
    "touch size arrays use the bounded parser": "settings_parse_float_list(val, s, n);" in load,
    "master volume restores a finite default before clamping": "if (!isfinite(g_settings.volume)) g_settings.volume = 1.0f;" in load,
    "touch and overlay geometry reject non-finite persisted values": "FINITE_OR(g_settings.overlay_pos[0], -1.0f);" in load and "FINITE_OR(g_settings.touch_pos2[i][1], -1.0f);" in load,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} settings-hardening checks passed")
raise SystemExit(bool(failed))
