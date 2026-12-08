"""Config loading and validation for DeltaGuard.

One YAML file describes the source, the target, the key columns and the
watermark column. Example:

    source:
      table: raw.orders        # a Spark/Delta table name, or use path:
      # path: data/source.csv
    target:
      path: /data/delta/orders # a Delta path, a CSV or a Parquet file
    keys: [order_id]
    watermark_column: updated_at
    required_columns: [customer_id, total]
    sample_size: 100           # optional, default 100
    checksum_columns: [total]  # optional, default all non-key columns
    watermark: "2026-12-06T00:00:00"  # optional, else max target watermark

A path ending in .csv or .parquet is read locally with pandas. A Delta
path or a table name needs pyspark + delta-spark, see loaders.py.
"""

from __future__ import annotations

import os

import yaml


class ConfigError(ValueError):
    """Raised when the YAML config is missing or invalid."""


REQUIRED_TOP_KEYS = ("source", "target", "keys", "watermark_column")


def load_config(path: str) -> dict:
    """Load and validate a YAML config file. Returns a plain dict."""
    if not os.path.exists(path):
        raise ConfigError(f"config file not found: {path}")
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    if not isinstance(raw, dict):
        raise ConfigError("config must be a YAML mapping at the top level")
    return validate_config(raw)


def validate_config(raw: dict) -> dict:
    """Validate a parsed config dict and fill in defaults."""
    for key in REQUIRED_TOP_KEYS:
        if key not in raw or raw[key] in (None, ""):
            raise ConfigError(f"config is missing required key: {key}")

    source = raw["source"]
    target = raw["target"]
    if not isinstance(source, dict) or not ("table" in source or "path" in source):
        raise ConfigError("source must have 'table' or 'path'")
    if not isinstance(target, dict) or not ("table" in target or "path" in target):
        raise ConfigError("target must have 'table' or 'path'")

    keys = raw["keys"]
    if not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys):
        raise ConfigError("keys must be a non-empty list of column names")

    watermark_column = raw["watermark_column"]
    if not isinstance(watermark_column, str):
        raise ConfigError("watermark_column must be a column name")

    required = raw.get("required_columns") or []
    if not isinstance(required, list) or not all(isinstance(c, str) for c in required):
        raise ConfigError("required_columns must be a list of column names")

    sample_size = raw.get("sample_size", 100)
    if not isinstance(sample_size, int) or sample_size < 1:
        raise ConfigError("sample_size must be a positive integer")

    checksum_columns = raw.get("checksum_columns")
    if checksum_columns is not None and (
        not isinstance(checksum_columns, list)
        or not all(isinstance(c, str) for c in checksum_columns)
    ):
        raise ConfigError("checksum_columns must be a list of column names")

    watermark = raw.get("watermark")
    if watermark is not None and not isinstance(watermark, str):
        raise ConfigError("watermark must be an ISO timestamp string")

    return {
        "source": source,
        "target": target,
        "keys": keys,
        "watermark_column": watermark_column,
        "required_columns": required,
        "sample_size": sample_size,
        "checksum_columns": checksum_columns,
        "watermark": watermark,
    }
