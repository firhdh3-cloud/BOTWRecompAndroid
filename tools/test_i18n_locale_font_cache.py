#!/usr/bin/env python3
"""Regression guards for Android locale-specific ImGui glyph atlas caching."""
from pathlib import Path

src = (Path(__file__).resolve().parents[1] / "runtime/ui/i18n.mm").read_text()

# The glyph-range cache must be invalidated logically when the language changes,
# even if no dynamically encountered glyph changed (g_gl_gen stayed constant).
assert "g_gl_ranges_code" in src
assert "g_gl_ranges_code == code" in src
assert "g_gl_ranges_code = code" in src

# Japanese/Korean/Chinese use different faces in NotoSansCJK-Regular.ttc.
# Never reuse the first locale's collection face after switching languages.
assert "static std::string chosen_code[2]" in src
assert "chosen_code[script] != code" in src
assert "chosen_code[script] = code" in src

print("Android locale font-cache regression guards passed")
