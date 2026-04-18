---
paths: ["dags/**"]
---

# Airflow DAG Conventions

Applies bila edit sebarang file dalam `dags/`.

---

## Naming Rules

| Item | Format | Contoh |
|---|---|---|
| DAG file | `dag_<pipeline>_<frequency>.py` | `dag_orders_daily.py` |
| DAG ID | `<pipeline>_<frequency>` | `orders_daily` |
| Task ID | `<action>_<layer>_<entity>` | `ingest_bronze_orders` |

---

## DAG Structure Standard

```python
# WHAT: Daily orders pipeline — Bronze ingest ke dbt transform
# WHY: Centralized orchestration untuk orders data flow
# WHEN: Setiap hari 2AM UTC, lepas S3 landing window (1AM-2AM)

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator

# UPPER_SNAKE_CASE untuk constants
DAG_ID = "orders_daily"
OWNER = "data-engineering"
# NOTE: Start date historical — Airflow akan backfill dari sini
START_DATE = datetime(2024, 1, 1)

default_args = {
    "owner": OWNER,
    "retries": 3,                              # retry 3x sebelum fail
    "retry_delay": timedelta(minutes=5),       # exponential lebih baik untuk prod
    "email_on_failure": True,
    "email_on_retry": False,
}

with DAG(
    dag_id=DAG_ID,
    default_args=default_args,
    schedule_interval="0 2 * * *",            # 2AM UTC daily
    start_date=START_DATE,
    catchup=False,                             # NOTE: catchup=False — jangan backfill auto
    tags=["orders", "daily", "bronze"],
) as dag:

    ingest_bronze = PythonOperator(
        task_id="ingest_bronze_orders",
        python_callable=ingest_bronze_orders,
        op_kwargs={"date": "{{ ds }}"},        # Airflow template — partition date
    )

    run_dbt = BashOperator(
        task_id="run_dbt_orders",
        bash_command="cd /opt/dbt && dbt run --select orders+ --target prod",
    )

    # Dependencies — explicit task order
    ingest_bronze >> run_dbt
```

---

## Retry & SLA Rules

| Scenario | Setting |
|---|---|
| Transient failures (network, timeout) | `retries=3`, `retry_delay=5min` |
| SLA breach alert | `sla=timedelta(hours=2)` |
| Critical pipeline | `email_on_failure=True` |
| Non-critical | `email_on_failure=False` |

---

## Task Design Rules

- **Satu task = satu logical unit** — jangan combine ingest + transform dalam satu task
- **Idempotent** — setiap task safe untuk re-run
- **Guna `{{ ds }}`** untuk partition date — jangan hardcode
- **Jangan letak business logic dalam DAG file** — import dari `ingestion/` atau `transform/`

```python
# ❌ Wrong — logic dalam DAG
def my_task():
    df = spark.read.parquet("s3://bucket/...")
    df = df.dropna()
    df.write.parquet(...)

# ✅ Correct — import dari module
from ingestion.s3.ingest_orders import ingest_bronze_orders
```

---

## Folder Structure

```
dags/
├── dag_orders_daily.py
├── dag_customers_daily.py
└── dag_events_hourly.py
```

Satu file = satu DAG. Jangan letak multiple DAGs dalam satu file.

---

## Lessons Learned

- `catchup=False` by default — enable explicitly kalau nak backfill
- Jangan guna `PythonOperator` untuk Spark jobs besar — guna `SparkSubmitOperator`
- Task timeout wajib set — tanpa timeout, hanging task akan block slot
- Guna `{{ ds }}` bukan `datetime.now()` — supaya DAG idempotent
