"""Recompute historical budget results from the paper's archived predictions."""

import csv
import gzip
from zipfile import BadZipFile, ZipFile

from .budget import BENCHMARK_PANELS, _check_headings, _evaluate_rows, _normalize_panel
from .errors import InputError


_MEMBER = "partner_level_reproducibility/outputs/partner_oof_predictions.csv.gz"
_COLUMNS = {
    "query_id": "query_id",
    "cell_id": "depmap_id",
    "panel": "source",
    "candidate_id": "partner_entity_id",
    "observed": "target_z",
    "baseline_score": "pred_rank_partner_anchor",
    "context_score": "pred_rank_full",
}


def _held_out_rows(reader):
    _check_headings(reader.fieldnames, (*_COLUMNS.values(), "scenario", "fold"))
    folds = {}
    for row in reader:
        if None in row:
            raise InputError(f"Unexpected extra field in archived predictions on line {reader.line_num}",
                             f"归档预测文件第 {reader.line_num} 行有多余字段。")
        if row["scenario"] != "leave_cell_out":
            continue
        cell, fold = row["depmap_id"], row["fold"]
        if not cell or not fold or folds.setdefault(cell, fold) != fold:
            raise InputError(f"Missing cell or inconsistent held-out fold on line {reader.line_num}",
                             f"第 {reader.line_num} 行缺少细胞系或折编号，或同一细胞系的折编号不一致。")
        yield reader.line_num, {key: row[column] for key, column in _COLUMNS.items()}
    if len(set(folds.values())) != 5:
        raise InputError("Expected five held-out folds in the archived grouped-cell evaluation.",
                         "归档预测应包含按细胞系分组的五个留出折。")


def replay_benchmark(path, budget: int, *, panel: str | None = "all") -> dict:
    """Read the compressed out-of-fold predictions and re-evaluate the paper's rankers."""
    panel = "all" if panel is None else _normalize_panel(panel)
    if panel not in BENCHMARK_PANELS:
        raise ValueError("Unknown historical panel. Use " + ", ".join(BENCHMARK_PANELS))
    try:
        with ZipFile(path) as archive:
            if _MEMBER not in archive.namelist():
                raise InputError(f"Supplementary Data archive is missing {_MEMBER}",
                                 f"补充数据压缩包中缺少 {_MEMBER}。")
            with archive.open(_MEMBER) as member, gzip.open(member, "rt", encoding="utf-8-sig", newline="") as data:
                source = csv.DictReader(data, strict=True)
                return _evaluate_rows(_held_out_rows(source), budget, panel=panel)
    except (BadZipFile, gzip.BadGzipFile, EOFError, csv.Error) as error:
        raise InputError(f"Could not read the archived predictions: {error}",
                         "无法读取归档预测。请检查论文补充 ZIP 文件及其中的压缩预测表。") from error
