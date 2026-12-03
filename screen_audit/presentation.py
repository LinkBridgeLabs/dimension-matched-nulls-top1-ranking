"""Human-readable screening reports in English and Simplified Chinese."""

from .evidence import _CANCER_ALIASES


_SUPPORT = {
    "both_modes_support": "Both screen intervals are above their reference.",
    "anchor_only_support": "Two modes measured; only the anchor interval is above reference.",
    "matrix_only_support": "Two modes measured; only the matrix interval is above reference.",
    "one_mode_measured": "One mode measured; cross-mode consistency unassessed.",
    "neither_mode_supports": "Neither screen interval is wholly above its reference.",
}

_ZH = {
    "Candidate evidence | {cancer}": "候选化合物的实测证据 | {cancer}",
    "{shown} of {eligible} eligible partners shown ({selection}; alphabetical order)":
        "共 {eligible} 个符合条件的搭档化合物，显示 {shown} 个（{selection}，按药名的字母顺序排列）",
    "pooled BH-positive only": "仅显示合并分析经 BH 校正后为阳性的结果",
    "all statuses": "所有结果",
    "Scores are measured standardized responses relative to each screen and TOP1 inhibitor.":
        "每项筛选均以相应 TOP1 抑制剂的平均反应为参照，对实测反应进行标准化。",
    "Pooled positives with both screen intervals above reference: {names}":
        "以下化合物在合并分析中为阳性，且两种筛选模式的区间均高于各自参照值：{names}",
    "No pooled positive candidate in this cancer. Use --all-candidates to inspect all estimates.":
        "该癌种中没有搭档化合物在合并分析中达到阳性标准。使用 --all-candidates 查看全部估计值。",
    "{compound} | pooled {status} | mean z {mean_z:+.3f}, BH q {q_bh:.3g}":
        "{compound} | 合并分析{status} | 平均 z 值 {mean_z:+.3f}，BH 校正 q 值 {q_bh:.3g}",
    "positive": "阳性",
    "negative": "阴性",
    "inconclusive": "结果不确定",
    "{source} + {top1_inhibitor}: mean z {mean_z:+.3f} [{ci_low:+.3f}, {ci_high:+.3f}], {n_cells} cells":
        "{source} + {top1_inhibitor}：平均 z 值 {mean_z:+.3f}，95% 区间 [{ci_low:+.3f}, {ci_high:+.3f}]，{n_cells} 个细胞系",
    "Both screen intervals are above their reference.":
        "两种筛选模式的区间均高于各自的参照值。",
    "Two modes measured; only the anchor interval is above reference.":
        "两种模式均有实测数据，仅锚定式筛选的区间完全高于参照值。",
    "Two modes measured; only the matrix interval is above reference.":
        "两种模式均有实测数据，仅矩阵式筛选的区间完全高于参照值。",
    "One mode measured; cross-mode consistency unassessed.":
        "仅一种模式有实测数据，无法评估两种模式的一致性。",
    "Neither screen interval is wholly above its reference.":
        "两种筛选模式的区间均未完全高于各自的参照值。",
    "Evaluation of supplied predictions": "自有预测的评估结果",
    "Historical panel benchmark": "历史筛选面板的基准结果",
    "{title} | {panel} | budget {budget}": "{title} | {panel} | 每项任务选 {budget} 个候选化合物",
    "Scope: all eligible cells in the selected panel(s), across cancer types.":
        "涵盖所选筛选面板中来自所有癌种、符合条件的细胞系。",
    "{n_queries} held-out tasks, {n_cells} cell lines":
        "{n_queries} 项留出测试任务，涉及 {n_cells} 个细胞系",
    "Supplied baseline": "输入的基线模型",
    "Supplied context model": "输入的背景模型",
    "Partner + TOP1 identity": "搭档化合物与 TOP1 抑制剂身份",
    "Identity + tumor context": "化合物身份与肿瘤背景",
    "{label}: {hits:g}/{n_queries} hits ({rate:.2%})": "{label}：命中 {hits:g}/{n_queries} 项任务（{rate:.2%}）",
    "95% interval unavailable": "无法估计 95% 区间",
    "95% interval [{low:+.2f}, {high:+.2f}]": "95% 区间 [{low:+.2f}, {high:+.2f}]",
    "Context minus baseline: {delta:+.2f} percentage points, {interval}.":
        "背景模型与基线模型的命中率之差为 {delta:+.2f} 个百分点，{interval}。",
    "The interval includes both lower and higher hit rates for the context model.":
        "区间涵盖零，背景模型的命中率可能低于或高于基线模型。",
    "Tasks excluded (<5 candidates): {count}": "因候选化合物少于 5 个而排除的任务数为 {count}。",
    "A hit selects a partner with the highest observed response in that task.":
        "入选名单中含有该任务实测反应最高的搭档化合物，即为命中。",
    "Historical hits refer to the best measured candidate in each task.":
        "历史筛选中的命中指选中了该任务实测反应最高的候选化合物。",
    "Source-specific results are exploratory.": "按数据来源单独计算的结果属于探索性分析。",
    "Interpret as a held-out benchmark only if both input scores were generated out of sample.":
        "两种模型均须对训练集以外的样本进行预测，才能将结果解释为留出测试表现。",
    "Only one cell is eligible; the cell-cluster interval is unavailable.":
        "只有一个细胞系符合条件，无法按细胞系聚类估计区间。",
    "Few independent cells are available; the cluster interval is imprecise.":
        "独立细胞系数量较少，按细胞系聚类估计的区间精度有限。",
}

_PANELS_ZH = {
    "all": "全部面板",
    "gdsc_anchor": "GDSC 锚定式筛选",
    "gdsc_matrix": "GDSC 矩阵式筛选",
    "almanac": "NCI-ALMANAC",
}


def _zh(message):
    return _ZH.get(message, message)


def cancer_name(name, lang="en"):
    """Return the study's display name for a canonical cancer context."""
    if lang == "zh":
        for alias in reversed(_CANCER_ALIASES.get(name, ())):
            if not alias.isascii():
                return alias
    return name


def _panel_name(name, lang):
    return _PANELS_ZH.get(name.lower(), name) if lang == "zh" else name


def format_candidates(report, *, lang="en"):
    tr = _zh if lang == "zh" else str
    rows = report["candidates"]
    print(tr("Candidate evidence | {cancer}").format(cancer=cancer_name(report["cancer"], lang)))
    print(tr("{shown} of {eligible} eligible partners shown ({selection}; alphabetical order)").format(
        shown=len(rows), eligible=report["eligible_pairs"], selection=tr(report["selection"])))
    print(tr("Scores are measured standardized responses relative to each screen and TOP1 inhibitor."))
    supported = [row["compound"] for row in rows if row["positive_evidence"] == "both_modes_support"]
    if supported:
        separator = "、" if lang == "zh" else ", "
        print(tr("Pooled positives with both screen intervals above reference: {names}").format(
            names=separator.join(supported)))
    if not rows:
        print(tr("No pooled positive candidate in this cancer. Use --all-candidates to inspect all estimates."))
    for row in rows:
        pooled = row["pooled"]
        print()
        print(tr("{compound} | pooled {status} | mean z {mean_z:+.3f}, BH q {q_bh:.3g}").format(
            compound=row["compound"], status=tr(pooled["status"]), mean_z=pooled["mean_z"], q_bh=pooled["q_bh"]))
        for screen in row["screens"]:
            line = tr("{source} + {top1_inhibitor}: mean z {mean_z:+.3f} [{ci_low:+.3f}, {ci_high:+.3f}], {n_cells} cells")
            print("  " + line.format_map({**screen, "source": _panel_name(screen["source"], lang)}))
        note = _SUPPORT.get(row["positive_evidence"])
        if note:
            print("  " + tr(note))


def format_budget(result, *, custom=False, lang="en"):
    tr = _zh if lang == "zh" else str
    title = "Evaluation of supplied predictions" if custom else "Historical panel benchmark"
    print(tr("{title} | {panel} | budget {budget}").format(
        title=tr(title), panel=_panel_name(result["panel"], lang), budget=result["budget"]))
    if not custom:
        print(tr("Scope: all eligible cells in the selected panel(s), across cancer types."))
    print(tr("{n_queries} held-out tasks, {n_cells} cell lines").format_map(result))
    labels = ("Supplied baseline", "Supplied context model") if custom else ("Partner + TOP1 identity", "Identity + tumor context")
    for label, key in zip(labels, ("baseline", "context")):
        print("  " + tr("{label}: {hits:g}/{n_queries} hits ({rate:.2%})").format(
            label=tr(label), hits=result[key + "_hits"], n_queries=result["n_queries"], rate=result[key + "_rate"]))
    if result["ci_low"] is None:
        interval = tr("95% interval unavailable")
    else:
        interval = tr("95% interval [{low:+.2f}, {high:+.2f}]").format(
            low=100 * result["ci_low"], high=100 * result["ci_high"])
    print("  " + tr("Context minus baseline: {delta:+.2f} percentage points, {interval}.").format(
        delta=100 * result["delta"], interval=interval))
    if result["ci_low"] is not None and result["ci_low"] < 0 < result["ci_high"]:
        print("  " + tr("The interval includes both lower and higher hit rates for the context model."))
    if result.get("excluded_queries"):
        print("  " + tr("Tasks excluded (<5 candidates): {count}").format(count=result["excluded_queries"]))
    if custom:
        print("  " + tr("A hit selects a partner with the highest observed response in that task."))
    for note in result.get("notes", []):
        print("  " + tr(note))
