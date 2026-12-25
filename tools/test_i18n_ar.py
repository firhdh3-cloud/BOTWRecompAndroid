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

# Arabic is a launcher-only Android app-locale override, independent of the game's selected language.
menu_language_source = settings_source.split("const char *settings_menu_language(void)", 1)[1].split(
    "bool settings_host_portuguese", 1
)[0]
arabic_override = menu_language_source.index('if (!(e && *e) && !strcmp(l, "ar")) return "ar";')
selected_game_locale = menu_language_source.index("chosen > LANG_AUTO && chosen < N_LANGUAGES")
assert arabic_override < selected_game_locale, (
    "Arabic app locale must take precedence for launcher menus even when a game language is selected"
)
assert "pthread_once(&g_menu_locale_once, settings_cache_menu_locale)" in menu_language_source, (
    "Android preferred locale must be cached instead of queried for every translated launcher label"
)
assert "SDL_GetPreferredLocales" not in menu_language_source, (
    "settings_menu_language must not allocate an SDL locale list for every launcher label"
)
assert "SDL_GetPreferredLocales(&n)" in settings_source.split(
    "static void settings_cache_menu_locale(void)", 1
)[1].split("const char *settings_menu_language(void)", 1)[0], (
    "cached Android locale resolver must read the preferred locale"
)

ui_source = (root / "runtime/ui/i18n.mm").read_text(encoding="utf-8")
assert 'strcmp(loc[0]->language, "ar")' in settings_source, "Arabic app locale override is missing"
assert 'android/icu/text/ArabicShaping' in ui_source and 'android/icu/text/Bidi' in ui_source, "Arabic shaping/bidi integration is missing"
assert "std::string shaped = arabic_shape_bidi(all.c_str())" in ui_source, "Arabic contextual glyphs are not collected from launcher translations"
assert "b.AddText(shaped.c_str())" in ui_source, "Arabic contextual glyphs are not added to the font atlas"
assert "static bool arabic_font(const char **path, const ImWchar *ranges)" in ui_source, "Arabic font selection does not receive required glyph ranges"
assert "stbtt_FindGlyphIndex(&info, cp) != 0" in ui_source, "Arabic font fallback does not check required glyph coverage"
assert "covered > best_covered" in ui_source, "Arabic font fallback does not choose the best-coverage font"
assert "NotoSansArabicUI-Regular.ttf" in ui_source and "DroidSansFallbackFull.ttf" in ui_source, "Arabic font fallback candidates are incomplete"
assert "if (!strcmp(t->code, \"ar\")) value = arabic_shape_bidi(value.c_str())" in ui_source, "Arabic text is not shaped on demand"

# The runtime also includes a second Arabic table for newer launcher strings.
# Validate it too: it is easy for this file to drift while the base table still passes.
extra = pairs(root / "runtime/ui/i18n_ar_extra.inc")
assert '#include "i18n_ar_extra.inc"' in ui_source, "Arabic extra translation table is not included at runtime"
combined = arabic + extra
translations = {}
for key, value in combined:
    previous = translations.get(key)
    assert previous is None or previous == value, (
        "Conflicting duplicate Arabic translation: " + repr(key)
    )
    translations[key] = value

bad_extra = []
for key, value in extra:
    if any(marker in key for marker in (
        "100% is the game's own level",
        "slowest 1% of the game",
        "The panel behind the text: 0%",
        "about 3% on a Mali-G68",
    )):
        continue
    if sorted(PLACEHOLDER.findall(key)) != sorted(PLACEHOLDER.findall(value)):
        bad_extra.append(key)
assert not bad_extra, "extra Arabic printf placeholder mismatch: " + repr(bad_extra)
assert any("\u0627" <= ch <= "\u064a" for _, value in extra for ch in value), (
    "Arabic extra translation table has no Arabic text"
)

print(f"Arabic launcher translations: {len(arabic)} base + {len(extra)} extra entries; "
      f"{len(arabic_resources)} Android resources; keys and placeholders valid.")
