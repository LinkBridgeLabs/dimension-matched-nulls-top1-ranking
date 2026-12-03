import io
import json
import unittest
from contextlib import redirect_stdout

from screen_audit import get_report
from screen_audit.cli import main


class ReportTests(unittest.TestCase):
    def test_cancer_and_panel_are_independent(self):
        report = get_report("乳腺癌", budget=2)
        self.assertEqual(report["eligible_pairs"], 6)
        self.assertEqual(len(report["candidates"]), 3)
        self.assertEqual(report["benchmark"]["n_queries"], 583)
        single = get_report("breast", budget=1, panel="gdsc_matrix")
        self.assertEqual(report["candidates"], single["candidates"])
        self.assertEqual(single["benchmark"]["n_queries"], 362)
        self.assertEqual(len(get_report("breast", budget=2, positives_only=False)["candidates"]), 6)

    def test_cancer_with_no_pooled_positives_retains_the_denominator(self):
        report = get_report("Glioblastoma", budget=2)
        self.assertGreater(report["eligible_pairs"], 0)
        self.assertEqual(report["candidates"], [])
        self.assertEqual(report["benchmark"]["n_queries"], 583)

    def test_cli_and_python_return_the_same_report(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(main(["report", "--cancer", "乳腺癌", "--budget", "2", "--json"]), 0)
        self.assertEqual(json.loads(output.getvalue()), get_report("breast", budget=2))

    def test_report_rejects_a_text_filter(self):
        with self.assertRaises(ValueError):
            get_report("breast", budget=2, positives_only="False")
