---
paths: [".github/**", ".github/workflows/**"]
---

# CI/CD Conventions

Applies bila edit sebarang file dalam `.github/workflows/`.

---

## Strategy

```
PR dibuka       → lint check + dbt test (auto)
Merge → develop → deploy staging (auto)
Merge → main    → deploy prod (manual approval required)
```

Zero manual deployment. Semua through GitHub Actions.

---

## Workflow Structure

```
.github/
└── workflows/
    ├── pr-checks.yml        # Every PR — ruff lint + dbt test
    ├── deploy-staging.yml   # Merge ke develop
    └── deploy-prod.yml      # Merge ke main — manual approval
```

---

## PR Checks

```yaml
# .github/workflows/pr-checks.yml
name: PR Checks

on:
  pull_request:
    branches: [develop, main]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install -r requirements.txt
      - name: Ruff lint
        run: ruff check . && ruff format --check .

  dbt-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install dbt-snowflake
      - name: dbt test
        env:
          SNOWFLAKE_ACCOUNT: ${{ secrets.SNOWFLAKE_ACCOUNT }}
          SNOWFLAKE_USER: ${{ secrets.SNOWFLAKE_USER }}
          SNOWFLAKE_PASSWORD: ${{ secrets.SNOWFLAKE_PASSWORD }}
          # WHAT: Isolated schema per CI run — prevent conflicts
          DBT_TARGET_SCHEMA: ci_${{ github.run_id }}
        run: |
          cd dbt && dbt deps
          dbt test --target ci
          dbt source freshness
```

---

## Deploy Prod

```yaml
# .github/workflows/deploy-prod.yml
name: Deploy Production

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    # WHAT: Require manual approval sebelum deploy
    # WHY: Prod deploy tak boleh auto — human sign-off wajib
    environment: production

    steps:
      - uses: actions/checkout@v4
      - run: pip install dbt-snowflake
      - name: dbt build prod
        env:
          SNOWFLAKE_ACCOUNT: ${{ secrets.SNOWFLAKE_ACCOUNT }}
          SNOWFLAKE_PASSWORD: ${{ secrets.SNOWFLAKE_PASSWORD }}
          DBT_TARGET_SCHEMA: prod
        run: cd dbt && dbt deps && dbt build --target prod
```

---

## GitHub Secrets

`Repo → Settings → Secrets and variables → Actions`

| Secret | Untuk |
|---|---|
| `SNOWFLAKE_ACCOUNT` | dbt connection |
| `SNOWFLAKE_USER` | dbt connection |
| `SNOWFLAKE_PASSWORD` | dbt connection |
| `SNOWFLAKE_ROLE` | dbt connection |
| `AWS_ACCESS_KEY_ID` | AWS pipeline jobs |
| `AWS_SECRET_ACCESS_KEY` | AWS pipeline jobs |
| `AZURE_CLIENT_ID` | Azure pipeline jobs |
| `AZURE_CLIENT_SECRET` | Azure pipeline jobs |
| `AZURE_TENANT_ID` | Azure pipeline jobs |

---

## Rules

- ❌ Jangan hardcode credentials dalam workflow files
- ❌ Jangan merge tanpa PR — direct push ke `main` atau `develop` blocked
- ✅ `environment: production` wajib untuk prod deploy — enforce manual approval
- ✅ CI schema isolated per run — `ci_<run_id>`
- ✅ `dbt test` mesti pass sebelum `dbt build`

---

## Lessons Learned

- `environment: production` dalam GitHub settings enforce approval gate — wajib setup
- Isolated CI schema prevent parallel test runs dari corrupt data antara satu sama lain
