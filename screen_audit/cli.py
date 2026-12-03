"""Command-line interface for the screening audit."""

import json

from .budget import evaluate_file, get_benchmark
from .cli_arguments import parse_arguments
from .errors import localized_error
from .evidence import list_cancers
from .presentation import cancer_name, format_budget, format_candidates
from .replay import replay_benchmark
from .report import get_report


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
        else:
            output = list_cancers()
            if not args.json:
                print("\n".join(cancer_name(name, lang) for name in output))
    except (ValueError, OSError, ImportError) as exc:
        parser.exit(2, f"screen-audit: {localized_error(exc, lang)}\n")
    if args.json:
        print(json.dumps(output, ensure_ascii=False, indent=2, allow_nan=False))
    return 0
