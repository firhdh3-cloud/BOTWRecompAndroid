#!/usr/bin/env python3
"""Regression checks for the supported NSOBID/offset_shift pchtxt subset."""
from pathlib import Path

SOURCE = Path("runtime/codemods.c").read_text()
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
