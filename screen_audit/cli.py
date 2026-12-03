"""Command-line interface for the screening audit."""

import json
import sys

from .budget import evaluate_file, get_benchmark
from .cli_arguments import parse_arguments
from .errors import localized_error
from .evidence import list_cancers
from .presentation import cancer_name, format_budget, format_candidates
from .replay import replay_benchmark
from .report import get_report


def _training_progress(stage, current, total, lang):
    if stage == "permutation":
        label = "已完成整条细胞表达谱置换" if lang == "zh" else "Completed whole-profile permutations"
        message = f"{label} {current}/{total}"
    else:
        groups = {"observed": ("cell", "细胞系"), "lineage": ("lineage", "谱系"),
                  "panel": ("panel", "面板"), "anchor": ("anchor", "主药")}
        en, zh = groups[stage]
        message = f"按{zh}留出拟合 {total} 折" if lang == "zh" else f"Fitting {total} held-out {en} folds"
    print(message, file=sys.stderr, flush=True)


def main(argv=None):
    parser, args, lang = parse_arguments(argv)
    try:
        if args.command == "report":
            output = get_report(
                args.cancer, budget=args.budget, panel=args.panel,
                positives_only=not args.all_candidates,
            )
            if not args.json:
                format_candidates(output, lang=lang)
                print()
                format_budget(output["benchmark"], lang=lang)
        elif args.command in ("benchmark", "evaluate"):
            custom = args.command == "evaluate"
            if custom:
                output = evaluate_file(args.path, args.budget, panel=args.panel)
            elif args.supplement:
                output = replay_benchmark(args.supplement, args.budget, panel=args.panel)
            else:
                output = get_benchmark(args.panel, args.budget)
            if not args.json:
                format_budget(output, custom=custom, lang=lang)
        elif args.command == "train":
            from .training import run_training
            output = run_training(
                args.responses, args.expression, args.output, folds=args.folds,
                permutations=args.permutations, resamples=args.resamples, threads=args.threads,
                seed=args.seed, extra_cv=args.extra_cv,
                progress=lambda stage, current, total: _training_progress(stage, current, total, lang),
            )
            if not args.json:
                for row in output["metrics"]:
                    print(f"{row['comparison']} / {row['metric']}: "
                          f"Δ {row['observed_delta']:+.5f}, p = {row['permutation_p_one_sided']:.5g}")
                print(("结果目录：" if lang == "zh" else "Results: ") + str(args.output))
        else:
            output = list_cancers()
            if not args.json:
                print("\n".join(cancer_name(name, lang) for name in output))
    except (ValueError, OSError, ImportError) as exc:
        parser.exit(2, f"screen-audit: {localized_error(exc, lang)}\n")
    if args.json:
        print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
    return 0
