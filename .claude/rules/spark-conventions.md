---
paths: ["transform/spark_jobs/**", "ingestion/**", "aggregation/**"]
---

# Spark Conventions

Applies bila edit PySpark code dalam `transform/spark_jobs/`, `ingestion/`, atau `aggregation/`.

---

## Core Rules

- **Explicit schema always** — jangan rely on Spark schema inference
- **Avoid `.collect()` on large DataFrames** — brings data ke driver, boleh OOM
- **Lazy evaluation** — chain transformations, trigger action sekali je
- **Partition awareness** — always filter by partition column dulu sebelum transform
- **Broadcast small tables** — kalau join dengan lookup table < 100MB, guna broadcast

---

## SparkSession — Guna Connector, Jangan Init Sendiri

```python
# ❌ Wrong — init SparkSession dalam pipeline code
from pyspark.sql import SparkSession
spark = SparkSession.builder.appName("myapp").getOrCreate()

# ✅ Correct — through connector
from utils.connectors.spark import SparkConnector
spark = SparkConnector.get_session(app_name="silver-orders-clean")
```

---

## Schema — Explicit Always

```python
from pyspark.sql.types import StructType, StructField, StringType, DecimalType, DateType

# WHAT: Explicit schema untuk orders Bronze read
# WHY: Inference slow pada large files + silently miscast types
ORDERS_BRONZE_SCHEMA = StructType([
    StructField("order_id",     StringType(),       nullable=True),
    StructField("customer_id",  StringType(),       nullable=True),
    StructField("order_date",   StringType(),       nullable=True),  # String dulu, cast later
    StructField("total_amount", StringType(),       nullable=True),  # Bronze = semua string
])

# ✅ Read dengan explicit schema
df = spark.read.schema(ORDERS_BRONZE_SCHEMA).parquet(path)
```

---

## Transformations — Chain, Jangan Materialize Tengah-tengah

```python
# ❌ Wrong — materialize setiap step (slow, extra storage)
df1 = df.filter(F.col("order_id").isNotNull())
df1.write.parquet("/tmp/step1")
df2 = spark.read.parquet("/tmp/step1")
df2 = df2.withColumn("total_amount", F.col("total_amount").cast("decimal(18,2)"))

# ✅ Correct — chain transformations, satu action kat hujung
result = (
    df
    .filter(F.col("order_id").isNotNull())
    .withColumn("total_amount", F.col("total_amount").cast("decimal(18,2)"))
    .withColumn("order_date", F.to_date(F.col("order_date"), "yyyy-MM-dd"))
    .withColumn("_processed_at", F.current_timestamp())
)
result.write.mode("overwrite").partitionBy("dt").parquet(output_path)
```

---

## Joins — Broadcast Small Tables

```python
from pyspark.sql.functions import broadcast

# WHAT: Join orders dengan currency lookup — broadcast sebab lookup < 10MB
# WHY: Avoid shuffle join yang expensive untuk small-big table join
# NOTE: Threshold broadcast default 10MB — boleh adjust via spark config
currency_lookup = SnowflakeConnector.read("DIM.CURRENCY_RATES")

result = orders_df.join(
    broadcast(currency_lookup),
    on="currency_code",
    how="left"
)
```

---

## Partitioning — Filter Dulu, Transform Lepas

```python
# ❌ Wrong — scan semua data, baru filter
df = spark.read.parquet("s3://bucket/bronze/orders/")
df = df.filter(F.col("dt") == date)

# ✅ Correct — partition pruning, scan relevant partition je
df = spark.read.parquet(f"s3://bucket/bronze/orders/dt={date}/")
```

---

## `.collect()` — Avoid pada Large Data

```python
# ❌ Wrong — collect 100M rows ke driver = OOM
all_orders = df.collect()
for row in all_orders:
    process(row)

# ✅ Correct — process dalam Spark, bukan driver
result = df.groupBy("customer_id").agg(F.count("order_id").alias("order_count"))
result.write.mode("overwrite").parquet(output_path)

# ✅ .collect() OK untuk small results je (e.g. row count, aggregated metrics)
metrics = df.agg(F.count("*").alias("total")).collect()[0]
logger.info(f"Total rows: {metrics['total']:,}")
```

---

## Caching — Guna Bila DataFrame Dipakai Lebih Dari Sekali

```python
# WHAT: Cache Silver orders sebab dipakai untuk 3 aggregations berbeza
# WHY: Tanpa cache, Spark re-compute dari Bronze 3x
# NOTE: Unpersist lepas habis guna — free memory
orders_df.cache()

revenue_df = orders_df.groupBy("order_date").agg(F.sum("total_amount"))
customer_df = orders_df.groupBy("customer_id").agg(F.count("order_id"))
product_df = orders_df.groupBy("product_id").agg(F.sum("quantity"))

orders_df.unpersist()  # WAJIB — jangan lupa
```

---

## Window Functions

```python
from pyspark.sql.window import Window

# WHAT: Dedupe — keep latest record per order_id
# WHY: Bronze boleh ada duplicate dari retry ingestion
window = Window.partitionBy("order_id").orderBy(F.col("updated_at").desc())

deduped_df = (
    df.withColumn("_rank", F.row_number().over(window))
      .filter(F.col("_rank") == 1)
      .drop("_rank")
)
```

---

## Performance Checklist

Sebelum submit Spark job:

- [ ] Schema explicit — takde inference
- [ ] Filter by partition column dulu
- [ ] Broadcast kecik tables dalam joins
- [ ] `.collect()` hanya untuk small results
- [ ] Cache kalau DataFrame dipakai > 1x, unpersist lepas habis
- [ ] Chain transformations — minimize intermediate materializations

---

## Lessons Learned

- Schema inference pada Parquet 10GB = 30+ saat overhead — explicit schema saves time
- Shuffle join tanpa broadcast pada lookup table kecil = unnecessary 10x slowdown
- Lupa `.unpersist()` = memory leak — Spark driver akan OOM pada long-running jobs
- Partition pruning adalah optimization paling impactful — always filter by `dt` dulu
