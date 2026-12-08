"""DeltaGuard CLI.

Usage:
    deltaguard validate --config config.yaml [--output report.json]

Exit codes: 0 pass, 1 fail, 2 config or load error.
"""

from __future__ import annotations

import argparse
import sys

from .checks import run_all_checks
from .config import ConfigError, load_config
from .loaders import LoadError, load_table
from .report import format_report, write_json_report


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        config = load_config(args.config)
        source = load_table(config["source"])
        target = load_table(config["target"])
    except (ConfigError, LoadError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    report = run_all_checks(source, target, config)
    print(format_report(report))
    if args.output:
        write_json_report(report, args.output)
        print(f"Report written to {args.output}")
    return 0 if report["passed"] else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deltaguard",
        description="Validate a Delta Lake table right after a CDC load.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    validate = sub.add_parser(
        "validate", help="run the six checks from a YAML config"
    )
    validate.add_argument("--config", required=True, help="path to config.yaml")
    validate.add_argument("--output", help="write the JSON report to this path")
    validate.set_defaults(func=cmd_validate)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
