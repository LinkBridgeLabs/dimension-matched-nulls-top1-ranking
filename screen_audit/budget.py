"""Compare top-one or top-two hit rates on identical held-out ranking tasks."""

import csv
import math
from collections import defaultdict
from importlib.resources import files

from .errors import InputError

DEFAULT_RESAMPLES = 5000
DEFAULT_SEED = 20261202
BENCHMARK_PANELS = ("all", "gdsc_anchor", "gdsc_matrix", "almanac")
COLUMNS = (
    "query_id", "cell_id", "panel", "candidate_id",
    "observed", "baseline_score", "context_score",
)


def _check_budget(budget):
    if type(budget) is not int or budget not in (1, 2):
        raise ValueError("budget must be the integer 1 or 2")


def _normalize_panel(panel):
    if not isinstance(panel, str) or not panel.strip():
        raise InputError("panel must be a nonempty screen name", "筛选面板名称不能为空。")
    return panel.strip().lower()


def get_benchmark(panel: str, budget: int) -> dict:
    """Load the verified historical grouped-cell, five-fold benchmark summary."""
    _check_budget(budget)
    panel = _normalize_panel(panel)
    if panel not in BENCHMARK_PANELS:
        raise ValueError("Unknown historical panel. Use " + ", ".join(BENCHMARK_PANELS))
    numeric_floats = (
        "baseline_hits", "context_hits", "baseline_rate", "context_rate",
        "delta", "ci_low", "ci_high",
    )
    data = files(__package__).joinpath("data").joinpath("budget_benchmark.csv")
    with data.open("r", encoding="utf-8", newline="") as handle:
        for record in csv.DictReader(handle):
            if record["panel"] == panel and int(record["budget"]) == budget:
                result = {"panel": panel}
                for name, raw in record.items():
                    if name != "panel":
                        result[name] = float(raw) if name in numeric_floats else int(raw)
                result["notes"] = [
                    "Historical hits refer to the best measured candidate in each task.",
                ]
                if panel != "all":
                    result["notes"].append("Source-specific results are exploratory.")
                return result
    raise RuntimeError("The packaged benchmark table is incomplete.")


def _hit_at_budget(scores, best, budget):
    """Return expected hit and cutoff-tie flag; all tied best outcomes qualify."""
    cutoff = sorted(scores, reverse=True)[budget - 1]
    above = sum(score > cutoff for score in scores)
    tied = sum(score == cutoff for score in scores)
    slots = budget - above
    cutoff_tie = tied > slots
    if any(score > cutoff and is_best for score, is_best in zip(scores, best)):
        return 1.0, cutoff_tie
    best_at_cutoff = sum(score == cutoff and is_best for score, is_best in zip(scores, best))
    miss_ways = math.comb(tied - best_at_cutoff, slots)
    total_ways = math.comb(tied, slots)
    return (total_ways - miss_ways) / total_ways, cutoff_tie


def _paired_interval(cells, resamples, seed):
    if len(cells) < 2:
        return None, None
    try:
        import numpy as np
    except ImportError as error:
        raise InputError(
            "Install NumPy for the paired cell-cluster bootstrap "
            "(python -m pip install numpy).",
            "按细胞系成组进行配对自助抽样需要 NumPy。请运行 python -m pip install numpy。"
        ) from error
    counts = np.array([cells[key][0] for key in sorted(cells)], dtype=np.int64)
    differences = np.array([cells[key][1] for key in sorted(cells)])
    rng = np.random.default_rng(seed)
    n_cells = len(counts)
    # Cap each batch of sampled indices for large user-supplied panels.
    batch_size = max(1, min(256, 1_000_000 // n_cells))
    estimates = []
    for start in range(0, resamples, batch_size):
        size = min(batch_size, resamples - start)
        draw = rng.integers(0, n_cells, (size, n_cells))
        boot_delta = differences[draw].sum(axis=1) / counts[draw].sum(axis=1)
        estimates.extend(boot_delta)
    low, high = np.percentile(estimates, [2.5, 97.5])
    return float(low), float(high)


def _check_headings(headings, required):
    headings = headings or []
    missing = [name for name in required if name not in headings]
    if missing:
        columns = ", ".join(missing)
        raise InputError(f"Missing CSV columns: {columns}", f"CSV 缺少必需列：{columns}")
    if len(headings) != len(set(headings)):
        raise InputError("CSV column names must be unique", "CSV 中的列名不能重复。")


def _read_tasks(rows):
    """Group (line number, record) pairs from either input format."""
    queries = {}
    for line, row in rows:
        if None in row or any(row[col] is None or not row[col].strip() for col in COLUMNS):
            raise InputError(f"Missing value or unexpected extra field on CSV line {line}",
                             f"CSV 第 {line} 行存在缺失值或多余字段。")
        query, cell, panel, candidate = (row[col].strip() for col in COLUMNS[:4])
        panel = panel.lower()
        try:
            outcome = tuple(float(row[col]) for col in COLUMNS[4:])
        except ValueError as error:
            raise InputError(f"Invalid numeric value on CSV line {line}",
                             f"CSV 第 {line} 行包含无效数值。") from error
        if not all(math.isfinite(number) for number in outcome):
            raise InputError(f"Scores and observed response must be finite on CSV line {line}",
                             f"CSV 第 {line} 行的模型得分和实测反应值均须为有限数值。")
        if query not in queries:
            queries[query] = (cell, panel, {})
        assigned_cell, assigned_panel, candidates = queries[query]
        if (cell, panel) != (assigned_cell, assigned_panel):
            raise InputError(f"Query {query!r} spans multiple cells or panels on CSV line {line}",
                             f"CSV 第 {line} 行的任务 {query!r} 对应多个细胞系或筛选面板。")
        if candidate in candidates:
            raise InputError(f"Duplicate candidate {candidate!r} in query {query!r}",
                             f"任务 {query!r} 中有重复的候选化合物 {candidate!r}。")
        candidates[candidate] = outcome
    return queries


def evaluate_file(path, budget: int, *, panel=None, resamples=DEFAULT_RESAMPLES,
                  seed=DEFAULT_SEED) -> dict:
    """Evaluate a CSV of held-out observations and two scores (larger ranks first).

    Use one row per unique candidate in a source-cell-anchor task. Each task with
    at least five candidates receives equal weight. Tied observed maxima are all
    valid hits. At a tied prediction cutoff the hit is the exact expected value
    over uniform selections without replacement. The paired interval resamples
    entire cell IDs, retaining all included tasks for each sampled cell. The
    caller is responsible for supplying genuinely held-out predictions.
    """
    with open(path, encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        try:
            _check_headings(reader.fieldnames, COLUMNS)
            rows = ((reader.line_num, row) for row in reader)
            return _evaluate_rows(rows, budget, panel=panel, resamples=resamples, seed=seed)
        except csv.Error as error:
            raise InputError(f"Invalid CSV near line {reader.line_num}: {error}",
                             f"CSV 第 {reader.line_num} 行附近的格式有误，请检查分隔符和引号。") from error


def _evaluate_rows(rows, budget, *, panel=None, resamples=DEFAULT_RESAMPLES, seed=DEFAULT_SEED):
    _check_budget(budget)
    if type(resamples) is not int or resamples < 2:
        raise ValueError("resamples must be an integer of at least 2")
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    selected_panel = "all" if panel is None else _normalize_panel(panel)
    queries = _read_tasks(rows)
    panels = sorted({source for _, source, _ in queries.values()})
    if panels and selected_panel != "all" and selected_panel not in panels:
        available = ", ".join(panels)
        raise InputError(f"Unknown panel {selected_panel!r} in this file. Available: {available}",
                         f"文件中没有筛选面板 {selected_panel!r}。可选面板：{available}")
    cells = defaultdict(lambda: [0, 0.0])
    n_queries = excluded = observed_ties = baseline_ties = context_ties = 0
    baseline_hits = context_hits = 0.0
    for query in sorted(queries):
        cell, source, candidates = queries[query]
        if selected_panel != "all" and source != selected_panel:
            continue
        if len(candidates) < 5:
            excluded += 1
            continue
        observed, baseline, context = zip(*candidates.values())
        maximum = max(observed)
        best = [score == maximum for score in observed]
        baseline_hit, baseline_tie = _hit_at_budget(baseline, best, budget)
        context_hit, context_tie = _hit_at_budget(context, best, budget)
        baseline_hits += baseline_hit
        context_hits += context_hit
        cells[cell][0] += 1
        cells[cell][1] += context_hit - baseline_hit
        n_queries += 1
        observed_ties += sum(best) > 1
        baseline_ties += baseline_tie
        context_ties += context_tie
    if not n_queries:
        raise InputError(f"No eligible tasks in panel {selected_panel!r} with at least five candidates",
                         f"面板 {selected_panel!r} 中没有候选数达到五个的任务。")
    low, high = _paired_interval(cells, resamples, seed)
    notes = ["Interpret as a held-out benchmark only if both input scores were generated out of sample."]
    if len(cells) == 1:
        notes.append("Only one cell is eligible; the cell-cluster interval is unavailable.")
    elif len(cells) < 10:
        notes.append("Few independent cells are available; the cluster interval is imprecise.")
    return {
        "panel": selected_panel, "budget": budget, "n_queries": n_queries, "n_cells": len(cells),
        "baseline_hits": baseline_hits, "context_hits": context_hits,
        "baseline_rate": baseline_hits / n_queries, "context_rate": context_hits / n_queries,
        "delta": (context_hits - baseline_hits) / n_queries, "ci_low": low, "ci_high": high,
        "resamples": resamples if low is not None else 0, "seed": seed, "excluded_queries": excluded,
        "n_observed_ties": observed_ties, "n_baseline_cutoff_ties": baseline_ties,
        "n_context_cutoff_ties": context_ties, "notes": notes,
    }
