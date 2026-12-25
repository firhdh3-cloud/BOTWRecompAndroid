#!/usr/bin/env python3
"""30 FPS window compliance from the [pace] lines of a BOTWRecompAndroid log.

A sample passes when its period is at most 33.33 ms plus a small tolerance, so
normal timer jitter around a 30 FPS cap is not counted as a miss. The result
describes the logged samples: if a [pace] line averages several frames, short
stutters are hidden and the rate is optimistic.

[pace] lines need LARECOMP_LOG_PACE=1. Without them the "[vk] t=... fps" lines of
a normal log are used (each covers about 2 s). Only windows drawing the 3D scene
are counted: menus and loading screens would raise the rate.
"""
import argparse
import math
import re
from pathlib import Path

PERIOD_RE = re.compile(r"\[pace\] period (\d+(?:\.\d+)?)")
BUDGET_MS = 1000.0 / 30.0
DEFAULT_TOLERANCE_MS = 1.0
WINDOW_RE = re.compile(r"\[vk\] t=[\d.]+ frame \d+ ([\d.]+) fps max (\d+)ms [^(\n]*\((\d+) draws")
SCENE_DRAWS = 40000  # a window with fewer draws is a menu or a loading screen


def summarize_windows(text):
    rows = [(float(f), int(m)) for f, m, d in WINDOW_RE.findall(text) if int(d) >= SCENE_DRAWS]
    if not rows:
        return None
    fps = sorted(f for f, _ in rows)
    passed = sum(f >= 29.5 for f in fps)
    return {"samples": len(fps), "passed": passed, "rate": 100.0 * passed / len(fps),
            "mean": sum(fps) / len(fps), "low": fps[0], "high": fps[-1], "worst": max(m for _, m in rows)}


def summarize(text, tolerance_ms=DEFAULT_TOLERANCE_MS):
    if not math.isfinite(tolerance_ms) or tolerance_ms < 0:
        raise ValueError("tolerance must be a finite, non-negative number of milliseconds")
    periods = sorted(float(v) for v in PERIOD_RE.findall(text))
    if not periods:
        return None
    total = len(periods)
    passed = sum(p <= BUDGET_MS + tolerance_ms for p in periods)

    def pct(q):
        return periods[max(0, math.ceil(total * q) - 1)]

    return {"samples": total, "passed": passed, "rate": 100.0 * passed / total,
            "p95": pct(0.95), "p99": pct(0.99)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    def nonnegative_finite(value):
        try:
            parsed = float(value)
        except ValueError as exc:
            raise argparse.ArgumentTypeError("must be a number") from exc
        if not math.isfinite(parsed) or parsed < 0:
            raise argparse.ArgumentTypeError("must be finite and non-negative")
        return parsed

    parser.add_argument("--tolerance", type=nonnegative_finite, default=1.0, help="ms (default 1.0)")
    args = parser.parse_args()
    text = args.log.read_text(encoding="utf-8", errors="replace")
    result = summarize(text, args.tolerance)
    if result is None:
        windows = summarize_windows(text)
        if windows is not None:
            print("From [vk] windows (no [pace] lines): {rate:.1f}% at 30 FPS ({passed}/{samples}), mean {mean:.1f} FPS, "
                  "range {low:.1f}-{high:.1f}, worst frame {worst} ms".format(**windows))
            return 0
        print("No [pace] samples found: no 30 FPS window compliance can be reported.")
        return 1
    print("30 FPS window compliance: {rate:.1f}% ({passed}/{samples} samples), "
          "p95 {p95:.2f} ms, p99 {p99:.2f} ms".format(**result))
    print("  Note: each sample is a logged pacing interval, not an individual frame; short stutters inside an averaged interval can be hidden.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
