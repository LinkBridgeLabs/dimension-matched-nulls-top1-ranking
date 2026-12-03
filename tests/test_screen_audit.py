import csv
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from screen_audit.budget import evaluate_file, get_benchmark
from screen_audit.evidence import get_candidates, list_cancers


class PaperDataTests(unittest.TestCase):
    def test_historical_budget_counts(self):
        for panel, k, tasks, baseline, context in (
            ("all", 1, 583, 207, 191),
            ("all", 2, 583, 317, 336),
            ("gdsc_matrix", 2, 362, 217, 238),
        ):
            with self.subTest(panel=panel, k=k):
                result = get_benchmark(panel, k)
                self.assertEqual(result["n_queries"], tasks)
                self.assertEqual((result["baseline_hits"], result["context_hits"]), (baseline, context))
                self.assertAlmostEqual(result["delta"], (context - baseline) / tasks)

    def test_candidate_coverage_and_modes(self):
        cancers = list_cancers()
        self.assertEqual(sum(len(get_candidates(c)) for c in cancers), 41)
        self.assertEqual(sum(len(get_candidates(c, positives_only=True)) for c in cancers), 8)
        positives = get_candidates("乳腺癌", positives_only=True)
        by_drug = {row["compound"]: row for row in positives}
        self.assertEqual(by_drug["Olaparib"]["positive_evidence"], "both_modes_support")
        self.assertEqual(by_drug["AZD7762"]["positive_evidence"], "one_mode_measured")
        azd = by_drug["AZD1775"]
        self.assertEqual(azd["positive_evidence"], "anchor_only_support")
        self.assertEqual({s["source"] for s in azd["screens"]}, {"GDSC_anchor", "GDSC_matrix"})


class CustomPanelTests(unittest.TestCase):
    def evaluate(self, rows, budget=1):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "predictions.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(("query_id", "cell_id", "panel", "candidate_id", "observed",
                                 "baseline_score", "context_score"))
                writer.writerows(rows)
            return evaluate_file(path, budget, resamples=500, seed=42)

    def task(self, query, cell, observed, baseline, context):
        return [(query, cell, "my_panel", str(i), y, b, c)
                for i, (y, b, c) in enumerate(zip(observed, baseline, context))]

    def test_cutoff_ties_observed_ties_and_one_cell(self):
        # Either of two observed maxima qualifies. With five tied predictions,
        # the exact chance to capture either in two slots is 1 - 3/10.
        rows = self.task("q", "c", [3, 3, 0, 0, 0], [0] * 5, [0, 4, 3, 2, 1])
        result = self.evaluate(rows, budget=2)
        self.assertAlmostEqual(result["baseline_hits"], 0.7)
        self.assertEqual(result["context_hits"], 1)
        self.assertEqual(result["n_observed_ties"], 1)
        self.assertEqual(result["n_baseline_cutoff_ties"], 1)
        self.assertEqual(result["n_context_cutoff_ties"], 0)
        self.assertIsNone(result["ci_low"])
        self.assertIsNone(result["ci_high"])

    def test_invalid_or_insufficient_tasks(self):
        rows = self.task("q", "first", range(5), range(5), range(5))
        mixed_cell = rows + [("q", "second", "my_panel", "sixth", 0, 0, 0)]
        for label, invalid in (("too few candidates", rows[:4]), ("no records", []),
                               ("duplicate", rows + [rows[0]]), ("mixed cells", mixed_cell)):
            with self.subTest(label=label), self.assertRaises(ValueError):
                self.evaluate(invalid)

    @unittest.skipUnless(find_spec("numpy"), "Install NumPy to test the paired bootstrap")
    def test_repeated_cells_preserve_task_weights(self):
        good, bad = [5, 4, 3, 2, 1], [1, 2, 3, 4, 5]
        rows = (self.task("q1", "cell-A", good, bad, good)
                + self.task("q2", "cell-A", good, bad, good)
                + self.task("q3", "cell-B", good, good, bad))
        result = self.evaluate(rows)
        self.assertEqual((result["n_queries"], result["n_cells"]), (3, 2))
        self.assertAlmostEqual(result["delta"], 1 / 3)
        self.assertEqual((result["ci_low"], result["ci_high"]), (-1.0, 1.0))


if __name__ == "__main__":
    unittest.main()
