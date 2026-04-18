---
paths: ["transform/**", "ingestion/**", "aggregation/**"]
---

# Delta Lake Conventions

Applies bila buat pipeline yang guna Delta Lake pada Databricks atau Spark.

---

## Kenapa Delta Lake

| Feature | Benefit |
|---|---|
| ACID transactions | No corrupt data bila pipeline fail tengah-tengah write |
| Time travel | Query data as-of any point in time — audit + backfill |
| Schema enforcement | Reject writes yang tak comply dengan schema |
| Z-Ordering | Colocate related data — faster queries pada high-cardinality columns |
| CDC / DLT | Capture incremental changes efficiently |

---

## Basic Delta Write Pattern

```python
# WHAT: Write Silver orders ke Delta format
# WHY: ACID compliance — kalau pipeline fail, data tak corrupt
# NOTE: Delta default — jangan tukar ke Parquet untuk Silver ke atas

from delta.tables import DeltaTable
from pyspark.sql import DataFrame
from utils.connectors.spark import SparkConnector

spark = SparkConnector.get_session("silver-orders")

def write_delta_silver(df: DataFrame, path: str, partition_col: str = "dt") -> None:
    """
    Write DataFrame ke Delta Lake Silver layer.

    Args:
        df: Cleaned DataFrame dari Silver transform
        path: ADLS Gen2 atau S3 path untuk Delta table
        partition_col: Partition column (default: dt)
    """
    (
        df.write
          .format("delta")
          .mode("overwrite")
          .option("overwriteSchema", "false")   # NOTE: False — jangan allow schema change senyap
          .partitionBy(partition_col)
          .save(path)
    )
```

---

## Merge Pattern (Upsert / CDC)

Guna bila nak update existing records tanpa full overwrite:

```python
# WHAT: Upsert orders — update kalau order_id wujud, insert kalau baru
# WHY: CDC pattern — process incremental changes tanpa re-ingest semua data
# WHEN: Guna bila source ada updates (e.g. order status berubah)

from delta.tables import DeltaTable

def upsert_silver_orders(new_df: DataFrame, delta_path: str) -> None:
    """Merge new/updated records into existing Delta table."""

    delta_table = DeltaTable.forPath(spark, delta_path)

    (
        delta_table.alias("existing")
        .merge(
            new_df.alias("updates"),
            "existing.order_id = updates.order_id"  # match key
        )
        .whenMatchedUpdateAll()    # update semua columns kalau match
        .whenNotMatchedInsertAll() # insert kalau baru
        .execute()
    )
```

---

## Time Travel

Query data as-of specific point in time — berguna untuk audit dan debugging:

```python
# WHAT: Query Silver orders as-of semalam — untuk audit comparison
# WHY: Detect kalau ada data berubah unexpectedly antara runs

# By timestamp
df_yesterday = spark.read.format("delta") \
    .option("timestampAsOf", "2024-01-14") \
    .load(delta_path)

# By version number
df_version_5 = spark.read.format("delta") \
    .option("versionAsOf", 5) \
    .load(delta_path)

# Tengok history semua versions
delta_table = DeltaTable.forPath(spark, delta_path)
delta_table.history().show(truncate=False)
```

---

## Z-Ordering

Optimise query performance pada columns yang selalu difilter:

```python
# WHAT: Z-Order by customer_id dan order_date
# WHY: Queries selalu filter by customer_id — colocate data untuk skip files
# NOTE: Z-Order effective untuk high-cardinality columns (customer_id, order_id)
#       Jangan Z-Order low-cardinality columns (status, currency) — tak berkesan

from delta.tables import DeltaTable

delta_table = DeltaTable.forPath(spark, delta_path)

# Run lepas batch write — optimize file layout
delta_table.optimize().executeZOrderBy("customer_id", "order_date")
```

---

## Schema Enforcement vs Evolution

```python
# Schema enforcement (default) — reject writes yang tak match
df.write.format("delta").mode("append").save(path)
# → Akan fail kalau df ada column baru atau type berbeza

# Schema evolution — allow new columns (guna dengan berhati-hati)
df.write.format("delta") \
    .option("mergeSchema", "true") \
    .mode("append") \
    .save(path)
# NOTE: Guna mergeSchema=true dengan berhati-hati — boleh introduce schema drift

# Jangan guna overwriteSchema=true tanpa explicit confirmation
# WHY: Akan overwrite existing schema — breaking change untuk downstream
```

---

## Vacuum — Cleanup Old Files

```python
# WHAT: Remove old Delta files yang dah tak diperlukan
# WHY: Storage cost — Delta retain all versions by default
# NOTE: Default retention 7 hari — jangan vacuum lebih pendek dari tu
#       Sebab time travel takkan boleh query versions yang dah vacuum

from delta.tables import DeltaTable

delta_table = DeltaTable.forPath(spark, delta_path)

# Vacuum files lebih tua dari 7 hari (default)
delta_table.vacuum()

# Custom retention — minimum 168 jam (7 hari)
delta_table.vacuum(retentionHours=168)
```

---

## Delta Lake per Layer

| Layer | Format | Mode | Z-Order |
|---|---|---|---|
| Bronze | Delta atau Parquet | overwrite by partition | Tidak perlu |
| Silver | Delta | overwrite / merge (CDC) | order_id, customer_id |
| Gold | Delta | overwrite by partition | order_date, product_id |

---

## Partition + Z-Order Strategy

```
Partition by → low-cardinality, selalu filter (dt, region, status)
Z-Order by   → high-cardinality, selalu filter (customer_id, order_id, product_id)

Contoh:
.partitionBy("dt")                          # partition by date
.executeZOrderBy("customer_id", "product_id")  # Z-Order by high cardinality
```

---

## Lessons Learned

- `overwriteSchema=false` adalah default yang betul — jangan override senyap-senyap
- Z-Order pada low-cardinality columns (e.g. `status`) tak berkesan — waste compute
- Vacuum wajib schedule — kalau tak, storage cost akan naik indefinitely
- Time travel adalah killer feature untuk debugging — simpan version history sekurang-kurangnya 30 hari
- Merge (upsert) lebih efficient dari full overwrite untuk CDC use cases
