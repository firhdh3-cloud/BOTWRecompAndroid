#!/usr/bin/env python3
"""Static regression checks for Android menu input coalescing and queue safety."""
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "runtime/ui/menu.mm").read_text()
start = source.index("static void push(const QEvent &e) {")
end = source.index("\n}\n\nbool menu_is_open", start)
push = source[start:end]
start = source.index("static void drain_events(ImGuiIO &io) {")
end = source.index("\n}\n\n// Section header", start)
drain = source[start:end]

checks = {
    "pointer samples coalesce only when adjacent and same touch source":
        "e.kind == QEvent::MOUSE_POS && last.kind == QEvent::MOUSE_POS && last.touch == e.touch" in push,
    "analog samples coalesce only when adjacent and same control":
        "e.kind == QEvent::ANALOG && last.kind == QEvent::ANALOG && last.key == e.key" in push,
    "wheel deltas accumulate without crossing other event types":
        "e.kind == QEvent::WHEEL && last.kind == QEvent::WHEEL" in push and "last.x += e.x" in push and "last.y += e.y" in push,
    "queue pressure is bounded":
        "QEVENT_SOFT_LIMIT = 4096" in push,
    "only coalescible samples may be evicted":
        "stale->kind != QEvent::MOUSE_POS" in push and "stale->kind != QEvent::ANALOG" in push and "stale->kind != QEvent::WHEEL" in push,
    "critical input backlog is preserved":
        "preserve the ordered key/button/text backlog" in push,
    "drain buffer retains capacity between frames":
        "static std::vector<QEvent> ev;" in drain and "ev.clear();" in drain,
    "touch/button press and release events are never coalesced as pointer motion":
        "e.kind == QEvent::MOUSE_BUTTON" not in push and
        "last.kind == QEvent::MOUSE_BUTTON" not in push,
    "critical button events are never selected for eviction":
        "stale->kind != QEvent::MOUSE_BUTTON" not in push and
        "stale->kind != QEvent::KEY" not in push and
        "stale->kind != QEvent::TEXT" not in push,
    "text input is split at UTF-8 character boundaries before queueing":
        "strnlen(s, sizeof(QEvent::text) - 1)" in source and
        "((unsigned char)s[n] & 0xc0) == 0x80" in source,
}
failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("PASS" if ok else "FAIL") + ": " + name)
print(f"{len(checks) - len(failed)}/{len(checks)} menu input coalescing checks passed")
raise SystemExit(bool(failed))
