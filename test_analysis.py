"""Run with python -m unittest -v. No CSV required."""
import unittest
from copy import deepcopy
from analysis import (pd, partition, analyse_chunk, merge_results, correct_result,
                      run_sequential_analysis, run_parallel_analysis)
from benchmark import summary


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame(dict(vendor_id=[1, 1, 1, 2, 2],
                                    passenger_count=[1, 0, 1, 1, 3],
                                    trip_duration=[10, 20, 90, 5, 100]))
        self.expected = dict(row_count=5, trip_duration_average=45.0,
                             trip_duration_min=5, trip_duration_max=100,
                             vendor_counts={"1": 3, "2": 2},
                             passenger_counts={"0": 1, "1": 3, "3": 1},
                             vendor_mean_duration={"1": 40.0, "2": 52.5})

    def test_sequential(self):
        self.assertEqual(run_sequential_analysis(self.df), self.expected)

    def test_uneven_partitions_cover_every_row_once(self):
        for n in range(1, 22):
            for w in range(1, n+1):
                parts = partition(pd.DataFrame({"i": range(n)}), w)
                sizes = list(map(len, parts))
                self.assertEqual([x for p in parts for x in p.index], list(range(n)))
                self.assertLessEqual(max(sizes)-min(sizes), 1)
                self.assertEqual(len(parts), w)

    def test_weighted_mean_and_missing_vendor(self):
        parts = [analyse_chunk(x) for x in partition(self.df, 2)]
        self.assertEqual(merge_results(parts[::-1]), self.expected)
        self.assertNotEqual((15+90)/2, self.expected["vendor_mean_duration"]["1"])

    def test_singletons(self):
        for w in [1, 5]:
            self.assertEqual(merge_results([analyse_chunk(x) for x in partition(self.df,w)]),
                             self.expected)

    def test_real_spawn_pool(self):
        self.assertEqual(run_parallel_analysis(self.df, 2), self.expected)

    def test_reject_empty_partition(self):
        for w in (0, -1, 6):
            with self.assertRaises(ValueError):
                partition(self.df, w)
        with self.assertRaises(ValueError):
            partition(self.df.iloc[:0], 1)

    def test_detect_wrong_outputs(self):
        for key, val in self.expected.items():
            bad = deepcopy(self.expected)
            if isinstance(val, dict):
                bad[key][next(iter(val))] += 1
            else:
                bad[key] += 1
            self.assertFalse(correct_result(bad, self.expected), key)
        bad = deepcopy(self.expected)
        del bad["vendor_mean_duration"]["2"]
        self.assertFalse(correct_result(bad, self.expected))

    def test_metrics_and_warmup(self):
        rows = [dict(rows=5, mode=m, workers=w, run=r, correct=True, ms=ms)
                for m,w,ts in [("sequential",1,[1,8,12]), ("fresh",2,[999,19,21])]
                for r,ms in enumerate(ts)]
        x = next(i for i in summary(rows) if i["mode"] == "fresh")
        self.assertEqual((x["passed"],x["mean_ms"],x["speedup"],x["efficiency_pct"]),
                         (2,20,0.5,25))


if __name__ == "__main__":
    unittest.main()
