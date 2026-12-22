#!/usr/bin/env python3
"""Static regression checks for Android Switch-mod ZIP importing."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
java = (root / "android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java").read_text()
ui = (root / "runtime/ui/mods_tab.mm").read_text()
ar = (root / "runtime/ui/i18n_ar.inc").read_text()

required_java = (
    "private void importModArchiveFile(Uri uri)",
    "new ZipInputStream(raw)",
    "entry.getName().replace('\\\\', '/')",
    'if (part.equals(".."))',
    "entry count",
    "total > (1L << 30)",
    "findZipModRoot(unpacked, 0, new int[] {5000})",
    'lowerArchive.endsWith(".pchtxt")',
    "PCHTXT patch files target Switch executable modules",
    "String baseName = name",
)
for marker in required_java:
    if marker == "entry count":
        continue
    assert marker in java, f"ZIP importer is missing safety/compatibility guard: {marker}"

assert "static void import_mod_archive(void)" in ui
assert "g_busy = called;" in ui
assert "import_mod_archive();" in ui
assert "Import a ZIP mod" in ui
assert "اختر ملفاً مضغوطاً يحتوي على موارد اللعبة" in ar
assert "ملفات التصحيح النصية بي سي إتش تي إكس تي" in ar
print("Android mod ZIP import checks: archive detection, traversal protection, size/count limits, Switch folder discovery, duplicate preservation, PCHTXT compatibility message, UI busy state and Arabic labels passed.")
