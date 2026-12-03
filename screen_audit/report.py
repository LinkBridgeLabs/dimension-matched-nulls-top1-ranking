"""Combine a cancer-specific evidence query with a panel-wide benchmark."""

from .budget import get_benchmark
from .evidence import get_candidates


def get_report(cancer: str, *, budget: int, panel: str = "all",
               positives_only: bool = True) -> dict:
    """Return a JSON-compatible report for a cancer context and shortlist budget.

    The cancer filter applies to the measured candidate pairs. The budget and
    panel select a historical benchmark across all cancer types in that panel.
    Budget does not truncate the alphabetical candidate list.

    Use positives_only=False to include negative and inconclusive pooled pairs.
    """
    if not isinstance(positives_only, bool):
        raise ValueError("positives_only must be True or False")
    candidates = get_candidates(cancer)
    benchmark = get_benchmark(panel, budget)
    selected = candidates
    if positives_only:
        selected = [c for c in candidates if c["pooled"]["status"] == "positive"]
    return {
        "cancer": candidates[0]["cancer"],
        "eligible_pairs": len(candidates),
        "selection": "pooled BH-positive only" if positives_only else "all statuses",
        "candidates": selected,
        "benchmark_scope": "All eligible cells in the selected panel(s), across cancer types",
        "benchmark": benchmark,
    }
