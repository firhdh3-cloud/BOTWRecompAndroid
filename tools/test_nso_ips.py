#!/usr/bin/env python3
"""Exercise the production NSO IPS reader with valid and malformed patches."""
import importlib.util
import pathlib
import sys
import tempfile
import types

# nso.py imports lz4 for NSO decompression; these parser tests don't need it.
 lz4 = types.ModuleType("lz4")
lz4.__path__ = []
lz4_block = types.ModuleType("lz4.block")
lz4_block.decompress = lambda *a, **k: b""
lz4.block = lz4_block
sys.modules.setdefault("lz4", lz4)
sys.modules.setdefault("lz4.block", lz4_block)
spec = importlib.util.spec_from_file_location("nso_under_test", pathlib.Path("tools/nso.py"))
nso = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nso)

def read(data):
    with tempfile.NamedTemporaryFile() as f:
        f.write(data)
        f.flush()
        return nso.read_ips(f.name)

assert read(b"PATCH" + bytes.fromhex("0001000002aabb") + b"EOF") == [(0x100, b"\xaa\xbb")]
assert read(b"PATCH" + bytes.fromhex("0001010000 0003 5a".replace(" ", "")) + b"EOF") == [(0x101, b"\x5a" * 3)]
assert read(b"IPS32" + bytes.fromhex("000001000002aabb") + b"EEOF") == [(0x100, b"\xaa\xbb")]
assert read(b"PATCH" + b"EOF" + b"\x00\x10\x00") == []

bad = [
    b"PATCH",
    b"PATCH" + b"EOF" + b"garbage",
    b"PATCH" + bytes.fromhex("0001000002aa") + b"EOF",
    b"PATCH" + bytes.fromhex("0001000000 0000 7f".replace(" ", "")) + b"EOF",
    b"IPS32" + bytes.fromhex("000001000002aa") + b"EEOF",
]
for data in bad:
    try:
        read(data)
    except ValueError:
        pass
    else:
        raise AssertionError("malformed IPS patch was accepted: %r" % (data,))

print("NSO IPS/IPS32 reader tests passed")
