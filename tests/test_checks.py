"""Tests for the six DeltaGuard checks.

Run with pytest when it is available:
    python3 -m pytest tests/
Or with plain Python, no extra dependency:
    python3 tests/run_tests.py
"""

from __future__ import annotations

import pandas as pd

from deltaguard.checks import run_all_checks

BASE_CONFIG = {
    "keys": ["order_id"],
    "watermark_column": "updated_at",
    "required_columns": ["customer_id", "total"],
    "sample_size": 100,
    "checksum_columns": None,
    "watermark": None,
}


def make_frames():
    rows = [
        {"order_id": 1, "customer_id": 101, "total": 49.99,
         "updated_at": "2026-12-05T10:00:00"},
        {"order_id": 2, "customer_id": 102, "total": 129.50,
         "updated_at": "2026-12-05T11:30:00"},
        {"order_id": 3, "customer_id": 103, "total": 19.99,
         "updated_at": "2026-12-06T09:15:00"},
    ]
    source = pd.DataFrame(rows)
    target = pd.DataFrame(rows)
    return source, target


def test_clean_data_passes():
    source, target = make_frames()
    report = run_all_checks(source, target, BASE_CONFIG)
    assert report["passed"] is True
    assert all(c["passed"] for c in report["checks"])


def test_seeded_late_arrival_fails():
    source, target = make_frames()
    late = pd.DataFrame([{"order_id": 4, "customer_id": 104, "total": 59.99,
                          "updated_at": "2026-12-01T08:00:00"}])
    # The late row is in the source only: it arrived after the watermark
    # and the MERGE never picked it up.
    source = pd.concat([source, late], ignore_index=True)
    report = run_all_checks(source, target, BASE_CONFIG)
    late_check = next(c for c in report["checks"] if c["name"] == "late_arrivals")
    assert late_check["passed"] is False
    assert late_check["details"]["late_count"] == 1
    assert "4" in late_check["details"]["late_keys"]
    assert report["passed"] is False


def test_duplicate_key_fails():
    source, target = make_frames()
    target = pd.concat([target, target.iloc[[1]]], ignore_index=True)
    report = run_all_checks(source, target, BASE_CONFIG)
    coverage = next(c for c in report["checks"] if c["name"] == "key_coverage")
    assert coverage["passed"] is False
    assert "2" in coverage["details"]["duplicate_target_keys"]
    assert report["passed"] is False


def test_schema_drift_fails():
    source, target = make_frames()
    target = target.rename(columns={"total": "amount"})
    target["extra_col"] = "x"
    report = run_all_checks(source, target, BASE_CONFIG)
    drift = next(c for c in report["checks"] if c["name"] == "schema_drift")
    assert drift["passed"] is False
    assert "extra_col" in drift["details"]["new_columns"]
    assert "total" in drift["details"]["dropped_columns"]
    assert report["passed"] is False


def test_null_in_required_column_fails():
    source, target = make_frames()
    target.loc[0, "customer_id"] = None
    report = run_all_checks(source, target, BASE_CONFIG)
    nulls = next(c for c in report["checks"] if c["name"] == "nulls")
    assert nulls["passed"] is False
    assert nulls["details"]["target.customer_id"] == 1
    assert report["passed"] is False


def test_checksum_mismatch_fails():
    source, target = make_frames()
    target.loc[0, "total"] = 999.99
    report = run_all_checks(source, target, BASE_CONFIG)
    checksum = next(c for c in report["checks"] if c["name"] == "checksum_sample")
    assert checksum["passed"] is False
    assert "1" in checksum["details"]["mismatched_keys"]
    assert report["passed"] is False
