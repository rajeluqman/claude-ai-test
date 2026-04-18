---
paths: ["tests/**", "dbt/tests/**", "dbt/models/**/*.yml"]
---

# Testing Conventions

Applies bila edit sebarang file dalam `tests/` atau dbt schema YAML files.

---

## Testing Strategy

| Layer | Tool | Jenis Test |
|---|---|---|
| dbt Staging | dbt tests | unique, not_null, relationships, accepted_values |
| dbt Warehouse | dbt tests | referential integrity, business rules |
| Source data | dbt source freshness | Detect stale data |

- **Unit tests:** Skip buat masa ni
- **Great Expectations:** Defer — akan implement dalam session berasingan

---

## dbt Tests — Wajib untuk Setiap Model

### Minimum Tests per Model

```yaml
# dbt/models/staging/schema.yml
version: 2

models:
  - name: stg_shopify__orders
    description: "Staging model untuk Shopify orders"
    columns:
      - name: order_id
        description: "Primary key"
        tests:
          - unique               # wajib pada PK
          - not_null             # wajib pada PK

      - name: customer_id
        tests:
          - not_null
          - relationships:       # referential integrity
              to: ref('stg_shopify__customers')
              field: customer_id

      - name: status
        tests:
          - accepted_values:
              values: ['pending', 'completed', 'cancelled', 'refunded']

      - name: total_amount
        tests:
          - not_null
          - dbt_utils.expression_is_true:
              expression: ">= 0"  # amount tak boleh negative
```

### Source Freshness Test

```yaml
# dbt/models/staging/sources.yml
version: 2

sources:
  - name: shopify
    database: BRONZE
    schema: RAW
    freshness:
      warn_after: {count: 12, period: hour}
      error_after: {count: 24, period: hour}
    loaded_at_field: _bronze_ingested_at

    tables:
      - name: orders
      - name: customers
```

---

## Running Tests

```bash
cd dbt

dbt test                               # semua tests
dbt test --select stg_shopify__orders  # specific model
dbt test --select staging.*            # semua staging models
dbt source freshness                   # source freshness check
```

---

## Test Failure Protocol

| Severity | Action |
|---|---|
| `unique` / `not_null` fail | STOP — investigate sebelum proceed |
| `relationships` fail | STOP — referential integrity broken |
| `accepted_values` fail | WARNING — enum value baru dari source |
| Source freshness error | STOP — data stale > 24 jam |
| Source freshness warning | INVESTIGATE — data stale > 12 jam |

---

## Lessons Learned

- Run `dbt test` sebelum `dbt run` dalam CI/CD — fail fast
- Source freshness test wajib ada — detect stale data sebelum downstream affected
- `dbt_utils.expression_is_true` berguna untuk business rule validation
