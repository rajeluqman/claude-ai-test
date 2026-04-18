---
paths: ["ingestion/**"]
---

# Bronze Layer Conventions

Applies bila edit sebarang file dalam `ingestion/`.

---

## Core Rules

- **Ingest raw as-is** — zero transformation kat Bronze
- **Append-only** untuk streaming, **overwrite by partition** untuk batch
- **Schema enforcement optional** kat Bronze — strict kat Silver
- **Partition by date** — semua Bronze data partition `dt=YYYY-MM-DD`
- **Immutable** — jangan delete atau modify existing Bronze data

---

## Folder & File Naming

```
ingestion/
├── s3/
│   └── ingest_orders.py          # snake_case
├── api/
│   └── ingest_customer_events.py
└── db/
    └── ingest_products_cdc.py
```

---

## Standard Ingest Pattern

```python
# WHAT: Ingest raw orders dari S3 ke Bronze Snowflake table
# WHY: Preserve original data sebelum any transformation
# WHEN: Airflow DAG — daily 2AM, after S3 landing confirmed

from utils.connectors.s3 import S3Reader
from utils.connectors.snowflake import SnowflakeConnector
import logging

logger = logging.getLogger(__name__)

# UPPER_SNAKE_CASE untuk constants
BRONZE_TABLE = "BRONZE.RAW_ORDERS"
# NOTE: Batch size 500 — tested optimal untuk memory vs throughput
BATCH_SIZE = 500

def ingest_bronze_orders(date: str) -> dict[str, int]:
    """
    Ingest raw orders dari S3 ke Bronze layer.

    Args:
        date: Partition date (YYYY-MM-DD)

    Returns:
        Dict dengan row counts: {"ingested": int, "failed": int}
    """
    logger.info(f"Bronze ingest started — {BRONZE_TABLE} — dt={date}")

    # WHAT: Baca dari S3 through connector — jangan raw spark.read
    df = S3Reader.read_parquet(f"orders/dt={date}/")

    row_count = df.count()
    logger.info(f"Source rows: {row_count:,}")

    # WHAT: Write dengan overwrite per partition — idempotent
    # WHY: Safe untuk re-run kalau pipeline fail
    SnowflakeConnector.write(
        df=df,
        table=BRONZE_TABLE,
        mode="overwrite",
        partition_col="dt"
    )

    logger.info(f"Bronze ingest completed — {row_count:,} rows — dt={date}")
    return {"ingested": row_count, "failed": 0}
```

---

## S3 Path Convention

```
s3://<bucket>/
└── bronze/
    ├── orders/
    │   └── dt=2024-01-01/        # partition by date
    ├── customers/
    │   └── dt=2024-01-01/
    └── events/
        └── dt=2024-01-01/
```

- Lowercase semua path
- Partition folder format: `dt=YYYY-MM-DD`
- Jangan guna spaces atau special characters

---

## Lessons Learned

- S3 path case-sensitive — standardize lowercase semua path
- Jangan assume S3 file dah landing — explicit check dulu sebelum ingest
- Bronze schema boleh evolve — log schema changes tapi jangan reject
