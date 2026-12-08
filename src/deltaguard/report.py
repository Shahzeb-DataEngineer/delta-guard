"""Report rendering for DeltaGuard: console output and JSON file."""

from __future__ import annotations

import json


def format_report(report: dict) -> str:
    """Render the report as plain console text."""
    lines = []
    lines.append("DeltaGuard validation report")
    lines.append("=" * 27)
    for check in report["checks"]:
        status = "PASS" if check["passed"] else "FAIL"
        lines.append(f"[{status}] {check['name']}: {check['summary']}")
    lines.append("-" * 27)
    overall = "PASS" if report["passed"] else "FAIL"
    lines.append(f"Overall: {overall}")
    return "\n".join(lines)


def write_json_report(report: dict, path: str) -> None:
    """Write the same report as JSON."""
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, default=str)
