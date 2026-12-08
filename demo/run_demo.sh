#!/usr/bin/env bash
# Run the DeltaGuard demo from the repo root. No Spark needed.
set -e
cd "$(dirname "$0")/.."
python3 demo/demo.py
