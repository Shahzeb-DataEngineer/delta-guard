# DeltaGuard

Validate a Delta Lake table right after a CDC load, before a broken dashboard tells you about it.

CDC loads into Delta Lake fail silently. A MERGE runs green, but rows go missing, late updates arrive after the watermark, a source column changes type, or duplicate keys slip in. Teams find out days later, from a broken dashboard, not from the pipeline.

DeltaGuard checks the table after every MERGE and fails loudly when something is off.

## What it checks (v0.1)

1. **Row counts** - source vs target, and rows added, updated, deleted in this load.
2. **Key coverage** - every source key present in target, no duplicate keys.
3. **Nulls** - in key columns and in columns marked required.
4. **Schema drift** - new, dropped or renamed columns, and type changes.
5. **Late arrivals** - updates older than the watermark, counted and listed.
6. **Checksum sample** - hash a sample of rows on both sides and compare.

Output is a pass/fail report on the console and as JSON, with a non-zero exit code on fail, so it plugs straight into Airflow, dbt or a Databricks job.

## Quickstart

```bash
pip install deltaguard
deltaguard validate --config config.yaml
```

Config is one YAML file: source table, Delta target path, key columns, watermark column. Real Delta tables need PySpark and delta-spark (`pip install 'deltaguard[spark]'`); the demo below runs without Spark, on plain CSV files with pandas only.

```yaml
source:
  table: raw.orders
target:
  path: /data/delta/orders
keys: [order_id]
watermark_column: updated_at
required_columns: [customer_id, total]
```

## Demo

No Spark needed. The demo seeds a small orders table as CSVs, then runs the CLI twice: once on clean data (PASS), once on data with a seeded late arrival and a duplicate key (FAIL, both caught).

```bash
python3 demo/demo.py
```

Expected output, clean run:

```
[PASS] row_counts: source 5 rows, target 5 rows, added 0, updated 0, deleted 0
[PASS] key_coverage: all source keys present, no duplicate keys
[PASS] nulls: no nulls in key or required columns
[PASS] schema_drift: schemas match
[PASS] late_arrivals: 0 late arrivals older than watermark 2026-12-06 12:00:00
[PASS] checksum_sample: 5 rows sampled, 0 checksum mismatches
Overall: PASS
```

Expected output, seeded bad run (exit code 1):

```
[FAIL] row_counts: source 6 rows, target 6 rows, added 1, updated 0, deleted 0; missing from target: 6
[FAIL] key_coverage: 1 source keys missing from target: 6; 1 duplicate keys in target: 2
[PASS] nulls: no nulls in key or required columns
[PASS] schema_drift: schemas match
[FAIL] late_arrivals: 1 late arrivals older than watermark 2026-12-06 12:00:00: 6
[PASS] checksum_sample: 5 rows sampled, 0 checksum mismatches
Overall: FAIL
```

The late arrival is order 6 (updated_at 2026-12-01, older than the watermark), and the duplicate key is order 2 in the target.

The demo also writes JSON reports to `demo/report-clean.json` and `demo/report-bad.json`. To run the pieces by hand:

```bash
python3 demo/generate_data.py --mode bad --outdir demo/data
PYTHONPATH=src python3 -m deltaguard.cli validate --config demo/config.yaml --output report.json
echo $?   # 1, validation failed
```

## Out of scope for v0.1

- AI layer (comes later, once the validator is used).
- Dashboard or web UI.
- Auto-fix or repair of bad rows. Report only, fix stays human.
- Other engines (DuckDB, BigQuery). Delta Lake first.

## Why this exists

Built from real CDC work on Delta Lake with Spark and dbt. Every data team with pipelines needs this check, and no small tool does exactly this.

## Contributing

Issues and PRs welcome. v0.1 is tracked in the first issue: `v0.1: validate a Delta table after a CDC MERGE`.

## License

Apache-2.0. See [LICENSE](LICENSE).
