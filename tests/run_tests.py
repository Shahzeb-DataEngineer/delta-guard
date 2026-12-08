"""Plain-Python test runner for DeltaGuard, no pytest needed.

Usage from the repo root:
    python3 tests/run_tests.py
"""

from __future__ import annotations

import os
import sys
import traceback

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.dirname(__file__))

import test_checks


def main() -> int:
    tests = [name for name in dir(test_checks) if name.startswith("test_")]
    failed = 0
    for name in sorted(tests):
        try:
            getattr(test_checks, name)()
            print(f"PASS {name}")
        except Exception:
            failed += 1
            print(f"FAIL {name}")
            traceback.print_exc()
    print(f"\n{len(tests) - failed}/{len(tests)} tests passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
