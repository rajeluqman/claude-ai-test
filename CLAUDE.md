# CLAUDE.md — Python ETL / Data Pipeline Project

> Project conventions and guidelines for Claude Code.
> Detailed conventions are in `.claude/rules/` — auto-loaded by file path.

---

## 🗂️ Project Overview

| Field | Detail |
|---|---|
| **Type** | Data Pipeline / ETL |
| **Stack** | Python · PySpark · Airflow · dbt · Snowflake · Docker · AWS / Azure |
| **Architecture** | Medallion (Bronze/Silver/Gold) + dbt-style (Staging/Warehouse/Marts) |
| **Owner** | Solo project — personal dev |

---

## 📁 Project Structure

```
project-root/
├── CLAUDE.md                         # This file (root level)
├── .venv/                            # Virtual environment (do not commit)
├── .env                              # Credentials (do not commit)
├── .env.example                      # Template for .env
│
├── .claude/
│   └── rules/                        # Path-based rules (auto-load)
│       ├── conventions.md            # Naming + pipeline + error handling
│       ├── bronze-layer.md           # Loads when editing ingestion/*
│       ├── silver-layer.md           # Loads when editing transform/*
│       ├── gold-layer.md             # Loads when editing aggregation/*
│       ├── spark-conventions.md      # Loads when editing Spark jobs
│       ├── dbt-models.md             # Loads when editing dbt/models/*
│       ├── airflow-dags.md           # Loads when editing dags/*
│       └── testing.md                # Loads when editing tests/*
│
├── ingestion/                        # Bronze layer — raw ingest
│   ├── s3/
│   ├── api/
│   └── db/
├── transform/                        # Silver layer — clean, validate
│   ├── spark_jobs/
│   └── schemas/
├── aggregation/                      # Gold layer — business aggregates
│
├── dbt/
│   ├── models/
│   │   ├── staging/                  # stg_<source>__<table>.sql
│   │   ├── warehouse/
│   │   │   ├── dimensions/           # dim_*.sql
│   │   │   └── facts/               # fct_*.sql
│   │   └── marts/
│   ├── macros/
│   └── profiles.yml
│
├── dags/                             # Airflow DAGs
├── docker/                           # Dockerfile, docker-compose
├── utils/
│   ├── connectors/                   # All I/O goes through here
│   │   ├── s3.py
│   │   ├── snowflake.py
│   │   └── api.py
│   └── logging/
│       └── logger.py
├── tests/                            # dbt tests + Great Expectations
├── docs/
│   ├── adr/                          # Architecture Decision Records
│   └── diagrams/
└── requirements.txt
```

---

## 🏗️ Architecture Flow

```
Source (S3 / API / DB)
        │
        ▼
  [ BRONZE ]  ← Raw as-is, no transformation (PySpark ingest)
        │
        ▼
  [ SILVER ]  ← Cleaned, validated, deduped (PySpark transform)
        │
        ▼
  [ GOLD ]    ← Aggregated, business-ready (Snowflake)
        │
        ▼
  [ dbt Staging ]  →  [ Warehouse ]  →  [ Marts ]
```

**Rule:** Medallion handles ingestion & storage. dbt handles transformation & modelling. Do not overlap.

---

## ⚙️ Initial Setup

```bash
# 1. Create virtual environment (REQUIRED — use .venv)
python3 -m venv .venv && source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Setup credentials
cp .env.example .env   # Edit with your connection details

# 4. Verify dbt
cd dbt && dbt debug    # Must show "All checks passed!"
dbt deps
```

---

## 🚀 Session Startup Protocol

Before doing anything in this repo, follow this order:

1. Read this `CLAUDE.md` in full
2. Read all files in `.claude/rules/`
3. Confirm which rules apply to the current task
4. Then proceed

Do not skip these steps even if the task looks simple.

---

## 🛑 Guardrails

### Do Not Auto-Execute — Ask for Confirmation First

| Situation | Action |
|---|---|
| Deploy to production | STOP — ask for confirmation |
| Alter Snowflake prod schema | STOP — ask for confirmation |
| Delete / DROP anything | STOP — ask for confirmation |
| Breaking change to existing pipeline | STOP — explain first |

### Checkpoint Protocol

After completing each **stage or module**, STOP and provide a summary:

```
✅ Done: [what was built]
📌 Assumptions: [what was assumed]
⚠️  Trade-offs: [what was sacrificed]
➡️  Next: [what will be built next]
Proceed?
```

---

## 🌿 Git Branching

```
main  ←  develop  ←  feature/<desc>
                  ←  fix/<desc>
                  ←  refactor/<desc>
                  ←  hotfix/<desc>
                  ←  chore/<desc>
                  ←  release/<version>
```

- ❌ Do not commit directly to `main` or `develop`
- ✅ One branch = one logical unit of work
- ✅ Commit format: `feat: add bronze S3 ingest`
- ✅ After merge → delete branch

---

## 📋 Architecture Decision Records (ADR)

Every major decision → document in `docs/adr/`.

```markdown
# ADR-001: Decision Title

## Context
Why this decision needs to be made.

## Decision
What was chosen and why.

## Consequences
- ✅ Benefits
- ⚠️  Trade-offs
```

- Sequential numbering: `001`, `002`, `003`
- Do not delete old ADRs — add a new one if the decision changes

---

## ❌ Never Do

- Do not commit `.env` or credentials
- Do not run `--target prod` manually — prod deploy goes through CI/CD
- Do not create raw I/O connections in pipeline code — use `utils/connectors/`
- Do not use `print()` — use `logging`
- Do not hardcode secrets, paths, or schema names
- Do not commit directly to `main`
