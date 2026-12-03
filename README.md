# TOP1 combination screen audit

Which partner compounds showed above-average responses when combined with a topoisomerase I (TOP1) inhibitor in a given cancer type? If a screen had room for only one or two follow-up experiments, how often would each model have selected a top-scoring partner? This Python package lets you examine both questions using measured free-drug combinations.

The package accompanies the manuscript *Dimension-matched null models reveal hidden feature information in context-aware compound ranking: an audit of public TOP1-inhibitor combination screens*. The candidate lookup covers 41 DNA damage response compound–cancer pairs across 12 cancer types. The shortlist benchmark compares two models on 583 held-out screening tasks across 447 cell lines. The manuscript’s **Supplementary Data** contain the full analysis, including model training, dimension-matched permutation controls, sensitivity analyses and frozen inputs.

## Install and run

Use Python 3.10 or newer. From a terminal, clone the repository and install the package in your Python environment. The built-in reports use only the standard library.

```sh
git clone https://github.com/LinkBridgeLabs/npj-screen-audit.git
cd npj-screen-audit
python -m pip install .
screen-audit report --cancer breast --budget 2
```

For an installation without Git, download the wheel from the [v0.2.0 release](https://github.com/LinkBridgeLabs/npj-screen-audit/releases/tag/v0.2.0) and run `python -m pip install ./npj_screen_audit-0.2.0-py3-none-any.whl` from the download directory.

The same report is available in Python.

```python
from screen_audit import get_report

report = get_report("breast", budget=2)
for candidate in report["candidates"]:
    print(candidate["compound"], candidate["positive_evidence"])

benchmark = report["benchmark"]
print(f'{benchmark["baseline_hits"]:.0f} → {benchmark["context_hits"]:.0f} hits '
      f'across {benchmark["n_queries"]} tasks')
```

The example prints the following output.

```text
AZD1775 anchor_only_support
AZD7762 one_mode_measured
Olaparib both_modes_support
317 → 336 hits across 583 tasks
```

**中文试用。** 癌种也可以直接输入 `get_report("乳腺癌", budget=2)`。默认显示该癌种合并分析阳性的所有候选，按药名排列。奥拉帕利在两种模式下的区间都高于各自参照，AZD1775 主要由锚定式筛选支持，AZD7762 只有一种模式的实测记录。预算为 2 表示每个历史任务可选两个。命中率基于所选面板的全部癌种，默认是 317/583（身份基线）和 336/583（加入背景）。用 `positives_only=False` 可查看该癌种全部结果。

## Choose an API entry point

| Function | Result |
|---|---|
| `get_report(cancer, *, budget, panel="all", positives_only=True)` | A JSON-compatible dictionary containing the evidence for that cancer and the budget benchmark for that panel. |
| `list_cancers()` | The 12 cancer contexts in the candidate audit. English names and common aliases, including Chinese names, work as input. |
| `get_candidates(cancer, *, positives_only=False)` | Every eligible measured pair by default, including negative and inconclusive results. |
| `get_benchmark(panel, budget)` | Packaged hit rates, counts and the paired interval for the difference. Budgets are 1 and 2. Panels are `all`, `gdsc_matrix`, `gdsc_anchor` and `almanac`. |
| `replay_benchmark(path, budget, *, panel="all")` | Recompute from the original held-out predictions in the paper’s Supplementary_Data.zip. |
| `evaluate_file(path, budget, *, panel=None, resamples=5000, seed=20261202)` | Score a new CSV of held-out observations and two sets of predictions. |

### Interpret the measurements

The cancer filter applies to the candidate evidence. For each partner, `screens` lists the measured TOP1 inhibitor, mode, cell count, mean standardized response and pointwise 95% interval. The reference is the average response for the corresponding source and TOP1 inhibitor. A pooled positive requires a positive mean and BH-adjusted `q < 0.05` across the 41 pairs. The mode-level intervals describe support under each observed condition. The TOP1 inhibitor and response metric may both differ across modes.

The `budget` and `panel` arguments apply to the benchmark. A hit means that at least one shortlisted candidate had the highest observed free-drug combination response in that task. The two rankers use partner and TOP1-inhibitor identities, and the second also uses tumor context. Predictions are from five-fold grouped-cell holdout. A task is one screen, cell line and TOP1 inhibitor with at least five measured partners. The 583 tasks cover 447 cell lines and receive equal weight.

| Shortlist | Identity baseline | With tumor context | Difference in percentage points (95% interval) |
|---|---:|---:|---:|
| One | 207/583 (35.51%) | 191/583 (32.76%) | −2.74 [−5.63, 0.00] |
| Two | 317/583 (54.37%) | 336/583 (57.63%) | +3.26 [−0.16, +6.63] |

Rates and differences in the Python results are fractions. Multiply `delta`, `ci_low` and `ci_high` by 100 to report percentage points. Panel-specific results are exploratory. Transfer to exatecan combinations or ADCs requires separate evidence.

## Recompute results or bring your own predictions

Install the optional NumPy dependency for calculating cell-cluster intervals: from the extracted source directory run `python -m pip install '.[evaluate]'`, or run `python -m pip install numpy` in an environment where the tool is installed.

```python
from screen_audit import replay_benchmark, evaluate_file

paper = replay_benchmark("Supplementary_Data.zip", budget=2, panel="gdsc_matrix")
mine = evaluate_file("examples/held_out_example.csv", budget=2)
```

For the first call, supply the path to the manuscript’s `Supplementary_Data.zip`. The second call uses the synthetic CSV in this repository. It contains three example tasks, each with five candidates. At budget 2, each model selects an observed maximum in two of the three tasks. To evaluate your own ranking, supply observations and scores from both models on the same held-out candidates.

| CSV column | Meaning |
|---|---|
| `query_id` | Unique task for one cell line, screening panel and TOP1 inhibitor. |
| `cell_id` | Cell-line identifier shared across its tasks. |
| `panel` | Screening dataset, optionally selected via `panel=`. |
| `candidate_id` | Unique candidate within each task. |
| `observed` | Measured outcome, with larger values ranking higher. |
| `baseline_score`, `context_score` | Finite held-out scores from the baseline and context models, with larger values ranking higher. |

With tied observed maxima, selecting any maximum counts as a hit. A tie at the predicted cutoff yields the expected hit over uniformly random selections from the tied group. Expected hit counts can be fractional. Paired percentile intervals resample whole cell lines and retain all their tasks. For a single eligible cell line the interval is unavailable (`None`).

## Command line

The command line uses the same functions and supports JSON output. In the extracted source directory, `python -m screen_audit` also works without package installation for the built-in lookups.

```sh
screen-audit cancers
screen-audit report --cancer breast --budget 2
screen-audit report --cancer colorectal --budget 1 --all-candidates --json
screen-audit benchmark --panel gdsc_matrix --budget 2
screen-audit benchmark --budget 2 --supplement /path/to/Supplementary_Data.zip
screen-audit evaluate examples/held_out_example.csv --budget 2
```

## Data provenance and tests

The bundled CSVs contain aggregate estimates. In `Supplementary_Data.zip`, their sources are under `partner_level_reproducibility/outputs/`.

| File | Use |
|---|---|
| `candidate_partner_context_estimates.csv` | Pooled means, intervals, cell counts and BH correction |
| `candidate_partner_context_by_source.csv` | Mode-specific means, intervals and cell counts |
| `technical_partner_units.csv` | Identity of the measured TOP1 inhibitor |
| `partner_oof_predictions.csv.gz` | Budget evaluation using `target_z`, `pred_rank_partner_anchor` and `pred_rank_full` in the `leave_cell_out` scenario |

The underlying screening data are from GDSC combinations and NCI-ALMANAC. Their source terms apply. The Python code is available under the [MIT License](LICENSE).

To run the tests from the repository root, install the evaluation extra so that the test suite also exercises the cell-line bootstrap.

```sh
python -m pip install '.[evaluate]'
python -m unittest discover -s tests
```
