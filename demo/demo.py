"""Run the DeltaGuard demo end to end, no Spark needed.

Step 1: seed clean data and validate, expect exit code 0 (PASS).
Step 2: seed bad data (one late arrival, one duplicate key) and validate,
        expect exit code 1 (FAIL) with both problems named in the report.

Run from the repo root:
    python3 demo/demo.py
"""

from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_cli(output: str) -> int:
    env = dict(os.environ)
    env["PYTHONPATH"] = os.path.join(ROOT, "src")
    cmd = [
        sys.executable, "-m", "deltaguard.cli", "validate",
        "--config", os.path.join(ROOT, "demo", "config.yaml"),
        "--output", output,
    ]
    proc = subprocess.run(cmd, env=env, cwd=ROOT)
    return proc.returncode


def seed(mode: str) -> None:
    cmd = [sys.executable, "demo/generate_data.py", "--mode", mode,
           "--outdir", "demo/data"]
    subprocess.run(cmd, cwd=ROOT, check=True)


def main() -> int:
    print("=== DeltaGuard demo: clean data (expect PASS, exit 0) ===")
    seed("clean")
    clean_code = run_cli(os.path.join(ROOT, "demo", "report-clean.json"))
    print(f"Clean run exit code: {clean_code}\n")

    print("=== DeltaGuard demo: seeded bad data (expect FAIL, exit 1) ===")
    seed("bad")
    bad_code = run_cli(os.path.join(ROOT, "demo", "report-bad.json"))
    print(f"Bad run exit code: {bad_code}\n")

    ok = clean_code == 0 and bad_code == 1
    print("Demo result:", "OK, both runs behaved as expected" if ok
          else "UNEXPECTED, check the exit codes above")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
