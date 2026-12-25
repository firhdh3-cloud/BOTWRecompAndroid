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
TEXTURE_RE = re.compile(
    rf"\[texture-trace\] window {FLOAT}s frame (\d+) kind (\S+) levels (\d+) "
    rf"source {FLOAT}MiB staging {FLOAT}MiB cpu-decode {FLOAT}ms max-level {FLOAT}ms"
)
POWER_RE = re.compile(
    rf"\[power\] {FLOAT} W battery {FLOAT} C soc {FLOAT} C cpu {FLOAT}% "
    rf"mhz (\S+) thermal (-?\d+) headroom {FLOAT} frame (\d+) ab (-?\d+)"
)
GPU_RE = re.compile(
GPU_MODE_RE = re.compile(r"\[gpufloor\] mode (off|on|auto), floor (on|off) \(frame (\d+)\)")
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
CMD_OP_RE = re.compile(
    rf"\[cmdhist\]\s+(\S+)\s+(\d+) a frame,\s+{FLOAT} KB a frame "
    rf"\(data {FLOAT} KB\), largest (\d+) bytes"
)
GPUPROF_RE = re.compile(r"\[gpuprof\]\s+([0-9]+(?:\.[0-9]+)?) ms\s+([0-9]+(?:\.[0-9]+)?)%\s+(.*?)(?:, (\d+) draws)?$")
GPUDRAW_RE = re.compile(r"^draw vs ([0-9a-fA-F]+) fs ([0-9a-fA-F]+) n (\d+) inst (\d+)(?: idx)?$")
ATTACH_RE = re.compile(r"\[gp-attachments\] mark=(\d+) area=(\d+)x(\d+) samples=(\d+) slots=(\d+) dropped=([0-9a-fA-F]+) active=([0-9a-fA-F]+) load=([0-9a-fA-F]+) clear=([0-9a-fA-F]+) store=([0-9a-fA-F]+) folded=(\d+) full=([0-9a-fA-F]+) partial=([0-9a-fA-F]+) formats=(.*)$")
CBUF_RE = re.compile(r"\[cbuf\] fixed (\d+) x ([0-9]+(?:\.[0-9]+)?) KB, dynamic (\d+) x ([0-9]+(?:\.[0-9]+)?) KB; copied ([0-9]+(?:\.[0-9]+)?) MB; in place, patched (\d+)")
DYNRES_RE = re.compile(r"\[dynres\] ([0-9]+(?:\.[0-9]+)?) -> ([0-9]+(?:\.[0-9]+)?) \(frame ([0-9]+(?:\.[0-9]+)?) ms, gpu ([0-9]+(?:\.[0-9]+)?) ms\)")
POST_RE = re.compile(r"\[post\] scene (\d+)x(\d+) -> fsr1 (\d+)x(\d+) \(format (\d+)\)")
FX_RE = re.compile(r"\[fx\] ([^:]+): its draws found \(fs ([0-9a-fA-F]+)\)")

RENDER_STATS_RE = re.compile(
    rf"(\d+) draws, (\d+) skipped, (\d+) passes, (\d+) dispatches "
    rf"\((\d+) chained\), (\d+) flushes, wait {FLOAT}ms, compile (\d+) "
    rf"\(waited {FLOAT}ms\), fbcopy (\d+) \({FLOAT} MPix, read (\d+), breaks (\d+)\), "
    rf"upload {FLOAT}MB, binds (\d+) pipe (\d+) sets"
    rf"(?:, skipped effects (\d+), shaders (\d+), shader-hash (\d+), pipelines (\d+))?"
)


WRITEBACK_RE = re.compile(
    r"\[vk\] write-back (small|large) slots full \((\d+) so far; slot (\d+)/(\d+)\): "
    r"(waiting for|dropped, not waiting for) the GPU \(submission (\d+)\)"
)
MEM_PRESSURE_RE = re.compile(
    r"\[vk\] texture memory pressure (entered|cleared) \(MemAvailable (\d+) MB\)"
)



def mean(rows, index):
    values = [row[index] for row in rows]
    return statistics.fmean(values) if values else None


def fmt(value, suffix=""):
    return "n/a" if value is None else f"{value:.2f}{suffix}"


def analyze(text: str) -> str:
    pace, texture, power, gpu, hitches, cmdhist, cmdops, render_stats, writebacks, pressure, gpuprof, attachments, cbuf, dynres, post, effects, gpu_modes = [], [], [], [], [], [], [], [], [], [], [], [], [], [], [], [], []
    for line in text.splitlines():
        m = PACE_RE.search(line)
        if m:
            values = [float(m.group(i)) for i in range(1, 6)]
            extra = m.group(6, 7, 8, 9, 10, 11)
            if extra[0] is not None:
                values += [int(extra[0]), int(extra[1]), *[float(v) for v in extra[2:5]], int(extra[5])]
            pace.append(values)
        m = TEXTURE_RE.search(line)
        if m:
            texture.append((float(m.group(1)), m.group(3), int(m.group(4)),
                            float(m.group(5)), float(m.group(6)), float(m.group(7)), float(m.group(8))))
        m = POWER_RE.search(line)
        if m:
            power.append((float(m.group(1)), float(m.group(2)), float(m.group(3)),
                          float(m.group(4)), m.group(5), int(m.group(6)), float(m.group(7))))
        m = GPU_RE.search(line)
        if m:
            gpu.append((int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4)), int(m.group(5))))
        m = GPU_MODE_RE.search(line)
        if m:
            gpu_modes.append((m.group(1), m.group(2), int(m.group(3))))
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
        m = GPUPROF_RE.search(line)
        if m:
            gpuprof.append((float(m.group(1)), float(m.group(2)), m.group(3).strip(),
                            int(m.group(4) or 0)))
        m = ATTACH_RE.search(line)
        if m:
            attachments.append((int(m.group(1)), int(m.group(2)), int(m.group(3)),
                                int(m.group(4)), int(m.group(5)),
                                *[int(m.group(i), 16) for i in range(6, 11)],
                                int(m.group(11)), int(m.group(12), 16), int(m.group(13), 16), m.group(14)))
        m = CBUF_RE.search(line)
        if m:
            cbuf.append((int(m.group(1)), float(m.group(2)), int(m.group(3)),
                         float(m.group(4)), float(m.group(5)), int(m.group(6))))
        m = DYNRES_RE.search(line)
        if m:
            dynres.append(tuple(float(m.group(i)) for i in range(1, 5)))
        m = POST_RE.search(line)
        if m:
            post.append(tuple(int(m.group(i)) for i in range(1, 6)))
        m = FX_RE.search(line)
        if m:
            effects.append((m.group(1).strip(), m.group(2).lower()))
        m = RENDER_STATS_RE.search(line)
        if m:
            render_stats.append((int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)),
                                 int(m.group(5)), int(m.group(6)), float(m.group(7)), int(m.group(8)),
                                 float(m.group(9)), int(m.group(10)), float(m.group(11)), int(m.group(12)),
                                 int(m.group(13)), float(m.group(14)), int(m.group(15)), int(m.group(16)),
                                 *[int(m.group(i) or 0) for i in range(17, 21)]))
        m = WRITEBACK_RE.search(line)
        if m:
            writebacks.append((m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5), int(m.group(6))))
        m = MEM_PRESSURE_RE.search(line)
        if m:
            pressure.append((m.group(1), int(m.group(2))))

    out = ["Adreno 710 runtime diagnostic summary"]
    if pace:
        out.append(f"Frame samples: {len(pace)}")
        out.append("  average period/busy/exec/texture-check: " +
                   "/".join(fmt(mean(pace, i), " ms") for i in range(4)))
        # [pace] period is the measured interval between presented frames, not
        # the configured target. Report tail latency and deadline compliance so
        # a good average cannot hide recurring frame-time spikes.
        periods = sorted(row[0] for row in pace)
        def percentile(values, p):
            return values[max(0, min(len(values) - 1, int((len(values) * p + 0.999999)) - 1))]
        limit_ms = 1000.0 / 30.0
        tolerance_ms = 1.0  # absorb timer quantization; shared with success_rate_30fps.py
        within = sum(value <= limit_ms + tolerance_ms for value in periods)
        out.append(
            f"  30 FPS pacing: {within}/{len(periods)} intervals "
            f"({within * 100.0 / len(periods):.1f}%) within {limit_ms + tolerance_ms:.2f} ms "
            f"(30 FPS deadline + {tolerance_ms:.2f} ms timer tolerance); "
            f"p95/p99 {percentile(periods, 0.95):.2f}/{percentile(periods, 0.99):.2f} ms"
        )
        detailed = [row for row in pace if len(row) >= 11]
        if detailed:
            out.append("  average game/render/GPU: " +
                       "/".join(fmt(mean(detailed, i), " ms") for i in (7, 8, 9)))
            avg_period, avg_gpu, avg_game, avg_render, avg_exec = (
                mean(detailed, 0), mean(detailed, 9), mean(detailed, 7), mean(detailed, 8), mean(detailed, 3)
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

    if gpuprof:
        totals = {}
        for ms, _pct, label, draws in gpuprof:
            item = totals.setdefault(label, [0.0, 0])
            item[0] += ms
            item[1] += draws
        out.append(f"GPU pass/draw profile rows: {len(gpuprof)}; summed row time {sum(r[0] for r in gpuprof):.2f} ms")
        out.append("  most expensive labels (aggregated across repeated rows):")
        for label, (ms, draws) in sorted(totals.items(), key=lambda item: item[1][0], reverse=True)[:8]:
            out.append(f"    {ms:.3f} ms, {draws} draws: {label}")
        shader_totals = {}
        for ms, _pct, label, draws in gpuprof:
            match = GPUDRAW_RE.match(label)
            if match:
                key = (match.group(1), match.group(2))
                item = shader_totals.setdefault(key, [0.0, 0, 0])
                item[0] += ms
                item[1] += draws
                item[2] += int(match.group(3)) * int(match.group(4)) * draws
        if shader_totals:
            out.append("  draw shader pairs by GPU time (n is vertex/index elements per instance):")
            for (vs, fs), (ms, draws, elements) in sorted(shader_totals.items(), key=lambda item: item[1][0], reverse=True)[:8]:
                out.append(f"    {ms:.3f} ms, {draws} draws, {elements} elements: VS {vs} / FS {fs}")
    else:
        out.append("GPU pass/draw profile: none ([gpuprof] rows absent).")

    if attachments:
        out.append(f"GPU attachment samples: {len(attachments)}; masks show per-slot operations (load/clear/store) and pass folding:")
        for row in attachments[-24:]:
            mark, w, h, samples, slots, dropped, active, load, clear, store, folded, full, partial, formats = row
            out.append(f"  mark {mark}: {w}x{h} samples {samples} slots {slots}; load=0x{load:x} clear=0x{clear:x} store=0x{store:x}; folded={folded} full=0x{full:x} partial=0x{partial:x}; dropped=0x{dropped:x} active=0x{active:x}")
    else:
        out.append("GPU attachment samples: none ([gp-attachments] lines absent; enable LARECOMP_GPUPROF_ATTACHMENTS=1).")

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

    if power:
        out.append(f"Power samples: {len(power)}; battery temp avg/max "
                   f"{fmt(mean(power, 1), ' C')}/{max(r[1] for r in power):.1f} C; "
                   f"SoC temp avg/max {fmt(mean(power, 2), ' C')}/{max(r[2] for r in power):.1f} C; "
                   f"CPU load avg {fmt(mean(power, 3), '%')}; latest cluster MHz {power[-1][4]}; "
                   f"latest thermal/headroom {power[-1][5]}/{power[-1][6]:.2f}")
    else:
        out.append("Power/thermal samples: none ([power] lines absent).")

    if gpu_modes:
        mode, floor, frame = gpu_modes[-1]
        out.append(f"GPU floor policy: mode {mode}, floor {floor} (last mode record at frame {frame}); this is policy state, not measured GPU frequency.")
    else:
        out.append("GPU floor policy: no [gpufloor] mode records.")

    if gpu:
        if gpu[-1][0] < 0:
            out.append(f"GPU clock samples: {len(gpu)}; latest clock unreadable (-1), floor {gpu[-1][1]}, "
                       f"mode {gpu[-1][2]}, missed frames {gpu[-1][3]}, beats {gpu[-1][4]}; this does not prove whether the hardware clock rose.")
        else:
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

    if post:
        scenes = sorted({(row[0], row[1]) for row in post})
        outputs = sorted({(row[2], row[3]) for row in post})
        scene_text = ", ".join(str(w) + "x" + str(h) for w, h in scenes)
        output_text = ", ".join(str(w) + "x" + str(h) for w, h in outputs)
        out.append(f"Render-scale samples: {len(post)}; internal scene sizes: {scene_text}; output sizes: {output_text}")
    else:
        out.append("Render-scale samples: none ([post] scene lines absent).")
    if dynres:
        out.append(f"Dynamic-resolution changes: {len(dynres)}; latest scale {dynres[-1][1]:.2f}; latest frame/GPU {dynres[-1][2]:.1f}/{dynres[-1][3]:.1f} ms")
    else:
        out.append("Dynamic-resolution changes: none ([dynres] lines absent).")
    if effects:
        out.append("Detected effect fragment shaders: " + ", ".join(name + "=" + shader for name, shader in effects))
    if cbuf:
        out.append(f"Constant-buffer copy windows: {len(cbuf)}; average copied {mean(cbuf, 4):.2f} MB/window; "
                   f"fixed {mean(cbuf, 0):.1f} binds x {mean(cbuf, 1):.2f} KB, dynamic {mean(cbuf, 2):.1f} binds x {mean(cbuf, 3):.2f} KB; "
                   f"in-place patched {sum(row[5] for row in cbuf)}")
    else:
        out.append("Constant-buffer copy stats: none ([cbuf] lines absent; enable LARECOMP_LOG_CBUF_BYTES=1).")

    if render_stats:
        out.append(f"Renderer-stat windows: {len(render_stats)}; average GPU wait {mean(render_stats, 6):.1f} ms, "
                   f"shader-build wait {mean(render_stats, 8):.1f} ms, feedback copies {mean(render_stats, 9):.1f}, "
                   f"feedback-copy traffic {mean(render_stats, 10):.1f} MPix/window")
        out.append(f"  latest renderer stats: {render_stats[-1][0]} draws, {render_stats[-1][2]} passes, "
                   f"{render_stats[-1][6]:.0f} ms wait, {render_stats[-1][9]} feedback copies "
                   f"({render_stats[-1][10]:.1f} MPix), {render_stats[-1][13]:.1f} MB upload")
        if any(row[16] or row[17] or row[18] or row[19] for row in render_stats):
            latest = render_stats[-1]
            out.append("  latest skipped draws by cause: "
                       f"effects {latest[16]}, shader-not-ready {latest[17]}, "
                       f"shader-hash filter {latest[18]}, pipeline-not-ready {latest[19]}")
    else:
        out.append("Renderer stats: none (renderer_stats text absent).")

    if writebacks:
        out.append(f"Write-back ring-full events: {len(writebacks)} log records")
        for kind in ("small", "large"):
            rows = [row for row in writebacks if row[0] == kind]
            if rows:
                last = rows[-1]
                waiting = sum(row[4] == "waiting for" for row in rows)
                dropped = sum(row[4] == "dropped, not waiting for" for row in rows)
                out.append(f"  {kind}: latest {last[2]}/{last[3]} slots occupied, cumulative full count {last[1]}, "
                           f"{waiting} wait records, {dropped} drop records")
        if any(row[4] == "waiting for" for row in writebacks):
            out.append("  signal: write-back ring exhaustion explicitly waited for GPU completion; compare small vs large pool before resizing either.")
    else:
        out.append("Write-back ring: no pool-specific full-slot records.")

    if pressure:
        entered = [mb for state, mb in pressure if state == "entered"]
        out.append(f"Texture memory pressure transitions: {len(pressure)}; "
                   f"{len(entered)} entered, {sum(state == 'cleared' for state, _ in pressure)} cleared")
        if entered:
            out.append(f"  lowest MemAvailable at pressure entry: {min(entered)} MB")
    else:
        out.append("Texture memory pressure: no transition records.")

    if not (pace or texture or power or gpu or hitches or cmdhist or render_stats or writebacks or pressure or gpuprof or attachments or cbuf or dynres or post or effects or gpu_modes):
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
