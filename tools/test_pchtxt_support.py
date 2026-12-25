#!/usr/bin/env python3
"""Regression checks for the supported NSOBID/offset_shift pchtxt subset."""
from pathlib import Path

SOURCE = Path("runtime/codemods.c").read_text()
JAVA = Path("android/botwrecompandroid/app/src/main/java/com/botwrecompandroid/BOTWRecompAndroidActivity.java").read_text()
REQUIRED = (
    "pchtxt_to_ips(",
    "@nsobid-",
    "offset_shift",
    '"@enabled"',
    '"@stop"',
    "NSOBID mismatch",
    "convert_pchtxts(dir, bid)",
    "remove(dst);  // Never leave an older converted patch active",
    "shift = 0;\n    save = NULL;",
    "address > 0xFFFFFF - shift",
    'strstr(a, "-pchtxt-")',
)
for token in REQUIRED:
    assert token in SOURCE, f"pchtxt loader contract missing: {token}"

# The Android folder importer preserves both exefs/ patches and loose patch files in the selected mod folder.
assert 'lower.endsWith(".pchtxt")' in JAVA
assert 'lower.endsWith(".ips")' in JAVA and 'lower.endsWith(".ips32")' in JAVA
assert 'copyDocs(tree, exefsDoc, new File(stage, "exefs"))' in JAVA
assert 'new File(patchDir, k.name)' in JAVA

FIXTURE = """@nsobid-CD57B23FA4BBAD65803D9788C01821EE
@flag print_values
@flag offset_shift 0x100
@enabled
00D7EE58 29019F1A
00D7EECC 29019F1A
@stop
"""

def to_ips(text: str, expected_id: str):
    lines = text.splitlines()
    got_id = None
    shift = 0
    enabled = False
    records = []
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("@nsobid-"):
            assert got_id is None, "duplicate NSOBID"
            got_id = line[8:].upper().rstrip("0")
        elif line.startswith("@flag") and "offset_shift" in line:
            shift = int(line.split("offset_shift", 1)[1].strip(), 16)
        elif line == "@enabled":
            enabled = True
        elif line == "@stop":
            enabled = False
        elif line.startswith("@"):
            continue
        elif enabled:
            parts = line.split()
            assert len(parts) == 2, f"malformed record: {line}"
            address = int(parts[0], 16) + shift
            payload = bytes.fromhex(parts[1])
            assert 0 <= address <= 0xFFFFFF and 0 < len(payload) <= 0xFFFF
            records.append((address, payload))
    assert got_id == expected_id.upper().rstrip("0"), "NSOBID mismatch"
    assert records, "no enabled records"
    out = bytearray(b"PATCH")
    for address, payload in records:
        out.extend(address.to_bytes(3, "big"))
        out.extend(len(payload).to_bytes(2, "big"))
        out.extend(payload)
    out.extend(b"EOF")
    return bytes(out)

patch = to_ips(FIXTURE, "CD57B23FA4BBAD65803D9788C01821EE")
assert patch[:5] == b"PATCH" and patch[-3:] == b"EOF"
assert patch[5:8] == (0x00D7EF58).to_bytes(3, "big")
assert patch[8:10] == bytes((0, 4))
assert patch[10:14] == bytes.fromhex("29019F1A")
assert patch[14:17] == (0x00D7EFCC).to_bytes(3, "big")
assert len(patch) == 5 + (3 + 2 + 4) * 2 + 3

# Exercise the exact two Korok .pchtxt mods shipped in this branch, not only a synthetic fixture.
GAME_ID = "CD57B23FA4BBAD65803D9788C01821EE"

def ips_records(blob: bytes):
    assert blob[:5] == b"PATCH" and blob[-3:] == b"EOF"
    pos = 5
    records = []
    while blob[pos:pos + 3] != b"EOF":
        address = int.from_bytes(blob[pos:pos + 3], "big")
        size = int.from_bytes(blob[pos + 3:pos + 5], "big")
        pos += 5
        payload = blob[pos:pos + size]
        assert len(payload) == size
        records.append((address, payload))
        pos += size
    assert pos == len(blob) - 3
    return records

KOROK_MODS = (
    (
        "mods/Korok_Map/exefs/korok_uncollected_1.9.0.pchtxt",
        [(0x00D7EF58, bytes.fromhex("29019F1A")),
         (0x00D7EFCC, bytes.fromhex("29019F1A"))],
    ),
    (
        "mods/Korok_Minimap/exefs/korok_minimap_1.9.0.pchtxt",
        [(0x00D7EF2C, bytes.fromhex("1F2003D5")),
         (0x00D7EFA0, bytes.fromhex("1F2003D5")),
         (0x00D7F0AC, bytes.fromhex("06000014")),
         (0x00D7F04C, bytes.fromhex("29008052")),
         (0x00D88D9C, bytes.fromhex("1F2003D5"))],
    ),
)
for mod_path, expected in KOROK_MODS:
    source = Path(mod_path)
    assert source.is_file(), f"Korok mod file missing: {mod_path}"
    text = source.read_text()
    assert "@flag offset_shift 0x100" in text
    assert "@enabled" in text and "@stop" in text
    converted = ips_records(to_ips(text, GAME_ID))
    assert converted == expected, f"unexpected converted records for {mod_path}: {converted}"

try:
    to_ips(FIXTURE, "00000000000000000000000000000000")
except AssertionError as exc:
    assert "NSOBID mismatch" in str(exc)
else:
    raise AssertionError("wrong game build ID was accepted")

try:
    to_ips(FIXTURE.replace("00D7EE58 29019F1A", "00D7EE58 29Z19F1A"),
           "CD57B23FA4BBAD65803D9788C01821EE")
except ValueError:
    pass
else:
    raise AssertionError("malformed patch bytes were accepted")

print("pchtxt support checks passed")
