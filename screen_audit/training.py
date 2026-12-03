"""Run the paper's grouped-cell training and permutation analysis on two CSVs."""

import hashlib
import json
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from tempfile import TemporaryDirectory

from .budget import evaluate_file
from .errors import InputError


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _versions():
    packages = ("numpy", "pandas", "scipy", "scikit-learn", "xgboost")
    result = {name: version(name) for name in packages}
    result["python"] = sys.version.split()[0]
    try:
        result["npj-screen-audit"] = version("npj-screen-audit")
    except PackageNotFoundError:
        result["npj-screen-audit"] = "source checkout"
    return result


def run_training(responses, expression, output, *, folds=5, permutations=200,
                 resamples=2000, seed=20260729, threads=4, extra_cv=(), progress=None):
    """Fit both model comparisons, evaluate grouped-cell OOF predictions, and refit the null.

    Write a complete result to a new directory and return its summary. Optional
    secondary holdouts use the observed profiles. All computation runs locally.
    """
    counts = {"folds": (folds, 2), "permutations": (permutations, 1),
              "resamples": (resamples, 2), "threads": (threads, 1), "seed": (seed, 0)}
    for name, (number, minimum) in counts.items():
        if type(number) is not int or number < minimum:
            raise ValueError(f"{name} must be an integer >= {minimum}")
    if seed > 2**31 - 1:
        raise ValueError("seed must be <= 2147483647")
    if isinstance(extra_cv, str):
        extra_cv = [extra_cv]
    extra_cv = list(dict.fromkeys(extra_cv))
    if set(extra_cv) - {"panel", "anchor", "lineage"}:
        raise ValueError("extra_cv supports panel, anchor and lineage")
    destination = Path(output).expanduser().absolute()
    if destination.exists() or destination.is_symlink():
        raise InputError(f"Output already exists: {destination}. Choose a new directory.",
                         f"输出路径已存在：{destination}。请使用新目录。")
    try:
        from .training_inputs import prepare_inputs
        from .training_model import run_models
    except ImportError as exc:
        raise InputError("Install the training dependencies from the source directory "
                         f"with python -m pip install '.[train]'. ({exc})",
                         f"请安装训练依赖。在源码目录运行 python -m pip install '.[train]'。({exc})") from exc
    paths = {"responses": Path(responses), "expression": Path(expression)}
    file_hashes = {key: _sha256(path) for key, path in paths.items()}
    inputs = prepare_inputs(**paths)
    additional_splits = _secondary_splits(inputs, extra_cv, folds)
    result = run_models(inputs, folds=folds, permutations=permutations, resamples=resamples,
                        seed=seed, threads=threads, progress=progress)
    summary = result["summary"]
    summary.update(input_sha256=file_hashes, input_summary=inputs.summary, software=_versions())
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent, prefix=".screen-audit-") as temp:
        stage = Path(temp) / "results"
        stage.mkdir()
        for key, name in (("oof", "oof_predictions"), ("folds", "folds"),
                          ("per_query", "per_query_metrics"), ("null_draws", "permutation_draws")):
            result[key].to_csv(stage / f"{name}.csv", index=False)
        # Use the existing benchmark's bootstrap settings so the two commands agree.
        summary["shortlists"] = [evaluate_file(stage / "oof_predictions.csv", budget)
                                 for budget in (1, 2)]
        if additional_splits:
            summary["additional_cv"] = _run_secondary(
                inputs, additional_splits, stage, seed, threads, resamples, progress)
        (stage / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        stage.rename(destination)
    return summary


def _secondary_splits(inputs, modes, folds):
    from .training_model import grouped_splits
    from sklearn.model_selection import LeaveOneGroupOut

    result = {}
    for mode in modes:
        group = {"panel": "source", "anchor": "anchor", "lineage": "lineage"}[mode]
        frame = inputs.frame
        if group not in frame or frame[group].isna().any() or frame[group].nunique() < 2:
            raise ValueError(f"--extra-cv {mode} requires a group for every retained cell and at least two groups")
        if mode == "lineage":
            splits = grouped_splits(frame, group, min(folds, frame[group].nunique()))
        else:
            splits = LeaveOneGroupOut().split(frame, groups=frame[group])
        result[mode] = list(splits)
    return result


def _run_secondary(inputs, scenarios, stage, seed, threads, resamples, progress):
    from .training_model import SCORES, fit_observed, observed_metrics

    results = {}
    for mode, splits in scenarios.items():
        if progress:
            progress(mode, 0, len(splits))
        oof, fold_table = fit_observed(inputs, splits, seed=seed, threads=threads)
        group = mode
        per_query, metrics = observed_metrics(
            oof, resamples=resamples if mode == "lineage" else 0, seed=seed + 1, cluster_column=group)
        if mode != "lineage":
            for row in metrics:
                baseline, context = SCORES[row["comparison"]]
                delta = per_query[f"{context}_{row['metric']}"] - per_query[f"{baseline}_{row['metric']}"]
                by_group = delta.groupby(per_query[group]).mean()
                row["held_out_group_means"] = {str(k): float(v) for k, v in by_group.items()}
                row["group_min"], row["group_max"] = float(by_group.min()), float(by_group.max())
        results[mode] = metrics
        directory = stage / f"leave_{mode}_out"
        directory.mkdir()
        oof.to_csv(directory / "oof_predictions.csv", index=False)
        fold_table.to_csv(directory / "folds.csv", index=False)
        per_query.to_csv(directory / "per_query_metrics.csv", index=False)
    return results
