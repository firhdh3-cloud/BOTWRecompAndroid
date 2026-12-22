#!/usr/bin/env python3
"""Guard targeted WaitSynchronization wakeups and overflow fallback."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
kernel = (root / "runtime/kernel.c").read_text()
header = (root / "runtime/kernel.h").read_text()

assert "KObject *sync_objs[8]" in header
assert "int sync_nobjs;" in header and "bool sync_overflow;" in header
signal = kernel[kernel.index("void kernel_signal("):kernel.index("// ------------------------------------------------------------------ time")]
assert "if (t->sync_overflow) { wake(t); continue; }" in signal
assert "if (t->sync_objs[i] == o) { wake(t); break; }" in signal
wait = kernel[kernel.index("static uint32_t svc_wait_synchronization"):kernel.index("// ------------------------------------------------------------------ debug output")]
assert "t->sync_nobjs = count > 0 ? (count < 8 ? count : 8) : 0;" in wait
assert "t->sync_overflow = count > 8;" in wait
assert "t->sync_objs[i] = handle_get(hs[i]);" in wait
assert "t->sync_nobjs = 0;" in wait and "t->sync_overflow = false;" in wait
print("PASS: WaitSynchronization wakes matching waiters; >8 handles retain safe wake-all fallback")
