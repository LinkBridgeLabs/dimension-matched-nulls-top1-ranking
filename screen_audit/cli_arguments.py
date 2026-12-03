"""Language selection and help for the screening audit command line."""

import argparse
from functools import partial
import sys

from .budget import BENCHMARK_PANELS


def _parse_error_zh(message):
    """Translate argparse's standard diagnostics, keeping option names and values."""
    for prefix, label in (
        ("the following arguments are required: ", "缺少必填参数："),
        ("unrecognized arguments: ", "无法识别的参数："),
        ("ambiguous option: ", "选项不明确："),
    ):
        if message.startswith(prefix):
            return label + message[len(prefix):]
    if message.startswith("argument "):
        name, _, detail = message[len("argument "):].partition(": ")
        if detail == "expected one argument":
            detail = "需要一个参数值"
        elif detail.startswith("invalid choice: "):
            value, _, options = detail[len("invalid choice: "):].rpartition(" (choose from ")
            detail = f"无效选项 {value}。可选值为 {options.removesuffix(')')}"
        elif detail.startswith("invalid int value: "):
            detail = "需要整数，收到 " + detail.removeprefix("invalid int value: ")
        elif detail.startswith("ignored explicit argument "):
            detail = "该选项不接受参数值 " + detail.removeprefix("ignored explicit argument ")
        return f"参数 {name}：{detail}"
    return message


class _HelpFormatter(argparse.HelpFormatter):
    def __init__(self, *args, lang, **kwargs):
        super().__init__(*args, **kwargs)
        self.usage_prefix = "用法： " if lang == "zh" else "usage: "

    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, self.usage_prefix if prefix is None else prefix)


class _Parser(argparse.ArgumentParser):
    """Use the same explicit language for headings, options and diagnostics."""

    def __init__(self, *args, lang, **kwargs):
        super().__init__(*args, add_help=False,
                         formatter_class=partial(_HelpFormatter, lang=lang), **kwargs)
        self.lang = lang
        self._positionals.title = self.text("positional arguments", "位置参数")
        self._optionals.title = self.text("options", "选项")
        self.add_argument("-h", "--help", action="help",
                          help=self.text("show this help message and exit", "显示帮助并退出"))
        self.add_argument("--lang", choices=("en", "zh"), default=argparse.SUPPRESS,
                          help=self.text("choose English (en, default) or Simplified Chinese (zh)",
                                         "选择界面语言，默认为英语（en），可选简体中文（zh）"))

    def text(self, english, chinese):
        return chinese if self.lang == "zh" else english

    def error(self, message):
        self.print_usage(sys.stderr)
        if self.lang == "zh":
            self.exit(2, f"{self.prog}：错误：{_parse_error_zh(message)}\n")
        self.exit(2, f"{self.prog}: error: {message}\n")


def parse_arguments(argv=None):
    # Help actions terminate parsing immediately. Read the language first so it
    # also applies in calls such as "report --help --lang zh".
    argv = sys.argv[1:] if argv is None else list(argv)
    probe = argparse.ArgumentParser(add_help=False, exit_on_error=False)
    probe.add_argument("--lang", default="en")
    try:
        requested, _ = probe.parse_known_args(argv)
        lang = "zh" if requested.lang == "zh" else "en"
    except argparse.ArgumentError:
        lang = "en"  # The complete parser reports the invalid option below.

    parser = _Parser(prog="screen-audit", lang=lang)
    tr = parser.text
    parser.description = tr(
        "Companion to the study of dimension-matched null models for context-aware compound ranking. "
        "Explore measured TOP1-inhibitor combinations and evaluate screening shortlists.",
        "背景感知化合物排序与维度匹配零模型研究的配套工具。"
        "查询 TOP1 抑制剂联合筛选的实测证据，评估候选名单的命中表现。")
    commands = parser.add_subparsers(dest="command", required=True,
                                     title=tr("commands", "命令"),
                                     parser_class=partial(_Parser, lang=lang))
    report = commands.add_parser("report", help=tr(
        "show cancer-specific evidence alongside a panel benchmark", "显示指定癌种的实测证据和所选面板的基准结果"))
    report.add_argument("--cancer", required=True, metavar=tr("CANCER", "癌种"),
                        help=tr("cancer name or alias, e.g. breast", "癌种名称或别名，例如乳腺癌"))
    report.add_argument("--all-candidates", action="store_true", help=tr(
        "include negative and inconclusive pairs", "同时显示结果为阴性或尚无定论的组合"))
    benchmark = commands.add_parser("benchmark", help=tr(
        "compare two rankers on held-out screens", "用留出的筛选任务比较两种排序模型"))
    benchmark.add_argument("--supplement", metavar="ZIP", help=tr(
        "recompute using the paper's Supplementary_Data.zip", "使用论文补充文件 Supplementary_Data.zip 重新计算"))
    for cmd in (benchmark, report):
        cmd.add_argument("--panel", choices=BENCHMARK_PANELS, default="all", help=tr(
            "scope of the historical benchmark", "指定历史基准使用的筛选面板"))
    evaluate = commands.add_parser("evaluate", help=tr(
        "compare held-out predictions from your own CSV", "比较自备 CSV 中两组留出预测"))
    evaluate.add_argument("path", metavar="CSV", help=tr(
        "CSV using the schema in the README", "按使用说明中的列格式准备的 CSV 文件"))
    evaluate.add_argument("--panel", metavar=tr("PANEL", "面板"), help=tr(
        "select a panel within the supplied file", "指定输入文件中的一个筛选面板"))
    cancers = commands.add_parser("cancers", help=tr(
        "list cancer types in the study", "列出研究涵盖的癌种"))
    for cmd in (report, benchmark, evaluate):
        cmd.add_argument("--budget", type=int, choices=(1, 2), required=True, help=tr(
            "shortlist size per task", "每个任务可选的候选化合物数量"))
    for cmd in (report, benchmark, evaluate, cancers):
        cmd.add_argument("--json", action="store_true", help=tr(
            "emit machine-readable JSON with canonical identifiers", "输出保留标准标识符的机器可读 JSON"))
    return parser, parser.parse_args(argv), lang
