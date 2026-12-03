"""Command-line interface for the screening audit."""

import argparse
import json

from .budget import BENCHMARK_PANELS, evaluate_file, get_benchmark
from .evidence import list_cancers
from .replay import replay_benchmark
from .report import get_report


SUPPORT = {
    "both_modes_support": "Both screen intervals are above their reference",
    "anchor_only_support": "Two modes measured; only the anchor interval is above reference",
    "matrix_only_support": "Two modes measured; only the matrix interval is above reference",
    "one_mode_measured": "One mode measured; cross-mode consistency unassessed",
    "neither_mode_supports": "Neither screen interval is wholly above its reference",
}


def format_candidates(report):
    rows = report["candidates"]
    print(f"Candidate evidence | {report['cancer']}")
    print(f"{len(rows)} of {report['eligible_pairs']} eligible partners shown "
          f"({report['selection']}; alphabetical order)")
    print("Scores are measured standardized responses relative to each screen and TOP1 inhibitor.")
    supported = [row["compound"] for row in rows if row["positive_evidence"] == "both_modes_support"]
    if supported:
        print("Pooled positives with both screen intervals above reference: " + ", ".join(supported))
    if not rows:
        print("No pooled positive candidate in this cancer. Use --all-candidates to inspect all estimates.")
    for row in rows:
        pooled = row["pooled"]
        print(f"\n{row['compound']} | pooled {pooled['status']} | "
              f"mean z {pooled['mean_z']:+.3f}, BH q {pooled['q_bh']:.3g}")
        for screen in row["screens"]:
            print(f"  {screen['source']} + {screen['top1_inhibitor']}: "
                  f"mean z {screen['mean_z']:+.3f} "
                  f"[{screen['ci_low']:+.3f}, {screen['ci_high']:+.3f}], "
                  f"{screen['n_cells']} cells")
        note = SUPPORT.get(row["positive_evidence"])
        if note:
            print(f"  {note}.")


def format_budget(result, *, custom=False):
    title = "Evaluation of supplied predictions" if custom else "Historical panel benchmark"
    print(f"{title} | {result['panel']} | budget {result['budget']}")
    if not custom:
        print("Scope: all eligible cells in the selected panel(s), across cancer types.")
    print(f"{result['n_queries']} held-out tasks, {result['n_cells']} cell lines")
    labels = ("Supplied baseline", "Supplied context model") if custom else ("Partner + TOP1 identity", "Identity + tumor context")
    for label, key in zip(labels, ("baseline", "context")):
        print(f"  {label}: {result[key + '_hits']:g}/{result['n_queries']} hits "
              f"({result[key + '_rate']:.2%})")
    delta = 100 * result["delta"]
    if result["ci_low"] is None:
        interval = "95% interval unavailable"
    else:
        interval = f"95% interval [{100 * result['ci_low']:+.2f}, {100 * result['ci_high']:+.2f}]"
    print(f"  Context minus baseline: {delta:+.2f} percentage points, {interval}.")
    if result["ci_low"] is not None and result["ci_low"] < 0 < result["ci_high"]:
        print("  The interval includes both lower and higher hit rates for the context model.")
    if result.get("excluded_queries"):
        print(f"  Tasks excluded (<5 candidates): {result['excluded_queries']}")
    if custom:
        print("A hit selects a partner with the highest observed response in that task.")
    for note in result.get("notes", []):
        print(f"  {note}")


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="screen-audit",
        description="Explore measured candidate evidence and the practical value of screening shortlists.")
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser("report", help="show cancer-specific evidence alongside a panel benchmark")
    report.add_argument("--cancer", required=True, help="cancer name or alias, e.g. breast or 乳腺癌")
    report.add_argument("--all-candidates", action="store_true", help="include negative and inconclusive pairs")
    benchmark = commands.add_parser("benchmark", help="compare the two rankers on the original held-out screens")
    benchmark.add_argument("--supplement", metavar="ZIP", help="recompute using the paper's Supplementary_Data.zip")
    for cmd in (benchmark, report):
        cmd.add_argument("--panel", choices=BENCHMARK_PANELS, default="all", help="scope of historical benchmark")
    evaluate = commands.add_parser("evaluate", help="compare held-out predictions from your own CSV")
    evaluate.add_argument("path", help="CSV using the schema in the README")
    evaluate.add_argument("--panel", help="optional panel selection within the supplied file")
    cancers = commands.add_parser("cancers", help="list the cancer contexts in the study audit")
    for cmd in (report, benchmark, evaluate):
        cmd.add_argument("--budget", type=int, choices=(1, 2), required=True, help="shortlist size per task")
    for cmd in (report, benchmark, evaluate, cancers):
        cmd.add_argument("--json", action="store_true", help="emit machine-readable JSON")

    args = parser.parse_args(argv)
    try:
        if args.command == "report":
            output = get_report(
                args.cancer, budget=args.budget, panel=args.panel,
                positives_only=not args.all_candidates,
            )
            if not args.json:
                format_candidates(output)
                print()
                format_budget(output["benchmark"])
        elif args.command in ("benchmark", "evaluate"):
            custom = args.command == "evaluate"
            if custom:
                output = evaluate_file(args.path, args.budget, panel=args.panel)
            elif args.supplement:
                output = replay_benchmark(args.supplement, args.budget, panel=args.panel)
            else:
                output = get_benchmark(args.panel, args.budget)
            if not args.json:
                format_budget(output, custom=custom)
        else:
            output = list_cancers()
            if not args.json:
                print("\n".join(output))
    except (ValueError, OSError, ImportError) as exc:
        parser.exit(2, f"screen-audit: {exc}\n")
    if args.json:
        print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
    return 0
