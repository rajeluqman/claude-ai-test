---
name: visualize
description: Visualizes data using pandas KPIs and Google Sheets. Reads Parquet files from the latest migrate data folder, computes business KPIs, builds denormalized tables, and exports to Google Sheets for Looker Studio visualization.
---

## Usages

### Step-1: Pick the python environment
Use the 'claudecode' python environment located at `/workspaces/claude-ai-test/claudecode`.

Required dependencies:
- `pandas>=3.0.2`
- `pyarrow>=23.0.1`
- `gspread>=6.0.0`

### Step-2: One-time GCP Setup (free)
Before running the script for the first time, set up Google Sheets API access:

1. Go to `console.cloud.google.com` → create a new free project
2. Go to **APIs & Services → Library** → enable **Google Sheets API** and **Google Drive API**
3. Go to **APIs & Services → Credentials** → Create Credentials → **OAuth 2.0 Client ID**
   - Application type: **Desktop app**
4. Download the JSON file → rename it to `client_secret.json`
5. Place the file at: `.claude/skills/visualize/credentials/client_secret.json`
6. On first script run, a browser window will open to authorize your Google account → token is saved automatically to `~/.config/gspread/authorized_user.json`
7. Subsequent runs use the cached token — no browser needed

### Step-3: Detect latest parquet folder
Source Parquet files are in `.claude/skills/migrate/data/` under timestamped subfolders (`YYYY-MM-DD_HH-MM-SS`). The script auto-detects the latest folder by sorting and taking the last entry.

### Step-4: Compute KPIs with pandas
Reads `fact_sales.parquet` and `fact_returns.parquet`. Computes:

| KPI | Formula |
|---|---|
| `total_sales` | `sum(fact_sales.net_amount)` |
| `total_returns` | `sum(fact_returns.refund_amount)` |
| `net_sales` | total_sales − total_returns |
| `avg_sales_per_store` | total_sales ÷ `nunique(store_sk)` |
| `avg_sales_per_product` | total_sales ÷ `nunique(product_sk)` |
| `avg_sales_per_customer` | total_sales ÷ `nunique(customer_sk)` |

### Step-5: Build denormalized tables
Joins fact tables with dimension tables for Looker Studio (Sheets connector does not support joins):

- **sales_detail** — `fact_sales` joined with `dim_date`, `dim_store`, `dim_product`, `dim_customer`
- **returns_detail** — `fact_returns` joined with `dim_date`, `dim_store`, `dim_product` (no customer_sk in fact_returns)

### Step-6: Export to Google Sheets
Exports 3 tabs to a spreadsheet named `visualize-pipeline`:

| Tab | Content | Used For |
|---|---|---|
| `kpis` | metric + value (6 rows) | KPI scorecard |
| `sales_detail` | Denormalized sales (7,173 rows) | All sales charts |
| `returns_detail` | Denormalized returns (215 rows) | All returns charts |

### Step-7: Logging
Creates a log directory at `.claude/skills/visualize/logs/<timestamp>/` using the same timestamp as the source folder. Saves log to `export_to_sheets.log`. Logs go to both file and console simultaneously.

## Looker Studio Setup (after script runs)

1. Go to `lookerstudio.google.com`
2. Create new report → **Add data** → select **Google Sheets**
3. Select spreadsheet `visualize-pipeline`
4. Add 3 data sources: `kpis`, `sales_detail`, `returns_detail`
5. Build charts:

| Chart | Data Source | Dimension | Metric |
|---|---|---|---|
| Sales trend over time | `sales_detail` | `date` | `net_amount` |
| Sales by store | `sales_detail` | `store_name` | `net_amount` |
| Sales by product | `sales_detail` | `product_name` | `net_amount` |
| Sales by customer | `sales_detail` | `customer_name` | `net_amount` |
| Returns trend over time | `returns_detail` | `date` | `refund_amount` |
| Returns by store | `returns_detail` | `store_name` | `refund_amount` |
| Returns by product | `returns_detail` | `product_name` | `refund_amount` |
| Returns by return reason | `returns_detail` | `return_reason` | `refund_amount` |

## Reference Script
`.claude/skills/visualize/scripts/export_to_sheets.py`

## Output Structure
```
.claude/skills/visualize/
├── credentials/
│   └── client_secret.json          ← place manually, do not commit
└── logs/
    └── <YYYY-MM-DD_HH-MM-SS>/
        └── export_to_sheets.log
```
