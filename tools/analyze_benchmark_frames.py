#!/usr/bin/env python3
"""Analyze detailed benchmark frames.csv counter deltas."""
import argparse, csv, math, statistics
from collections import Counter
from pathlib import Path

LABELS = {
 "build_wait_ns":"pipeline/shader build wait", "gpu_wait_ns":"GPU wait",
 "bc_decode_ns":"BC texture decode", "astc_decode_ns":"ASTC texture decode",
 "texture_upload_ns":"texture upload", "file_ns":"file reads",
 "pipeline_evict_ns":"pipeline eviction", "render_queue_wait_ns":"render queue wait",
 "texture_sample_hash_ns":"texture sample hashing", "texture_full_hash_ns":"texture full hashing",
 "maxwell_translate_ns":"Maxwell translation", "spirv_compile_ns":"SPIR-V compilation",
 "pipeline_create_ns":"pipeline creation",
}
def num(row,key,default=None):
 try: v=float(row.get(key,""))
 except (TypeError,ValueError,OverflowError): return default
 return v if math.isfinite(v) else default

def analyze(path):
 with path.open(newline="",encoding="utf-8-sig",errors="replace") as f:
  reader=csv.DictReader(f); fields=set(reader.fieldnames or [])
  missing=sorted({"frame","window","period_ms","likely_cause","thermal_status"}-fields)
  if missing: return "Unsupported benchmark frames.csv; missing columns: "+", ".join(missing)
  rows=list(reader)
 measured=[r for r in rows if (r.get("window") or "").strip() in ("1","true","True")]
 if not measured: return "No measured-window rows found (window=1)."
 valid=[(r,num(r,"period_ms")) for r in measured]
 invalid=sum(v is None or v<=0 for _,v in valid)
 valid=[(r,v) for r,v in valid if v is not None and v>0]
 if not valid: return f"Measured rows found ({len(measured)}), but none has a valid positive period_ms."
 periods=sorted(v for _,v in valid)
 over=[(r,v) for r,v in valid if (r.get("over_budget") or "").strip() in ("1","true","True")]
 causes=Counter((r.get("likely_cause") or "unclassified").strip() or "unclassified" for r,_ in over)
 totals=Counter()
 for r,_ in valid:
  for col in LABELS:
   value=num(r,col,0) or 0
   if value>0: totals[col]+=value
 out=[
  "BOTWRecompAndroid detailed benchmark-frame analysis",
  f"Measured-window rows: {len(measured)}; valid timing rows: {len(valid)}; invalid rows: {invalid}",
  f"30 FPS ceiling (<= 34.33 ms): {sum(v<=1000/30+1 for _,v in valid)}/{len(valid)} ({100*sum(v<=1000/30+1 for _,v in valid)/len(valid):.1f}%)",
  f"Frame period p50/p95/p99: {statistics.median(periods):.2f}/{periods[math.ceil(.95*len(periods))-1]:.2f}/{periods[math.ceil(.99*len(periods))-1]:.2f} ms",
  f"Frames over benchmark-selected budget: {len(over)}/{len(valid)}",
 ]
 if causes:
  out.append("Likely-cause labels on over-budget frames:")
  out.extend(f"  {k}: {v}" for k,v in causes.most_common())
 else: out.append("No measured frame is marked over_budget.")
 out.append("Counter totals across measured frames (milliseconds):")
 ranked=sorted(totals.items(),key=lambda x:x[1],reverse=True)
 out.extend(f"  {LABELS[k]}: {v/1e6:.2f}" for k,v in ranked[:12])
 if not ranked: out.append("  No non-zero counters; benchmark counter instrumentation may not have been active.")
 out.append("Slow-frame details (up to 40):")
 for r,period in sorted(over,key=lambda x:x[1],reverse=True)[:40]:
  vals=sorted(((num(r,k,0) or 0,LABELS[k]) for k in LABELS if (num(r,k,0) or 0)>0),reverse=True)
  top=", ".join(f"{name} {v/1e6:.2f} ms" for v,name in vals[:3]) or "no non-zero stall counter"
  d=num(r,"display_period_ms"); display=f"{d:.2f} ms" if d is not None and d>0 else "unavailable"
  out.append(f"  frame {r.get('frame','?')}: {period:.2f} ms; likely_cause={r.get('likely_cause') or 'unclassified'}; top={top}; thermal_status={r.get('thermal_status','-1')}; thermal_headroom={r.get('thermal_headroom') or 'unavailable'}; display_period={display}")
 if len(over)>40: out.append(f"  ... {len(over)-40} additional slow frames omitted.")
 out.append("Limits: likely_cause is a heuristic from per-frame stall counters. Counters can overlap and are not additive; display timing is driver feedback.")
 return "\n".join(out)

def main():
 p=argparse.ArgumentParser(description=__doc__); p.add_argument("csv",type=Path); a=p.parse_args()
 try: print(analyze(a.csv))
 except OSError as e: p.error(str(e))
 return 0
if __name__=="__main__": raise SystemExit(main())
