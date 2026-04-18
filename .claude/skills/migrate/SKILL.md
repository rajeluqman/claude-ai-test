---
name: migrate
description: Converts CSV files from the latest fetchAPI data folder into Parquet format and saves them to the migrate data directory. Use when migrating fetched CSV data to Parquet for downstream processing.
---

## Usages

### Step-1: Pick the python environment
Before you start, make sure to use the 'claudecode' python environment located at `/workspaces/claude-ai-test/claudecode`. Install dependencies using that environment's pip if not already available.

Required dependencies:
- `pandas>=3.0.2`
- `pyarrow>=23.0.1`

### Step-2: Detect the latest source folder
The source CSV files are stored in `.claude/skills/fetchAPI/data/` under timestamped subfolders in the format `YYYY-MM-DD_HH-MM-SS`. You need to detect the latest folder by sorting all subfolders and picking the last one.

### Step-3: Convert CSV files to Parquet
Read each `.csv` file from the latest source folder using `pandas` and write it as a `.parquet` file using `pyarrow` as the engine. Output files should be saved to `.claude/skills/migrate/data/<same-timestamp-folder>/` mirroring the source folder name.

Conversion rules:
- Read with `pd.read_csv()`
- Write with `df.to_parquet(..., index=False, engine="pyarrow")`
- Preserve original filename, change extension only (e.g. `fact_sales.csv` → `fact_sales.parquet`)

### Step-4: Logging and Summary
Use Python `logging` (not `print()`). After all files are converted, log a summary showing:
- Total number of files converted
- Total row count across all files
- Output destination path
- Per-file status with row count

Log format: `%(asctime)s [%(levelname)s] %(message)s`

### Step-5: Save log file
Create a log directory at `.claude/skills/migrate/logs/` using the same timestamp as the source folder (e.g. `2026-04-15_13-48-02`). Save the log output to a file named `convert_to_parquet.log` inside that directory.

Log directory structure:
```
.claude/skills/migrate/logs/
└── <YYYY-MM-DD_HH-MM-SS>/
    └── convert_to_parquet.log
```

Both `FileHandler` and `StreamHandler` must be active — logs go to file AND console simultaneously.

## Reference Script
The implementation for this skill is located at:
`.claude/skills/migrate/scripts/convert_to_parquet.py`

## Output Structure
```
.claude/skills/migrate/data/
└── <YYYY-MM-DD_HH-MM-SS>/
    ├── dim_customer.parquet
    ├── dim_date.parquet
    ├── dim_product.parquet
    ├── dim_store.parquet
    ├── fact_returns.parquet
    └── fact_sales.parquet
```
