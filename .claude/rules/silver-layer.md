---
paths: ["transform/**"]
---

# Silver Layer Conventions

Applies bila edit sebarang file dalam `transform/`.

---

## Core Rules

- **Clean, validate, dedupe** — output Silver mesti reliable untuk Gold layer
- **Strict schema enforcement** — reject atau DLQ rows yang tak comply
- **Idempotent** — safe untuk re-run, guna `overwrite` by partition
- **Jangan aggregate** — aggregation buat kat Gold, bukan Silver
- **Preserve Bronze lineage** — tambah `_bronze_ingested_at` column untuk traceability

---

## Folder & File Naming

```
transform/
├── spark_jobs/
│   ├── clean_orders.py           # snake_case
│   ├── clean_customers.py
│   └── validate_events.py
└── schemas/
    ├── orders_schema.py          # explicit schema definitions
    └── customers_schema.py
```

---

## Validation Rules

| Check | Action kalau fail |
|---|---|
| NULL pada required field | DLQ + log WARNING + continue |
| Wrong data type | DLQ + log WARNING + continue |
| Column missing dari schema | STOP pipeline + log CRITICAL |
| Duplicate primary key | Dedupe — keep latest record |
| Date format invalid | DLQ + log WARNING + continue |

---

## Standard Clean Pattern

```python
# WHAT: Clean dan validate raw orders dari Bronze ke Silver
# WHY: Downstream Gold aggregations expect clean, typed data
# WHEN: Airflow DAG — lepas bronze ingest selesai, daily 3AM

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from utils.connectors.snowflake import SnowflakeConnector
from utils.logging.logger import get_logger

logger = get_logger(__name__)

# UPPER_SNAKE_CASE untuk constants
BRONZE_TABLE = "BRONZE.RAW_ORDERS"
SILVER_TABLE = "SILVER.CLEAN_ORDERS"
REQUIRED_COLS = ["order_id", "customer_id", "order_date", "total_amount"]
# NOTE: DLQ table untuk bad records — jangan delete, audit trail
DLQ_TABLE = "SILVER.DLQ_ORDERS"

def clean_silver_orders(date: str) -> dict[str, int]:
    """
    Clean dan validate orders dari Bronze ke Silver layer.

    Args:
        date: Partition date (YYYY-MM-DD)

    Returns:
        Dict dengan row counts: {"clean": int, "rejected": int}
    """
    logger.info(f"Silver clean started — {SILVER_TABLE} — dt={date}")

    df = SnowflakeConnector.read(
        table=BRONZE_TABLE,
        filter=f"dt = '{date}'"
    )
    raw_count = df.count()
    logger.info(f"Bronze rows loaded: {raw_count:,}")

    # WHAT: Pisah rows yang valid dan invalid
    # WHY: Bad records ke DLQ, jangan block clean records
    clean_df, dlq_df = _split_valid_invalid(df)

    # WHAT: Dedupe by order_id — keep latest
    # WHY: Bronze boleh ada duplicate sebab retry ingestion
    clean_df = _dedupe(clean_df, primary_key="order_id")

    # WHAT: Cast types explicitly
    # WHY: Bronze simpan semua as string — Silver kena proper types
    clean_df = _cast_types(clean_df)

    # WHAT: Tambah audit columns
    clean_df = clean_df.withColumn("_silver_processed_at", F.current_timestamp())

    clean_count = clean_df.count()
    dlq_count = dlq_df.count()

    if dlq_count > 0:
        logger.warning(f"DLQ: {dlq_count:,} rows rejected — dt={date}")
        SnowflakeConnector.write(dlq_df, DLQ_TABLE, mode="append")

    SnowflakeConnector.write(clean_df, SILVER_TABLE, mode="overwrite", partition_col="dt")

    logger.info(f"Silver clean completed — {clean_count:,} clean, {dlq_count:,} rejected")
    return {"clean": clean_count, "rejected": dlq_count}


def _split_valid_invalid(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Split DataFrame kepada valid rows dan DLQ rows."""
    # WHAT: Check semua required columns untuk NULL
    null_condition = F.lit(False)
    for col in REQUIRED_COLS:
        null_condition = null_condition | F.col(col).isNull()

    dlq_df = df.filter(null_condition)
    clean_df = df.filter(~null_condition)
    return clean_df, dlq_df


def _dedupe(df: DataFrame, primary_key: str) -> DataFrame:
    """Keep latest record per primary key."""
    from pyspark.sql.window import Window
    window = Window.partitionBy(primary_key).orderBy(F.col("updated_at").desc())
    return (
        df.withColumn("_rank", F.row_number().over(window))
          .filter(F.col("_rank") == 1)
          .drop("_rank")
    )


def _cast_types(df: DataFrame) -> DataFrame:
    """Cast columns ke proper types."""
    return df.withColumn("total_amount", F.col("total_amount").cast("decimal(18,2)")) \
             .withColumn("order_date", F.to_date(F.col("order_date"), "yyyy-MM-dd"))
```

---

## Schema Definition Standard

```python
# schemas/orders_schema.py
from pyspark.sql.types import StructType, StructField, StringType, DecimalType, DateType

# WHAT: Explicit schema untuk Silver orders
# WHY: Prevent schema drift dari Bronze — fail fast kalau ada mismatch
ORDERS_SCHEMA = StructType([
    StructField("order_id",      StringType(),          nullable=False),
    StructField("customer_id",   StringType(),          nullable=False),
    StructField("order_date",    DateType(),            nullable=False),
    StructField("total_amount",  DecimalType(18, 2),    nullable=True),
    StructField("currency",      StringType(),          nullable=True),
])
```

---

## Lessons Learned

- Dedupe wajib kat Silver — Bronze boleh ada duplicate sebab pipeline retry
- DLQ jangan delete — berguna untuk audit dan re-processing
- Cast types explicitly — jangan rely on Spark type inference
- `_silver_processed_at` audit column wajib — untuk lineage tracking
