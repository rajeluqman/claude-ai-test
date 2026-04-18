---
paths: ["aggregation/**"]
---

# Gold Layer Conventions

Applies bila edit sebarang file dalam `aggregation/`.

---

## Core Rules

- **Aggregate, summarize, enrich** — Gold adalah business-ready layer
- **Read from Silver only** — jangan skip layer, jangan baca dari Bronze
- **Idempotent** — guna `overwrite` by partition
- **Denormalized** — Gold boleh ada redundant columns untuk query performance
- **Business naming** — column names ikut business terminology, bukan technical

---

## Folder & File Naming

```
aggregation/
├── revenue_daily.py              # snake_case
├── customer_lifetime_value.py
└── inventory_summary.py
```

---

## Standard Aggregation Pattern

```python
# WHAT: Aggregate daily revenue dari Silver orders ke Gold
# WHY: Business consumers (BI, dashboards) perlukan pre-aggregated data
# WHEN: Airflow DAG — lepas Silver clean selesai, daily 4AM

from pyspark.sql import functions as F
from utils.connectors.snowflake import SnowflakeConnector
from utils.logging.logger import get_logger

logger = get_logger(__name__)

SILVER_TABLE = "SILVER.CLEAN_ORDERS"
GOLD_TABLE = "GOLD.DAILY_REVENUE"

def aggregate_daily_revenue(date: str) -> dict[str, int]:
    """
    Aggregate daily revenue metrics dari Silver ke Gold.

    Args:
        date: Partition date (YYYY-MM-DD)

    Returns:
        Dict dengan row counts: {"aggregated": int}
    """
    logger.info(f"Gold aggregation started — {GOLD_TABLE} — dt={date}")

    df = SnowflakeConnector.read(
        table=SILVER_TABLE,
        filter=f"dt = '{date}'"
    )

    # WHAT: Aggregate by date dan currency
    # WHY: Business nak tengok revenue breakdown per currency per day
    gold_df = df.groupBy("order_date", "currency").agg(
        F.count("order_id").alias("total_orders"),
        F.sum("total_amount").alias("total_revenue"),
        F.avg("total_amount").alias("avg_order_value"),
        F.countDistinct("customer_id").alias("unique_customers"),
    )

    # WHAT: Tambah audit column
    gold_df = gold_df.withColumn("_gold_processed_at", F.current_timestamp())

    row_count = gold_df.count()
    SnowflakeConnector.write(gold_df, GOLD_TABLE, mode="overwrite", partition_col="order_date")

    logger.info(f"Gold aggregation completed — {row_count:,} rows — dt={date}")
    return {"aggregated": row_count}
```

---

## Column Naming — Business Terminology

```python
# ❌ Wrong — technical naming
df.select("cnt_ord", "amt_rev", "dt_ord")

# ✅ Correct — business naming
df.select(
    "total_orders",
    "total_revenue",
    "order_date"
)
```

---

## Gold Layer Boundaries

| Boleh buat | Jangan buat |
|---|---|
| Aggregate (sum, count, avg) | Transform atau clean data |
| Enrich dengan lookup tables | Baca dari Bronze terus |
| Denormalize untuk performance | Business logic yang belong di dbt |
| Pre-compute KPIs | Delete Silver data |

---

## Audit Columns — Wajib

| Column | Type | Purpose |
|---|---|---|
| `_gold_processed_at` | timestamp | Bila row ni di-aggregate |
| `_silver_source_table` | string | Dari Silver table mana |
| `_partition_date` | date | Partition key untuk pruning |

---

## Lessons Learned

- Gold output kena stable — BI dashboards depend on ni, jangan ubah schema tanpa notify
- Guna `overwrite` by partition — kalau pipeline re-run, data tak duplicate
- Pre-compute common KPIs kat Gold — kurangkan compute cost kat BI layer
