#!/usr/bin/env python3
"""Regression guard for learned global-memory joins during Vulkan draw recording."""
from pathlib import Path

source = Path("runtime/nvn/vulkan/exec.c").read_text()
get_start = source.index("static GaRes *gres_get")
get_end = source.index("// This draw's / dispatch's ranges through the arena", get_start)
get_body = source[get_start:get_end]
assert "if (gres_in_draw)" in get_body
assert get_body.index("if (gres_in_draw)") < get_body.index("vk_end_pass();")
assert "return NULL;" in get_body[get_body.index("if (gres_in_draw)"):]

learn_start = source.index("static void gres_learn_misses(void)")
learn_end = source.index("static bool gres_prepare", learn_start)
assert learn_start < learn_end
learn_body = source[learn_start:learn_end]
assert "gres_learn(w[1 + i]);" in learn_body
assert "ga_wrote((uint64_t)GMISS_WORD * 4, 4);" in learn_body

draw_start = source.index("static void draw_(CmdRec *r, bool indexed) {")
draw_end = source.index("\nstatic ", draw_start + 20)
draw = source[draw_start:draw_end]
prepass = draw.index("begin_pass();")
assert draw.index("gres_learn_misses();") < prepass
assert draw.index("gres_premerge(") < prepass
guard_start = draw.index("gres_in_draw = true;")
prepare = draw.index("gcopy_prepare(", guard_start)
guard_end = draw.index("gres_in_draw = false;", prepare)
assert guard_start < prepare < guard_end

compute_start = source.index("static void dispatch_compute(")
compute_end = source.index("\nstatic ", compute_start + 20)
compute = source[compute_start:compute_end]
assert compute.index("gres_learn_misses()") < compute.index("gcopy_prepare(")

print("learned global-memory draw-pass regression: OK")
