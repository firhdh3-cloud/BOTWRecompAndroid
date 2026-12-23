#!/usr/bin/env python3
"""Summarize Adreno 710 BOTWRecompAndroid runtime diagnostics from a log file."""
from __future__ import annotations

import argparse
import re
import statistics
from pathlib import Path

FLOAT = r"(-?\d+(?:\.\d+)?)"
PACE_RE = re.compile(
    rf"\[pace\] period {FLOAT} blocked {FLOAT} busy {FLOAT} ms exec {FLOAT} tex {FLOAT}"
    rf"(?: interval (-?\d+) slow (-?\d+) game {FLOAT} render {FLOAT} gpu {FLOAT} ab (-?\d+))?"
)
PACE_TRACE_RE = re.compile(
    rf"\[pace-trace\] n (\d+) one (\d+) late-only (\d+) work-over (\d+) "
    rf"forced30 (\d+) period {FLOAT} blocked {FLOAT} game {FLOAT} render {FLOAT} "
    rf"max {FLOAT} avg-step {FLOAT} over (\d+) retry {FLOAT}"
)
TEXTURE_RE = re.compile(
    rf"\[texture-trace\] window {FLOAT}s frame (\d+) kind (\S+) levels (\d+) "
    rf"source {FLOAT}MiB staging {FLOAT}MiB cpu-decode {FLOAT}ms max-level {FLOAT}ms"
)
POWER_RE = re.compile(
    rf"\[power\] {FLOAT} W battery {FLOAT} C soc {FLOAT} C cpu {FLOAT}% "
    rf"mhz (\S+) thermal (-?\d+) headroom {FLOAT} frame (\d+) ab (-?\d+)"
)
DYNRES_RE = re.compile(rf"\[dynres\] {FLOAT} -> {FLOAT} \(frame {FLOAT} ms, gpu {FLOAT} ms\)")
GPU_PROFILE_RE = re.compile(r"\x5Bgpu-profile\x5D (.+)")
GCOPY_TRACE_RE = re.compile(
    rf"\[gcopy-trace\] window {FLOAT}s calls (\d+) load (\d+) store (\d+) "
    rf"bytes {FLOAT} MiB cpu {FLOAT} ms max {FLOAT} ms avg {FLOAT} ms"
)
VK_HEAP_COPY_RE = re.compile(r"\x5Bvk\x5D no heap import: (.+)")
VK_LRZ_OFF_RE = re.compile(r"\x5Bvk\x5D Turnip LRZ off \x28([^\x29]*)\x29(?:, (.*))?")
GPU_RE = re.compile(
    r"\[gpufloor\] clock (-?\d+) MHz, floor ([01]) \(mode (\w+)\), "
    r"(\d+) frames missed in all, (\d+) beats"
)
HITCH_RE = re.compile(
    rf"\[hitch\] frame (\d+): {FLOAT} ms = backend exec {FLOAT} "
    rf"\(of which GPU waits {FLOAT}\) \+ present {FLOAT} \+ other {FLOAT}; "
    r"(\d+) draws, (\d+) submits, compiles (\d+) pending"
)
CMD_TOTAL_RE = re.compile(
    rf"\[cmdhist\] (\d+) lists, (\d+) frames: (\d+) records {FLOAT} KB a frame "
    rf"\({FLOAT} KB of it copied data, header (\d+) bytes\)"
)
JOBQ_SPIN_RE = re.compile(r"\[jobq\] initial worker spin: (\d+) us")
CORE_TURNS_RE = re.compile(r"\[kernel\] threads take turns on cores \(mask\) (0x[0-9a-fA-F]+) \(LARECOMP_CORE_LOCKS\)")
CORE_TURN_PRIO_RE = re.compile(r"\[kernel\] core turns by priority:")
JOBQ_STAT_RE = re.compile(
    r"\[jobq\] last (\d+(?:\.\d+)?) s \(([^)]*)\): "
    r"(\d+) waits for core 0's item, (\d+) empty passes, "
    r"(\d+(?:\.\d+)?) ms in all, longest (\d+(?:\.\d+)?) ms, "
    r"(\d+) over 8 ms, (\d+) over 30 ms"
)
CMD_OP_RE = re.compile(
    rf"\[cmdhist\]\s+(\S+)\s+(\d+) a frame,\s+{FLOAT} KB a frame "
    rf"\(data {FLOAT} KB\), largest (\d+) bytes"
)


def mean(rows, index):
    values = [row[index] for row in rows]
    return statistics.fmean(values) if values else None


def fmt(value, suffix=""):
    return "n/a" if value is None else f"{value:.2f}{suffix}"


def analyze(text: str) -> str:
    pace, pace_trace, texture, power, gpu, hitches, cmdhist, cmdops = [], [], [], [], [], [], [], []
    dynres, gpu_profiles = [], []
    vk_heap_copy, vk_lrz_off = [], []
    gcopy_trace = []
    jobq_spin, jobq_stats = [], []
    core_turn_masks, core_turn_priority = [], False
    for line in text.splitlines():
        m = CORE_TURNS_RE.search(line)
        if m:
            core_turn_masks.append(int(m.group(1), 16))
        if CORE_TURN_PRIO_RE.search(line):
            core_turn_priority = True
        m = JOBQ_SPIN_RE.search(line)
        if m:
            jobq_spin.append(int(m.group(1)))
        m = JOBQ_STAT_RE.search(line)
        if m:
            jobq_stats.append((float(m.group(1)), m.group(2), *[
                int(m.group(i)) for i in (3, 4)
            ], float(m.group(5)), float(m.group(6)), int(m.group(7)), int(m.group(8))))
        m = PACE_RE.search(line)
        if m:
            values = [float(m.group(i)) for i in range(1, 6)]
            extra = m.group(6, 7, 8, 9, 10, 11)
            if extra[0] is not None:
                values += [int(extra[0]), int(extra[1]), *[float(v) for v in extra[2:5]], int(extra[5])]
            pace.append(values)
        m = PACE_TRACE_RE.search(line)
        if m:
            pace_trace.append((int(m.group(1)), int(m.group(2)), int(m.group(3)),
                               int(m.group(4)), int(m.group(5)), *[
                                   float(m.group(i)) for i in range(6, 12)
                               ], int(m.group(12)), float(m.group(13))))
        m = TEXTURE_RE.search(line)
        if m:
            texture.append((float(m.group(1)), m.group(3), int(m.group(4)),
                            float(m.group(5)), float(m.group(6)), float(m.group(7)), float(m.group(8))))
        m = POWER_RE.search(line)
        if m:
            power.append((float(m.group(1)), float(m.group(2)), float(m.group(3)),
                          float(m.group(4)), m.group(5), int(m.group(6)), float(m.group(7))))
        m = DYNRES_RE.search(line)
        if m:
            dynres.append(tuple(float(m.group(i)) for i in range(1, 5)))
        m = GPU_PROFILE_RE.search(line)
        if m:
            gpu_profiles.append(m.group(1))
        m = GCOPY_TRACE_RE.search(line)
        if m:
            gcopy_trace.append((float(m.group(1)), int(m.group(2)), int(m.group(3)),
                                int(m.group(4)), float(m.group(5)), float(m.group(6)),
                                float(m.group(7)), float(m.group(8))))
        m = VK_HEAP_COPY_RE.search(line)
        if m:
            vk_heap_copy.append(m.group(1))
        m = VK_LRZ_OFF_RE.search(line)
        if m:
            vk_lrz_off.append((m.group(1), m.group(2) or ""))
        m = GPU_RE.search(line)
        if m:
            gpu.append((int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4)), int(m.group(5))))
        m = HITCH_RE.search(line)
        if m:
            hitches.append(tuple(float(m.group(i)) for i in range(2, 7)) +
                           tuple(int(m.group(i)) for i in range(7, 10)))
        m = CMD_TOTAL_RE.search(line)
        if m:
            cmdhist.append((int(m.group(1)), int(m.group(2)), int(m.group(3)),
                            float(m.group(4)), float(m.group(5)), int(m.group(6))))
        m = CMD_OP_RE.search(line)
        if m:
            cmdops.append((m.group(1), int(m.group(2)), float(m.group(3)),
                           float(m.group(4)), int(m.group(5))))

    out = ["Adreno 710 runtime diagnostic summary"]
    if pace:
        out.append(f"Frame samples: {len(pace)}")
        out.append("  average period/busy/exec/texture-check: " +
                   "/".join(fmt(mean(pace, i), " ms") for i in range(4)))
        # Older or partially captured [pace] records may omit the extended thread/GPU
        # fields. Aggregate the extended samples independently instead of letting the
        # first short record hide valid measurements later in the same log.
        extended_pace = [row for row in pace if len(row) >= 11]
        if extended_pace:
            def extended_mean(index):
                values = [row[index] for row in extended_pace]
                return statistics.fmean(values) if values else None

            out.append("  average game/render/GPU: " +
                       "/".join(fmt(extended_mean(i), " ms") for i in (7, 8, 9)))
            avg_period, avg_gpu, avg_game, avg_render, avg_exec = (
                extended_mean(0), extended_mean(9), extended_mean(7),
                extended_mean(8), extended_mean(3)
            )
            if avg_period and avg_exec is not None and avg_exec >= avg_period * 0.70:
                out.append("  signal: Vulkan command-list execution/translation is near the frame budget; inspect opcode mix, submits, and render-thread waits.")
            if avg_period and avg_gpu is not None and avg_gpu >= avg_period * 0.70:
                out.append("  signal: GPU time is near the frame budget; inspect GPU-bound effects and clock telemetry.")
            if avg_period and avg_game is not None and avg_game >= avg_period * 0.70:
                out.append("  signal: game-thread work is near the frame budget; inspect CPU/game-thread scheduling.")
            if avg_period and avg_render is not None and avg_render >= avg_period * 0.70:
                out.append("  signal: render-thread work is near the frame budget; inspect command translation and waits.")
    else:
        out.append("Frame samples: none ([pace] lines absent).")

    if pace_trace:
        frames = sum(r[0] for r in pace_trace)
        one = sum(r[1] for r in pace_trace)
        late_only = sum(r[2] for r in pace_trace)
        work_over = sum(r[3] for r in pace_trace)
        weighted = lambda index: sum(r[0] * r[index] for r in pace_trace) / frames if frames else 0.0
        out.append(f"Frame pacing trace windows: {len(pace_trace)}; {frames} frames, "
                   f"late-only {late_only}, work-over {work_over}, forced-30 frames {sum(r[4] for r in pace_trace)}")
        out.append("  weighted period/blocked/game/render: " +
                   "/".join(fmt(weighted(i), " ms") for i in (5, 6, 7, 8)) +
                   f"; max work {max(r[9] for r in pace_trace):.2f} ms")
        if late_only > work_over:
            out.append("  signal: more single-step frames were late despite low measured work; inspect presentation/vsync scheduling before reducing rendering quality.")
        elif work_over > 0:
            out.append("  signal: measured game/render work exceeded the frame budget in some windows; use the per-thread averages to isolate the bottleneck.")
    else:
        out.append("Frame pacing trace: none ([pace-trace] lines absent).")

    if core_turn_masks:
        masks = ", ".join(f"0x{mask:x}" for mask in core_turn_masks)
        out.append(f"CPU core-turn scheduling: enabled in {len(core_turn_masks)} startup record(s), mask(s) {masks}.")
        if any(mask & 0x6 for mask in core_turn_masks):
            out.append("  signal: core turns also serialize guest threads on cores 1-2; compare the same scene with Settings > Switch-style core turns off. This is a scheduling candidate, not proof of the frame-time cause.")
        if core_turn_priority:
            out.append("  priority handoff is enabled for core turns.")
    else:
        out.append("CPU core-turn scheduling: no non-default mask record found (core 0-only is the normal default).")

    if jobq_spin or jobq_stats:
        if jobq_spin:
            out.append("Worker queue initial spin windows: " +
                       ", ".join(f"{value} us" for value in jobq_spin))
        if jobq_stats:
            out.append(f"Worker queue windows: {len(jobq_stats)}; "
                       f"waits {sum(r[2] for r in jobq_stats)}, "
                       f"empty passes {sum(r[3] for r in jobq_stats)}, "
                       f"wait time {sum(r[4] for r in jobq_stats):.1f} ms, "
                       f"longest {max(r[5] for r in jobq_stats):.2f} ms, "
                       f">8 ms {sum(r[6] for r in jobq_stats)}, "
                       f">30 ms {sum(r[7] for r in jobq_stats)}")
            modes = sorted({r[1] for r in jobq_stats})
            out.append("  wait strategy: " + "; ".join(modes))
    else:
        out.append("Worker queue diagnostics: none ([jobq] lines absent).")

    if texture:
        out.append(f"Texture trace windows: {len(texture)}")
        for kind in ("native", "bc-cpu", "astc-cpu"):
            rows = [r for r in texture if r[1] == kind]
            if rows:
                out.append(f"  {kind}: {sum(r[2] for r in rows)} levels, "
                           f"{sum(r[3] for r in rows):.2f} MiB source, "
                           f"{sum(r[4] for r in rows):.2f} MiB staging, "
                           f"{sum(r[5] for r in rows):.2f} ms CPU decode, "
                           f"max level {max(r[6] for r in rows):.2f} ms")
    else:
        out.append("Texture trace: none ([texture-trace] lines absent).")

    if dynres:
        out.append(f"Dynamic-resolution changes: {len(dynres)}; latest scale {dynres[-1][1]:.2f}, "
                   f"range {min(min(r[0], r[1]) for r in dynres):.2f}-{max(max(r[0], r[1]) for r in dynres):.2f}; "
                   f"average frame/GPU at change {mean(dynres, 2):.2f}/{mean(dynres, 3):.2f} ms")
    else:
        out.append("Dynamic-resolution changes: none ([dynres] lines absent).")

    if gpu_profiles:
        out.append(f"GPU optional-effects profile events: {len(gpu_profiles)}")
        for event in gpu_profiles[-6:]:
            out.append(f"  {event}")
    else:
        out.append("GPU optional-effects profile events: none ([gpu-profile] lines absent).")

    if gcopy_trace:
        out.append(f"Guest-memory CPU copy trace windows: {len(gcopy_trace)}; "
                   f"{sum(r[1] for r in gcopy_trace)} calls, "
                   f"{sum(r[2] for r in gcopy_trace)} loads, {sum(r[3] for r in gcopy_trace)} stores, "
                   f"{sum(r[4] for r in gcopy_trace):.2f} MiB copied, "
                   f"{sum(r[5] for r in gcopy_trace):.2f} ms CPU time, "
                   f"max call {max(r[6] for r in gcopy_trace):.2f} ms")
        out.append("  signal: compare CPU copy time with game/render/GPU timings; this trace is opt-in and does not itself imply a bottleneck.")
    if vk_heap_copy:
        out.append("Vulkan guest-memory transport: CPU-copy path active (" + "; ".join(vk_heap_copy[-2:]) + "). This can add CPU/memory-bandwidth cost; the log alone does not prove it is the FPS bottleneck.")
    if vk_lrz_off:
        out.append("Turnip LRZ: disabled (" + "; ".join(reason + (", " + detail if detail else "") for reason, detail in vk_lrz_off[-2:]) + "). Keep this driver policy unchanged until a controlled device A/B test confirms it is safe to enable.")

    if power:
        out.append(f"Power samples: {len(power)}; battery temp avg/max "
                   f"{fmt(mean(power, 1), ' C')}/{max(r[1] for r in power):.1f} C; "
                   f"SoC temp avg/max {fmt(mean(power, 2), ' C')}/{max(r[2] for r in power):.1f} C; "
                   f"CPU load avg {fmt(mean(power, 3), '%')}; latest cluster MHz {power[-1][4]}; "
                   f"latest thermal/headroom {power[-1][5]}/{power[-1][6]:.2f}")
    else:
        out.append("Power/thermal samples: none ([power] lines absent).")

    if gpu:
        out.append(f"GPU clock samples: {len(gpu)}; latest {gpu[-1][0]} MHz, floor {gpu[-1][1]}, "
                   f"mode {gpu[-1][2]}, missed frames {gpu[-1][3]}, beats {gpu[-1][4]}")
    else:
        out.append("GPU clock samples: none ([gpufloor] clock lines absent).")

    if hitches:
        out.append(f"Slow-frame hitch samples: {len(hitches)}; average total/backend/GPU-wait/present/other "
                   + "/".join(fmt(mean(hitches, i), " ms") for i in range(5)))
        out.append(f"  average draws/submits/pending compiles: "
                   f"{mean(hitches, 5):.1f}/{mean(hitches, 6):.1f}/{mean(hitches, 7):.1f}")
        backend = mean(hitches, 1)
        waits = mean(hitches, 2)
        if backend and waits is not None and waits >= backend * 0.30:
            out.append("  signal: GPU waits are a substantial share of slow-frame backend time; inspect fence/queue completion before changing thread scheduling.")
        if mean(hitches, 7) > 0:
            out.append("  signal: shader compiles were pending during slow frames; inspect pipeline prewarming and compile scheduling.")
    else:
        out.append("Hitch breakdown: none ([hitch] lines absent).")

    if cmdhist:
        last = cmdhist[-1]
        out.append(f"Command-list histogram: {last[0]} lists over {last[1]} frames; "
                   f"{last[2]} records/frame, {last[3]:.1f} KB/frame total, "
                   f"{last[4]:.1f} KB/frame copied payload, {last[5]}-byte header")
        if cmdops:
            out.append("  largest command categories by copied bytes:")
            for op, count, total_kb, data_kb, largest in cmdops[-16:]:
                out.append(f"    {op}: {count}/frame, {total_kb:.1f} KB/frame "
                           f"({data_kb:.1f} KB payload), largest {largest} bytes")
    else:
        out.append("Command-list histogram: none ([cmdhist] lines absent).")

    if not (pace or pace_trace or texture or power or gpu or hitches or cmdhist or jobq_spin or jobq_stats or core_turn_masks or dynres or gpu_profiles or vk_heap_copy or vk_lrz_off or gcopy_trace):
        out.append("No recognized diagnostic records found. Enable the runtime diagnostic flags and capture a fresh gameplay log.")
    out.append("This is a measurement summary, not proof of a fix or a guaranteed FPS prediction.")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path, help="BOTWRecompAndroid runtime log")
    args = parser.parse_args()
    try:
        data = args.log.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        parser.error(str(exc))
    print(analyze(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
