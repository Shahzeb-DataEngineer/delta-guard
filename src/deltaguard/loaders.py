"""Data loaders for DeltaGuard.

Sources and targets can be local files (CSV or Parquet, read with pandas)
or Delta Lake tables. Delta paths and table names need either the
`deltalake` package (local Delta reads) or pyspark + delta-spark (a Spark
session). Neither is a hard dependency, so the CSV/Parquet demo runs with
plain pandas and the error messages below say exactly what to install.

`from_spark` converts a Spark DataFrame to pandas so the same six checks
run unchanged inside a Databricks or Spark job.
"""

from __future__ import annotations

import os

import pandas as pd


class LoadError(RuntimeError):
    """Raised when a source or target cannot be loaded."""


def _is_delta_path(path: str) -> bool:
    return not path.lower().endswith((".csv", ".parquet", ".pq"))


def load_path(path: str) -> pd.DataFrame:
    """Load a local file path into a pandas DataFrame."""
    if path.lower().endswith(".csv"):
        return pd.read_csv(path)
    if path.lower().endswith((".parquet", ".pq")):
        try:
            return pd.read_parquet(path)
        except ImportError as exc:
            raise LoadError(
                "reading Parquet needs pyarrow: pip install pyarrow"
            ) from exc
    return load_delta_path(path)


def load_delta_path(path: str) -> pd.DataFrame:
    """Load a Delta Lake path with the deltalake package, if installed."""
    try:
        from deltalake import DeltaTable
    except ImportError as exc:
        raise LoadError(
            f"{path} looks like a Delta Lake path, but the 'deltalake' "
            "package is not installed. Install it with "
            "pip install 'deltaguard[delta]' and retry, or point the config "
            "at a CSV or Parquet export for a local run."
        ) from exc
    try:
        return DeltaTable(path).to_pandas()
    except Exception as exc:  # Delta read failure, surface the cause
        raise LoadError(f"could not read Delta table at {path}: {exc}") from exc


def load_table(spec: dict, spark=None) -> pd.DataFrame:
    """Load a source or target spec from the config.

    spec is {"path": ...} or {"table": ...}. A table name needs a Spark
    session; pass one in, or install pyspark + delta-spark and build one.
    """
    if "path" in spec:
        path = spec["path"]
        if not os.path.exists(path):
            raise LoadError(f"path not found: {path}")
        return load_path(path)
    table = spec["table"]
    if spark is None:
        raise LoadError(
            f"table '{table}' needs a Spark session with Delta Lake support. "
            "Install pyspark and delta-spark with "
            "pip install 'deltaguard[spark]' and pass a Spark session, or "
            "point the config at a CSV or Parquet export instead."
        )
    return spark.table(table).toPandas()


def from_spark(df) -> pd.DataFrame:
    """Convert a Spark DataFrame to pandas. Pass pandas through unchanged."""
    if isinstance(df, pd.DataFrame):
        return df
    to_pandas = getattr(df, "toPandas", None)
    if to_pandas is None:
        raise LoadError("from_spark needs a Spark DataFrame or a pandas DataFrame")
    return to_pandas()
