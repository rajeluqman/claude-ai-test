# Data Pipeline Documentation Guideline
> Mapping: Software Development Docs → Data Pipeline Docs

Setiap projek software ada set dokumentasi standard. Data pipeline ada equivalent dia sendiri.
Dokumen ini explain satu-satu dan tunjuk cara mapping antara kedua-dua dunia.

---

## Peta Keseluruhan

```
SOFTWARE DEV          DATA PIPELINE         SOALAN YANG DIJAWAB
─────────────────────────────────────────────────────────────────────
URS / BRD        →    BRD                   Business nak tahu apa dari data ni?
PRD              →    DRD                   Source mana? Schema? Frequency?
SPEC             →    Pipeline SPEC         Transform macam mana? Rules apa?
SRS              →    SAD                   Architecture — tool mana, layer mana?
CODE             →    CODE                  Implementasi sebenar
UAT              →    DQD                   Data betul ke? Row count, NULL, reconcile?
MANUAL           →    OPS Runbook           Pipeline fail pukul 3 pagi — buat apa?
─────────────────────────────────────────────────────────────────────
```

---

## 1. URS / BRD — Business Requirements Document

### Software Dev: URS (User Requirements Specification)
Dokumen paling awal. Capture apa yang user/stakeholder nak dari sistem.
Ditulis dalam bahasa bisnes, bukan teknikal.

### Data Pipeline Equivalent: BRD (Business Requirements Document)

**Soalan yang dijawab:**
> "Business nak tahu apa dari data ni?"

**Isi kandungan BRD untuk pipeline:**
```
- Siapa yang guna data ni? (Data Analyst, Operations Team, Management)
- Apa keputusan yang akan dibuat berdasarkan data ni?
- KPI apa yang perlu dikira? (eg. daily oil production, anomaly rate)
- Berapa kerap report perlu dikemaskini? (real-time / daily / weekly)
- Apa format output yang dikehendaki? (dashboard, Excel, API)
- Apa definisi bisnes? (eg. "downtime" = production < 100 bbls/hari)
```

**Contoh untuk Oil & Gas project:**
```markdown
## BRD: Volve Well Monitoring Pipeline

Stakeholder: Operations Team, Data Engineering Team
Keperluan Bisnes:
  1. Detect anomali sensor dalam masa < 5 minit
  2. Report harian production per well siap sebelum jam 6 AM
  3. Alert automatik bila pressure drop > 500 psi
  4. Dashboard tunjuk trend 7-hari untuk setiap well

KPI Utama:
  - Pipeline reliability: >99% successful daily runs
  - Anomaly detection precision: >85%
  - Forecast accuracy (MAPE): <15%
```

**File dalam projek:** `docs/BRD.md`

---

## 2. PRD → DRD — Data Requirements Document

### Software Dev: PRD (Product Requirements Document)
Translate keperluan bisnes kepada keperluan produk. Tunjuk feature apa, 
macam mana fungsi, siapa boleh guna.

### Data Pipeline Equivalent: DRD (Data Requirements Document)

**Soalan yang dijawab:**
> "Source mana? Schema macam mana? Frequency berapa?"

**Isi kandungan DRD untuk pipeline:**
```
- Sumber data mana? (S3, API, database, CSV upload)
- Schema setiap source? (nama column, data type, nullable ke?)
- Frequency data masuk? (real-time stream / hourly batch / daily file)
- Volume data? (berapa row sehari, berapa GB sebulan)
- Data retention? (simpan berapa lama)
- SLA data freshness? (data mesti available dalam berapa minit/jam)
- Contoh data — sample row untuk setiap source
```

**Contoh untuk Oil & Gas project:**
```markdown
## DRD: Volve Production Data

Source: Equinor Volve Field (S3 landing zone)
Format: Excel CSV, WITSML/XML, LAS
Frequency: Daily batch (file arrive by 1 AM)
Volume: ~500 rows/hari per well, 5 wells = ~2,500 rows/hari

Schema (source):
  DATEPRD          DATE       Production date
  WELL_BORE_CODE   STRING     Well identifier (eg. NO 15/9-F-1 C)
  BORE_OIL_VOL     FLOAT      Daily oil (bbls) — nullable
  AVG_WHP_P        FLOAT      Wellhead pressure (psi) — nullable
  ...

SLA: Data mesti available di Silver layer sebelum jam 6 AM
Retention: Bronze — forever | Silver — 3 tahun | Gold — 5 tahun
```

**File dalam projek:** `docs/DRD.md`

---

## 3. SPEC → Pipeline SPEC

### Software Dev: SPEC (Functional Specification)
Detail teknikal untuk setiap feature. Developer refer ini untuk code.

### Data Pipeline Equivalent: Pipeline SPEC

**Soalan yang dijawab:**
> "Transform logic macam mana? Business rules apa? Data flow diagram?"

**Isi kandungan Pipeline SPEC:**
```
- Data flow diagram (source → bronze → silver → gold → serving)
- Transformation logic setiap layer:
    Bronze:  simpan as-is, tambah metadata (ingestion_ts, source)
    Silver:  clean, dedupe, type cast, handle null, validate
    Gold:    aggregate, KPI calculation, feature engineering
- Business rules:
    eg. water_cut = water_vol / (oil_vol + water_vol) * 100
    eg. anomaly flag kalau pressure_delta > 500 psi dari rolling avg
- Error handling:
    Null values → impute atau quarantine?
    Duplicate records → keep latest atau drop?
    Out of range → flag atau reject?
- Partitioning strategy: partition by date + well_id
```

**Contoh snippet Pipeline SPEC:**
```markdown
## Pipeline SPEC: Silver Layer — Production Cleaning

Input:  bronze.raw_production
Output: silver.cleaned_production

Transformation Steps:
  1. DEDUPLICATE: Keep row dengan latest ingestion_ts per (DATEPRD, WELL_BORE_CODE)
  2. TYPE CAST:
     - DATEPRD → DATE (format: YYYY-MM-DD)
     - BORE_OIL_VOL → FLOAT (coerce errors → NULL)
  3. NULL HANDLING:
     - WELL_BORE_CODE null → REJECT (quarantine)
     - BORE_OIL_VOL null → KEEP, flag is_oil_null=True
  4. DERIVED COLUMNS:
     - water_cut = BORE_WAT_VOL / (BORE_OIL_VOL + BORE_WAT_VOL) * 100
     - gas_oil_ratio = BORE_GAS_VOL / BORE_OIL_VOL (null if oil=0)
  5. FILTER: Buang FLOW_KIND = 'Test' records

Business Rules:
  - Pressure 0–10,000 psi sahaja valid
  - Negative oil volume = data error, quarantine
```

**File dalam projek:** `docs/PIPELINE_SPEC.md` + `<layer>/HOW_IT_WORKS.txt`

---

## 4. SRS → SAD — Solution Architecture Document

### Software Dev: SRS (Software Requirements Specification)
Gabungan functional + non-functional requirements. Jadi asas untuk architecture decision.

### Data Pipeline Equivalent: SAD (Solution Architecture Document)

**Soalan yang dijawab:**
> "Architecture mana — Snowflake, Airflow, layer mana?"

**Isi kandungan SAD untuk pipeline:**
```
- Architecture diagram (component + data flow)
- Tool selection + justification:
    Kenapa Kafka dan bukan RabbitMQ?
    Kenapa Databricks dan bukan pure Glue?
    Kenapa Delta Lake dan bukan Parquet biasa?
- Layer responsibilities (Bronze/Silver/Gold)
- Infrastructure specs (instance type, cluster size, storage tier)
- Security & access control (siapa boleh access layer mana)
- Cost estimation (free-tier constraints, optimization strategy)
- Scalability considerations (kalau data 10x ganda, architecture masih hold?)
- Non-functional requirements:
    Availability: >99.9% uptime
    Latency: streaming < 5 minit, batch siap sebelum 6 AM
    Recovery: RPO < 1 jam, RTO < 2 jam
```

**Contoh Architecture Decision Record (ADR) dalam SAD:**
```markdown
## ADR-001: Pilih Delta Lake sebagai table format

Status: Accepted
Date: 2025-01-15

Context:
  Perlu format yang support ACID transactions dan schema evolution
  untuk handle sensor data yang kadang-kadang ada column baru.

Decision:
  Guna Delta Lake 2.4+ sebagai table format untuk semua layer.

Consequences:
  (+) Time travel untuk reprocess historical data
  (+) Schema evolution tanpa breaking change
  (+) MERGE operation untuk upsert (SCD handling)
  (-) Require Delta runtime (Databricks atau open source delta-spark)
  (-) Slightly more complex daripada raw Parquet
```

**File dalam projek:** `docs/ARCHITECTURE.md` + `docs/ADR/`

---

## 5. CODE → CODE

### Software Dev & Data Pipeline: Sama — Implementasi Sebenar

**Perbezaan cara code dalam data pipeline:**

```
Software Dev              Data Pipeline
─────────────────────────────────────────
Classes & methods    →    Notebooks & PySpark scripts
Unit tests           →    Data validation tests (Great Expectations)
API contracts        →    Table schemas & data contracts
Version control      →    Git + Delta Lake versioning
CI/CD pipeline       →    Airflow DAG + data quality gates
```

**Standard dalam projek ini:**
```
Setiap layer folder ada:
  main_script.py          ← kod sebenar
  HOW_IT_WORKS.txt        ← explain what/when/why setiap function
  CREDENTIALS.txt         ← cara connect ke tool (terminal)
  DASHBOARD_SETUP.txt     ← cara setup kalau kena buat di UI
  requirements.txt        ← dependencies
  tests/                  ← unit + integration tests
```

**File dalam projek:** `bronze/`, `silver/`, `gold/`, `ml/`, `ingestion/`

---

## 6. UAT → DQD — Data Quality Document

### Software Dev: UAT (User Acceptance Testing)
Test yang dilakukan oleh user/stakeholder untuk confirm sistem memenuhi keperluan.

### Data Pipeline Equivalent: DQD (Data Quality Document)

**Soalan yang dijawab:**
> "Data betul ke? Row count check, NULL check, reconciliation?"

**Isi kandungan DQD:**
```
- Data quality dimensions:
    Completeness: Tiada NULL dalam critical fields
    Accuracy:     Nilai dalam range yang valid
    Consistency:  Data match antara layer (Bronze count = Silver count ± tolerance)
    Timeliness:   Data arrive dalam SLA yang ditetapkan
    Uniqueness:   Tiada duplicate records

- Validation rules per field (dengan threshold dan severity):
    well_id:    NOT NULL                         CRITICAL — reject
    pressure:   BETWEEN 0 AND 10,000 psi         HIGH — quarantine
    oil_volume: >= 0                             MEDIUM — flag
    timestamp:  NOT future, monotonic            CRITICAL — reject

- Reconciliation checks:
    Source row count vs Bronze count (tolerance: 0)
    Bronze count vs Silver count (tolerance: <1% after dedup)
    Silver aggregation vs Gold aggregation (exact match)

- DQ report:
    Pass rate per suite (target: >95%)
    Failure trend over time
    Quarantine volume
```

**Contoh Great Expectations suite dalam DQD:**
```markdown
## DQD: Silver Production Suite

Suite: cleaned_production_suite
Layer: Silver
Run: Daily 6 AM

Expectations:
  expect_column_to_exist: [DATEPRD, WELL_BORE_CODE, BORE_OIL_VOL]
  expect_column_values_to_not_be_null:
    column: WELL_BORE_CODE
    mostly: 1.0  ← 100%, no tolerance
  expect_column_values_to_be_between:
    column: AVG_WHP_P
    min_value: 0
    max_value: 10000
    mostly: 0.99  ← allow 1% outlier
  expect_table_row_count_to_be_between:
    min_value: 100   ← minimum 100 rows/hari (alert kalau kurang)
    max_value: 50000

Action on Failure:
  CRITICAL fail → block Gold layer, alert Data Engineering
  HIGH fail     → quarantine bad rows, continue with good rows
  MEDIUM fail   → log warning, continue
```

**File dalam projek:** `data_quality/` + `docs/DQD.md`

---

## 7. MANUAL → OPS Runbook

### Software Dev: MANUAL (User Manual / Operations Manual)
Panduan untuk guna sistem dan handle masalah operasi.

### Data Pipeline Equivalent: OPS Runbook

**Soalan yang dijawab:**
> "Pipeline fail pukul 3 pagi — buat apa?"

**Isi kandungan OPS Runbook:**
```
- Pipeline architecture overview (gambar ringkas)
- Monitoring endpoints:
    Airflow UI: http://...
    Kafka lag: CloudWatch dashboard
    Spark jobs: Databricks Jobs UI
    DQ results: Snowflake table silver.dq_results

- Alert categories + response:
    CRITICAL: PagerDuty — on-call wajib respond dalam 15 minit
    HIGH:     Slack alert — respond dalam 1 jam
    MEDIUM:   Email — respond dalam hari bekerja

- Runbook per scenario (playbook):

    SCENARIO: Bronze Glue job fail
      Symptom:  Airflow task run_glue_bronze = FAILED
      Check:    AWS Glue Console → Jobs → check error log
      Fix 1:    Kalau S3 file missing → check s3://volve-landing/
      Fix 2:    Kalau schema mismatch → check bronze/glue_jobs/HOW_IT_WORKS.txt
      Rerun:    Airflow UI → Clear task → Rerun from bronze step
      Escalate: Kalau tak selesai dalam 30 min → page senior engineer

    SCENARIO: Kafka consumer lag > 1000 messages
      Symptom:  CloudWatch alarm "KafkaLag" triggered
      Check:    MSK Console → Monitoring → Consumer group lag
      Fix 1:    Restart NiFi ConsumeKafka processor
      Fix 2:    Scale up NiFi node kalau throughput issue
      Impact:   Streaming anomaly detection delay — alert ops team

    SCENARIO: DQ validation CRITICAL fail
      Symptom:  Airflow task check_dq_results = FAILED (critical)
      Check:    Snowflake → SELECT * FROM silver.dq_results WHERE run_date = TODAY
      Fix:      Identify failed expectation → check source data
      Decision: Kalau source corrupt → skip hari ini, alert data owner
                Kalau transform bug → fix code, backfill

- Backfill procedure:
    1. Identify date range yang affected
    2. Clear Bronze Delta partition: VACUUM + DELETE WHERE date=...
    3. Rerun dari Airflow dengan date parameter
    4. Verify reconciliation selepas backfill

- Contact list:
    Data Engineering on-call: [nama + nombor]
    AWS Support: [account number + support tier]
    Databricks Support: [support portal link]
```

**File dalam projek:** `docs/OPS_RUNBOOK.md`

---

## Cara Mapping dalam Projek

Setiap dokumen dalam bahagian 1–7 punya tempat yang spesifik dalam folder projek.
Docs folder untuk dokumentasi, layer folders untuk kod + tutorial inline.

```
volve-pipeline/
│
├── docs/
│   ├── BRD.md              ← #1 URS/BRD  — business requirements
│   ├── DRD.md              ← #2 PRD/DRD  — data source & schema
│   ├── PIPELINE_SPEC.md    ← #3 SPEC     — transform logic & rules
│   ├── ARCHITECTURE.md     ← #4 SRS/SAD  — tool stack & architecture
│   ├── ADR/                ←             — architecture decision records
│   ├── DQD.md              ← #6 UAT/DQD  — data quality rules
│   └── OPS_RUNBOOK.md      ← #7 MANUAL  — ops procedures
│
├── bronze/                 ← #5 CODE — raw ingestion layer
├── silver/                 ← #5 CODE — cleaned/validated layer
├── gold/                   ← #5 CODE — analytics-ready layer
├── data_quality/           ← #6 DQD  — GX suites implementation
└── airflow/                ← #7 OPS  — DAG orchestration
```

---

## Struktur Folder Lengkap Projek

### Kenapa Struktur Folder Penting

Projek ini ada dua jenis: **learning sandbox** (`claude-ai-test`) dan **portfolio project sebenar** (`volve-pipeline`). Dua perkara berbeza — perlu struktur yang berbeza.

Masalah tanpa struktur yang betul:

| Masalah | Akibat |
|---|---|
| Tiada struktur | Claude Code terpaksa teka context setiap sesi baru |
| Tiada tutorial inline | Stop sesi → esok kena explain semula dari awal |
| Tiada credential guide | Stuck bila kena setup Databricks/Azure dari dashboard |
| Tiada status tracking | Tak tahu mana nak sambung bila resume projek |

### Folder Tree Penuh

```
volve-pipeline/                          ← root projek
│
├── CLAUDE.md                            ← ⭐ KUNCI — context untuk Claude Code
├── PROJECT_STATUS.md                    ← status semasa, apa dah siap, apa next
├── .env.example                         ← template credential (JANGAN commit .env)
│
├── docs/                                ← semua 7 dokumen (BRD → OPS Runbook)
│   ├── BRD.md
│   ├── DRD.md
│   ├── PIPELINE_SPEC.md
│   ├── ARCHITECTURE.md
│   ├── ADR/
│   ├── DATA_DICTIONARY.md
│   ├── DQD.md
│   ├── OPS_RUNBOOK.md
│   └── INTERVIEW_GUIDE.md
│
├── infrastructure/
│   ├── terraform/                       ← AWS S3, MSK, Lambda IaC
│   ├── credentials/
│   │   └── SETUP_GUIDE.txt             ← cara setup credential di dashboard
│   └── README.txt
│
├── ingestion/
│   ├── kafka_producer/
│   │   ├── volve_producer.py            ← main script
│   │   ├── HOW_IT_WORKS.txt            ← ⭐ explain what/when/why
│   │   └── CREDENTIALS.txt             ← cara connect MSK dari terminal
│   └── nifi/
│       ├── templates/                   ← XML NiFi flow definitions
│       ├── scripts/
│       │   └── validate_sensor.groovy
│       ├── HOW_IT_WORKS.txt
│       └── DASHBOARD_SETUP.txt         ← ⭐ NiFi kena setup dari UI
│
├── bronze/
│   ├── glue_jobs/
│   │   ├── bronze_production_daily.py
│   │   ├── bronze_drilling_witsml.py
│   │   ├── bronze_streaming_compact.py
│   │   ├── HOW_IT_WORKS.txt            ← ⭐ explain tiap script
│   │   └── CREDENTIALS.txt             ← AWS Glue connection setup
│   └── README.txt
│
├── silver/
│   ├── notebooks/
│   │   ├── silver_clean_production.py
│   │   ├── silver_clean_sensors.py
│   │   ├── silver_data_quality.py
│   │   ├── HOW_IT_WORKS.txt            ← ⭐ explain tiap notebook + logic
│   │   └── DATABRICKS_SETUP.txt        ← ⭐ cara upload/run di Databricks
│   └── README.txt
│
├── gold/
│   ├── notebooks/
│   │   ├── gold_fact_production.py
│   │   ├── gold_feature_store.py
│   │   ├── gold_aggregations.py
│   │   ├── gold_anomaly_batch.py
│   │   ├── HOW_IT_WORKS.txt
│   │   └── DATABRICKS_SETUP.txt
│   └── README.txt
│
├── ml/
│   ├── training/
│   │   ├── train_anomaly_detector.py
│   │   ├── train_classifier.py
│   │   ├── train_forecaster.py
│   │   ├── HOW_IT_WORKS.txt
│   │   └── MLFLOW_SETUP.txt            ← cara register model, stage transitions
│   └── scoring/
│       ├── batch_scoring.py
│       ├── streaming_scoring.py
│       └── HOW_IT_WORKS.txt
│
├── data_quality/
│   ├── expectations/                    ← Great Expectations suites
│   ├── checkpoints/
│   ├── HOW_IT_WORKS.txt
│   └── README.txt
│
├── airflow/
│   ├── dags/
│   │   ├── volve_daily_pipeline.py
│   │   ├── volve_streaming_monitor.py
│   │   └── HOW_IT_WORKS.txt
│   └── MWAA_SETUP.txt                  ← ⭐ AWS MWAA kena setup dari console
│
└── tests/
    ├── unit/
    ├── integration/
    └── HOW_IT_WORKS.txt
```

---

## Jenis-Jenis File Khas & Fungsinya

Ada 4 jenis file khas yang wujud dalam **setiap layer folder**. Ini yang buat sistem ni
boleh di-resume tanpa explain semula.

---

### File 1: `CLAUDE.md` — Context Utama Untuk AI

Letak di root projek. Claude Code baca file ini **automatik** setiap kali start sesi baru.

```markdown
# Volve Pipeline Project

## Project Context
Oil & Gas DE pipeline — Equinor Volve + Petrobras 3W dataset
PRD: docs/PRD.md | Architecture: docs/ARCHITECTURE.md

## Current Status
→ Lihat PROJECT_STATUS.md untuk progress terkini

## Tech Stack
- Ingestion: NiFi 1.23 + Kafka (MSK Serverless)
- Storage: S3 + Delta Lake
- ETL: AWS Glue (Bronze) + Databricks (Silver/Gold)
- Orchestration: Airflow MWAA 2.7
- Warehouse: Snowflake
- ML: MLflow + XGBoost + Prophet

## Layer Responsibilities
Bronze: Raw data as-is → Silver: cleaned/validated → Gold: analytics-ready

## Conventions
- Python files: snake_case
- Tables: layer.table_name (eg. silver.cleaned_production)
- Partition by: date + well_id
- Never commit: .env, credentials/, *.parquet
```

**Kesan:** Claude Code terus faham context — tanpa kau perlu explain semula tiap sesi.

---

### File 2: `HOW_IT_WORKS.txt` — Tutorial Inline Setiap Layer

Letak dalam setiap layer folder bersama-sama script. Jawab soalan **what, when, why**
untuk setiap file dalam folder tu.

Contoh `silver/notebooks/HOW_IT_WORKS.txt`:

```
=== SILVER LAYER — APA, BILA, KENAPA ===

TUJUAN LAYER INI:
  Ambil data mentah dari Bronze, bersihkan, validate, sedia untuk Gold.

FILE: silver_clean_production.py
  WHAT:   Baca bronze.raw_production, buang duplicate, cast type, handle null
  WHEN:   Run setiap hari jam 5 AM (selepas Bronze siap jam 4 AM)
  WHY:    Data dari Glue masih ada null dan string yang perlu jadi float
  INPUT:  bronze.raw_production (Delta table di S3)
  OUTPUT: silver.cleaned_production (Delta table di S3)

FILE: silver_clean_sensors.py
  WHAT:   Resample sensor readings ke 1-minit interval, interpolate gaps
  WHEN:   Run jam 5:30 AM selepas silver_clean_production
  WHY:    Sensor data tidak consistent — ada gap, ada duplicate timestamp
  INPUT:  bronze.raw_sensors
  OUTPUT: silver.cleaned_sensors

FILE: silver_data_quality.py
  WHAT:   Run Great Expectations suite ke atas silver tables
  WHEN:   Run jam 6 AM, selepas semua Silver selesai
  WHY:    Kalau data tak pass DQ, jangan proceed ke Gold — block downstream
  INPUT:  silver.* tables
  OUTPUT: silver.dq_results + alerts kalau fail

CARA RUN MANUAL (untuk test):
  python silver_clean_production.py --date 2013-01-15 --well F-1

CARA DEBUG:
  Check logs: airflow/logs/silver_clean_production/
```

**Kesan:** Tak perlu ingat kenapa setiap script ditulis — semua ada dalam folder yang sama.

---

### File 3: `CREDENTIALS.txt` & `DASHBOARD_SETUP.txt` — Panduan Credential

**`CREDENTIALS.txt`** — untuk tools yang boleh configure dari terminal.

**`DASHBOARD_SETUP.txt`** — untuk tools yang **kena buat dari UI** (Databricks, NiFi, MWAA).

Contoh `silver/notebooks/DATABRICKS_SETUP.txt`:

```
=== DATABRICKS SETUP — BUAT DI DASHBOARD (bukan terminal) ===

KENAPA BUKAN TERMINAL:
  Databricks Community Edition — cluster management kena buat via UI.
  Token boleh generate dari UI, then simpan dalam .env.

LANGKAH-LANGKAH:

1. CREATE CLUSTER (Databricks UI)
   → Compute → Create Cluster
   → Runtime: 14.x ML
   → Node type: smallest available di Community Edition
   → Auto-terminate: 30 minit

2. GENERATE ACCESS TOKEN
   → User Settings → Access Tokens → Generate New Token
   → Simpan dalam .env:
     DATABRICKS_HOST=https://community.cloud.databricks.com
     DATABRICKS_TOKEN=dapi_xxxxxxxxxxxx

3. UPLOAD NOTEBOOK
   → Workspace → Import → pilih .py file dari folder ini
   → ATAU guna CLI: databricks workspace import silver_clean_production.py

4. CONNECT KE S3
   → Setup AWS credentials dalam Databricks Secrets:
     databricks secrets create-scope --scope aws
     databricks secrets put --scope aws --key access-key
   → Dalam notebook guna:
     spark.conf.set("fs.s3a.access.key", dbutils.secrets.get("aws","access-key"))

5. RUN NOTEBOOK
   → Attach ke cluster → Run All
   → Atau schedule via Databricks Jobs UI

TROUBLESHOOT:
  Cluster terminated?  → Restart dari Compute tab
  S3 access denied?   → Check IAM role atau secret scope
  Import fail?        → Test Python syntax dulu (run local)
```

**Kesan:** Tak akan stuck bila kena setup tool yang tak boleh buat dari terminal.

---

### File 4: `PROJECT_STATUS.md` — Resume Sesi Tanpa Explain Semula

Letak di root projek. Kemaskini setiap kali stop kerja.

```markdown
# Project Status — Kemaskini: 2026-04-30

## Phase Semasa: Phase 2 — Core Pipeline (Week 3-4)

## Siap ✅
- [x] AWS account setup
- [x] S3 bucket structure (bronze/silver/gold paths)
- [x] Glue Bronze job: bronze_production_daily.py

## Dalam Progress 🔄
- [ ] silver_clean_production.py — 70% siap, ada issue null handling line 45
- [ ] Great Expectations suite — belum start

## Next Step Bila Sambung
1. Fix null issue dalam silver_clean_production.py (check silver/notebooks/HOW_IT_WORKS.txt)
2. Test run dengan data 2013-01-01 to 2013-01-31
3. Lepas tu baru buat silver_clean_sensors.py

## Known Issues / Blockers
- Databricks Community Edition cluster auto-terminate tiap 2 jam
  → Solusi: save checkpoint, restart cluster, load dari checkpoint

## Decisions Made
- Guna Prophet untuk forecasting (bukan ARIMA) — lebih senang handle seasonality
- Focus 3 wells sahaja: F-1, F-11, F-12 (free-tier S3 limit)
```

**Kesan:** Esok sambung kerja — buka `PROJECT_STATUS.md`, terus tahu nak buat apa.

---

## Masalah Yang Diselesaikan Dengan Struktur Ini

| Masalah Sekarang | Penyelesaian |
|---|---|
| Start sesi baru, kena explain semula | `CLAUDE.md` + `PROJECT_STATUS.md` — Claude Code baca sendiri |
| Stuck bila setup Databricks/NiFi/MWAA | `DASHBOARD_SETUP.txt` dalam setiap layer folder |
| Tak ingat kenapa script ditulis macam tu | `HOW_IT_WORKS.txt` inline bersama kod |
| Nak handover ke AI lain atau orang lain | Semua self-explanatory dalam folder |
| Pipeline besar, tak tahu mana nak mula | `PROJECT_STATUS.md` ada next step yang jelas |
| Credential tersebar merata | Setiap layer ada `CREDENTIALS.txt` sendiri |
| Dokumentasi jauh dari kod | Docs dalam `docs/`, tutorial inline dalam layer folder |

---

## Cara Start Projek Baru

Bila ready nak build, guna prompt ni dengan Claude Code:

```
"Baca docs/PRD.md, then scaffold struktur folder volve-pipeline
dengan CLAUDE.md, PROJECT_STATUS.md, dan setiap layer folder
lengkap dengan HOW_IT_WORKS.txt dan DASHBOARD_SETUP.txt.
Start dengan Phase 1 dari PRD."
```

Claude Code akan generate semua scaffold sekaligus — kau tinggal fill in kod.

Bila sambung sesi esok atau lusa:

```
"Baca CLAUDE.md dan PROJECT_STATUS.md dulu, then sambung dari mana kita stop."
```

---

## Urutan Buat Dokumentasi

Jangan buat semua sekaligus. Ikut urutan ni — setiap dokumen inform dokumen seterusnya:

```
1. BRD            → faham apa business nak dulu         (30 minit)
2. DRD            → explore dataset, faham source        (1-2 jam)
3. SAD            → decide tool stack + architecture     (1 jam)
4. Pipeline SPEC  → detail transform logic setiap layer  (2-3 jam)
5. CODE           → implement (majority of time)
6. DQD            → tulis validation rules lepas tau pattern data (1 jam)
7. OPS Runbook    → tulis lepas pipeline dah running     (1-2 jam)
```

Urutan ini penting — jangan skip terus ke CODE tanpa ada BRD dan DRD.
Kalau tak ada BRD, kau akan implement benda yang business tak nak.
Kalau tak ada DRD, kau akan buat assumption salah pasal schema dan frequency.

---

*Guideline ini applicable untuk mana-mana data pipeline project — bukan hanya Oil & Gas.*
*Last updated: 2026-04-30*
