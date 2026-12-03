# Dimension-matched null models reveal hidden feature information in context-aware compound ranking: an audit of public TOP1-inhibitor combination screens

**English** · [简体中文](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/blob/main/README.zh-CN.md)

Use your combination-screen measurements and cell-line expression profiles to test whether molecular context improves partner selection. The tool trains the paper’s models, evaluates them on held-out cells and refits them after permuting whole molecular profiles. It also accepts existing predictions and includes a searchable summary of the published screens.

| What do you want to do? | What you provide | What you get |
|---|---|---|
| Train on your own screen | Combination responses and one expression profile per cell line | Out-of-fold scores, ranking metrics, shortlist hit rates and a dimension-matched permutation test. [Training guide](#train-on-your-own-screen) |
| Look up the evidence for a cancer type | A cancer name, such as `breast` | A report with measured partners, TOP1 inhibitors, cell counts and response intervals. The lookup covers 41 compound–cancer pairs across 12 cancer types in GDSC. |
| Compare shortlists in the original study | A shortlist size of 1 or 2, optionally a screening panel | Hit counts and rates for the identity-only and tumor-context models, with a paired interval for their difference. The pooled benchmark covers 583 held-out tasks across 447 cell lines. |
| Evaluate your own models | A CSV with a measured response and two held-out model scores per candidate | The same shortlist comparison on your data. Try six held-out NCI-ALMANAC cell lines or inspect the smaller synthetic template. [Measured example](examples/almanac_held_out.csv) · [Template](examples/held_out_example.csv) |

The built-in reports describe historical **free-drug** screens. You can check the two primary permutation statistics from 200 archived draws in the source download using Python’s standard library. [How to check the paper’s main result](#check-the-main-study-result)

## Train on your own screen

Start with two UTF-8 CSV files. Each response should already be an assay-level combination measurement, such as a Bliss score, on a scale where larger values rank higher. Use one comparable assay metric within each panel and anchor. If smaller values indicate stronger activity, reverse their direction first. Use the same identifiers for each cell and compound across files and resolve drug aliases before training.

| Input | Columns and units |
|---|---|
| [responses.csv](examples/training/responses.csv) | One row per measurement: `panel,cell_id,anchor_id,candidate_id,response`. Repeated measurements are supported. Optionally mark composite drug partners with `is_composite` (true/false or 1/0). |
| [expression.csv](examples/training/expression.csv) | One row per `cell_id`, one numeric column per gene or other molecular feature. Supply comparable processed measurements across cells. Blank or NA feature values are imputed within training folds. An optional `lineage` column provides groups for validation. |

From a clone or extracted release source, install the training extra. Python 3.11 with the supplied constraints gives the paper’s numerical environment. The example is **synthetic** and includes 18 cells and six candidate partners.

```sh
python -m pip install -c examples/training/paper-constraints.txt '.[train]'
screen-audit train --responses examples/training/responses.csv --expression examples/training/expression.csv --output demo_run --permutations 3
```

For your analysis, replace the two file paths and use a fresh output directory. Omit `--permutations` to run all **200** draws. Three draws exercise the workflow and give a minimum possible permutation p value of 0.25. The primary evaluation needs at least two cells with usable training data and at least one task with five distinct candidates and differing responses. A task is one panel, cell and anchor.

**What is fitted.** Within each panel–anchor group, the program standardizes recorded responses by their sample mean and standard deviation, then drops composite partners and averages technical repeats. This defines the retrospective response scale across all measurements in that group. Cells missing from the expression table are counted and excluded. Each validation fold learns its own feature imputation values and drug-identity priors. The program fits an identity-only and a context-augmented XGBoost pairwise ranker. It also fits the paper’s pointwise residual model and compares it with its training-fold partner–anchor mean. Supplying only RNA evaluates the RNA features you provide. The paper's primary molecular block included 98 measurements across multiple modalities.

**What is evaluated.** The primary analysis holds out whole cells in five folds (fewer when fewer cells are available). At each permutation it reassigns entire profiles among cells, including missing values, keeps the same folds, and refits both context models. For each comparison it reports NDCG@5, pairwise accuracy, the paired difference and its cell-cluster bootstrap interval, the null distribution, and a one-sided add-one p value. To request the paper’s additional observed-data holdouts, add `--extra-cv lineage panel anchor` or select individual groups. Each requested grouping needs at least two distinct groups. Panel and anchor summaries report the range of held-out group means. The permutation test uses the primary cell holdout.

**Reading a run.** Open `summary.json` for estimates, permutation p values and the two shortlist budgets. The observed difference answers whether context improved on drug identity. The permutation p value asks whether the observed difference was unusually high compared with equally large shuffled feature blocks. `oof_predictions.csv` contains both observed model comparisons and one fold per cell. `per_query_metrics.csv`, `folds.csv` and `permutation_draws.csv` give task scores, fit counts and every null draw. Input-file hashes, software versions, seeds and exclusions are saved in the summary. For the two shortlist budgets, a hit means selecting a partner with the highest measured response in the held-out task.

To refit the primary analysis on the original measurements when you have the manuscript supplement:

```sh
python examples/training/from_supplement.py /path/to/Supplementary_Data.zip paper_inputs
screen-audit train --responses paper_inputs/responses.csv --expression paper_inputs/expression.csv --output paper_run
```


In the release check on the manuscript data, all 16,275 modeled measurements had the archived fold assignments under each of the four holdouts. The four prediction columns agreed within 3 × 10⁻⁸. The grouped-cell ranking and shortlist results agreed at the reported precision. The first full-profile permutation was also refitted on the paper inputs. Starting from raw responses changed the pointwise pairwise-accuracy gain by less than 2 × 10⁻⁷ because near ties are sensitive to rounding in the archived standardized response table. The synthetic example was run with all 200 draws.

## Install and run

Use Python 3.10 or newer. From a terminal, clone the repository and install the package in your Python environment. The built-in reports use only the standard library.

```sh
git clone https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking.git
cd dimension-matched-nulls-top1-ranking
python -m pip install .
screen-audit report --cancer breast --budget 2
```

To install without Git, download the wheel and run `python -m pip install ./npj_screen_audit-0.4.0-py3-none-any.whl` from the download directory. [Download v0.4.0](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/releases/tag/v0.4.0)

The example files are in the source checkout. If you installed the wheel, download and extract the [versioned source ZIP](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/archive/refs/tags/v0.4.0.zip) and run the examples from its root.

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

## Work through a measured NCI-ALMANAC example

This CSV contains held-out predictions from the study and the corresponding measured responses. The example takes the first six eligible cell lines in sorted DepMap ID order, keeping all candidates in every eligible ALMANAC task for those cells. Selection uses IDs and the study’s minimum of five candidates per task. The six cell lines each have one SN-38 and one topotecan task, giving 12 complete tasks and 1,183 candidate observations. The `observed` column is the study’s standardized response derived from measured ComboScores. The two score columns are predictions made with the corresponding cell line held out. [Example CSV](examples/almanac_held_out.csv) · [NCI-ALMANAC](https://www.cancer.gov/news-events/cancer-currents-blog/2017/nci-almanac-drug-combinations)

From the source directory, install the evaluation extra and run the example.

```sh
python -m pip install '.[evaluate]'
screen-audit evaluate examples/almanac_held_out.csv --panel almanac --budget 2
```

Each model selects a highest-response partner in **2/12 tasks (16.67%)**. Only one of those hits is shared. For example, the context model alone hits for cell line `ACH-000090` with SN-38, and the identity baseline alone hits for `ACH-000147` with topotecan. The paired hit-rate difference is 0.00 percentage points, with a 95% cell-line bootstrap interval of −25.00 to +25.00. This small subset illustrates how to read an evaluation of historical predictions. Use the full panel benchmark for the study’s ALMANAC estimates.

To regenerate the exact CSV from the full supplementary archive, run `python examples/extract_almanac_example.py Supplementary_Data.zip regenerated.csv`. [Extraction script and column mapping](examples/extract_almanac_example.py)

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

From the repository root, run the offline check with Python 3.10 or newer. It reads the original ranker’s two summary rows and the per-draw differences included in the repository. [Verification script and CSVs](examples/permutation_check)

```sh
python examples/permutation_check/verify.py
```

| Ranking metric | Observed gain over the identity baseline (archived 95% interval) | Recomputed mean gain under permutation | Draws at or above the observed gain |
|---|---:|---:|---:|
| NDCG@5 | +0.00545 [−0.00150, +0.01274] | −0.00985 | 0/200 |
| Pairwise accuracy | +0.00740 [−0.00424, +0.02025] | −0.02027 | 0/200 |

For each metric, the one-sided permutation *p* is (0 + 1)/(200 + 1) = 0.00498. The observed gains exceed every shuffled gain. Both archived intervals for the gain over the identity-only model include zero. This check recomputes the null statistics from the published draws. To refit on the study inputs, use the supplement adapter in the training guide. The full manuscript supplement is scheduled for public release after acceptance.

To check the wider set of archived results, extract the manuscript’s `Supplementary_Data.zip`, use the Python environment specified in the supplement and run the following commands from the extracted archive root.

```sh
cd partner_level_reproducibility
python validate_reported_results.py
```

The final line reads `All manuscript-linked numerical checks passed.` The individual permutations are in `outputs/control_permutation_null_draws.csv`. The model-refitting code is in `run_null_and_power_controls.py`. The package’s `benchmark --supplement` command reads the archived held-out predictions to recompute shortlist hit rates.

## Data provenance and tests

To identify the software used in an analysis, report `npj-screen-audit` and its version. For v0.4.0, the tagged source and installable package are available together. [Software release v0.4.0](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/releases/tag/v0.4.0)

The CSVs installed under `screen_audit/data/` contain aggregate estimates. In `Supplementary_Data.zip`, their sources are under `partner_level_reproducibility/outputs/`.

| File | Use |
|---|---|
| `candidate_partner_context_estimates.csv` | Pooled means, intervals, cell counts and BH correction |
| `candidate_partner_context_by_source.csv` | Mode-specific means, intervals and cell counts |
| `technical_partner_units.csv` | Identity of the measured TOP1 inhibitor |
| `partner_oof_predictions.csv.gz` | Budget evaluation using `target_z`, `pred_rank_partner_anchor` and `pred_rank_full` in the `leave_cell_out` scenario |

The underlying screening data are from GDSC combinations and NCI-ALMANAC. Their source terms apply. The Python code is available under the [MIT License](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/blob/v0.4.0/LICENSE).

To run the tests from the repository root, install the training extra to exercise the model-fitting and bootstrap tests.

```sh
python -m pip install '.[train]'
python -m unittest discover -s tests
```
