#!/usr/bin/env python3
import unittest

from analyze_gpuprof import parse, rank

LOG = """12:00:00.000 [gpuprof] 3 marks, 10.00 ms first to last (rows: the work after each mark, until the next)
12:00:00.000 [gpuprof]  6.000 ms  60.0%  pass 0x1a, 12 draws
12:00:00.000 [gpuprof]  4.000 ms  40.0%  present
12:00:05.000 [gpuprof] 3 marks, 20.00 ms first to last (rows: the work after each mark, until the next)
12:00:05.000 [gpuprof]  8.000 ms  40.0%  pass 0x2b
, 9 draws
12:00:05.000 [gpuprof]  2.000 ms  10.0%  pass 0x3c, 1 draws
"""


class GpuProfTests(unittest.TestCase):
    def test_frames_are_averaged_and_ranked(self):
        frames = parse(LOG)
        self.assertEqual([t for t, _ in frames], [10.0, 20.0])
        self.assertEqual(rank(frames), [("pass 0x*", 8.0, 6.0, 10.0), ("present", 2.0, 0.0, 4.0)])

    def test_nothing_to_report(self):
        self.assertEqual(parse("startup only\n"), [])


if __name__ == "__main__":
    unittest.main()
