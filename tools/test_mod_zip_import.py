#!/usr/bin/env python3
"""Static regression checks for Android Switch-mod ZIP and 7z importing."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
java = (root / "android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java").read_text()
ui = (root / "runtime/ui/mods_tab.mm").read_text()
ar = (root / "runtime/ui/i18n_ar.inc").read_text()
seven = (root / "runtime/bnp_7z.c").read_text()
ui_header = (root / "runtime/bnp.h").read_text()

required_java = (
    "private void importModArchiveFile(Uri uri)",
    "private void extractRarMod(File archiveFile, File destination)",
    "import com.github.junrar.Archive;",
    "import com.github.junrar.rarfile.FileHeader;",
    "new Archive(archiveFile)",
    "archive.hasBrokenHeaders()",
    "header.isEncrypted()",
    "header.isSplitBefore() || header.isSplitAfter()",
    "header.getRedirection() != null",
    "header.getFileName()",
    "header.isDirectory()",
    "relative.startsWith(\"/\")",
    "output.getCanonicalPath()",
    "archive.getInputStream(header)",
    "output.exists()",
    "maxEntries = 50000",
    "maxExpanded = 1L << 30",
    "boolean rarArchive = lowerArchive.endsWith(\".rar\")",
    "if (rarArchive)",
    'lowerArchive.endsWith(".rar")',
    "private void extractTarMod(InputStream source, File destination, boolean gzip)",
    "private static byte[] readTarMetadata(InputStream in, long size)",
    "private static String paxValue(byte[] data, String wanted)",
    "if (nextPaxPath != null) paxPath = nextPaxPath",
    "if (nextPaxSize != null) paxSizeText = nextPaxSize",
    "if (type == 'L')",
    "if (type == 'x')",
    "if (type == 'g')",
    "globalPaxPath = null, globalPaxSizeText = null",
    "else if (globalPaxPath != null) name = globalPaxPath",
    "globalPaxSizeText = nextSize.isEmpty() ? null : nextSize",
    "size > (1L << 20)",
    "new java.util.zip.GZIPInputStream(source, 65536)",
    "lowerArchive.endsWith(\".tar.gz\")",
    "lowerArchive.endsWith(\".tgz\")",
    "extractTarMod(in, unpacked, gzipTarArchive)",
    "new ZipInputStream(raw)",
    "entry.getName().replace('\\\\', '/')",
    'if (part.equals(".."))',
    "if (++entries > 50000)",
    "total > (1L << 30)",
    "findZipModRoot(unpacked, 0, new int[] {5000})",
    'lowerArchive.endsWith(".pchtxt")',
    'lowerArchive.endsWith(".rar")',
    "String baseName = name",
    'lowerArchive.endsWith(".7z")',
    "nativeExtractMod7z(archiveFile.getPath(), unpacked.getPath())",
    "تعذر فك ضغط أرشيف 7z",
    "replaceAll",
)
for marker in required_java:
    assert marker in java, f"ZIP importer is missing safety/compatibility guard: {marker}"

assert "static void import_mod_archive(void)" in ui
assert "g_busy = called;" in ui
assert "import_mod_archive();" in ui
assert "Import a mod archive or PCHTXT file" in ui
assert "RAR, TAR or TAR.GZ" in ui
assert "Supported mod inputs: extracted mod folders, ZIP, 7z, RAR, TAR and TAR.GZ archives" in ui
assert "ZIP, 7z, RAR, TAR or TAR.GZ mods" in ui
assert 'implementation("com.github.junrar:junrar:8.1.2")' in (root / "android/botwrecompandroid/app/build.gradle.kts").read_text()
assert "يمكنك استيراد التعديلات من أرشيفات زيب أو 7z أو رار أو تار" in ar
assert "وأرشيفات زيب و7z ورار وتار" in ar
assert "تصحيحات بي سي إتش تي إكس تي" in ar
assert "bnp_7z_extract" in ui_header and "bnp_7z_extract(a, d, why, sizeof why)" in ui
assert "if (++entries > 50000)" in seven
assert "(1ULL << 30) - total_size" in seven
assert "استيراد تعديل مضغوط" in ar
assert "بي سي إتش تي إكس تي" in ar
codemods = (root / "runtime/codemods.c").read_text()
for marker in (
    "pchtxt_convert", "@nsobid-", "@flag ", "@enabled", "@disabled", "@stop",
    "offset_shift", "IPS32", "pchtxt_make_ips", "PCHTXT NSO build ID does not match",
    "pchtxt_suffix(f)", "codemods_apply_ips",
):
    assert marker in codemods, f"PCHTXT code-patch support is missing: {marker}"
assert 'patchDir = new File(unpacked, "exefs")' in java
assert "4L << 20" in java
assert 'String patchName = archiveName.replaceAll' in java, "Standalone PCHTXT filename is not sanitized and preserved"
assert 'File patchDir = new File(unpacked, "exefs")' in java, "Standalone PCHTXT is not staged as an exefs code patch"
assert 'File patchFile = new File(patchDir, patchName)' in java, "PCHTXT is not copied into the mod exefs directory"
assert 'String baseName = name' in java, "PCHTXT mod folder naming/collision handling is missing"
assert "pchtxt_build_id" in codemods and "pchtxt_value" in codemods, "PCHTXT build-ID/value validation is missing"
assert 'if (!strncmp(p, "@nsobid-", 8))' in codemods, "IPSwitch NSO build-ID header parsing is missing"
assert "PCHTXT NSO build ID does not match this game's main module" in codemods, "Wrong-game PCHTXT patches are not rejected"
assert "bnp_7z_extract" in seven
print("Android mod import checks: ZIP, 7z, RAR, TAR/TAR.GZ, GNU long names, PAX local path/size metadata, metadata bounds, traversal/link/encryption protection, 1 GB and entry-count limits, Switch folder discovery, PCHTXT compatibility message, UI busy state and Arabic labels passed.")
