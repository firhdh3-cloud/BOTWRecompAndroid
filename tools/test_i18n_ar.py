#!/usr/bin/env python3
"""Validate the Android Arabic launcher translation table against the English keys."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

PAIR = re.compile(r'\{"((?:\\.|[^"\\])*)",\s*"((?:\\.|[^"\\])*)"\},', re.S)
PLACEHOLDER = re.compile(r'%(?:\d+\$)?[-+#0 \'\d]*(?:\.\d+)?[hljztL]*[diuoxXfFeEgGaAcspn]|%%')

def pairs(path):
    raw = path.read_text(encoding="utf-8")
    return [(json.loads('"' + a + '"'), json.loads('"' + b + '"')) for a, b in PAIR.findall(raw)]


def validate_initializer(path):
    """Reject unmatched C++ initializer braces, including orphan translation rows."""
    raw = path.read_text(encoding="utf-8")
    depth = 0
    quoted = escaped = line_comment = block_comment = False
    i = 0
    while i < len(raw):
        ch = raw[i]
        nxt = raw[i + 1] if i + 1 < len(raw) else ""
        if line_comment:
            if ch == "\n":
                line_comment = False
        elif block_comment:
            if ch == "*" and nxt == "/":
                block_comment = False
                i += 1
        elif quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == "/" and nxt == "/":
            line_comment = True
            i += 1
        elif ch == "/" and nxt == "*":
            block_comment = True
            i += 1
        elif ch == '"':
            quoted = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            assert depth >= 0, f"orphan closing brace in {path}"
        i += 1
    assert depth == 0, f"unclosed initializer in {path}"

root = Path(__file__).resolve().parents[1]
validate_initializer(root / "runtime/ui/i18n_es.inc")
validate_initializer(root / "runtime/ui/i18n_ar.inc")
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
assert "if (i18n_is_rtl()) fs *= 1.28f;" in theme, "Arabic launcher font size boost is missing"
assert "font_scale() * 0.95f" in theme, "Launcher baseline font size increase is missing"
assert "size_px * 0.92f" in (root / "runtime/ui/i18n.mm").read_text(encoding="utf-8"), "Arabic fallback glyphs are still undersized"

assert "if (i18n_is_rtl()) tr = 0;" in theme, "Arabic text tracking still separates contextual glyphs"
assert not any("ملف موارد اللعبة.bin" in value for _, value in arabic), "Untranslated internal ROMFS filename suffix remains in Arabic UI"
launcher = (root / "runtime/ui/launcher.mm").read_text(encoding="utf-8")
assert "gpu_desc_for_ui(vk_gpu_desc())" in launcher, "Detected GPU and driver names are not localized for Arabic"
for hardware_name in ("Adreno", "Snapdragon", "Qualcomm", "Turnip", "Mesa", "Mali", "Maleoon", "Xclipse", "NVIDIA", "GeForce", "Radeon", "Intel", "MediaTek", "Exynos", "Dimensity", "Helio", "Tensor", "Kirin", "Unisoc", "Apple", "Cortex", "Kryo"):
    assert hardware_name in launcher, f"Missing Arabic hardware-name mapping: {hardware_name}"
locale_root = ET.parse(root / "android/botwrecompandroid/app/src/main/res/xml/locales_config.xml").getroot()
locales = {node.attrib.get("{http://schemas.android.com/apk/res/android}name") for node in locale_root.findall("locale")}
expected_locales = {"en", "ar", "pt", "es", "fr", "de", "it", "nl", "ru", "ja", "ko", "zh-Hans", "zh-Hant"}
assert locales == expected_locales, "Android per-app languages must match all supported launcher languages"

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
assert ".menu_language = MENU_LANG_EN" in settings_source, "English must be the fresh-install launcher language"
assert ': MENU_LANG_EN]' in settings_source, "Invalid launcher language must safely fall back to English"
assert "g_settings.menu_language" in settings_source, "Android launcher menu language is not selectable"
assert "g_menu_language_codes[N_MENU_LANGUAGES]" in settings_source, "Supported app menu languages are missing"
assert "menu_language = %s" in settings_source, "App menu language is not persisted"
assert 'return "en";' in settings_source, "Non-Android launcher language must remain English"
assert "const char *settings_language(void)" in settings_source, "game text language selection must remain separate from launcher locale"
launcher_settings = (root / "runtime/ui/launcher.mm").read_text(encoding="utf-8")
assert 'selected = MENU_LANG_EN;' in launcher_settings, "Invalid launcher selection must fall back to English"
assert 'opt_choice("Menu language", &selected, g_menu_language_names, N_MENU_LANGUAGES' in launcher_settings, "Launcher language selector is missing"
assert 'android_call("restartApp")' in launcher_settings, "Language selector does not offer a font-atlas restart"
assert 'android/icu/text/ArabicShaping' in ui_source and 'android/icu/text/Bidi' in ui_source, "Arabic shaping/bidi integration is missing"
assert "for (unsigned c = 0xFB50; c <= 0xFEFF; c++) b.AddChar" in ui_source, "Arabic presentation-form glyphs are not included in the font atlas"
assert "stbtt_FindGlyphIndex(&info, 0xFE8D) != 0" in ui_source, "Arabic font fallback lacks a presentation-form glyph probe"
assert "if (!strcmp(t->code, \"ar\")) value = arabic_shape_bidi(value.c_str())" in ui_source, "Arabic text is not shaped on demand"
assert "Also shape dynamic Arabic messages" in ui_source, "Dynamic Arabic messages outside translation tables are not shaped"

# Every selectable launcher language must have a table; partial tables may fall back to English,
# but duplicate/unknown keys or changed printf placeholders make switching unsafe.
language_tables = {
    "ar": "i18n_ar.inc", "pt": "i18n_pt.inc", "es": "i18n_es.inc", "fr": "i18n_fr.inc",
    "de": "i18n_de.inc", "it": "i18n_it.inc", "nl": "i18n_nl.inc", "ru": "i18n_ru.inc",
    "ja": "i18n_ja.inc", "ko": "i18n_ko.inc", "zh-Hans": "i18n_zh_hans.inc",
    "zh-Hant": "i18n_zh_hant.inc",
}
assert set(language_tables) == expected_locales - {"en"}, "Selectable launcher locales and translation tables differ"
for locale, filename in language_tables.items():
    table_path = root / "runtime/ui" / filename
    validate_initializer(table_path)
    rows = pairs(table_path)
    table_keys = [key for key, _ in rows]
    assert len(table_keys) == len(set(table_keys)), f"duplicate {locale} translation keys"
    for key, value in rows:
        if any(marker in key for marker in (
            "100% is the game's own level",
            "slowest 1% of the game",
            "The panel behind the text: 0%",
            "about 3% on a Mali-G68",
        )):  # Literal percentages in plain-text help, not printf arguments.
            continue
        if "%" in key and not PLACEHOLDER.search(key):  # Plain-text percentage, not a printf token.
            continue
        if sorted(PLACEHOLDER.findall(key)) != sorted(PLACEHOLDER.findall(value)):
            raise AssertionError(f"{locale} printf placeholder mismatch: {key!r}")

# Android must package a resource directory for every locale advertised to system settings.
for locale in expected_locales - {"en"}:
    resource_dir = "values-" + ("zh-rCN" if locale == "zh-Hans" else "zh-rTW" if locale == "zh-Hant" else locale)
    xml_path = root / "android/botwrecompandroid/app/src/main/res" / resource_dir / "strings.xml"
    assert xml_path.is_file(), f"missing Android string resources for {locale}"
    locale_xml = ET.parse(xml_path).getroot()
    locale_resources = {node.attrib["name"]: node.text or "" for node in locale_xml.findall("string")}
    assert locale_resources.keys() == base_resources.keys(), f"Android string resource names differ for {locale}"
    for name, value in locale_resources.items():
        if sorted(PLACEHOLDER.findall(base_resources[name])) != sorted(PLACEHOLDER.findall(value)):
            raise AssertionError(f"Android {locale} resource placeholder mismatch: {name}")

print(f"Arabic launcher translations: {len(arabic)} entries; {len(arabic_resources)} Android resources; keys and placeholders valid.")
