# Airflow Project — Weather Data Pipeline

A two-DAG pipeline demonstrating **Airflow 3.x Asset-oriented scheduling** (AIP-72). The pipeline fetches weather data, transforms it, writes it as a file asset, then automatically triggers a reporting DAG when the asset is ready.

---

## Architecture

```
data_fetch DAG
  │
  ├── prepare_storage      → creates /opt/airflow/data/
  ├── fetch_api_data       → simulates API call (New York weather)
  ├── transform_data       → adds processed_at + status metadata
  └── materialize_asset    → writes weather_report.json  ──► emits Asset event
                                                                    │
                                                                    ▼
                                                          data_report DAG (auto-triggered)
                                                            └── read_asset → reads + prints report
```

---

## DAGs

### 1. `data_fetch` — Producer DAG

**File:** [dags/data_fetch.py](dags/data_fetch.py)

Fetches and transforms weather data, then materialises it as an Airflow Asset.

| Task | What it does |
|---|---|
| `prepare_storage` | Creates `/opt/airflow/data/` directory if it doesn't exist |
| `fetch_api_data` | Simulates an external API call — returns raw weather JSON `{city, temp, unit}` |
| `transform_data` | Enriches the raw data with `processed_at` (ISO timestamp) and `status: "cleansed"` |
| `materialize_asset` | Writes the final JSON to disk and emits an **Asset event** to Airflow |

The key line is the `outlets` declaration on the final task:

```python
@task(outlets=[weather_data_asset])
def materialize_asset(final_data, path):
    ...
```

This tells Airflow: *"when this task completes, the asset at `file:///opt/airflow/data/weather_report.json` has been updated."*

---

### 2. `data_report` — Consumer DAG

**File:** [dags/data_report.py](dags/data_report.py)

Reads the weather report and logs the result. **Does not run on a time schedule** — it is triggered automatically by Airflow whenever the `weather_data_asset` is updated.

```python
@dag(schedule=[weather_data_asset])   # triggered by asset, not by cron
def data_report():
    ...
```

| Task | What it does |
|---|---|
| `read_asset` | Opens `weather_report.json`, reads it, prints city + temperature |

---

## Key Concepts

### Asset-Oriented Scheduling (Airflow 3.x)
Traditional Airflow schedules DAGs on a time interval (`0 2 * * *`). This project uses **data-aware scheduling** — `data_report` has no cron schedule. Instead it declares a dependency on `weather_data_asset`, and Airflow triggers it automatically when the producer marks that asset as updated.

This decouples the two DAGs: the producer and consumer don't need to know each other's schedule, only the shared asset URI.

### Producer → Consumer Pattern
```
Producer DAG  →  emits Asset event  →  Airflow scheduler  →  triggers Consumer DAG
```

`data_fetch` is the **producer** (`outlets=[...]`).  
`data_report` is the **consumer** (`schedule=[...]`).

### TaskFlow API
Both DAGs use the modern `@dag` / `@task` decorator pattern (TaskFlow API) instead of the classic `DAG(...)` context manager and `PythonOperator`. This makes data passing between tasks explicit via return values and function arguments.

---

## Asset

| Property | Value |
|---|---|
| Name | `weather_data_asset` |
| URI | `file:///opt/airflow/data/weather_report.json` |
| Format | JSON |
| Written by | `data_fetch` → `materialize_asset` task |
| Read by | `data_report` → `read_asset` task |

Sample output written to the asset:
```json
{
  "city": "New York",
  "temp": 22,
  "unit": "C",
  "processed_at": "2026-04-26T10:30:00.123456",
  "status": "cleansed"
}
```

---

## Running Locally

Requirements: Docker + Airflow 3.x (AIP-72 support required for Assets).

```bash
# Place DAG files in your Airflow dags/ folder
cp dags/data_fetch.py  $AIRFLOW_HOME/dags/
cp dags/data_report.py $AIRFLOW_HOME/dags/

# Trigger the producer manually from CLI
airflow dags trigger data_fetch

# Or trigger from the Airflow UI — data_report will auto-run after
```

The `/opt/airflow/data/` directory will be created automatically by `prepare_storage`.

---

## Notes

- `fetch_api_data` currently returns hardcoded data — replace with a real `requests.get(...)` call for production use.
- `data_report` imports `weather_data_asset` directly from `data_fetch` — both files must be in the same `dags/` folder for this import to resolve.
- Both DAGs use `print()` for output — in production, replace with `logging.getLogger(__name__)` per project conventions.
