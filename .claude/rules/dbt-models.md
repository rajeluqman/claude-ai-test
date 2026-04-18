---
paths: ["dbt/models/**", "dbt/macros/**"]
---

# dbt Model Conventions

Applies bila edit sebarang file dalam `dbt/models/` atau `dbt/macros/`.

---

## Naming Rules

| Layer | Format | Contoh |
|---|---|---|
| Staging | `stg_<source>__<table>.sql` | `stg_shopify__orders.sql` |
| Dimensions | `dim_<entity>.sql` | `dim_customers.sql` |
| Facts | `fct_<event>.sql` | `fct_daily_revenue.sql` |
| Marts | `<domain>_<description>.sql` | `marketing_campaign_performance.sql` |

- Double underscore `__` antara source dan table dalam staging
- Lowercase semua, snake_case
- Jangan guna abbreviations yang tak jelas

---

## Materialization Rules

| Layer | Materialization | Kenapa |
|---|---|---|
| Staging | `view` | 1:1 source, no storage cost |
| Dimensions | `table` | Queried frequently, perlu performance |
| Facts | `incremental` | Data besar, append new records je |
| Marts | `table` | Consumer-facing, predictable performance |

```sql
-- staging — view
{{ config(materialized='view') }}

-- facts — incremental
{{ config(
    materialized='incremental',
    unique_key='order_id',
    on_schema_change='fail'
) }}
```

---

## Dependency Rules

```
Source → Staging → Warehouse (dims/facts) → Marts
```

- ❌ Jangan select terus dari source dalam warehouse atau marts
- ❌ Jangan skip layer — warehouse mesti dari staging
- ✅ Marts boleh join dims + facts

---

## SQL Style

```sql
-- WHAT: Staging model untuk Shopify orders
-- WHY: Standardize column names sebelum warehouse layer
-- WHEN: Run selepas Bronze ingest selesai

{{ config(materialized='view') }}

with source as (
    select * from {{ source('shopify', 'orders') }}
),

renamed as (
    select
        -- identifiers
        id                          as order_id,
        customer_id,

        -- timestamps
        created_at                  as order_created_at,
        updated_at                  as order_updated_at,

        -- amounts
        total_price                 as order_total_amount,
        currency

    from source
)

select * from renamed
```

- CTEs, bukan subqueries
- Explicit column naming — jangan `select *` dalam warehouse/marts
- Group columns by type: identifiers, timestamps, amounts, flags
- Lowercase semua SQL keywords

---

## dbt Tests (wajib ada)

```yaml
# schema.yml
models:
  - name: stg_shopify__orders
    columns:
      - name: order_id
        tests:
          - unique
          - not_null
      - name: customer_id
        tests:
          - not_null
          - relationships:
              to: ref('stg_shopify__customers')
              field: customer_id
```

Minimum tests untuk setiap model:
- `unique` + `not_null` pada primary key
- `not_null` pada mandatory foreign keys
- `relationships` untuk referential integrity

---

## Lessons Learned

- `on_schema_change='fail'` untuk incremental models — prevent silent schema drift
- Staging views jangan ada business logic — rename dan recast je
- Guna `{{ source() }}` dalam staging, `{{ ref() }}` dalam warehouse ke atas
