#!/usr/bin/env python3
"""Compare two in-game benchmark report.csv files (before, after), per scene: the median of the runs that finished."""
import argparse
import csv
from statistics import median

# column, label, True where a higher value is better
METRICS = (('fps', 'FPS', True), ('low_1pct_fps', '1% low', True), ('low_01pct_fps', '0.1% low', True),
           ('frame_p50', 'frame ms p50', False), ('frame_p95', 'frame ms p95', False), ('frame_p99', 'frame ms p99', False),
           ('gpu_p50', 'GPU ms p50', False), ('cpu_p50', 'CPU ms p50', False), ('over_50ms', 'frames >50ms', False),
           ('thermal_end', 'thermal at end', False))


def load(path):
    scenes = {}
    with open(path, newline='', encoding='utf-8') as f:
        for row in csv.DictReader(f):
            if row['status'] == 'ok':
                scenes.setdefault(row['scene'], []).append(row)
    return scenes


def compare(before, after):
    lines = []
    for scene in sorted(set(before) | set(after)):
        a, b = before.get(scene, []), after.get(scene, [])
        lines.append(f'{scene}  (runs: {len(a)} before, {len(b)} after)')
        if not a or not b:
            lines.append('  no finished run on one side: not compared')
            continue
        for key, label, higher in METRICS:
            x, y = (median(float(r[key]) for r in rows) for rows in (a, b))
            verdict = 'same' if x == y else 'better' if (y > x) == higher else 'worse'
            pct = f' ({(y - x) / x * 100:+.1f}%)' if x else ''
            lines.append(f'  {label:15} {x:8.2f} -> {y:8.2f}{pct}  {verdict}')
    return '\n'.join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('before')
    p.add_argument('after')
    args = p.parse_args()
    print(compare(load(args.before), load(args.after)))


if __name__ == '__main__':
    main()
