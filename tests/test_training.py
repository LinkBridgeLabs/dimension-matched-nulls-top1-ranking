import csv
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from screen_audit import evaluate_file, run_training

try:
    import numpy as np
    from screen_audit.training_inputs import prepare_inputs
    from screen_audit.training_model import fit_observed, grouped_splits, observed_metrics
except ImportError:
    prepare_inputs = None


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "training"


@unittest.skipUnless(prepare_inputs, "install the train extra to test model fitting")
class TrainingTests(unittest.TestCase):
    def test_end_to_end_and_held_out_units(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "run"
            args = (EXAMPLE / "responses.csv", EXAMPLE / "expression.csv", output)
            summary = run_training(*args, permutations=2, resamples=40, threads=1,
                                   extra_cv=("lineage", "panel", "anchor"))
            self.assertEqual(summary, json.loads((output / "summary.json").read_text()))
            self.assertEqual((summary["folds"], summary["n_queries"], summary["n_cells"]), (5, 36, 18))
            self.assertEqual(len(summary["metrics"]), 4)
            with (output / "permutation_draws.csv").open() as handle:
                draws = list(csv.DictReader(handle))
            self.assertEqual(len(draws), 8)
            for m in summary["metrics"]:
                values = [float(d["mean_delta"]) for d in draws
                          if (d["metric"], d["comparison"]) == (m["metric"], m["comparison"])]
                count = sum(value >= m["observed_delta"] for value in values)
                self.assertEqual(m["permutation_p_one_sided"], (1 + count) / 3)
            # Manually assign complete donor profiles, including missing values,
            # and refit on the original folds to check the first generated draw.
            inputs = prepare_inputs(args[0], args[1])
            frame = inputs.frame.copy()
            features = inputs.context_features
            profiles = frame.drop_duplicates("depmap_id").set_index("depmap_id")[features]
            rng = np.random.default_rng([summary["permutation_seed"], 1, 0])
            donors = dict(zip(profiles.index, rng.permutation(profiles.index)))
            frame[features] = profiles.loc[frame.depmap_id.map(donors)].to_numpy()
            splits = grouped_splits(frame, "depmap_id", 5)
            shuffled, _ = fit_observed(replace(inputs, frame=frame), splits, threads=1)
            _, expected = observed_metrics(shuffled, resamples=0)
            for m in expected:
                recorded = next(d for d in draws if d["draw"] == "0" and
                                (d["metric"], d["comparison"]) == (m["metric"], m["comparison"]))
                self.assertAlmostEqual(float(recorded["mean_delta"]), m["observed_delta"], places=12)
            for mode, column in [("cell", "cell_id"), ("lineage", "lineage"),
                                 ("panel", "panel"), ("anchor", "anchor")]:
                directory = output if mode == "cell" else output / f"leave_{mode}_out"
                with (directory / "oof_predictions.csv").open() as handle:
                    rows = list(csv.DictReader(handle))
                self.assertEqual(len(rows), 216)
                assignments = {(r[column], r["fold"]) for r in rows}
                self.assertEqual(len(assignments), len({r[column] for r in rows}))
            self.assertEqual(summary["shortlists"][1], evaluate_file(output / "oof_predictions.csv", 2))
            with self.assertRaisesRegex(ValueError, "already exists"):
                run_training(*args)

    def test_standardize_before_exclusions_and_replicate_collapse(self):
        with tempfile.TemporaryDirectory() as tmp:
            responses, expression = Path(tmp) / "responses.csv", Path(tmp) / "expression.csv"
            responses.write_text(
                "panel,cell_id,anchor_id,candidate_id,response,is_composite\n"
                "P,C,A,D,1,0\nP,C,A,D,3,0\nP,C,A,E,5,0\n"
                "P,C,A,F,7,1\nP,unmatched,A,G,9,0\nP,,A,H,11,0\n")
            expression.write_text("cell_id,lineage,G1\nC,L,4.5\n")
            inputs = prepare_inputs(responses, expression)
            self.assertEqual(inputs.summary["raw_response_rows"], 6)
            self.assertEqual(inputs.summary["units_without_expression_row"], 1)
            self.assertEqual(len(inputs.context_features), 1)
            self.assertEqual(len(inputs.frame), 2)
            d = inputs.frame.set_index("partner_entity_id").loc["D"]
            self.assertEqual(d.n_technical_rows, 2)
            self.assertAlmostEqual(d.target_z, (2 - 6) / (14 ** 0.5))

    def test_invalid_inputs_do_not_leave_partial_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "results"
            with self.assertRaisesRegex(ValueError, "folds"):
                run_training(EXAMPLE / "responses.csv", EXAMPLE / "expression.csv",
                             output, folds=1, permutations=1)
            self.assertFalse(output.exists())
