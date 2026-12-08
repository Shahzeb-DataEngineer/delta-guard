"""The six DeltaGuard checks, as pure functions over pandas DataFrames.

Each check takes (source, target, config) and returns a dict with:
  name    - short check name
  passed  - True when nothing is wrong
  summary - one line for the console report
  details - numbers and example keys for the JSON report

run_all_checks runs all six and returns the full report dict.
"""

from __future__ import annotations

import hashlib

import pandas as pd

MAX_EXAMPLES = 10


def _key_tuple(df: pd.DataFrame, keys: list[str]) -> pd.Series:
    """One string per row, joining the key columns."""
    return df[keys].astype(str).agg("|".join, axis=1)


def _check_columns(df: pd.DataFrame, columns: list[str], side: str) -> list[str]:
    missing = [c for c in columns if c not in df.columns]
    if missing:
        return [f"{side} is missing columns: {', '.join(missing)}"]
    return []


def check_row_counts(source: pd.DataFrame, target: pd.DataFrame, config: dict) -> dict:
    """Check 1: row counts, plus added, updated and deleted in this load.

    Added = keys in source but not target, deleted = keys in target but
    not source, updated = keys on both sides where a non-key value differs.
    """
    keys = config["keys"]
    errors = _check_columns(source, keys, "source") + _check_columns(target, keys, "target")
    if errors:
        return {"name": "row_counts", "passed": False, "summary": "; ".join(errors),
                "details": {"source_rows": len(source), "target_rows": len(target)}}

    src_keys = set(_key_tuple(source, keys))
    tgt_keys = set(_key_tuple(target, keys))
    added = sorted(src_keys - tgt_keys)
    deleted = sorted(tgt_keys - src_keys)

    updated = 0
    common = src_keys & tgt_keys
    if common:
        compare_cols = [c for c in source.columns if c not in keys and c in target.columns]
        if compare_cols:
            src_idx = source.set_index(_key_tuple(source, keys))
            tgt_idx = target.set_index(_key_tuple(target, keys))
            for key in common:
                s_row = src_idx.loc[key]
                t_row = tgt_idx.loc[key]
                # Duplicate keys collapse to the first row here; duplicates
                # are a failure of check 2, not of this count.
                if isinstance(s_row, pd.DataFrame):
                    s_row = s_row.iloc[0]
                if isinstance(t_row, pd.DataFrame):
                    t_row = t_row.iloc[0]
                if any(str(s_row[c]) != str(t_row[c]) for c in compare_cols):
                    updated += 1

    details = {
        "source_rows": len(source),
        "target_rows": len(target),
        "added": len(added),
        "updated": updated,
        "deleted": len(deleted),
        "added_keys": added[:MAX_EXAMPLES],
        "deleted_keys": deleted[:MAX_EXAMPLES],
    }
    # A load that adds rows is normal. A load that deletes rows or loses
    # source rows is not, so those fail the check.
    passed = not deleted and not added
    summary = (
        f"source {len(source)} rows, target {len(target)} rows, "
        f"added {len(added)}, updated {updated}, deleted {len(deleted)}"
    )
    if deleted:
        summary += f"; deleted keys: {', '.join(deleted[:MAX_EXAMPLES])}"
    if added:
        summary += f"; missing from target: {', '.join(added[:MAX_EXAMPLES])}"
    return {"name": "row_counts", "passed": passed, "summary": summary, "details": details}


def check_key_coverage(source: pd.DataFrame, target: pd.DataFrame, config: dict) -> dict:
    """Check 2: every source key present in target, no duplicate keys."""
    keys = config["keys"]
    errors = _check_columns(source, keys, "source") + _check_columns(target, keys, "target")
    if errors:
        return {"name": "key_coverage", "passed": False, "summary": "; ".join(errors),
                "details": {}}

    src_keys = _key_tuple(source, keys)
    tgt_keys = _key_tuple(target, keys)
    missing = sorted(set(src_keys) - set(tgt_keys))
    dup_target = sorted(tgt_keys[tgt_keys.duplicated()].unique())
    dup_source = sorted(src_keys[src_keys.duplicated()].unique())

    details = {
        "missing_keys": missing[:MAX_EXAMPLES],
        "missing_count": len(missing),
        "duplicate_target_keys": dup_target[:MAX_EXAMPLES],
        "duplicate_target_count": len(dup_target),
        "duplicate_source_keys": dup_source[:MAX_EXAMPLES],
        "duplicate_source_count": len(dup_source),
    }
    passed = not missing and not dup_target and not dup_source
    parts = []
    if missing:
        parts.append(f"{len(missing)} source keys missing from target: {', '.join(missing[:MAX_EXAMPLES])}")
    if dup_target:
        parts.append(f"{len(dup_target)} duplicate keys in target: {', '.join(dup_target[:MAX_EXAMPLES])}")
    if dup_source:
        parts.append(f"{len(dup_source)} duplicate keys in source: {', '.join(dup_source[:MAX_EXAMPLES])}")
    summary = "; ".join(parts) if parts else "all source keys present, no duplicate keys"
    return {"name": "key_coverage", "passed": passed, "summary": summary, "details": details}


def check_nulls(source: pd.DataFrame, target: pd.DataFrame, config: dict) -> dict:
    """Check 3: nulls in key columns and in columns marked required."""
    keys = config["keys"]
    columns = list(dict.fromkeys(keys + list(config.get("required_columns") or [])))
    details: dict = {}
    problems = []
    for side, df in (("source", source), ("target", target)):
        for col in columns:
            if col not in df.columns:
                problems.append(f"{side} is missing column {col}")
                continue
            count = int(df[col].isna().sum())
            details[f"{side}.{col}"] = count
            if count:
                problems.append(f"{count} nulls in {side}.{col}")
    passed = not problems
    summary = "; ".join(problems) if problems else "no nulls in key or required columns"
    return {"name": "nulls", "passed": passed, "summary": summary, "details": details}


def check_schema_drift(source: pd.DataFrame, target: pd.DataFrame, config: dict) -> dict:
    """Check 4: new, dropped or renamed columns, and type changes.

    A rename cannot be proven from two snapshots, so a dropped column and
    a new column with the same type are flagged as a possible rename.
    """
    src_cols = set(source.columns)
    tgt_cols = set(target.columns)
    new = sorted(tgt_cols - src_cols)
    dropped = sorted(src_cols - tgt_cols)
    type_changes = {}
    for col in sorted(src_cols & tgt_cols):
        s_type, t_type = str(source[col].dtype), str(target[col].dtype)
        if s_type != t_type:
            type_changes[col] = {"source": s_type, "target": t_type}

    possible_renames = []
    for old in dropped:
        for new_col in new:
            if str(source[old].dtype) == str(target[new_col].dtype):
                possible_renames.append(f"{old} -> {new_col}")

    details = {
        "new_columns": new,
        "dropped_columns": dropped,
        "type_changes": type_changes,
        "possible_renames": possible_renames,
    }
    passed = not new and not dropped and not type_changes
    parts = []
    if new:
        parts.append(f"new columns: {', '.join(new)}")
    if dropped:
        parts.append(f"dropped columns: {', '.join(dropped)}")
    if type_changes:
        parts.append("type changes: " + ", ".join(
            f"{c} ({v['source']} -> {v['target']})" for c, v in type_changes.items()))
    if possible_renames:
        parts.append("possible renames: " + ", ".join(possible_renames))
    summary = "; ".join(parts) if parts else "schemas match"
    return {"name": "schema_drift", "passed": passed, "summary": summary, "details": details}


def check_late_arrivals(source: pd.DataFrame, target: pd.DataFrame, config: dict) -> dict:
    """Check 5: updates older than the watermark, counted and listed.

    The watermark is config['watermark'] when set, else the max of the
    watermark column already in the target. A source row older than the
    watermark is late, unless it is already reflected identically in the
    target, in which case it arrived before the watermark passed and
    there is nothing new to flag.
    """
    col = config["watermark_column"]
    errors = _check_columns(source, [col], "source") + _check_columns(target, [col], "target")
    if errors:
        return {"name": "late_arrivals", "passed": False, "summary": "; ".join(errors),
                "details": {}}

    watermark = config.get("watermark")
    if watermark is None:
        watermark = str(pd.to_datetime(target[col]).max())
    watermark_ts = pd.to_datetime(watermark)

    src_ts = pd.to_datetime(source[col], errors="coerce")
    candidates = source[src_ts < watermark_ts]
    shared = [c for c in source.columns if c not in config["keys"] and c in target.columns]
    tgt_by_key = target.set_index(_key_tuple(target, config["keys"]))
    tgt_hashes = {}
    for key, row in tgt_by_key.iterrows():
        first = row.iloc[0] if isinstance(row, pd.DataFrame) else row
        tgt_hashes[key] = _row_hash(first, shared)

    late_keys: list[str] = []
    for _, row in candidates.iterrows():
        key = "|".join(str(row[k]) for k in config["keys"])
        if key in tgt_hashes and tgt_hashes[key] == _row_hash(row, shared):
            continue
        late_keys.append(key)

    details = {
        "watermark": str(watermark_ts),
        "watermark_column": col,
        "late_count": len(late_keys),
        "late_keys": sorted(late_keys)[:MAX_EXAMPLES],
    }
    passed = len(late_keys) == 0
    summary = (
        f"{len(late_keys)} late arrivals older than watermark {watermark_ts}"
        + (f": {', '.join(sorted(late_keys)[:MAX_EXAMPLES])}" if late_keys else "")
    )
    return {"name": "late_arrivals", "passed": passed, "summary": summary, "details": details}


def _row_hash(row: pd.Series, columns: list[str]) -> str:
    values = "|".join("" if pd.isna(row[c]) else str(row[c]) for c in columns)
    return hashlib.md5(values.encode("utf-8")).hexdigest()


def check_checksum_sample(source: pd.DataFrame, target: pd.DataFrame, config: dict) -> dict:
    """Check 6: hash a sample of rows on both sides and compare.

    Sample is deterministic: keys sorted, first sample_size rows. Rows are
    hashed over the checksum columns (default: all non-key columns shared
    by both sides). A key present on one side only is skipped here, check
    2 already reports it.
    """
    keys = config["keys"]
    errors = _check_columns(source, keys, "source") + _check_columns(target, keys, "target")
    if errors:
        return {"name": "checksum_sample", "passed": False, "summary": "; ".join(errors),
                "details": {}}

    columns = config.get("checksum_columns")
    if columns is None:
        columns = [c for c in source.columns if c not in keys and c in target.columns]
    missing = [c for c in columns if c not in source.columns or c not in target.columns]
    if missing:
        return {"name": "checksum_sample", "passed": False,
                "summary": f"checksum columns missing: {', '.join(missing)}", "details": {}}

    sample_size = config.get("sample_size", 100)
    src_sorted = source.sort_values(keys).head(sample_size)
    tgt_by_key = target.set_index(_key_tuple(target, keys))

    compared = 0
    mismatched: list[str] = []
    for _, row in src_sorted.iterrows():
        key = "|".join(str(row[k]) for k in keys)
        if key not in tgt_by_key.index:
            continue
        tgt_row = tgt_by_key.loc[key]
        if isinstance(tgt_row, pd.DataFrame):
            tgt_row = tgt_row.iloc[0]
        compared += 1
        if _row_hash(row, columns) != _row_hash(tgt_row, columns):
            mismatched.append(key)

    details = {
        "sample_size": compared,
        "columns": columns,
        "mismatched_count": len(mismatched),
        "mismatched_keys": mismatched[:MAX_EXAMPLES],
    }
    passed = not mismatched
    summary = (
        f"{compared} rows sampled, {len(mismatched)} checksum mismatches"
        + (f": {', '.join(mismatched[:MAX_EXAMPLES])}" if mismatched else "")
    )
    return {"name": "checksum_sample", "passed": passed, "summary": summary, "details": details}


CHECKS = [
    check_row_counts,
    check_key_coverage,
    check_nulls,
    check_schema_drift,
    check_late_arrivals,
    check_checksum_sample,
]


def run_all_checks(source: pd.DataFrame, target: pd.DataFrame, config: dict) -> dict:
    """Run all six checks and return the report dict."""
    results = [fn(source, target, config) for fn in CHECKS]
    passed = all(r["passed"] for r in results)
    return {
        "passed": passed,
        "checks": results,
        "source_rows": len(source),
        "target_rows": len(target),
    }
