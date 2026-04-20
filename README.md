# Python Matplotlib Pipeline

A modular data pipeline project built with Python, implementing a Medallion architecture (Bronze / Silver / Gold). The pipeline ingests raw data from external APIs, converts it to Parquet format, computes business KPIs, and generates visualizations using matplotlib and seaborn.

---

## Architecture

```
Source (API)
     │
     ▼
[ fetchAPI ]   — Async HTTP ingestion → CSV (Bronze)
     │
     ▼
[ migrate ]    — CSV → Parquet conversion (Silver)
     │
     ▼
[ visualize ]  — KPI computation + matplotlib/seaborn charts (Gold)
```

---

## Skills

### fetchAPI
Fetches dimensional and fact data from remote URLs using async `httpx`. Saves CSV files into timestamped output folders.

- **Script:** `.claude/skills/fetchAPI/fetch_data.py`
- **Output:** `.claude/skills/fetchAPI/data/<YYYY-MM-DD_HH-MM-SS>/`
- **Tables:** `dim_customer`, `dim_date`, `dim_product`, `dim_store`, `fact_sales`, `fact_returns`

### migrate
Reads the latest CSV folder from fetchAPI output and converts all files to Parquet using `pandas` and `pyarrow`.

- **Script:** `.claude/skills/migrate/scripts/convert_to_parquet.py`
- **Output:** `.claude/skills/migrate/data/<YYYY-MM-DD_HH-MM-SS>/`

### visualize
Reads the latest Parquet folder, computes 6 business KPIs, builds denormalized tables via dimension joins, and saves 8 charts as PNG files.

- **Script:** `.claude/skills/visualize/scripts/visualize.py`
- **Output:** `.claude/skills/visualize/visualizations/<source-timestamp>/<run-timestamp>/`

#### KPIs Computed

| KPI | Formula |
|---|---|
| Total Sales | `sum(fact_sales.net_amount)` |
| Total Returns | `sum(fact_returns.refund_amount)` |
| Net Sales | Total Sales − Total Returns |
| Avg Sales per Store | Total Sales ÷ unique stores |
| Avg Sales per Product | Total Sales ÷ unique products |
| Avg Sales per Customer | Total Sales ÷ unique customers |

---

## Visualizations

### Sales

![Sales Trend](.claude/skills/visualize/visualizations/2026-04-15_13-48-02/2026-04-20_03-06-53/sales_trend.png)

![Sales by Store](.claude/skills/visualize/visualizations/2026-04-15_13-48-02/2026-04-20_03-06-53/sales_by_store.png)

![Sales by Product](.claude/skills/visualize/visualizations/2026-04-15_13-48-02/2026-04-20_03-06-53/sales_by_product.png)

![Sales by Customer](.claude/skills/visualize/visualizations/2026-04-15_13-48-02/2026-04-20_03-06-53/sales_by_customer.png)

### Returns

![Returns Trend](.claude/skills/visualize/visualizations/2026-04-15_13-48-02/2026-04-20_03-06-53/returns_trend.png)

![Returns by Store](.claude/skills/visualize/visualizations/2026-04-15_13-48-02/2026-04-20_03-06-53/returns_by_store.png)

![Returns by Product](.claude/skills/visualize/visualizations/2026-04-15_13-48-02/2026-04-20_03-06-53/returns_by_product.png)

![Returns by Return Reason](.claude/skills/visualize/visualizations/2026-04-15_13-48-02/2026-04-20_03-06-53/returns_by_return_reason.png)

---

## Stack

| Layer | Technology |
|---|---|
| Ingestion | Python · httpx · asyncio |
| Storage | Parquet · pyarrow |
| Transformation | pandas |
| Visualization | matplotlib · seaborn |
| Pipeline Design | Medallion Architecture |
| Future | PySpark · Airflow · dbt · Snowflake |

---

## Setup

### Requirements
- Python 3.12+

### Install dependencies

```bash
pip install pandas pyarrow httpx matplotlib seaborn
```

### Run the pipeline

```bash
# Step 1 — Fetch CSVs from API
python .claude/skills/fetchAPI/fetch_data.py

# Step 2 — Convert CSV to Parquet
python .claude/skills/migrate/scripts/convert_to_parquet.py

# Step 3 — Compute KPIs and generate charts
python .claude/skills/visualize/scripts/visualize.py
```

---

## Project Structure

```
.
├── .claude/
│   ├── rules/                  # Coding conventions (auto-loaded by Claude Code)
│   └── skills/
│       ├── fetchAPI/           # Ingestion skill
│       ├── migrate/            # Conversion skill
│       └── visualize/          # KPI + visualization skill
│           └── visualizations/ # Generated PNG charts
├── claudecode/                 # Python virtual environment
├── CLAUDE.md                   # Project conventions for Claude Code
└── README.md
```

---

## Development Journey

| Branch | PR | What was built |
|---|---|---|
| `feature/data-pipeline-skills` | [#1](https://github.com/rajeluqman/python-matplotlib-pipeline/pull/1) | Project structure, CLAUDE.md, fetchAPI skill (async CSV ingestion), migrate skill (CSV → Parquet), initial visualize skill (Google Sheets export) |
| `feature/matplotlib-visualization` | [#2](https://github.com/rajeluqman/python-matplotlib-pipeline/pull/2) | Replaced Google Sheets / Looker Studio with matplotlib + seaborn — 8 PNG charts, KPI computation, timestamped output folders |
| `fix/error-handling` | — | Specific HTTP exceptions in fetchAPI, per-file DLQ pattern in migrate, division-by-zero guards in KPI computation, per-chart try-except in visualize |

---

## Conventions

See [CLAUDE.md](CLAUDE.md) for full coding standards, git branching strategy, and guardrails.
