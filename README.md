# Dimension-matched null models reveal hidden feature information in context-aware compound ranking: an audit of public TOP1-inhibitor combination screens

**English** · [简体中文](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/blob/main/README.zh-CN.md)

This Python tool helps cancer pharmacology researchers **look up measured drug combinations and evaluate how well a model selects partners for a TOP1 inhibitor**. With a cancer type, you can see which partners were tested, how they performed relative to the screen average, and whether different screens supported the same finding. With held-out predictions, you can check how often a shortlist of one or two partners captured a top measured response.

| What do you want to do? | What you provide | What you get |
|---|---|---|
| Look up the evidence for a cancer type | A cancer name, such as `breast` | A report with measured partners, TOP1 inhibitors, cell counts and response intervals. The lookup covers 41 compound–cancer pairs across 12 cancer types in GDSC. |
| Compare shortlists in the original study | A shortlist size of 1 or 2, optionally a screening panel | Hit counts and rates for the identity-only and tumor-context models, with a paired interval for their difference. The pooled benchmark covers 583 held-out tasks across 447 cell lines. |
| Evaluate your own models | A CSV with a measured response and two held-out model scores per candidate | The same shortlist comparison on your data. The repository includes a small synthetic input. [Example CSV](examples/held_out_example.csv) |

The built-in reports describe historical **free-drug** screens. For the dimension-matched permutation analysis in the paper title, use the model scripts and frozen results in the manuscript’s `Supplementary_Data.zip`. [How to check the paper’s main result](#check-the-main-study-result)

## Install and run

Use Python 3.10 or newer. From a terminal, clone the repository and install the package in your Python environment. The built-in reports use only the standard library.

```sh
git clone https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking.git
cd dimension-matched-nulls-top1-ranking
python -m pip install .
screen-audit report --cancer breast --budget 2
```

To install without Git, download the wheel and run `python -m pip install ./npj_screen_audit-0.3.1-py3-none-any.whl` from the download directory. [Download v0.3.1](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/releases/tag/v0.3.1)

The command line displays English by default. Use `--lang zh` before or after any subcommand for Simplified Chinese help and reports. Use `--lang en` to explicitly select English. The Python API and `--json` output use the same English field names and identifiers in either language.

```sh
screen-audit --lang zh --help
screen-audit report --lang zh --help
screen-audit --lang zh report --cancer breast --budget 2
```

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

**Reading the breast-cancer example.** Three of the six eligible partners are positive after pooling the screens and correcting for multiple testing. Olaparib’s response interval lies above its reference both with camptothecin in the GDSC anchor screen and with SN-38 in the GDSC matrix screen. AZD1775 shows this pattern only in the anchor screen. AZD7762 was measured in one mode. Use `positives_only=False` to inspect all six.

The three names are listed alphabetically. The budget of two belongs to a separate historical comparison across all cancer types. With two slots per task, the identity-only model captured a highest-response partner in 317 of 583 tasks and the tumor-context model in 336. The hit-rate difference was +3.26 percentage points (95% interval −0.16 to +6.63). The interval includes zero.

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

To compute intervals by resampling cell lines, install NumPy. Run `python -m pip install '.[evaluate]'` from the source directory, or run `python -m pip install numpy` if you installed the wheel.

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

## Check the main study result

The paper asks whether tumor-context measurements help rank partners once the identities of the partner and the TOP1 inhibitor are known. Its null model shuffles whole tumor-context vectors between cell lines. This preserves the number and distribution of the features while breaking their original link to each cell line.

If you have the manuscript’s `Supplementary_Data.zip`, extract it and open `partner_level_reproducibility/outputs/control_permutation_summary.csv`. For the `ranker` row with metric `ndcg_at_5`, the observed gain over the identity baseline is +0.00545 (95% interval −0.00150 to +0.01274). The mean gain across 200 shuffles is −0.00985. The measured features outperform the shuffled controls, while the interval for the gain over the identity-only model includes zero.

To check the archived numerical results, use the Python environment specified in the supplement and run the following commands from the extracted archive root.

```sh
cd partner_level_reproducibility
python validate_reported_results.py
```

The final line reads `All manuscript-linked numerical checks passed.` The individual permutations are in `outputs/control_permutation_null_draws.csv`. The model-refitting code is in `run_null_and_power_controls.py`. The package’s `benchmark --supplement` command reads the archived held-out predictions to recompute shortlist hit rates.

## Data provenance and tests

To identify the software used in an analysis, report `npj-screen-audit` and its version. For v0.3.1, the tagged source and installable package are available together. [Software release v0.3.1](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/releases/tag/v0.3.1)

The bundled CSVs contain aggregate estimates. In `Supplementary_Data.zip`, their sources are under `partner_level_reproducibility/outputs/`.

| File | Use |
|---|---|
| `candidate_partner_context_estimates.csv` | Pooled means, intervals, cell counts and BH correction |
| `candidate_partner_context_by_source.csv` | Mode-specific means, intervals and cell counts |
| `technical_partner_units.csv` | Identity of the measured TOP1 inhibitor |
| `partner_oof_predictions.csv.gz` | Budget evaluation using `target_z`, `pred_rank_partner_anchor` and `pred_rank_full` in the `leave_cell_out` scenario |

The underlying screening data are from GDSC combinations and NCI-ALMANAC. Their source terms apply. The Python code is available under the [MIT License](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/blob/v0.3.1/LICENSE).

To run the tests from the repository root, install the evaluation extra so that the test suite also exercises the cell-line bootstrap.

```sh
python -m pip install '.[evaluate]'
python -m unittest discover -s tests
```
