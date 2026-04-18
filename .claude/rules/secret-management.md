---
paths: ["utils/connectors/**", "utils/secrets/**", ".env*"]
---

# Secret Management

Applies bila edit connectors, secrets utils, atau environment config.

---

## Three-Layer Strategy

```
Local Dev   → Azure CLI / AWS CLI login (sekali setup, auto-refresh)
CI/CD       → GitHub Secrets (inject as env vars masa pipeline run)
Production  → Azure Key Vault / AWS Secrets Manager (runtime fetch)
```

Zero hardcoded secrets di mana-mana layer.

---

## Layer 1 — Local Dev Setup

### Azure CLI

```bash
# Install (sekali je)
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

# Login — browser popup, masuk credentials
az login

# Set subscription
az account set --subscription "<subscription-id>"

# Verify
az account show

# Lepas ni semua Azure SDK (azure-storage-blob, azure-keyvault)
# auto-pick up credentials — tak perlu hardcode apa-apa
```

### AWS CLI

```bash
# Install (sekali je)
pip install awscli

# Configure — masuk access key sekali
aws configure
# AWS Access Key ID: <key>
# AWS Secret Access Key: <secret>
# Default region: ap-southeast-1
# Default output format: json

# Verify
aws sts get-caller-identity

# Lepas ni semua AWS SDK (boto3)
# auto-pick up dari ~/.aws/credentials
```

### Verify Credentials Dalam Code

```python
# utils/secrets/env_loader.py
# WHAT: Validate semua required env vars ada masa startup
# WHY: Fail fast — lebih baik crash awal dari crash tengah pipeline

import os
import logging

logger = logging.getLogger(__name__)

REQUIRED_ENV_VARS = [
    "SNOWFLAKE_ACCOUNT",
    "SNOWFLAKE_USER",
    "SNOWFLAKE_PASSWORD",
]

def validate_env() -> None:
    """Validate semua required environment variables ada."""
    missing = [var for var in REQUIRED_ENV_VARS if not os.getenv(var)]
    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}\n"
            f"Check .env.example untuk reference."
        )
    logger.info("Environment validation passed")
```

---

## Layer 2 — CI/CD (GitHub Secrets)

Secrets inject automatically masa GitHub Actions run — refer `cicd.md`.

```yaml
# Dalam workflow file — secrets inject sebagai env vars
env:
  SNOWFLAKE_PASSWORD: ${{ secrets.SNOWFLAKE_PASSWORD }}
  AZURE_CLIENT_SECRET: ${{ secrets.AZURE_CLIENT_SECRET }}
```

---

## Layer 3 — Production

### Azure Key Vault

```python
# utils/secrets/azure_keyvault.py
# WHAT: Fetch secrets dari Azure Key Vault masa runtime
# WHY: Zero secrets dalam code atau environment files di prod
# WHEN: Dipanggil sekali masa app startup

from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential
import os

# WHAT: DefaultAzureCredential auto-detect auth method
# WHY: Sama code works untuk local (CLI login) dan prod (Managed Identity)
# NOTE: Urutan detection: Env vars → CLI login → Managed Identity → VS Code
def get_secret(secret_name: str) -> str:
    """
    Fetch secret dari Azure Key Vault.

    Args:
        secret_name: Nama secret dalam Key Vault

    Returns:
        Secret value sebagai string
    """
    vault_url = os.getenv("KEY_VAULT_URL")
    credential = DefaultAzureCredential()
    client = SecretClient(vault_url=vault_url, credential=credential)

    secret = client.get_secret(secret_name)
    return secret.value
```

### AWS Secrets Manager

```python
# utils/secrets/aws_secrets.py
# WHAT: Fetch secrets dari AWS Secrets Manager masa runtime
# WHY: Prod credentials tak disimpan dalam environment files

import boto3
import json
import os

def get_secret(secret_name: str, region: str = None) -> dict:
    """
    Fetch secret dari AWS Secrets Manager.

    Args:
        secret_name: Nama secret dalam Secrets Manager
        region: AWS region (default dari AWS_DEFAULT_REGION)

    Returns:
        Dict dengan secret key-value pairs
    """
    region = region or os.getenv("AWS_DEFAULT_REGION", "ap-southeast-1")

    # WHAT: boto3 auto-pick up credentials dari CLI config atau IAM role
    # WHY: Tak perlu pass credentials explicitly
    client = boto3.client("secretsmanager", region_name=region)

    response = client.get_secret_value(SecretId=secret_name)
    return json.loads(response["SecretString"])
```

---

## Connector Pattern — Inject Secrets

```python
# utils/connectors/snowflake.py
# WHAT: Snowflake connector yang fetch credentials dari appropriate source
# WHY: Pipeline code tak perlu tahu dari mana credentials datang

import os
from utils.secrets.env_loader import validate_env

class SnowflakeConnector:

    @staticmethod
    def get_connection():
        # WHAT: Validate env vars ada dulu
        validate_env()

        return snowflake.connector.connect(
            account=os.getenv("SNOWFLAKE_ACCOUNT"),
            user=os.getenv("SNOWFLAKE_USER"),
            password=os.getenv("SNOWFLAKE_PASSWORD"),
            role=os.getenv("SNOWFLAKE_ROLE"),
            warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"),
        )
```

---

## Rules

- ❌ Zero hardcoded secrets dalam code, config, atau YAML files
- ❌ Jangan log secret values — `logger.info(f"Password: {password}")` adalah violation
- ✅ Local dev → CLI login (`az login` / `aws configure`)
- ✅ CI/CD → GitHub Secrets
- ✅ Production → Key Vault / Secrets Manager
- ✅ `validate_env()` dipanggil masa startup — fail fast

---

## Lessons Learned

- `DefaultAzureCredential` adalah best practice — sama code untuk local dan prod
- `boto3` auto-pick up `~/.aws/credentials` — tak perlu pass key explicitly dalam code
- Jangan letak secrets dalam `docker-compose.yml` — guna `.env` file yang gitignored
