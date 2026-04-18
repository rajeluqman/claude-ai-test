# Python ETL Data Pipeline

A modular data pipeline project built with Python, implementing a Medallion architecture (Bronze / Silver / Gold) with dbt-style transformation layers. The pipeline ingests raw data from external APIs, converts it to Parquet format, computes business KPIs, and exports to Google Sheets for Looker Studio visualization.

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
[ visualize ]  — KPI computation → Google Sheets → Looker Studio (Gold)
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
Reads the latest Parquet folder, computes 6 business KPIs, builds denormalized tables via dimension joins, and exports to Google Sheets for Looker Studio.

- **Script:** `.claude/skills/visualize/scripts/export_to_sheets.py`
- **Output:** Google Spreadsheet `visualize-pipeline` (3 tabs)

#### KPIs Computed

| KPI | Formula |
|---|---|
| Total Sales | `sum(fact_sales.net_amount)` |
| Total Returns | `sum(fact_returns.refund_amount)` |
| Net Sales | Total Sales − Total Returns |
| Avg Sales per Store | Total Sales ÷ unique stores |
| Avg Sales per Product | Total Sales ÷ unique products |
| Avg Sales per Customer | Total Sales ÷ unique customers |

#### Looker Studio Charts

| Chart | Data Source |
|---|---|
| Sales trend over time | `sales_detail` |
| Sales by store | `sales_detail` |
| Sales by product | `sales_detail` |
| Sales by customer | `sales_detail` |
| Returns trend over time | `returns_detail` |
| Returns by store | `returns_detail` |
| Returns by product | `returns_detail` |
| Returns by return reason | `returns_detail` |

---

## Stack

| Layer | Technology |
|---|---|
| Ingestion | Python · httpx · asyncio |
| Storage | Parquet · pyarrow |
| Transformation | pandas |
| Visualization | Google Sheets · Looker Studio |
| Pipeline Design | Medallion Architecture |
| Future | PySpark · Airflow · dbt · Snowflake |

---

## Setup

### Requirements
- Python 3.12+
- Google Cloud project with Sheets API + Drive API enabled
- OAuth 2.0 credentials (`client_secret.json`)

### Install dependencies

```bash
# Using the claudecode virtual environment
pip install pandas pyarrow gspread httpx
```

### Run the pipeline

```bash
# Step 1 — Fetch CSVs from API
python .claude/skills/fetchAPI/fetch_data.py

# Step 2 — Convert CSV to Parquet
python .claude/skills/migrate/scripts/convert_to_parquet.py

# Step 3 — Compute KPIs and export to Google Sheets
python .claude/skills/visualize/scripts/export_to_sheets.py
```

### Google Sheets setup (one-time)

1. Go to [console.cloud.google.com](https://console.cloud.google.com) → create a free project
2. Enable **Google Sheets API** and **Google Drive API**
3. Create **OAuth 2.0 Client ID** (Desktop app) → download JSON → rename to `client_secret.json`
4. Place at `.claude/skills/visualize/credentials/client_secret.json`
5. First run opens a browser for authorization → token is cached automatically

---

## Project Structure

```
.
├── .claude/
│   ├── rules/                  # Coding conventions (auto-loaded by Claude Code)
│   └── skills/
│       ├── fetchAPI/           # Ingestion skill
│       ├── migrate/            # Conversion skill
│       └── visualize/          # KPI + export skill
├── claudecode/                 # Python virtual environment
├── CLAUDE.md                   # Project conventions for Claude Code
└── README.md
```

---

## Conventions

See [CLAUDE.md](CLAUDE.md) for full coding standards, git branching strategy, and guardrails.
