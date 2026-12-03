"""Prepare measured combination responses and cell profiles for the published rankers."""

import csv
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .budget import _check_headings
from .errors import InputError


@dataclass
class PreparedInputs:
    frame: pd.DataFrame
    partner_features: list
    anchor_features: list
    context_features: list
    summary: dict


def _read_csv(path, required):
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        try:
            headers = [h.strip() for h in next(reader, [])]
            _check_headings(headers, required)
            if "" in headers:
                raise ValueError("CSV contains an empty column name")
            rows = []
            for row in reader:
                if not row:
                    continue
                if len(row) != len(headers):
                    raise ValueError(f"CSV record ending on line {reader.line_num} has "
                                     f"{len(row)} fields, expected {len(headers)}")
                rows.append([value.strip() for value in row])
        except (csv.Error, ValueError) as error:
            raise ValueError(f"{path}: {error}") from error
    if not rows:
        raise InputError(f"{path}: CSV contains no data rows", f"{path}：CSV 没有数据行。")
    return pd.DataFrame(rows, columns=headers)


def _numeric(series):
    missing = series.str.lower().isin(["", "na", "nan", "n/a", "null"])
    # Converting through Python's float parser preserves the precision of the CSV.
    try:
        values = series.mask(missing, np.nan).astype(float)
    except ValueError as error:
        raise ValueError(f"Invalid number in column {series.name!r}: {error}") from error
    if not np.isfinite(values[~missing]).all():
        raise ValueError(f"Non-finite value in column {series.name!r}")
    return values


def _profiles(path):
    expression = _read_csv(path, ["cell_id"])
    if expression["cell_id"].eq("").any() or expression["cell_id"].duplicated().any():
        raise ValueError("Expression CSV requires one unique, nonempty cell_id per row")
    features = [c for c in expression if c not in ("cell_id", "lineage")]
    if not features:
        raise ValueError("Expression CSV needs at least one numeric feature column")
    # XGBoost forbids brackets and '<' in feature names. Escape literal '%' first.
    names = ["ctx_" + _escaped_feature(c) for c in features]
    metadata = expression.drop(columns=features).rename(columns={"cell_id": "depmap_id"})
    numeric = pd.DataFrame({name: _numeric(expression[c]) for c, name in zip(features, names)})
    return pd.concat([metadata, numeric], axis=1), names


def _escaped_feature(label):
    return label.replace("%", "%25").replace("[", "%5B").replace("]", "%5D").replace("<", "%3C")


def _query_ids(frame):
    # Preserve the published IDs while keeping user IDs with embedded '||' unambiguous.
    parts = [frame[c].str.replace("%", "%25", regex=False).str.replace("|", "%7C", regex=False)
             for c in ("source", "depmap_id", "anchor")]
    return parts[0] + "||" + parts[1] + "||" + parts[2]


def prepare_inputs(responses, expression):
    """Construct one standardized target per panel, cell, anchor and canonical partner.

    The sample mean and SD for each panel/anchor use every measured row before
    technical replicates are collapsed or unmapped cells/composites are excluded.
    Expression is not imputed here; imputation belongs inside each training fold.
    """
    required = ["panel", "cell_id", "anchor_id", "candidate_id", "response"]
    raw = _read_csv(responses, required)
    raw = raw[required + (["is_composite"] if "is_composite" in raw else [])].copy()
    profiles, context_features = _profiles(expression)
    for column in ("panel", "anchor_id", "candidate_id"):
        if raw[column].eq("").any():
            raise ValueError(f"Response CSV contains an empty identifier in {column!r}")
    if "is_composite" in raw:
        flags = raw["is_composite"].str.lower().map(
            {"true": True, "false": False, "1": True, "0": False}
        )
        if flags.isna().any():
            raise ValueError("is_composite must contain true/false or 1/0")
        if flags.groupby(raw["candidate_id"]).nunique().gt(1).any():
            raise ValueError("is_composite must be consistent for each candidate_id")
        raw["is_composite"] = flags
    else:
        raw["is_composite"] = False
    n_raw = len(raw)
    raw["response"] = _numeric(raw["response"])
    measured = raw.dropna(subset=["response"]).copy()
    if measured.empty:
        raise ValueError("Response CSV has no measured numeric responses")
    groups = measured.groupby(["panel", "anchor_id"])["response"]
    stats = groups.agg(["count", "mean", "std"]).reset_index()
    bad = stats.loc[(stats["std"] <= 0) | ~np.isfinite(stats["std"]) | ~np.isfinite(stats["mean"])]
    if not bad.empty:
        group = tuple(bad[["panel", "anchor_id"]].iloc[0])
        raise ValueError(f"Panel/anchor {group!r} needs at least two finite responses "
                         "with a nonzero sample standard deviation")
    measured["target_z"] = groups.transform(lambda x: (x - x.mean()) / x.std(ddof=1))
    if not np.isfinite(measured["target_z"]).all():
        raise ValueError("Standardization produced a non-finite target; check response scale")

    singles = measured.loc[~measured["is_composite"] & measured["cell_id"].ne("")].rename(
        columns={"panel": "source", "cell_id": "depmap_id", "anchor_id": "anchor",
                 "candidate_id": "partner_entity_id"}
    )
    keys = ["source", "depmap_id", "anchor", "partner_entity_id"]
    units = singles.groupby(keys, sort=True, as_index=False).agg(
        target_z=("target_z", "mean"), n_technical_rows=("target_z", "size")
    )
    matched = units["depmap_id"].isin(profiles["depmap_id"])
    frame = units.loc[matched].merge(profiles, on="depmap_id", how="left", validate="many_to_one")
    if frame.empty:
        raise ValueError("No single-partner response rows matched the expression cell IDs")
    if "lineage" in frame and frame["lineage"].eq("").any():
        raise ValueError("If lineage is supplied, give a lineage for every matched cell")
    if not frame[context_features].notna().any().any():
        raise ValueError("All context measurements are missing for the matched cells")

    # The archived fit joined a sorted technical table to partner dummy labels.
    # pandas 1.5's inner join grouped rows by partner in first-appearance order.
    # Make this order explicit across pandas versions for the seeded permutation.
    partner_order = pd.factorize(frame["partner_entity_id"], sort=False)[0]
    frame = frame.iloc[np.argsort(partner_order, kind="stable")].reset_index(drop=True)

    entities = sorted(frame["partner_entity_id"].unique())
    partner_features = [f"ptr_{i:03d}" for i in range(len(entities))]
    partner_dummies = pd.get_dummies(frame["partner_entity_id"], dtype=float).reindex(columns=entities)
    partner_dummies.columns = partner_features
    anchors = sorted(frame["anchor"].unique())
    anchor_features = ["anc_" + _escaped_feature(a) for a in anchors]
    anchor_dummies = pd.get_dummies(frame["anchor"], dtype=float).reindex(columns=anchors)
    anchor_dummies.columns = anchor_features
    frame = pd.concat([frame, partner_dummies, anchor_dummies], axis=1)
    frame.insert(0, "row_id", np.arange(len(frame)))
    frame["query_id"] = _query_ids(frame)

    summary = {
        "raw_response_rows": n_raw,
        "rows_missing_response": n_raw - len(measured),
        "standardization_pools": stats.to_dict(orient="records"),
        "rows_without_cell_id": int(measured["cell_id"].eq("").sum()),
        "composite_rows": int(measured["is_composite"].sum()),
        "single_partner_units_before_profile_match": len(units),
        "units_without_expression_row": int((~matched).sum()),
        "expression_rows": len(profiles),
        "model_units": len(frame),
        "model_queries": int(frame["query_id"].nunique()),
        "model_cells": int(frame["depmap_id"].nunique()),
        "model_candidates": len(entities),
        "model_anchors": len(anchors),
        "context_features": len(context_features),
        "has_lineage": "lineage" in profiles,
    }
    return PreparedInputs(frame, partner_features, anchor_features, context_features, summary)
