#!/usr/bin/env python3
"""Average the "[gpuprof]" reports of several frames (LARECOMP_GPUPROF_AT=a,b,c) and rank the passes by GPU time.

One frame is noisy, so each row is the mean over all reported frames (a pass missing from a frame counts as 0), with
its lowest and highest frame. Rows with the same label in one frame are added up. On Turnip's tiled rendering the
timestamps inside a pass are approximate: use the ranking to choose what to test, not as an exact cost.
"""
import argparse
import re
from pathlib import Path

HEADER = re.compile(r"\[gpuprof\] \d+ marks, ([\d.]+) ms first to last")
ROW = re.compile(r"\[gpuprof\]\s+([\d.]+) ms\s+[\d.]+%\s+(.*)")


def label_key(text):
    text = re.sub(r",\s*\d+ draws.*$", "", text.strip())
    return re.sub(r"0x[0-9a-fA-F]+", "0x*", text)


def parse(text):
    """[(total_ms, {label: ms})], one per reported frame."""
    frames = []
    for line in text.splitlines():
        head = HEADER.search(line)
        if head:
            frames.append((float(head.group(1)), {}))
            continue
        row = ROW.search(line)
        if row and frames:
            rows = frames[-1][1]
            key = label_key(row.group(2))
            rows[key] = rows.get(key, 0.0) + float(row.group(1))
    return [f for f in frames if f[1]]


def rank(frames):
    """[(label, mean, low, high)], the most expensive first."""
    labels = {label for _, rows in frames for label in rows}
    out = []
    for label in labels:
        values = [rows.get(label, 0.0) for _, rows in frames]
        out.append((label, sum(values) / len(values), min(values), max(values)))
    return sorted(out, key=lambda r: (-r[1], r[0]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("logs", type=Path, nargs="+")
    parser.add_argument("--top", type=int, default=15)
    args = parser.parse_args()
    frames = []
    for log in args.logs:
        frames += parse(log.read_text(encoding="utf-8", errors="replace"))
    if not frames:
        print("No [gpuprof] frames found: nothing to report.")
        return 1
    totals = [t for t, _ in frames]
    mean_total = sum(totals) / len(totals)
    print(f"{len(frames)} frames, GPU {mean_total:.2f} ms on average ({min(totals):.2f}-{max(totals):.2f})")
    for label, mean, low, high in rank(frames)[: args.top]:
        share = 100 * mean / mean_total if mean_total else 0
        unstable = "  [varies]" if high > 1.5 * low + 0.5 else ""
        print(f"{mean:7.3f} ms {share:5.1f}%  ({low:.3f}-{high:.3f}){unstable}  {label}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
