---
paths: ["dags/**", "ingestion/**", "transform/**", "aggregation/**"]
---

# Backfill Strategy

Applies bila buat pipeline reruns, historical processing, atau failure recovery.

---

## Kenapa Backfill Perlu Strategy

Bila pipeline fail atau ada bug dalam transformation logic — kau perlu re-process historical data. Tanpa strategy yang betul, boleh dapat duplicate data atau corrupt downstream.

---

## Prerequisite — Pipeline Mesti Idempotent

Backfill only works kalau pipeline idempotent. Semua writes guna `overwrite` by partition:

```python
# ✅ Safe untuk backfill — overwrite partition, tak duplicate
df.write.mode("overwrite").partitionBy("dt").parquet(output_path)

# ❌ Bahaya untuk backfill — akan duplicate data
df.write.mode("append").parquet(output_path)
```

---

## Airflow Backfill

### Via CLI

```bash
# Backfill single DAG untuk date range
airflow dags backfill \
  --start-date 2024-01-01 \
  --end-date 2024-01-31 \
  dag_orders_daily

# Backfill dengan specific task je
airflow dags backfill \
  --start-date 2024-01-01 \
  --end-date 2024-01-31 \
  --task-regex "ingest_bronze_orders" \
  dag_orders_daily

# Dry run dulu — tengok task mana yang akan run tanpa execute
airflow dags backfill \
  --start-date 2024-01-01 \
  --end-date 2024-01-31 \
  --dry-run \
  dag_orders_daily
```

### Via Airflow UI

```
DAGs → pilih DAG → Graph View → pilih date → Clear task → confirm
```

---

## Manual Backfill (Spark)

Bila nak backfill specific layer je tanpa trigger full DAG:

```python
# scripts/backfill_bronze.py
# WHAT: Manual backfill script untuk Bronze layer
# WHY: Bila source data ada untuk past dates tapi ingestion missed
# WHEN: Run manually — bukan part of regular pipeline

import argparse
from datetime import datetime, timedelta
from ingestion.s3.ingest_orders import ingest_bronze_orders
from utils.logging.logger import get_logger

logger = get_logger(__name__)

def backfill_bronze(start_date: str, end_date: str) -> None:
    """
    Backfill Bronze ingest untuk date range.

    Args:
        start_date: Start date YYYY-MM-DD (inclusive)
        end_date: End date YYYY-MM-DD (inclusive)
    """
    start = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")

    current = start
    failed_dates = []

    while current <= end:
        date_str = current.strftime("%Y-%m-%d")
        logger.info(f"Backfilling Bronze — dt={date_str}")

        try:
            result = ingest_bronze_orders(date=date_str)
            logger.info(f"✅ dt={date_str} — {result['ingested']:,} rows")
        except Exception as e:
            logger.error(f"❌ dt={date_str} — failed: {e}")
            failed_dates.append(date_str)

        current += timedelta(days=1)

    if failed_dates:
        logger.warning(f"Backfill incomplete. Failed dates: {failed_dates}")
    else:
        logger.info("Backfill completed successfully")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-date", required=True)
    parser.add_argument("--end-date", required=True)
    args = parser.parse_args()

    backfill_bronze(args.start_date, args.end_date)
```

```bash
# Usage
python scripts/backfill_bronze.py --start-date 2024-01-01 --end-date 2024-01-31
```

---

## dbt Backfill

Bila transformation logic berubah dan perlu recompute historical:

```bash
# Rerun specific model untuk all partitions
dbt run --select fct_daily_revenue --full-refresh

# Rerun model dan semua downstream dependencies
dbt run --select fct_daily_revenue+ --full-refresh

# Incremental model — full refresh reset semua data
dbt run --select fct_daily_revenue --full-refresh --target prod
```

---

## Backfill Decision Tree

```
Ada bug dalam pipeline?
│
├── Bug dalam Bronze ingest?
│   └── Fix code → backfill Bronze → rerun Silver → rerun Gold → rerun dbt
│
├── Bug dalam Silver transform?
│   └── Fix code → backfill Silver je → rerun Gold → rerun dbt
│   (Bronze tak perlu re-ingest — data dah ada)
│
├── Bug dalam dbt model?
│   └── Fix model → dbt run --full-refresh untuk affected models je
│
└── Bug dalam Gold aggregation?
    └── Fix code → backfill Gold je → rerun dbt marts
```

---

## Rules

- ✅ Dry run dulu sebelum actual backfill — `--dry-run`
- ✅ Backfill off-peak hours — elak compete dengan production pipeline
- ✅ Monitor DLQ rate masa backfill — kalau tinggi, ada issue kat upstream
- ❌ Jangan backfill prod tanpa confirm — tanya dulu
- ❌ Jangan guna `append` mode — akan duplicate data

---

## Lessons Learned

- Idempotency adalah prerequisite backfill — kalau pipeline guna `append`, backfill akan duplicate
- Start dengan dry run — preview dulu sebelum commit
- Backfill layer by layer — jangan skip, ikut Bronze → Silver → Gold → dbt
- Log failed dates dalam list — senang nak retry specific dates je
