"""Check the primary ranker against its archived dimension-matched permutations.

The CSVs are the ranker rows from the two identically named files under
partner_level_reproducibility/outputs/ in the manuscript's Supplementary Data.
The observed differences and their confidence intervals were computed in the
original analysis. This example recomputes the null means and permutation p
values from the individual archived draws. It needs only Python's standard library.
"""

import argparse
import csv
import math
from pathlib import Path
from statistics import fmean


HERE = Path(__file__).resolve().parent
METRICS = ("ndcg_at_5", "pairwise_accuracy")


def read_rows(name):
    with (HERE / name).open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if any(row["comparison"] != "ranker" or row["metric"] not in METRICS for row in rows):
        raise ValueError(f"Unexpected comparison or metric in {name}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lang", choices=("en", "zh"), default="en",
                        help="select the output language (default: en)")
    chinese = parser.parse_args().lang == "zh"
    observed = read_rows("control_permutation_summary.csv")
    draws = read_rows("control_permutation_null_draws.csv")
    if sorted(row["metric"] for row in observed) != sorted(METRICS):
        raise ValueError("Expected one observed result per metric")

    print("指标 | 实测增益 | 置换均值 | ≥ 实测增益的次数/总置换次数 | 单侧 p 值" if chinese else
          "Metric | Observed gain | Null mean | Draws >= observed / total | One-sided p")
    for row in observed:
        metric = row["metric"]
        selected = [draw for draw in draws if draw["metric"] == metric]
        if (int(row["n_permutations"]) != 200 or
                sorted(int(draw["draw"]) for draw in selected) != list(range(200)) or
                any(int(draw["n_paired_queries"]) != 583 for draw in selected)):
            raise ValueError(f"Expected draws 0 through 199, each covering 583 queries, for {metric}")

        values = [float(draw["mean_delta"]) for draw in selected]
        gain = float(row["observed_delta"])
        if not math.isfinite(gain) or not all(math.isfinite(value) for value in values):
            raise ValueError(f"Expected finite observed and permutation gains for {metric}")
        null_mean = fmean(values)
        exceed = sum(value >= gain for value in values)
        p_value = (exceed + 1) / (len(values) + 1)
        if (not math.isclose(null_mean, float(row["null_mean"]), rel_tol=0, abs_tol=1e-12) or
                not math.isclose(p_value, float(row["permutation_p_one_sided"]), rel_tol=0, abs_tol=1e-12)):
            raise ValueError(f"Recomputed statistics differ from the archived summary for {metric}")

        print(f"{metric} | {gain:+.5f} | {null_mean:+.5f} | {exceed}/{len(values)} | {p_value:.8f}")
    print("两个指标的置换均值和单侧 p 值均与归档结果一致。" if chinese else
          "Null means and one-sided p values match the archived results for both metrics.")


if __name__ == "__main__":
    main()
