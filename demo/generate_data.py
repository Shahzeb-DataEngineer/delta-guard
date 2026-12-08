"""Seed demo data for DeltaGuard.

Two modes:
  clean - source and target match, every check passes.
  bad   - one seeded late arrival (order 6, updated_at older than the
          watermark) and one duplicate key in the target (order 2 twice).

Usage:
    python3 demo/generate_data.py --mode clean --outdir demo/data
    python3 demo/generate_data.py --mode bad --outdir demo/data
"""

from __future__ import annotations

import argparse
import csv
import os

COLUMNS = ["order_id", "customer_id", "total", "status", "updated_at"]

BASE_ROWS = [
    {"order_id": 1, "customer_id": 101, "total": 49.99, "status": "shipped",
     "updated_at": "2026-12-05T10:00:00"},
    {"order_id": 2, "customer_id": 102, "total": 129.50, "status": "shipped",
     "updated_at": "2026-12-05T11:30:00"},
    {"order_id": 3, "customer_id": 103, "total": 19.99, "status": "delivered",
     "updated_at": "2026-12-06T09:15:00"},
    {"order_id": 4, "customer_id": 104, "total": 75.00, "status": "shipped",
     "updated_at": "2026-12-06T10:45:00"},
    {"order_id": 5, "customer_id": 105, "total": 210.00, "status": "processing",
     "updated_at": "2026-12-06T12:00:00"},
]

# The seeded late arrival: updated_at 2026-12-01, older than the watermark
# (the newest updated_at already in the target, 2026-12-06).
LATE_ROW = {"order_id": 6, "customer_id": 106, "total": 59.99,
            "status": "processing", "updated_at": "2026-12-01T08:00:00"}


def write_csv(path: str, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed DeltaGuard demo data.")
    parser.add_argument("--mode", choices=["clean", "bad"], required=True)
    parser.add_argument("--outdir", default="demo/data")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    if args.mode == "clean":
        source_rows = list(BASE_ROWS)
        target_rows = list(BASE_ROWS)
    else:
        source_rows = list(BASE_ROWS) + [LATE_ROW]
        # Target holds a duplicate of order 2, the seeded duplicate key,
        # but not the late row: it arrived after the watermark and the
        # MERGE never picked it up.
        target_rows = list(BASE_ROWS) + [dict(BASE_ROWS[1])]

    write_csv(os.path.join(args.outdir, "source.csv"), source_rows)
    write_csv(os.path.join(args.outdir, "target.csv"), target_rows)
    print(f"Wrote {args.mode} demo data: "
          f"{len(source_rows)} source rows, {len(target_rows)} target rows.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
