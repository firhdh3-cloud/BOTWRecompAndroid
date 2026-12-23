#!/usr/bin/env python3
"""Guard the compact Maxwell texture-slot map against index/slot overflow."""
from pathlib import Path
import re

source = Path("runtime/nvn/maxwell/translate.c").read_text(encoding="utf-8")
ctx = re.search(r"typedef struct\s*\{(?P<body>.*?)\}\s*Ctx;", source, re.S)
assert ctx, "Maxwell Ctx declaration not found"
body = ctx.group("body")
assert re.search(r"uint8_t\s+tex_slot\s*\[\s*8192\s*\]", body), (
    "texture-slot map must remain byte-sized (slots 1..31; zero is unused)"
)
assert "if (index >= 8192) return 0;" in source, "texture index bounds guard missing"
assert "if (s >= 31) { fail(c, \"too many textures\"); return 0; }" in source, (
    "texture slot limit must remain <=31 so slot+1 fits uint8_t"
)
assert "c->tex_slot[index] = s + 1;" in source, "slot encoding changed; re-audit byte range"
print("Maxwell texture-slot map: compact storage and bounds verified")
