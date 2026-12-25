#!/usr/bin/env python3
import csv, tempfile, unittest
from pathlib import Path
from analyze_benchmark_frames import analyze
FIELDS=["frame","window","period_ms","over_budget","likely_cause","thermal_status","thermal_headroom","display_period_ms","build_wait_ns","gpu_wait_ns","bc_decode_ns","astc_decode_ns","texture_upload_ns","file_ns","pipeline_evict_ns","render_queue_wait_ns","texture_sample_hash_ns","texture_full_hash_ns","maxwell_translate_ns","spirv_compile_ns","pipeline_create_ns"]
class TestBenchmarkAnalyzer(unittest.TestCase):
 def make(self,rows):
  f=tempfile.NamedTemporaryFile("w",newline="",encoding="utf-8",suffix=".csv",delete=False)
  with f: w=csv.DictWriter(f,fieldnames=FIELDS); w.writeheader(); w.writerows(rows)
  self.addCleanup(lambda:Path(f.name).unlink(missing_ok=True)); return Path(f.name)
 def test_measured_counters_and_thermal(self):
  p=self.make([{"frame":1,"window":0,"period_ms":80,"over_budget":1,"likely_cause":"pipeline_wait","build_wait_ns":90000000},{"frame":2,"window":1,"period_ms":50,"over_budget":1,"likely_cause":"gpu_wait","gpu_wait_ns":22000000,"build_wait_ns":3000000,"thermal_status":3,"thermal_headroom":.88,"display_period_ms":50},{"frame":3,"window":1,"period_ms":30,"over_budget":0,"texture_upload_ns":5000000}])
  r=analyze(p); self.assertIn("Measured-window rows: 2",r); self.assertIn("gpu_wait: 1",r); self.assertIn("GPU wait: 22.00",r); self.assertIn("thermal_status=3",r); self.assertNotIn("frame 1:",r)
 def test_no_window(self):
  self.assertIn("No measured-window rows",analyze(self.make([{"frame":1,"window":0,"period_ms":50}])))
 def test_unrelated_csv(self):
  p=Path(tempfile.mktemp(suffix=".csv")); p.write_text("frame,period_ms\\n1,40\\n",encoding="utf-8")
  self.addCleanup(lambda:p.unlink(missing_ok=True))
  self.assertIn("missing columns",analyze(p))
if __name__=="__main__": unittest.main()
