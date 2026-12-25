#!/usr/bin/env python3
"""Analyze botwrecomp-performance.csv; distinguish measured signals from correlations."""
from __future__ import annotations

import argparse
import bisect
import csv
import math
import statistics
from collections import Counter
from pathlib import Path

FPS30_FRAME_MS = 1000.0 / 30.0
FRAME_TOLERANCE_MS = 1.0
EVENT_BEFORE_NS = 250_000_000
EVENT_AFTER_NS = 2_000_000_000
SYSTEM_MAX_AGE_NS = 2_000_000_000

EVENT_RULES = (
    ("framebuffer feedback/copies", ("fbcopy", "snapshot_image", "feedback read", "colour target copy", "color target copy")),
    ("pipeline/shader", ("pipeline", "shader", "spir-v", "spirv", "compile", "prewarm")),
    ("GPU queue/fence", ("gpu wait", "waiting for the gpu", "fence", "queue wait", "semaphore")),
    ("texture work", ("texture", "astc", "bc decode", "upload")),
    ("file/storage I/O", ("file read", "pread", "storage", "i/o")),
    ("memory pressure", ("memory pressure", "memavailable", "out of memory", "allocation failed")),
    ("thermal/throttling", ("thermal", "throttl", "headroom")),
    ("write-back pressure", ("write-back", "writeback", "ring full", "slots full")),
)


def number(row, key, default=None):
    try:
        value = float(row.get(key, ""))
    except (TypeError, ValueError, OverflowError):
        return default
    return value if math.isfinite(value) else default


def event_kinds(text):
    low = text.lower()
    return [name for name, words in EVENT_RULES if any(word in low for word in words)]


def percentile(values, p):
    ordered = sorted(values)
    if not ordered:
        return None
    # Nearest-rank percentile: p95 is the observation at ceil(.95*N).
    return ordered[max(0, min(len(ordered) - 1, math.ceil(len(ordered) * p) - 1))]


def analyze(path: Path) -> str:
    with path.open(newline="", encoding="utf-8-sig", errors="replace") as f:
        rows = list(csv.DictReader(f))

    frames = [r for r in rows if r.get("record_type") == "frame"]
    events = [r for r in rows if r.get("record_type") == "event"]
    systems = [r for r in rows if r.get("record_type") == "system"]
    if not frames:
        return "No frame records found. Enable Save full performance diagnostics and select a writable folder."

    # Sort once, then use binary search for nearby events and the most recent system sample.
    frames.sort(key=lambda r: number(r, "monotonic_ns", 0) or 0)
    events = [(number(r, "monotonic_ns"), r) for r in events]
    events = sorted(((t, r) for t, r in events if t is not None), key=lambda item: item[0])
    systems = [(number(r, "monotonic_ns"), r) for r in systems]
    systems = sorted(((t, r) for t, r in systems if t is not None), key=lambda item: item[0])
    event_times = [t for t, _ in events]
    system_times = [t for t, _ in systems]

    valid_frames = []
    invalid_timing = 0
    for r in frames:
        period, target = number(r, "frame_ms"), number(r, "target_ms")
        if period is None or period <= 0 or target is None or target <= 0:
            invalid_timing += 1
            continue
        valid_frames.append((r, period, target))

    if not valid_frames:
        return f"Frame rows found ({len(frames)}), but none has valid positive frame_ms and target_ms values."

    periods = [period for _, period, _ in valid_frames]
    target_met = sum(period <= target + FRAME_TOLERANCE_MS for _, period, target in valid_frames)
    fps30_met = sum(period <= FPS30_FRAME_MS + FRAME_TOLERANCE_MS for _, period, _ in valid_frames)
    late = [(r, period, target) for r, period, target in valid_frames
            if period > target + FRAME_TOLERANCE_MS]

    cause_counts = Counter()
    correlated_event_counts = Counter()
    drop_details = []
    for r, period, target in late:
        cause = (r.get("cause_hint") or "unclassified").strip() or "unclassified"
        evidence = (r.get("evidence_level") or "unknown").strip() or "unknown"
        cause_counts[cause] += 1
        t = number(r, "monotonic_ns")
        nearby = []
        if t is not None:
            lo = bisect.bisect_left(event_times, t - EVENT_BEFORE_NS)
            hi = bisect.bisect_right(event_times, t + EVENT_AFTER_NS)
            for et, event in events[lo:hi]:
                msg = (event.get("event") or "").strip()
                kinds = event_kinds(msg)
                if kinds:
                    nearby.append((et - t, kinds, msg[:180]))
                    for kind in set(kinds):
                        correlated_event_counts[kind] += 1

        prior = None
        if t is not None:
            si = bisect.bisect_right(system_times, t) - 1
            if si >= 0 and t - system_times[si] <= SYSTEM_MAX_AGE_NS:
                prior = systems[si][1]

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
                signals.append(f"Android thermal status {thermal:.0f}")
            if headroom is not None and headroom >= 0.85:
                signals.append(f"thermal headroom {headroom:.2f}")
            if cpu is not None and cpu >= 90:
                signals.append(f"process CPU load {cpu:.0f}%")
            if soc is not None and soc >= 50:
                signals.append(f"SoC temperature {soc:.1f} C")

        metrics = {
            "blocked": number(r, "blocked_ms"),
            "cpu": number(r, "cpu_busy_ms"),
            "game": number(r, "game_ms"),
            "render": number(r, "render_ms"),
            "gpu": number(r, "gpu_ms"),
        }
        drop_details.append((period, target, cause, evidence, metrics, nearby, signals))

    total_dropped = sum(max(0, int(number(row, "dropped_records", 0) or 0)) for _, row in systems)
    out = [
        "BOTWRecompAndroid performance-trace analysis",
        f"Frame rows: {len(frames)}; valid timing samples: {len(valid_frames)}; invalid timing rows: {invalid_timing}",
        f"Target-deadline compliance: {target_met}/{len(valid_frames)} ({target_met * 100.0 / len(valid_frames):.1f}%)",
        f"30 FPS ceiling (<= {FPS30_FRAME_MS + FRAME_TOLERANCE_MS:.2f} ms): {fps30_met}/{len(valid_frames)} ({fps30_met * 100.0 / len(valid_frames):.1f}%)",
        f"Frame-time p50/p95/p99: {statistics.median(periods):.2f}/{percentile(periods, .95):.2f}/{percentile(periods, .99):.2f} ms",
        f"System samples: {len(systems)}; diagnostic events: {len(events)}; logger-dropped records: {total_dropped}",
        f"Frames over target deadline (+{FRAME_TOLERANCE_MS:.1f} ms tolerance): {len(late)}",
    ]
    if correlated_event_counts:
        out.append("Event categories observed near late frames (correlation only):")
        for name, count in correlated_event_counts.most_common():
            out.append(f"  {name}: {count} event(s)")
    if cause_counts:
        out.append("Runtime frame classifications (not guaranteed root causes):")
        for name, count in cause_counts.most_common():
            out.append(f"  {name}: {count}")
    else:
        out.append("No valid frame exceeded its recorded target by more than the timer tolerance.")

    if drop_details:
        out.append("Slow-frame evidence (event and system matches are correlations, not proof of causation):")
        for period, target, cause, evidence, metrics, nearby, signals in drop_details[:30]:
            def show(value):
                return "n/a" if value is None or value < 0 else f"{value:.2f}"
            out.append(f"  {period:.2f} ms vs {target:.2f} ms target — {cause} [{evidence}]")
            out.append("    measured ms: blocked={blocked}, cpu_busy={cpu}, game={game}, render={render}, gpu={gpu}".format(
                **{key: show(value) for key, value in metrics.items()}))
            if nearby:
                categories = []
                seen = set()
                for offset, kinds, _ in nearby:
                    for kind in kinds:
                        if kind not in seen:
                            categories.append(kind)
                            seen.add(kind)
                out.append("    nearby event categories: " + ", ".join(categories))
                for offset, _, msg in nearby[:3]:
                    relation = f"{abs(offset) / 1e6:.0f} ms before" if offset < 0 else f"{offset / 1e6:.0f} ms after"
                    out.append(f"    event ({relation}): {msg}")
            if signals:
                out.append("    recent system signals: " + "; ".join(signals))
            if not nearby and not signals:
                out.append("    no matching event or recent system warning; root cause remains unresolved.")
        if len(drop_details) > 30:
            out.append(f"  ... {len(drop_details) - 30} additional slow frames omitted from detail output.")
    out.append("Interpretation: strong_component_signal identifies the largest measured work component, not a proven root cause. GPU time may be unavailable (-1); driver-internal GPU causes can remain unresolved.")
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
