---
paths: ["**/*.py", "utils/**", "ingestion/**", "transform/**", "aggregation/**"]
---

# General Conventions

Applies to all Python files in this project.

---

## 🔤 Naming Conventions

| Convention | Format | Use For |
|---|---|---|
| `snake_case` | lowercase, underscore | Variables, functions, modules, file names |
| `PascalCase` | each word capitalised | Classes |
| `UPPER_SNAKE_CASE` | uppercase, underscore | Constants, environment variables |
| `kebab-case` | lowercase, dash | Folders, Git branches, Docker images, URLs |

```python
# Variables & functions → snake_case
batch_date = "2024-01-01"
def ingest_bronze_orders(source_path: str) -> bool: ...

# Classes → PascalCase
class BronzeIngestionPipeline: ...
class SnowflakeConnector: ...

# Constants → UPPER_SNAKE_CASE
MAX_RETRY_COUNT = 3
DEFAULT_BATCH_SIZE = 500
```

```bash
# Folders & branches → kebab-case
feature/bronze-orders-ingestion
docker/spark-base/
```

---

## 🔌 All I/O Through Utils Connectors

**Do not create raw connections or raw requests in pipeline code.**
All I/O must go through `utils/connectors/`.

```python
# ❌ Wrong — raw connection in pipeline
import snowflake.connector
conn = snowflake.connector.connect(account=os.getenv("SF_ACCOUNT"), ...)
df = spark.read.parquet("s3://bucket/bronze/orders/")

# ✅ Correct — through connector
from utils.connectors.snowflake import SnowflakeConnector
from utils.connectors.s3 import S3Reader

conn = SnowflakeConnector.get_connection()
df = S3Reader.read_parquet("bronze/orders/")
```

**Why:** If the S3 path or Snowflake account changes → update one place only.
Do not bypass this rule even if it seems simpler.

---

## 🔐 Secrets via Environment Variables Only

Zero secrets in code — regardless of file type: `.py`, `.yaml`, `.sql`, `.json`.

```python
# ❌ Wrong
conn = connect(password="mypassword123", account="xy12345.snowflake")

# ✅ Correct
import os
conn = connect(
    password=os.getenv("SNOWFLAKE_PASSWORD"),
    account=os.getenv("SNOWFLAKE_ACCOUNT")
)
```

**Covers all:**
- Database passwords & accounts
- API keys & tokens
- S3 bucket names (environment-specific)
- Schema names (`dev` vs `prod`)
- Any value that differs between dev/staging/prod

---

## 🏗️ Pipeline Conventions

### 1. Single Responsibility
Each function does one thing only.

```python
# ❌ Wrong — mixing ingest + transform + write
def process_orders(date):
    df = spark.read.parquet(...)
    df = df.dropna()
    df.write.parquet(...)

# ✅ Correct — separated
def read_bronze(date: str) -> DataFrame: ...
def clean_silver(df: DataFrame) -> DataFrame: ...
def write_silver(df: DataFrame, date: str) -> None: ...
```

### 2. Idempotency
Run 10 times, same result. Use `overwrite`, not `append` for batch pipelines.

```python
# ✅ Safe to re-run
df.write.mode("overwrite").partitionBy("dt").parquet(path)
```

### 3. Immutable Bronze
Bronze layer must never be transformed or deleted.
Raw data stays as-is — if there's a bug downstream, re-process from Bronze.

### 4. Explicit Dependencies
Do not assume data already exists. Each stage must explicitly check previous stage output.

---

## 📝 Code Comments

### WHAT / WHY / WHEN — Function Level

```python
# WHAT: Read raw orders from S3 Bronze layer
# WHY: Source of truth before transformation
# WHEN: Called by Airflow DAG every day at 2AM
def read_bronze_orders(date: str) -> DataFrame:

    # WHAT: Schema enforcement — drop corrupt rows
    # WHY: Downstream Silver layer expects clean schema
    return spark.read.schema(ORDERS_SCHEMA).parquet(path)
```

### TODO / FIXME / NOTE / HACK — Line Level

```python
# TODO: Add retry logic when S3 connection times out
# FIXME: NULL handling for column 'region' is incomplete
# NOTE: Do not change batch size — tested, 500 is optimal for memory
# HACK: Temporary fix — waiting for Snowflake connector v2.1 release
```

`NOTE:` and `HACK:` comments are intentional — do not "fix" them.

---

## 🚨 Error Handling

### Error Categories & Actions

| Error Type | Example | Action |
|---|---|---|
| Transient | Network timeout, API rate limit | Retry with exponential backoff |
| Data Quality | NULL in required field, wrong format | Dead Letter Queue + log + continue |
| Schema | Column missing, type mismatch | STOP pipeline + alert |
| Infrastructure | Snowflake down, S3 unreachable | Circuit breaker + alert |

### Standard Pattern

```python
import logging
from utils.connectors.s3 import S3Reader

logger = logging.getLogger(__name__)

def ingest_bronze(date: str) -> bool:
    """
    Ingest raw orders from S3 into the Bronze layer.

    Args:
        date: Partition date in YYYY-MM-DD format

    Returns:
        True if ingest succeeded

    Raises:
        SchemaError: If source schema has changed
        ConnectionError: If S3 is unreachable after retries
    """
    logger.info(f"Bronze ingest started — orders — dt={date}")

    try:
        df = S3Reader.read_parquet(f"bronze/orders/dt={date}/")
        row_count = df.count()
        logger.info(f"Bronze ingest completed — {row_count:,} rows")
        return True

    except SchemaError as e:
        # Schema error = STOP, do not continue
        logger.critical(f"Schema mismatch — pipeline aborted: {e}")
        raise

    except ConnectionError as e:
        logger.error(f"S3 connection failed — dt={date}: {e}", exc_info=True)
        raise
```

---

## 📊 Logging Hierarchy

| Level | When to Use | Example |
|---|---|---|
| `DEBUG` | Row-level detail — dev only | `Row 9821: NULL email — skip` |
| `INFO` | Milestones — start, end, row counts | `Ingest completed — 150,432 rows` |
| `WARNING` | Unexpected but pipeline continues | `DLQ: 42 rows rejected` |
| `ERROR` | Failed but recoverable | `Retry 1/3 — Snowflake timeout` |
| `CRITICAL` | Pipeline must stop | `Error rate > 5% — aborted` |

```python
# ✅ Correct hierarchy
logger.info("Bronze ingest started — orders — dt=2024-01-01")    # milestone
logger.debug("Row 9821: validation passed")                        # row-level
logger.warning("DLQ: 42 rows rejected — schema mismatch")        # soft issue
logger.error("Snowflake write failed — retry 1/3")               # hard issue
logger.critical("Pipeline aborted — error rate exceeded 5%")     # stop

# Production → log level INFO
# Development → log level DEBUG
```

---

## ✅ Coding Standards Checklist

Before committing any Python file:

- [ ] Type hints on all functions
- [ ] Docstring present — Args, Returns, Raises
- [ ] Use `logger` not `print()`
- [ ] All I/O through `utils/connectors/`
- [ ] Zero hardcoded secrets or paths
- [ ] `ruff check . --fix && ruff format .` has been run
