#!/usr/bin/env python3
"""Guard kernel worker names and main-thread identity wiring."""
from pathlib import Path

src = Path("runtime/kernel.c").read_text(encoding="utf-8")
assert "static KThread *g_main_thread;" in src
thread = src.split("static void *thread_main(void *arg) {", 1)[1].split("\nstatic KThread *thread_new", 1)[0]
assert thread.index("t_cur = t;") < thread.index("__atomic_load_n(&g_main_thread, __ATOMIC_ACQUIRE)")
assert 'plat_set_thread_name("hos-main");' in thread
assert 'plat_set_thread_name_fmt("hos-c%d-t%llu",' in thread
assert "__atomic_load_n(&t->core, __ATOMIC_RELAXED)" in thread
assert "(unsigned long long)t->id" in thread

run = src.split("void kernel_run_main(", 1)[1].split("\n}", 1)[0]
assert run.index("__atomic_store_n(&g_main_thread, t, __ATOMIC_RELEASE);") < run.index("thread_start(t);")
print("PASS: main and guest kernel threads receive distinct profiling names")
