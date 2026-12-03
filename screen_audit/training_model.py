"""The study's identity/context models, grouped-cell evaluation and matched null."""
from dataclasses import dataclass
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import ndcg_score
from xgboost import XGBRanker, XGBRegressor

from .errors import InputError


MODEL_SEED = 20260729
METRICS = ("ndcg_at_5", "pairwise_accuracy")
SCORES = {
    "ranker": ("baseline_score", "context_score"),
    "pointwise": ("pointwise_baseline_score", "pointwise_context_score"),
}
TREE_PARAMS = dict(n_estimators=150, max_depth=4, learning_rate=0.03, subsample=0.8,
                   colsample_bytree=0.6, reg_lambda=1.0, tree_method="hist", verbosity=0)


def grouped_splits(frame, group_column, n_splits):
    """Reproduce scikit-learn 1.3's GroupKFold, including tied group sizes."""
    groups, inverse = np.unique(frame[group_column].to_numpy(), return_inverse=True)
    if not 2 <= n_splits <= len(groups):
        raise InputError(f"Cross-validation needs between 2 and {len(groups)} folds "
                         f"and at least two distinct groups in {group_column}.",
                         f"交叉验证需要至少两个独立的 {group_column} 分组，折数不能超过分组数。")
    counts = np.bincount(inverse)
    loads = np.zeros(n_splits, dtype=np.int64)
    assignment = np.empty(len(groups), dtype=np.int64)
    for group in np.argsort(counts, kind="quicksort")[::-1]:
        fold = np.argmin(loads)
        loads[fold] += counts[group]
        assignment[group] = fold
    row_fold = assignment[inverse]
    return [(np.flatnonzero(row_fold != i), np.flatnonzero(row_fold == i))
            for i in range(n_splits)]


def _partner_prior(train, test):
    """Fit the partner–anchor mean, with partner and global training fallbacks."""
    pair_means = train.groupby(["partner_entity_id", "anchor"]).target_z.mean()
    partner_means = train.groupby("partner_entity_id").target_z.mean()

    def predict(table):
        pairs = pd.MultiIndex.from_frame(table[["partner_entity_id", "anchor"]])
        paired = pair_means.reindex(pairs).to_numpy()
        fallback = table.partner_entity_id.map(partner_means).fillna(train.target_z.mean())
        return np.where(np.isnan(paired), fallback, paired)

    return predict(train), predict(test)


@dataclass
class Fold:
    train: np.ndarray
    test: np.ndarray
    ranked: np.ndarray
    query_codes: np.ndarray
    residual: np.ndarray
    test_prior: np.ndarray


class _Experiment:
    def __init__(self, inputs, splits, seed, threads):
        self.frame = inputs.frame.reset_index(drop=True)
        self.identity = self.frame[inputs.partner_features + inputs.anchor_features].to_numpy()
        self.target = self.frame.target_z.to_numpy(dtype=float)
        self.params = dict(TREE_PARAMS, random_state=seed, n_jobs=threads)
        # First occurrence order matches the paper's null donor assignment.
        self.cell_codes, cells = pd.factorize(self.frame.depmap_id, sort=False)
        by_cell = self.frame.drop_duplicates("depmap_id").set_index("depmap_id")
        self.profiles = by_cell.loc[cells, inputs.context_features].to_numpy(dtype=float)
        self.folds = []
        for train, test in splits:
            training = self.frame.iloc[train]
            coverage = training.groupby("query_id").query_id.transform("size")
            ranked = training.loc[coverage >= 2].sort_values(["query_id", "partner_entity_id"])
            if ranked.empty:
                raise InputError("A training fold has no task with at least two candidate partners.",
                                 "有训练折不包含至少两种候选药的排序任务。")
            prior, test_prior = _partner_prior(training, self.frame.iloc[test])
            self.folds.append(Fold(train, test, ranked.index.to_numpy(),
                                   pd.factorize(ranked.query_id, sort=True)[0],
                                   self.target[train] - prior, test_prior))

    def _rank(self, features, fold):
        ranker = XGBRanker(**self.params, objective="rank:pairwise", min_child_weight=5)
        ranker.fit(features[fold.ranked], self.target[fold.ranked], qid=fold.query_codes)
        return ranker.predict(features[fold.test])

    def baseline(self):
        rank = np.empty(len(self.frame), dtype=float)
        prior = np.empty(len(self.frame), dtype=float)
        for fold in self.folds:
            rank[fold.test] = self._rank(self.identity, fold)
            prior[fold.test] = fold.test_prior
        return rank, prior

    def context(self, profiles):
        # Each observation has its cell's complete (possibly permuted) profile.
        context = profiles[self.cell_codes]
        identity_width = self.identity.shape[1]
        features = np.column_stack((self.identity, context)).astype(np.float32)
        rank = np.empty(len(self.frame), dtype=float)
        pointwise = np.empty(len(self.frame), dtype=float)
        diagnostics = []
        for i, fold in enumerate(self.folds):
            train_context = context[fold.train]
            # numpy emits a warning for precisely the all-missing case handled below.
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=RuntimeWarning, message="All-NaN slice")
                medians = np.nanmedian(train_context, axis=0)
            absent = np.isnan(medians)
            medians[absent] = 0.0
            features[:, identity_width:] = np.where(np.isnan(context), medians, context)
            rank[fold.test] = self._rank(features, fold)
            regressor = XGBRegressor(**self.params, objective="reg:squarederror", min_child_weight=10)
            regressor.fit(features[fold.train], fold.residual)
            pointwise[fold.test] = fold.test_prior + regressor.predict(features[fold.test])
            diagnostics.append(dict(fold=i, n_train_rows=len(fold.train), n_test_rows=len(fold.test),
                                    n_rank_train_rows=len(fold.ranked),
                                    n_train_cells=self.frame.depmap_id.iloc[fold.train].nunique(),
                                    n_test_cells=self.frame.depmap_id.iloc[fold.test].nunique(),
                                    n_train_context_values_imputed=int(np.isnan(train_context).sum()),
                                    n_test_context_values_imputed=int(np.isnan(context[fold.test]).sum()),
                                    n_context_features_all_missing_in_train=int(absent.sum())))
        return rank, pointwise, pd.DataFrame(diagnostics)

    def observed(self):
        rank, prior = self.baseline()
        full, pointwise, diagnostics = self.context(self.profiles)
        keys = ["query_id", "source", "depmap_id", "anchor", "partner_entity_id", "target_z"]
        if "lineage" in self.frame:
            keys.append("lineage")
        oof = self.frame[keys].rename(columns=dict(source="panel", depmap_id="cell_id",
                                                    partner_entity_id="candidate_id", target_z="observed")).copy()
        oof["baseline_score"], oof["context_score"] = rank, full
        oof["pointwise_baseline_score"], oof["pointwise_context_score"] = prior, pointwise
        oof["fold"] = -1
        for i, fold in enumerate(self.folds):
            oof.loc[fold.test, "fold"] = i
        return oof, diagnostics


def fit_observed(inputs, splits, *, seed=MODEL_SEED, threads=4):
    """Fit both pre-specified comparisons and return all out-of-fold predictions."""
    return _Experiment(inputs, splits, seed, threads).observed()


def _pairwise(truth, scores):
    n = len(truth)
    correct = valid_count = 0
    # Limit peak memory for large custom panels; count each unordered pair once.
    for start in range(0, n, max(1, 1_000_000 // n)):
        stop = min(n, start + max(1, 1_000_000 // n))
        rows, cols = np.nonzero(np.arange(start, stop)[:, None] < np.arange(n))
        rows += start
        delta = truth[rows] - truth[cols]
        valid = np.abs(delta) > 1e-12
        order = np.sign(scores[rows[valid]] - scores[cols[valid]])
        correct += np.count_nonzero(order == np.sign(delta[valid])) + 0.5 * np.count_nonzero(order == 0)
        valid_count += np.count_nonzero(valid)
    return float(correct / valid_count)


def _query_metrics(oof, score_names):
    records = []
    # Paper bootstrap uses first-appearance order in concatenated fold predictions.
    ordered = oof.sort_values("fold", kind="stable")
    for query, group in ordered.groupby("query_id", sort=False):
        truth = group.observed.to_numpy(dtype=float)
        if len(truth) < 5 or truth.max() - truth.min() <= 1e-12:
            continue
        rel = (truth - truth.min()).reshape(1, -1)
        row = {k: group[k].iloc[0] for k in ["panel", "cell_id", "anchor", "fold"]}
        if "lineage" in group:
            row["lineage"] = group.lineage.iloc[0]
        row.update(query_id=query, n_partners=len(truth))
        for column in score_names:
            scores = group[column].to_numpy(dtype=float)
            row[column + "_ndcg_at_5"] = float(ndcg_score(rel, scores.reshape(1, -1), k=5))
            row[column + "_pairwise_accuracy"] = _pairwise(truth, scores)
        records.append(row)
    if not records:
        raise InputError("No ranking task has at least five candidates and nonconstant responses.",
                         "没有至少含五种候选药且反应值有差异的排序任务。")
    return pd.DataFrame(records)


def _interval(per_query, values, cluster_column, rng, resamples):
    grouped = per_query.assign(difference=values).groupby(cluster_column, sort=False).difference.agg(["sum", "count"])
    n = len(grouped)
    if n < 2 or not resamples:
        return None, None
    sums, counts = grouped["sum"].to_numpy(), grouped["count"].to_numpy()
    chunks = []
    batch = max(1, 1_000_000 // n)
    for begin in range(0, resamples, batch):
        draws = rng.integers(0, n, size=(min(batch, resamples-begin), n))
        chunks.append(sums[draws].sum(axis=1) / counts[draws].sum(axis=1))
    return tuple(map(float, np.quantile(np.concatenate(chunks), [0.025, 0.975])))


def observed_metrics(oof, *, resamples=2000, seed=MODEL_SEED + 1, cluster_column="cell_id"):
    """Calculate query-weighted rank metrics and paired cluster bootstrap intervals."""
    table = _query_metrics(oof, [column for columns in SCORES.values() for column in columns])
    rng = np.random.default_rng(seed)
    summary = []
    for comparison, (base, full) in SCORES.items():
        for metric in METRICS:
            baseline = table[f"{base}_{metric}"]
            context = table[f"{full}_{metric}"]
            delta = context - baseline
            low, high = _interval(table, delta, cluster_column, rng, resamples)
            summary.append(dict(comparison=comparison, metric=metric, n_paired_queries=len(table),
                                n_cells=int(table.cell_id.nunique()), baseline_mean=float(baseline.mean()),
                                context_mean=float(context.mean()), observed_delta=float(delta.mean()),
                                observed_ci_low=low, observed_ci_high=high))
    return table, summary


def run_models(inputs, *, folds=5, permutations=200, resamples=2000, seed=MODEL_SEED, threads=4,
               progress=None):
    """Run the primary grouped-cell comparisons and whole-cell profile permutation refits."""
    requested_folds = folds
    folds = min(folds, inputs.frame.depmap_id.nunique())
    sizes = inputs.frame.groupby("query_id").target_z.agg(["size", "max", "min"])
    if not ((sizes["size"] >= 5) & ((sizes["max"] - sizes["min"]) > 1e-12)).any():
        raise InputError("No ranking task has at least five candidates and nonconstant responses.",
                         "没有至少含五种候选药且反应值有差异的排序任务。")
    splits = grouped_splits(inputs.frame, "depmap_id", folds)
    experiment = _Experiment(inputs, splits, seed, threads)
    if progress:
        progress("observed", 0, folds)
    oof, fold_table = experiment.observed()
    table, metrics = observed_metrics(oof, resamples=resamples, seed=seed+1)
    null_rows = []
    baseline = table.set_index("query_id")
    for draw in range(permutations):
        rng = np.random.default_rng([seed+1, 1, draw])
        donors = rng.permutation(len(experiment.profiles))
        rank, pointwise, _ = experiment.context(experiment.profiles[donors])
        permuted = oof.assign(context_score=rank, pointwise_context_score=pointwise)
        scores = _query_metrics(permuted, ["context_score", "pointwise_context_score"]).set_index("query_id")
        for comparison, (base, full) in SCORES.items():
            for metric in METRICS:
                delta = scores[f"{full}_{metric}"] - baseline[f"{base}_{metric}"]
                null_rows.append(dict(draw=draw, comparison=comparison, metric=metric,
                                      mean_delta=float(delta.mean()), n_paired_queries=len(delta)))
        if progress:
            progress("permutation", draw + 1, permutations)
    null = pd.DataFrame(null_rows)
    for row in metrics:
        mask = (null.comparison == row["comparison"]) & (null.metric == row["metric"])
        values = null.loc[mask, "mean_delta"]
        exceed = int((values >= row["observed_delta"]).sum())
        row.update(null_mean=float(values.mean()), null_sd=float(values.std()) if permutations > 1 else None,
                   null_q025=float(values.quantile(0.025)), null_q975=float(values.quantile(0.975)),
                   n_permutations=permutations, n_at_least_observed=exceed,
                   permutation_p_one_sided=(1 + exceed) / (1 + permutations))
    summary = dict(folds=folds, folds_requested=requested_folds, permutations=permutations,
                   resamples=resamples, seed=seed, permutation_seed=seed+1, threads=threads,
                   n_rows=len(oof), n_cells=int(oof.cell_id.nunique()),
                   n_queries=int(oof.query_id.nunique()), n_eligible_queries=len(table),
                   min_candidates_train_ranker=2, min_candidates_evaluation=5,
                   tree_params=TREE_PARAMS.copy(),
                   ranker_params=dict(objective="rank:pairwise", min_child_weight=5),
                   regressor_params=dict(objective="reg:squarederror", min_child_weight=10),
                   metrics=metrics)
    return dict(summary=summary, oof=oof, folds=fold_table, per_query=table, null_draws=null)
