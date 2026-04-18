---
paths: ["dbt/profiles.yml", ".env*", "docker/**"]
---

# Environment Strategy

Applies bila edit `dbt/profiles.yml`, `.env*`, atau Docker config.

---

## Three Environments

| Environment | Schema | Siapa Guna | Deploy Cara |
|---|---|---|---|
| `dev` | `dev_<nama>` e.g. `dev_mang` | Local development | Manual — kau je |
| `staging` | `staging` | Integration testing | Auto — merge ke `develop` |
| `prod` | `prod` | Live data | Manual approval — merge ke `main` |

---

## dbt profiles.yml

```yaml
# dbt/profiles.yml
default:
  target: dev
  outputs:

    dev:
      type: snowflake
      account: "{{ env_var('SNOWFLAKE_ACCOUNT') }}"
      user: "{{ env_var('SNOWFLAKE_USER') }}"
      password: "{{ env_var('SNOWFLAKE_PASSWORD') }}"
      role: TRANSFORMER_DEV
      database: ANALYTICS
      schema: "{{ env_var('DBT_TARGET_SCHEMA', 'dev_mang') }}"
      warehouse: COMPUTE_WH_DEV
      threads: 4

    staging:
      type: snowflake
      account: "{{ env_var('SNOWFLAKE_ACCOUNT') }}"
      user: "{{ env_var('SNOWFLAKE_USER') }}"
      password: "{{ env_var('SNOWFLAKE_PASSWORD') }}"
      role: TRANSFORMER_STAGING
      database: ANALYTICS
      schema: staging
      warehouse: COMPUTE_WH_DEV
      threads: 4

    prod:
      type: snowflake
      account: "{{ env_var('SNOWFLAKE_ACCOUNT') }}"
      user: "{{ env_var('SNOWFLAKE_USER') }}"
      password: "{{ env_var('SNOWFLAKE_PASSWORD') }}"
      role: TRANSFORMER_PROD
      database: ANALYTICS
      schema: prod
      warehouse: COMPUTE_WH_PROD
      threads: 8

    ci:
      type: snowflake
      account: "{{ env_var('SNOWFLAKE_ACCOUNT') }}"
      user: "{{ env_var('SNOWFLAKE_USER') }}"
      password: "{{ env_var('SNOWFLAKE_PASSWORD') }}"
      role: TRANSFORMER_CI
      database: ANALYTICS
      # WHAT: Isolated schema per CI run
      # WHY: Prevent parallel CI runs dari corrupt each other
      schema: "{{ env_var('DBT_TARGET_SCHEMA') }}"
      warehouse: COMPUTE_WH_DEV
      threads: 4
```

---

## .env Structure

```bash
# .env.example — commit this, jangan commit .env

# ── SNOWFLAKE ──────────────────────────────
SNOWFLAKE_ACCOUNT=xy12345.snowflake.com
SNOWFLAKE_USER=svc_transformer_dev
SNOWFLAKE_PASSWORD=
SNOWFLAKE_ROLE=TRANSFORMER_DEV
SNOWFLAKE_WAREHOUSE=COMPUTE_WH_DEV
SNOWFLAKE_DATABASE=ANALYTICS

# ── DBT ────────────────────────────────────
DBT_TARGET_SCHEMA=dev_mang        # tukar ikut nama kau

# ── AWS ────────────────────────────────────
AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_DEFAULT_REGION=ap-southeast-1
S3_BRONZE_BUCKET=project-bronze-dev
S3_SILVER_BUCKET=project-silver-dev

# ── AZURE ──────────────────────────────────
AZURE_TENANT_ID=
AZURE_CLIENT_ID=
AZURE_CLIENT_SECRET=
AZURE_SUBSCRIPTION_ID=
ADLS_STORAGE_ACCOUNT=projectadlsdev
ADLS_CONTAINER_BRONZE=bronze
ADLS_CONTAINER_SILVER=silver
KEY_VAULT_URL=https://project-kv-dev.vault.azure.net/

# ── AIRFLOW ────────────────────────────────
AIRFLOW__CORE__EXECUTOR=LocalExecutor
AIRFLOW__DATABASE__SQL_ALCHEMY_CONN=sqlite:////opt/airflow/airflow.db
```

---

## Environment-Specific Behaviour

| Config | Dev | Staging | Prod |
|---|---|---|---|
| Snowflake warehouse size | X-Small | Small | Medium |
| dbt threads | 4 | 4 | 8 |
| Airflow parallelism | Low | Medium | High |
| Logging level | DEBUG | INFO | INFO |
| S3/ADLS bucket | `-dev` suffix | `-staging` suffix | no suffix |

---

## Rules

- ❌ Jangan guna prod credentials untuk local dev
- ❌ Jangan share `.env` file — setiap developer ada `.env` sendiri
- ✅ `.env.example` mesti dikemaskini bila ada variable baru
- ✅ `DBT_TARGET_SCHEMA` wajib set ke nama kau — `dev_<nama>`
- ✅ Prod schema (`prod`) hanya boleh diubah through CI/CD

---

## Lessons Learned

- `dev_<nama>` schema isolation prevent dev kerja dari overwrite each other
- Jangan guna `COMPUTE_WH_PROD` untuk dev — mahal, buang credit
- `.env.example` outdated adalah punca utama onboarding issues
