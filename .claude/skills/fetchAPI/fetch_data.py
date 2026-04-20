import asyncio
import httpx
import logging
import os
from datetime import datetime
from pathlib import Path

URLS = [
    "https://raw.githubusercontent.com/anshlambagit/AnshLambaYoutube/refs/heads/main/DBT_Masterclass/dim_customer.csv",
    "https://raw.githubusercontent.com/anshlambagit/AnshLambaYoutube/refs/heads/main/DBT_Masterclass/dim_date.csv",
    "https://raw.githubusercontent.com/anshlambagit/AnshLambaYoutube/refs/heads/main/DBT_Masterclass/dim_store.csv",
    "https://raw.githubusercontent.com/anshlambagit/AnshLambaYoutube/refs/heads/main/DBT_Masterclass/dim_product.csv",
    "https://raw.githubusercontent.com/anshlambagit/AnshLambaYoutube/refs/heads/main/DBT_Masterclass/fact_sales.csv",
    "https://raw.githubusercontent.com/anshlambagit/AnshLambaYoutube/refs/heads/main/DBT_Masterclass/fact_returns.csv",
]

BASE_DIR = Path("/workspaces/claude-ai-test/.claude/skills/fetchAPI")
timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

data_dir = BASE_DIR / "data" / timestamp
log_dir = BASE_DIR / "logs" / timestamp

data_dir.mkdir(parents=True, exist_ok=True)
log_dir.mkdir(parents=True, exist_ok=True)

log_file = log_dir / "fetchAPI.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


async def fetch_url(client: httpx.AsyncClient, url: str) -> tuple[str, bool, str | None]:
    filename = url.split("/")[-1]
    logger.info(f"Fetching: {url}")
    try:
        response = await client.get(url, follow_redirects=True, timeout=30.0)
        response.raise_for_status()
        dest = data_dir / filename
        dest.write_text(response.text, encoding="utf-8")
        logger.info(f"SUCCESS — saved {filename} ({len(response.text)} bytes) → {dest}")
        return filename, True, None
    except httpx.TimeoutException as exc:
        logger.error(f"TIMEOUT — {filename}: {exc}")
        return filename, False, str(exc)
    except httpx.HTTPStatusError as exc:
        logger.error(f"HTTP {exc.response.status_code} — {filename}: {exc}")
        return filename, False, str(exc)
    except httpx.RequestError as exc:
        logger.error(f"REQUEST ERROR — {filename}: {exc}")
        return filename, False, str(exc)


async def main():
    logger.info("=" * 60)
    logger.info(f"fetchAPI run started at {timestamp}")
    logger.info(f"Data directory : {data_dir}")
    logger.info(f"Log directory  : {log_dir}")
    logger.info(f"Total URLs     : {len(URLS)}")
    logger.info("=" * 60)

    async with httpx.AsyncClient() as client:
        results = await asyncio.gather(*[fetch_url(client, url) for url in URLS])

    successes = [r for r in results if r[1]]
    failures = [r for r in results if not r[1]]

    logger.info("=" * 60)
    logger.info(f"SUMMARY — {len(successes)} succeeded, {len(failures)} failed")
    for name, ok, err in results:
        status = "OK " if ok else "ERR"
        detail = "" if ok else f" — {err}"
        logger.info(f"  [{status}] {name}{detail}")
    logger.info("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
