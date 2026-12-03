# 维度匹配零模型揭示背景感知化合物排序中隐藏的特征信息：对公开 TOP1 抑制剂联合筛选的评估

[English](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/blob/main/README.md) · **简体中文**

这个 Python 工具供肿瘤药理研究者**查询 TOP1 抑制剂联合用药的实测证据，评估模型挑选搭档化合物的表现**。输入癌种，可以看到哪些组合做过实验、响应相对筛选平均水平有多高，以及不同筛选是否支持同一发现。如果手上有模型对留出样本的预测，还可以检查每次只挑一两个候选时，模型有多大机会选中实测响应最高的搭档。

| 想做什么 | 需要提供什么 | 能得到什么 |
|---|---|---|
| 查询某一癌种的联合筛选证据 | 癌种名称，例如 `乳腺癌` | 报告列出实测搭档、联用的 TOP1 抑制剂、细胞系数和响应区间。查询涵盖 GDSC 中 12 个癌种的 41 个化合物–癌种组合。 |
| 比较论文中两种模型挑选候选的表现 | 每次选 1 个或 2 个候选，也可指定筛选面板 | 得到仅用化合物身份的模型和加入肿瘤背景的模型各自的命中数、命中率，以及差值的配对区间。合并评估涵盖 447 个细胞系的 583 项留出任务。 |
| 评估自己的模型 | 一份 CSV，每个候选对应一个实测响应和两组留出预测评分 | 在自己的数据上得到同样的候选名单比较。可用六个 NCI-ALMANAC 留出细胞系试跑，或用更小的合成示例查看文件格式。[实测示例](examples/almanac_held_out.csv) · [格式模板](examples/held_out_example.csv) |

内置报告描述的是历史**游离药物**筛选。源码已附 200 次置换的归档结果，使用 Python 标准库即可核验论文两项主要排序指标的置换统计量。[如何核验论文主结果](#核验论文主结果)

## 安装和首次运行

需要 Python 3.10 或更新版本。在终端克隆仓库，然后在自己的 Python 环境中安装。查询内置报告只需要 Python 标准库。

```sh
git clone https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking.git
cd dimension-matched-nulls-top1-ranking
python -m pip install .
screen-audit report --cancer 乳腺癌 --budget 2 --lang zh
```

也可以下载 wheel 安装包，在下载目录运行 `python -m pip install ./npj_screen_audit-0.3.2-py3-none-any.whl`。[下载 v0.3.2](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/releases/tag/v0.3.2)

示例文件位于源码目录。通过 wheel 安装的读者可下载并解压[本版本源码 ZIP](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/archive/refs/tags/v0.3.2.zip)，在解压后的根目录运行示例。

命令行默认显示英文。在任一子命令前后加上 `--lang zh`，即可查看简体中文帮助或报告。也可以用 `--lang en` 指定英文。Python API 和 `--json` 的输出在两种语言下都使用同一套英文字段名与标识符。

```sh
screen-audit --lang zh --help
screen-audit report --lang zh --help
screen-audit --lang zh report --cancer 乳腺癌 --budget 2
```

在 Python 中可查询同一份报告。

```python
from screen_audit import get_report

report = get_report("乳腺癌", budget=2)
for candidate in report["candidates"]:
    print(candidate["compound"], candidate["positive_evidence"])

benchmark = report["benchmark"]
print(f'在 {benchmark["n_queries"]} 个任务中，命中数从 '
      f'{benchmark["baseline_hits"]:.0f} 增至 {benchmark["context_hits"]:.0f}')
```

示例输出如下。

```text
AZD1775 anchor_only_support
AZD7762 one_mode_measured
Olaparib both_modes_support
在 583 个任务中，命中数从 317 增至 336
```

**如何读这个乳腺癌示例。** 共有 6 个符合条件的搭档，合并各筛选并进行多重检验校正后，3 个为阳性。奥拉帕利（Olaparib）在两项实测组合中的响应区间都高于各自的参照值：在 GDSC 锚定式筛选中与喜树碱（camptothecin）联用，在 GDSC 矩阵式筛选中与 SN-38 联用。AZD1775 仅在锚定式筛选中呈现这一结果。AZD7762 只有一种模式的记录。使用 `positives_only=False` 可以查看全部 6 个搭档。

这 3 个名字按药名的字母顺序排列。“每次选 2 个”用于另一项覆盖所有癌种的历史评估。在 583 项任务中，仅用化合物身份的模型有 317 次选中实测响应最高的搭档，加入肿瘤背景的模型有 336 次。命中率相差 +3.26 个百分点，95% 区间为 −0.16 至 +6.63，包含零。

## Python 接口

| 函数 | 返回结果 |
|---|---|
| `get_report(cancer, *, budget, panel="all", positives_only=True)` | 可转成 JSON 的字典，包含指定癌种的候选证据，以及所选数据集在指定预算下的基准评估。 |
| `list_cancers()` | 候选审计涵盖的 12 个癌种。查询时可以使用英文名称，也可以使用别名，包括常用中文名称。 |
| `get_candidates(cancer, *, positives_only=False)` | 默认返回所有符合条件的实测组合，包括合并分析为阴性和结论不确定的组合。 |
| `get_benchmark(panel, budget)` | 内置的命中率、命中数及两种模型命中率差值的配对区间。预算可取 1 或 2。数据集可选 `all`、`gdsc_matrix`、`gdsc_anchor` 或 `almanac`。 |
| `replay_benchmark(path, budget, *, panel="all")` | 读取论文 `Supplementary_Data.zip` 中的原始留出预测，重新计算基准结果。 |
| `evaluate_file(path, budget, *, panel=None, resamples=5000, seed=20261202)` | 对自备 CSV 中同一批留出候选的观测值和两组预测评分进行评估。 |

### 解读候选证据和基准结果

癌种筛选条件作用于候选证据。对每个候选化合物，`screens` 列出与之联用的 TOP1 抑制剂、筛选模式、细胞系数、平均标准化响应及其逐项 95% 区间。参照值是同一数据来源、同一 TOP1 抑制剂的平均响应。一个组合要判定为合并分析阳性，需同时满足合并均值大于零，以及对全部 41 个组合进行 Benjamini–Hochberg（BH）校正后 `q < 0.05`。各模式的区间反映该实测条件下的证据。不同模式使用的 TOP1 抑制剂及响应指标均可能不同。

`budget` 和 `panel` 作用于基准评估。如果入选候选中至少有一个取得该任务最高的实测游离药物联合响应，就计为一次命中。两种排序模型均使用候选化合物和 TOP1 抑制剂的身份信息，第二种模型还使用肿瘤背景特征。预测来自按细胞系分组的五折留出评估。一个任务由一个筛选数据集、一个细胞系和一种 TOP1 抑制剂确定，至少含五个实测候选。583 个任务覆盖 447 个细胞系，每个任务权重相同。

| 每个任务入选数 | 仅用身份信息 | 加入肿瘤背景 | 命中率差值，百分点（95% 区间） |
|---|---:|---:|---:|
| 1 | 207/583 (35.51%) | 191/583 (32.76%) | −2.74 [−5.63, 0.00] |
| 2 | 317/583 (54.37%) | 336/583 (57.63%) | +3.26 [−0.16, +6.63] |

Python 返回的命中率和差值以小数表示。要以百分点报告差值和区间，将 `delta`、`ci_low` 和 `ci_high` 分别乘以 100。单个筛选数据集的结果属于探索性分析。外推到依喜替康（exatecan）联合用药或抗体偶联药物（ADC）需要单独的证据。

## 用 NCI-ALMANAC 实测数据运行一次评估

这份 CSV 把论文中的留出预测与对应的实测响应放在同一行。示例按 DepMap 编号排序，取前 6 个符合条件的细胞系，保留每个细胞系在 ALMANAC 中所有合格任务的全部候选。选取时只看编号和每项任务至少 5 个候选这一条件。每个细胞系各有一项 SN-38 任务和一项拓扑替康（topotecan）任务，共 12 个完整任务，含 1,183 条候选记录。`observed` 列是根据实测 ComboScore 得到的标准化响应，两列模型评分均来自将对应细胞系留出训练的预测。[实测示例 CSV](examples/almanac_held_out.csv) · [NCI-ALMANAC 数据来源](https://www.cancer.gov/news-events/cancer-currents-blog/2017/nci-almanac-drug-combinations)

在源码根目录安装评估所需的依赖，再运行示例。

```sh
python -m pip install '.[evaluate]'
screen-audit evaluate examples/almanac_held_out.csv --panel almanac --budget 2 --lang zh
```

两种模型各在 **2/12 项任务（16.67%）** 中选中了实测响应最高的搭档，其中只有一项共同命中。例如，在细胞系 `ACH-000090` 与 SN-38 的任务中，仅背景模型命中。在 `ACH-000147` 与拓扑替康的任务中，仅身份基线命中。配对命中率差为 0.00 个百分点，按细胞系重采样的 95% 区间为 −25.00 至 +25.00 个百分点。这 6 个细胞系用于演示如何解读历史预测。论文对 ALMANAC 整个面板的估计请查看完整面板基准。

如需从完整补充包重新生成这份 CSV，可运行 `python examples/extract_almanac_example.py Supplementary_Data.zip regenerated.csv`。[提取脚本与列名映射](examples/extract_almanac_example.py)

## 复算基准结果或评估自己的预测

按细胞系重采样计算区间需要 NumPy。在源码目录运行 `python -m pip install '.[evaluate]'` 即可安装。通过 wheel 安装的用户可在同一环境中运行 `python -m pip install numpy`。

```python
from screen_audit import replay_benchmark, evaluate_file

paper = replay_benchmark("Supplementary_Data.zip", budget=2, panel="gdsc_matrix")
mine = evaluate_file("examples/held_out_example.csv", budget=2)
```

第一行调用需要提供论文补充文件 `Supplementary_Data.zip` 的实际路径。第二行调用使用仓库中的合成 CSV，其中有三个任务，每个任务含五个候选。预算为 2 时，两种模型各在三个任务中命中两次。评估自己的排序时，请对同一批留出候选提供实测结果和两个模型的预测评分。

| CSV 列名 | 含义 |
|---|---|
| `query_id` | 单个任务的唯一标识，对应一个细胞系、一个筛选数据集和一种 TOP1 抑制剂。 |
| `cell_id` | 细胞系标识，同一细胞系的不同任务共用该标识。 |
| `panel` | 筛选数据集，可用 `panel=` 指定评估范围。 |
| `candidate_id` | 候选在该任务内的唯一标识。 |
| `observed` | 实测响应，数值越大，排名越高。 |
| `baseline_score`、`context_score` | 基线模型和背景模型的留出预测评分，均须为有限数值，越大排名越高。 |

当多个候选并列取得最高实测响应时，选中其中任意一个即算命中。如果预测评分在入选边界处并列，工具计算从并列候选中等概率抽取剩余名额时的期望命中数，因此命中数可以是小数。配对百分位区间通过对整个细胞系重采样获得，每次抽中某个细胞系都会保留其全部任务。如果只有一个符合条件的细胞系，区间返回 `None`。

## 命令行

命令行调用与 Python API 相同的函数，支持 JSON 输出。在源码目录中也可以直接运行 `python -m screen_audit` 来查询内置数据。以下示例使用简体中文界面。

```sh
screen-audit cancers --lang zh
screen-audit report --cancer 乳腺癌 --budget 2 --lang zh
screen-audit report --cancer 结直肠癌 --budget 1 --all-candidates --json --lang zh
screen-audit benchmark --panel gdsc_matrix --budget 2 --lang zh
screen-audit benchmark --budget 2 --supplement /path/to/Supplementary_Data.zip --lang zh
screen-audit evaluate examples/held_out_example.csv --budget 2 --lang zh
```

## 核验论文主结果

论文英文题名为 *Dimension-matched null models reveal hidden feature information in context-aware compound ranking: an audit of public TOP1-inhibitor combination screens*。

在已知搭档化合物和 TOP1 抑制剂身份的前提下，肿瘤背景特征还能为搭档排序提供多少信息？论文在细胞系之间置换整组背景特征，使特征的数量和分布保持一致，同时打乱特征与原细胞系的对应关系。

在仓库根目录使用 Python 3.10 或更新版本运行以下命令即可离线核验。脚本读取仓库附带的两行排序模型汇总值和每次置换的差值。[核验脚本与 CSV](examples/permutation_check)

```sh
python examples/permutation_check/verify.py --lang zh
```

| 排序指标 | 相对身份基线的实测增益（归档的 95% 区间） | 复算的置换平均增益 | 置换增益达到或超过实测增益的次数 |
|---|---:|---:|---:|
| NDCG@5 | +0.00545 [−0.00150, +0.01274] | −0.00985 | 0/200 |
| 两两排序准确率 | +0.00740 [−0.00424, +0.02025] | −0.02027 | 0/200 |

两项指标的单侧置换 *p* 值均为 (0 + 1)/(200 + 1) = 0.00498。实测增益高于每一次置换增益，两项指标相对身份基线的增益区间都包含零。此处从归档的逐次结果复算置换统计量，重新拟合模型需使用完整补充材料，计划在论文接收后公开。

要进一步核验论文的整套归档数值，请解压 `Supplementary_Data.zip`，使用补充材料指定的 Python 环境，在解压后的根目录运行以下命令。

```sh
cd partner_level_reproducibility
python validate_reported_results.py
```

验证通过后，最后一行为 `All manuscript-linked numerical checks passed.`。各次置换的结果位于 `outputs/control_permutation_null_draws.csv`，重新拟合模型的脚本为 `run_null_and_power_controls.py`。Python 包中的 `benchmark --supplement` 命令读取已归档的留出预测，用于复算候选名单的命中率。

## 数据来源与测试

报告使用的软件时，请注明包名 `npj-screen-audit` 和版本。v0.3.2 的版本页同时提供对应源码和安装包。[软件版本 v0.3.2](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/releases/tag/v0.3.2)

安装包 `screen_audit/data/` 中的 CSV 保存汇总估计值。对应源文件位于 `Supplementary_Data.zip` 的 `partner_level_reproducibility/outputs/` 目录中。

| 文件 | 用途 |
|---|---|
| `candidate_partner_context_estimates.csv` | 合并均值、区间、细胞系数及 BH 校正结果 |
| `candidate_partner_context_by_source.csv` | 各筛选模式的均值、区间和细胞系数 |
| `technical_partner_units.csv` | 实测组合使用的 TOP1 抑制剂身份信息 |
| `partner_oof_predictions.csv.gz` | 取 `leave_cell_out` 情形中的 `target_z`、`pred_rank_partner_anchor` 和 `pred_rank_full` 计算不同预算下的命中情况 |

上游筛选数据来自 GDSC combinations 和 NCI-ALMANAC，依各自数据源的条款使用。Python 代码采用 [MIT 许可证](https://github.com/LinkBridgeLabs/dimension-matched-nulls-top1-ranking/blob/v0.3.2/LICENSE)。

在仓库根目录运行以下命令。安装可选评估依赖后，测试也会覆盖按细胞系进行 Bootstrap 重采样的计算。

```sh
python -m pip install '.[evaluate]'
python -m unittest discover -s tests
```
