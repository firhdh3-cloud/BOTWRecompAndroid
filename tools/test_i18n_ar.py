#!/usr/bin/env python3
"""Validate the Android Arabic launcher translation table against the English keys."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

PAIR = re.compile(r'\{"((?:\\.|[^"\\])*)",\s*"((?:\\.|[^"\\])*)"\},', re.S)
PLACEHOLDER = re.compile(r'%(?:\d+\$)?[-+#0 \'\d]*(?:\.\d+)?[hljztL]*[diuoxXfFeEgGaAcspn%]')

def pairs(path):
    raw = path.read_text(encoding="utf-8")
    return [(json.loads('"' + a + '"'), json.loads('"' + b + '"')) for a, b in PAIR.findall(raw)]

root = Path(__file__).resolve().parents[1]
english_keys = {key for key, _ in pairs(root / "runtime/ui/i18n_es.inc")}
arabic = pairs(root / "runtime/ui/i18n_ar.inc")
keys = [key for key, _ in arabic]
assert len(keys) == len(set(keys)), "duplicate Arabic translation keys"
missing = sorted(set(keys) - english_keys)
assert not missing, "Arabic keys absent from the English source table: " + repr(missing)
untranslated = sorted(english_keys - set(keys))
assert not untranslated, "English launcher keys missing Arabic translations: " + repr(untranslated)

bad = []
for key, value in arabic:
    if any(marker in key for marker in (
        "100% is the game's own level",
        "slowest 1% of the game",
        "The panel behind the text: 0%",
        "about 3% on a Mali-G68",
    )):  # Literal percentages in plain-text help, not printf arguments.
        continue
    if sorted(PLACEHOLDER.findall(key)) != sorted(PLACEHOLDER.findall(value)):
        bad.append(key)
assert not bad, "printf placeholder mismatch: " + repr(bad)

assert any("\u0627" <= ch <= "\u064a" for _, value in arabic for ch in value), "Arabic text missing"
# Hardware and platform names must be Arabic in visible translations.
visible_values = [value for _, value in arabic if not any(token in value for token in ("/", ".dll", ".txt", ".sav", ".bfttf", ".ttf", "botwcoop://"))]
for brand in ("Snapdragon", "Adreno", "Qualcomm", "Vulkan", "Turnip", "Mesa", "Nintendo", "Switch", "Android", "GPU", "CPU", "RAM", "DLC", "Cemu", "Yuzu", "Ryujinx", "ZIP", "Wii U", "romfs", "exefs", "OpenGL", "AMD", "FSR", "TAR", "GZIP"):
    assert not any(brand in value for value in visible_values), f"Untranslated technical name in Arabic UI: {brand}"
for word in ("Auto", "Game version", "Import failed", "In use", "Log folder", "Controller", "Text:", "button names", "Connected through", "Folder:", "Can't run", "Installing the DLC", "Wrong game version", "ZIP or 7z mods"):
    assert not any(word in value for value in visible_values), f"Untranslated English UI word in Arabic launcher: {word}"
theme = (root / "runtime/ui/ui_theme.mm").read_text(encoding="utf-8")
assert "if (i18n_is_rtl()) fs *= 1.24f;" in theme, "Arabic launcher font size boost is missing"
assert not any("ملف موارد اللعبة.bin" in value for _, value in arabic), "Untranslated internal ROMFS filename suffix remains in Arabic UI"
launcher = (root / "runtime/ui/launcher.mm").read_text(encoding="utf-8")
assert "gpu_desc_for_ui(vk_gpu_desc())" in launcher, "Detected GPU and driver names are not localized for Arabic"
for hardware_name in ("Adreno", "Snapdragon", "Qualcomm", "Turnip", "Mesa", "Mali", "Maleoon", "Xclipse", "NVIDIA", "GeForce", "Radeon", "Intel", "MediaTek", "Exynos", "Dimensity", "Helio", "Tensor", "Kirin", "Unisoc", "Apple", "Cortex", "Kryo"):
    assert hardware_name in launcher, f"Missing Arabic hardware-name mapping: {hardware_name}"
locale_root = ET.parse(root / "android/botwrecompandroid/app/src/main/res/xml/locales_config.xml").getroot()
locales = {node.attrib.get("{http://schemas.android.com/apk/res/android}name") for node in locale_root.findall("locale")}
assert "ar" in locales, "Arabic is missing from Android's per-app language list"

base_xml = ET.parse(root / "android/botwrecompandroid/app/src/main/res/values/strings.xml").getroot()
arabic_xml = ET.parse(root / "android/botwrecompandroid/app/src/main/res/values-ar/strings.xml").getroot()
base_resources = {node.attrib["name"]: node.text or "" for node in base_xml.findall("string")}
arabic_resources = {node.attrib["name"]: node.text or "" for node in arabic_xml.findall("string")}
assert base_resources.keys() == arabic_resources.keys(), "Arabic Android resource names differ from the base locale"
for name, value in arabic_resources.items():
    if sorted(PLACEHOLDER.findall(base_resources[name])) != sorted(PLACEHOLDER.findall(value)):
        raise AssertionError("Android resource placeholder mismatch: " + name)

settings_source = (root / "runtime/settings.c").read_text(encoding="utf-8")
ui_source = (root / "runtime/ui/i18n.mm").read_text(encoding="utf-8")
assert 'strcmp(loc[0]->language, "ar")' in settings_source, "Arabic app locale override is missing"
arabic_override = settings_source.index('if (arabic) return lang = "ar";')
game_language_choice = settings_source.index("chosen > LANG_AUTO && chosen < N_LANGUAGES")
assert arabic_override < game_language_choice, "Arabic app locale must override launcher language without changing the game language"
assert "const char *settings_language(void)" in settings_source, "game text language selection must remain separate from launcher locale"
assert 'android/icu/text/ArabicShaping' in ui_source and 'android/icu/text/Bidi' in ui_source, "Arabic shaping/bidi integration is missing"
assert "for (unsigned c = 0xFB50; c <= 0xFEFF; c++) b.AddChar" in ui_source, "Arabic presentation-form glyphs are not included in the font atlas"
assert "stbtt_FindGlyphIndex(&info, 0xFE8D) != 0" in ui_source, "Arabic font fallback lacks a presentation-form glyph probe"
assert "if (!strcmp(t->code, \"ar\")) value = arabic_shape_bidi(value.c_str())" in ui_source, "Arabic text is not shaped on demand"

print(f"Arabic launcher translations: {len(arabic)} entries; {len(arabic_resources)} Android resources; keys and placeholders valid.")
