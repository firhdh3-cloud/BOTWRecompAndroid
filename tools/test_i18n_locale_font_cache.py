#!/usr/bin/env python3
"""Regression guards for Android locale-specific ImGui glyph atlas caching and script coverage."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
src = (root / "runtime/ui/i18n.mm").read_text(encoding="utf-8")

assert "g_gl_ranges_code" in src
assert "g_gl_ranges_code == code" in src
assert "g_gl_ranges_code = code" in src
assert "chosen_code[script] != code" in src
assert "chosen_ranges[script] != ranges" in src
assert '"/system/fonts/NotoSansCJK-Regular.ttc"' in src
assert 'int face = !strcmp(code, "ja") ? 0 : !strcmp(code, "ko") ? 1 : !strcmp(code, "zh-Hant") ? 3 : 2;' in src
assert '"/system/fonts/NotoSans-Regular.ttf"' in src
assert '"/system/fonts/DroidSansFallbackFull.ttf"' in src
assert "c >= 0x1100 && c <= 0x11FF" in src
assert "c >= 0xA960 && c <= 0xA97F" in src
assert "c >= 0xAC00 && c <= 0xD7FF" in src
assert "const unsigned first = cjk ? 0x1100 : 0x0400" in src

for filename, low, high in [
    ("i18n_ru.inc", 0x0400, 0x052F),
    ("i18n_ja.inc", 0x3040, 0x30FF),
    ("i18n_ko.inc", 0xAC00, 0xD7AF),
]:
    content = (root / "runtime/ui" / filename).read_text(encoding="utf-8")
    assert any(low <= ord(ch) <= high for ch in content), f"{filename} lacks native-script text"

print("Android locale glyph coverage regression guards passed")
