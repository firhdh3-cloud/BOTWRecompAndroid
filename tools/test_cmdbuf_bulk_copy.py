from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = (root / "runtime/nvn/cmdbuf.c").read_text()

assert "_Static_assert(SHADOW_K == 8" in source
assert "static CmdRec *rec_reserve(" in source
assert "static void copy_snapshot_to_cb(" in source
helper = source[source.index("static void copy_snapshot_to_cb("):source.index("// CallCommands too:", source.index("static void copy_snapshot_to_cb("))]
assert 'getenv("LARECOMP_NO_CMDBUF_BULK")' in helper
assert "write_at(cb)" in helper
assert "page_avail" in helper and "JUMP_RESERVE" in helper
assert "memcpy((void *)(uintptr_t)write_at(cb), snapshot + offset, remaining)" in helper
assert "memcpy((void *)(uintptr_t)write_at(cb), snapshot + offset, chunk)" in helper
assert "rec_reserve(c, cb, size)" in helper
assert "copy_snapshot_to_cb(c, cb, snapshot, used);" in source
prototype = source.index("static void copy_snapshot_to_cb(")
call = source.index("copy_snapshot_to_cb(c, cb, snapshot, used);")
definition = source.index("static void copy_snapshot_to_cb(", prototype + 1)
assert prototype < call < definition
print("PASS: NVN command snapshot bulk-copy wiring, page/chunk bounds, and per-record fallback")
