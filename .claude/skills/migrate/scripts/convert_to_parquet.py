import logging
from pathlib import Path

import pandas as pd

# WHAT: Source & destination base dirs
# WHY: Centralized paths — easy to update if folder structure changes
SOURCE_BASE = Path("/workspaces/claude-ai-test/.claude/skills/fetchAPI/data")
DEST_BASE = Path("/workspaces/claude-ai-test/.claude/skills/migrate/data")
LOG_BASE = Path("/workspaces/claude-ai-test/.claude/skills/migrate/logs")


def setup_logger(timestamp: str) -> logging.Logger:
    log_dir = LOG_BASE / timestamp
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "convert_to_parquet.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(),
        ],
    )
    return logging.getLogger(__name__)


logger = logging.getLogger(__name__)


def get_latest_folder(base: Path) -> Path:
    folders = sorted([f for f in base.iterdir() if f.is_dir()])
    if not folders:
        raise FileNotFoundError(f"No folders found in {base}")
    return folders[-1]


def convert_csv_to_parquet(source_folder: Path, dest_folder: Path) -> tuple[list[dict], list[str]]:
    dest_folder.mkdir(parents=True, exist_ok=True)
    csv_files = sorted(source_folder.glob("*.csv"))

    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {source_folder}")

    logger.info(f"Found {len(csv_files)} CSV file(s) to convert")

    results = []
    failed = []
    for csv_path in csv_files:
        try:
            df = pd.read_csv(csv_path)
            parquet_path = dest_folder / csv_path.with_suffix(".parquet").name
            df.to_parquet(parquet_path, index=False, engine="pyarrow")
            results.append({"file": csv_path.name, "rows": len(df), "dest": parquet_path})
            logger.info(f"  Converted: {csv_path.name} → {parquet_path.name} ({len(df):,} rows)")
        except Exception as exc:
            failed.append(csv_path.name)
            logger.warning(f"  FAILED: {csv_path.name} — {exc}")

    return results, failed


def main() -> None:
    latest_folder = get_latest_folder(SOURCE_BASE)
    dest_folder = DEST_BASE / latest_folder.name

    global logger
    logger = setup_logger(latest_folder.name)

    logger.info("=" * 60)
    logger.info("convert_to_parquet — started")
    logger.info(f"Latest folder : {latest_folder.name}")
    logger.info(f"Source        → {latest_folder}")
    logger.info(f"Output        → {dest_folder}")
    logger.info(f"Log           → {LOG_BASE / latest_folder.name / 'convert_to_parquet.log'}")
    logger.info("=" * 60)

    results, failed = convert_csv_to_parquet(latest_folder, dest_folder)

    total_rows = sum(r["rows"] for r in results)
    logger.info("=" * 60)
    logger.info(f"SUMMARY — {len(results)} converted | {len(failed)} failed | {total_rows:,} total rows")
    logger.info(f"Output  → {dest_folder}")
    for r in results:
        logger.info(f"  [OK]  {r['file']:<25} {r['rows']:>6,} rows")
    for name in failed:
        logger.warning(f"  [ERR] {name}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
