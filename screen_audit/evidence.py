"""Query the archived aggregate estimates for the 41 eligible DDR pairs."""

import csv
from importlib.resources import files

from .errors import InputError


_CANCER_ALIASES = {
    "B-Cell Non-Hodgkin's Lymphoma": ("B-cell NHL", "B细胞非霍奇金淋巴瘤"),
    "Breast Carcinoma": ("breast", "breast cancer", "乳腺癌"),
    "Colorectal Carcinoma": ("colorectal", "colorectal cancer", "结直肠癌"),
    "Esophageal Squamous Cell Carcinoma": ("ESCC", "食管鳞癌", "食管鳞状细胞癌"),
    "Gastric Carcinoma": ("gastric", "stomach cancer", "胃癌"),
    "Glioblastoma": ("GBM", "胶质母细胞瘤"),
    "Lung Adenocarcinoma": ("LUAD", "肺腺癌"),
    "Melanoma": ("黑色素瘤",),
    "Neuroblastoma": ("神经母细胞瘤",),
    "Ovarian Carcinoma": ("ovarian", "ovarian cancer", "卵巢癌"),
    "Pancreatic Carcinoma": ("pancreatic", "pancreatic cancer", "胰腺癌"),
    "Small Cell Lung Carcinoma": ("SCLC", "small cell lung cancer", "小细胞肺癌"),
}


def list_cancers() -> list[str]:
    """Return the cancer contexts in the frozen audit."""
    return sorted(_CANCER_ALIASES)


def _normalize(name):
    return "".join(char for char in name.casefold() if char.isalnum())


def _canonical_cancer(name):
    if not isinstance(name, str) or not name.strip():
        raise InputError("cancer must be a nonempty cancer name or alias", "请输入癌种名称或别名。")
    key = _normalize(name)
    for label, aliases in _CANCER_ALIASES.items():
        if any(_normalize(alias) == key for alias in (label, *aliases)):
            return label
    raise InputError(f"Unknown cancer context {name!r}. Available: {', '.join(list_cancers())}.",
                     f"未找到癌种 {name!r}。运行 screen-audit cancers --lang zh 查看可选癌种。")


def _pooled_status(mean_z, q_bh):
    if q_bh < 0.05 and mean_z > 0:
        return "positive"
    if q_bh < 0.05 and mean_z < 0:
        return "negative"
    return "inconclusive"


def _screen_estimate(row):
    low, high = float(row["source_ci_low"]), float(row["source_ci_high"])
    direction = "includes_reference"
    if low > 0:
        direction = "above_reference"
    elif high < 0:
        direction = "below_reference"
    return {
        "source": row["source"],
        "top1_inhibitor": row["top1_inhibitor"],
        "n_cells": int(row["source_n_cells"]),
        "mean_z": float(row["source_mean_z"]),
        "ci_low": low,
        "ci_high": high,
        "interval_direction": direction,
    }


def _positive_evidence(status, screens):
    # This descriptive summary uses pointwise intervals, not a replication test.
    if status != "positive":
        return "not_pooled_positive"
    if len(screens) == 1:
        return "one_mode_measured"
    supported = {s["source"] for s in screens if s["interval_direction"] == "above_reference"}
    if len(supported) == 2:
        return "both_modes_support"
    if supported == {"GDSC_anchor"}:
        return "anchor_only_support"
    if supported == {"GDSC_matrix"}:
        return "matrix_only_support"
    return "neither_mode_supports"


def get_candidates(cancer: str, *, positives_only: bool = False) -> list[dict]:
    """Return measured partners alphabetically for a supported cancer context.

    Positive means a positive pooled mean and BH q < 0.05 across all 41 pairs.
    The reference for each standardized score is specific to its source and
    TOP1 inhibitor. A missing mode has no evidence in this audit.
    """
    if not isinstance(positives_only, bool):
        raise ValueError("positives_only must be True or False")
    label = _canonical_cancer(cancer)
    result = {}
    resource = files(__package__).joinpath("data").joinpath("candidates.csv")
    with resource.open("r", newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["cancer"] != label:
                continue
            compound = row["compound"]
            if compound not in result:
                mean_z = float(row["pooled_mean_z"])
                q_bh = float(row["pooled_q_bh"])
                result[compound] = {
                    "compound": compound,
                    "cancer": label,
                    "mechanism": row["mechanism"],
                    "pooled": {
                        "n_cells": int(row["pooled_n_cells"]),
                        "mean_z": mean_z,
                        "ci_low": float(row["pooled_ci_low"]),
                        "ci_high": float(row["pooled_ci_high"]),
                        "q_bh": q_bh,
                        "status": _pooled_status(mean_z, q_bh),
                    },
                    "screens": [],
                }
            result[compound]["screens"].append(_screen_estimate(row))
    selected = []
    for name in sorted(result):
        candidate = result[name]
        status = candidate["pooled"]["status"]
        if positives_only and status != "positive":
            continue
        candidate["positive_evidence"] = _positive_evidence(status, candidate["screens"])
        selected.append(candidate)
    return selected
