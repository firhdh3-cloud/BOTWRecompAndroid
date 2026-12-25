#!/usr/bin/env python3
"""Analyze botwrecomp-performance.csv without claiming correlation is causation."""
from __future__ import annotations

import argparse
import csv
import statistics
from collections import Counter
from pathlib import Path

EVENT_RULES = (
    ("pipeline/shader", ("pipeline", "shader", "spir-v", "spirv", "compile", "prewarm")),
    ("GPU queue/fence", ("gpu wait", "waiting for the gpu", "fence", "queue wait", "semaphore")),
    ("texture work", ("texture", "astc", "bc decode", "upload")),
    ("file/storage I/O", ("file read", "pread", "storage", "i/o")),
    ("memory pressure", ("memory pressure", "memavailable", "out of memory", "allocation failed")),
    ("thermal/throttling", ("thermal", "throttl", "headroom")),
    ("write-back pressure", ("write-back", "writeback", "ring full", "slots full")),
)

def number(row, key, default=None):
    value = row.get(key, "")
    try:
        return float(value)
    except (TypeError, ValueError):
        return default

def event_kinds(text):
    low = text.lower()
    return [name for name, words in EVENT_RULES if any(word in low for word in words)]

def analyze(path: Path) -> str:
    with path.open(newline="", encoding="utf-8-sig", errors="replace") as f:
        rows = list(csv.DictReader(f))
    frames = [r for r in rows if r.get("record_type") == "frame"]
    events = [r for r in rows if r.get("record_type") == "event"]
    systems = [r for r in rows if r.get("record_type") == "system"]
    if not frames:
        return "No frame records found. Confirm that Save full performance diagnostics was enabled and a folder was selected."

    frames.sort(key=lambda r: number(r, "monotonic_ns", 0) or 0)
    events.sort(key=lambda r: number(r, "monotonic_ns", 0) or 0)
    systems.sort(key=lambda r: number(r, "monotonic_ns", 0) or 0)

    periods = [number(r, "frame_ms") for r in frames]
    periods = [v for v in periods if v is not None and v > 0]
    if not periods:
        return "Frame rows exist, but their frame_ms values are missing or invalid."
    def percentile(values, p):
        ordered = sorted(values)
        return ordered[max(0, min(len(ordered) - 1, int(len(ordered) * p + 0.999999) - 1))]

    within = 0
    for r in frames:
        period, target = number(r, "frame_ms"), number(r, "target_ms")
        if period is not None and target is not None and target > 0 and period <= target + 1.0:
            within += 1

    cause_counts = Counter()
    drop_details = []
    for r in frames:
        period, target = number(r, "frame_ms"), number(r, "target_ms")
        if period is None or target is None or period <= target + 1.0:
            continue
        cause = (r.get("cause_hint") or "unclassified").strip() or "unclassified"
        evidence = (r.get("evidence_level") or "unknown").strip() or "unknown"
        cause_counts[cause] += 1
        t = number(r, "monotonic_ns", 0) or 0
        nearby = []
        for e in events:
            et = number(e, "monotonic_ns", 0) or 0
            if -250_000_000 <= et - t <= 2_000_000_000:
                msg = (e.get("event") or "").strip()
                kinds = event_kinds(msg)
                if kinds:
                    nearby.append((kinds, msg[:180]))
        prior = None
        for s in systems:
            st = number(s, "monotonic_ns", 0) or 0
            if st <= t and t - st <= 2_000_000_000:
                prior = s
            elif st > t:
                break
        signals = []
        if prior:
            avail = number(prior, "available_mb")
            thermal = number(prior, "thermal_status")
            headroom = number(prior, "thermal_headroom")
            cpu = number(prior, "cpu_pct")
            soc = number(prior, "soc_temp_c")
            if avail is not None and avail <= 350:
                signals.append(f"low available RAM ({avail:.0f} MB)")
            if thermal is not None and thermal >= 2:
                signals.append(f"Android thermal status {thermal}")
            if headroom is not None and headroom >= 0.85:
                signals.append(f"thermal headroom {headroom:.2f}")
            if cpu is not None and cpu >= 90:
                signals.append(f"system CPU load {cpu:.0f}%")
            if soc is not None and soc >= 50:
                signals.append(f"SoC temperature {soc:.1f} C")
        drop_details.append((period, target, cause, evidence, nearby, signals))

    out = [
        "BOTWRecompAndroid performance-trace analysis",
        f"Frame samples: {len(frames)}; system samples: {len(systems)}; diagnostic events: {len(events)}",
        f"30 FPS deadline compliance: {within}/{len(frames)} frames ({within * 100.0 / len(frames):.1f}%)",
        f"Frame-time p50/p95/p99: {statistics.median(periods):.2f}/{percentile(periods, .95):.2f}/{percentile(periods, .99):.2f} ms",
        f"Queue records dropped by logger: {sum(int(number(r, 'dropped_records', 0) or 0) for r in systems)}",
    ]
    if cause_counts:
        out.append("Drop classifications (runtime's measured-component heuristic):")
        for name, count in cause_counts.most_common():
            out.append(f"  {name}: {count}")
    else:
        out.append("No frame exceeded its recorded target by more than the 1 ms timer tolerance.")

    if drop_details:
        out.append("Slow-frame evidence (events/telemetry are correlations, not proof of causation):")
        for period, target, cause, evidence, nearby, signals in drop_details[:30]:
            out.append(f"  {period:.2f} ms vs {target:.2f} ms target — {cause} [{evidence}]")
            if nearby:
                unique = []
                seen = set()
                for kinds, msg in nearby:
                    for kind in kinds:
                        if kind not in seen:
                            unique.append(kind)
                            seen.add(kind)
                out.append("    nearby event categories: " + ", ".join(unique))
                for _, msg in nearby[:3]:
                    out.append("    event: " + msg)
            if signals:
                out.append("    concurrent system signals: " + "; ".join(signals))
            if not nearby and not signals:
                out.append("    no matching event or recent system warning; cause remains unresolved.")
        if len(drop_details) > 30:
            out.append(f"  ... {len(drop_details) - 30} additional slow frames omitted from the detail list.")
    out.append("Interpretation: a strong_component_signal identifies the largest measured work component; nearby events and system samples are supporting correlations only. Driver-internal GPU causes may remain unresolved.")
    return "\n".join(out)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path, help="botwrecomp-performance.csv")
    args = parser.parse_args()
    try:
        print(analyze(args.csv))
    except OSError as exc:
        parser.error(str(exc))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
