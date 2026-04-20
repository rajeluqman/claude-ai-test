import logging
from pathlib import Path

import gspread
import pandas as pd

SOURCE_BASE      = Path("/workspaces/claude-ai-test/.claude/skills/migrate/data")
LOG_BASE         = Path("/workspaces/claude-ai-test/.claude/skills/visualize/logs")
CREDS_FILE       = Path("/workspaces/claude-ai-test/.claude/skills/visualize/credentials/client_secret.json")
SPREADSHEET_NAME = "visualize-pipeline"

logger = logging.getLogger(__name__)


def setup_logger(timestamp: str) -> logging.Logger:
    log_dir = LOG_BASE / timestamp
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "export_to_sheets.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(),
        ],
    )
    return logging.getLogger(__name__)


def get_latest_folder(base: Path) -> Path:
    folders = sorted([f for f in base.iterdir() if f.is_dir()])
    if not folders:
        raise FileNotFoundError(f"No folders found in {base}")
    return folders[-1]


def load_parquet_files(folder: Path) -> dict[str, pd.DataFrame]:
    files = ["fact_sales", "fact_returns", "dim_date", "dim_store", "dim_product", "dim_customer"]
    return {name: pd.read_parquet(folder / f"{name}.parquet") for name in files}


def compute_kpis(sales_df: pd.DataFrame, returns_df: pd.DataFrame) -> dict[str, float]:
    total_sales    = sales_df["net_amount"].sum()
    total_returns  = returns_df["refund_amount"].sum()
    return {
        "total_sales":             round(total_sales, 2),
        "total_returns":           round(total_returns, 2),
        "net_sales":               round(total_sales - total_returns, 2),
        "avg_sales_per_store":     round(total_sales / max(1, sales_df["store_sk"].nunique()), 2),
        "avg_sales_per_product":   round(total_sales / max(1, sales_df["product_sk"].nunique()), 2),
        "avg_sales_per_customer":  round(total_sales / max(1, sales_df["customer_sk"].nunique()), 2),
    }


def build_kpis_df(kpis: dict[str, float]) -> pd.DataFrame:
    return pd.DataFrame(list(kpis.items()), columns=["metric", "value"])


def build_kpis_wide_df(kpis: dict[str, float]) -> pd.DataFrame:
    return pd.DataFrame([kpis])


def build_sales_detail(sales_df: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> pd.DataFrame:
    df = sales_df.copy()
    df = df.merge(dims["dim_date"][["date_sk", "date", "month_name", "quarter", "year"]], on="date_sk", how="left")
    df = df.merge(dims["dim_store"][["store_sk", "store_name", "city", "region", "country"]], on="store_sk", how="left")
    df = df.merge(dims["dim_product"][["product_sk", "product_name", "department", "category"]], on="product_sk", how="left")
    df = df.merge(dims["dim_customer"][["customer_sk", "first_name", "last_name", "loyalty_tier"]], on="customer_sk", how="left")
    df["customer_name"] = df["first_name"] + " " + df["last_name"]
    return df.drop(columns=["first_name", "last_name"])


def build_returns_detail(returns_df: pd.DataFrame, dims: dict[str, pd.DataFrame]) -> pd.DataFrame:
    df = returns_df.copy()
    df = df.merge(dims["dim_date"][["date_sk", "date", "month_name", "quarter", "year"]], on="date_sk", how="left")
    df = df.merge(dims["dim_store"][["store_sk", "store_name", "city", "region", "country"]], on="store_sk", how="left")
    df = df.merge(dims["dim_product"][["product_sk", "product_name", "department", "category"]], on="product_sk", how="left")
    return df


def get_or_create_spreadsheet(gc: gspread.Client, name: str) -> gspread.Spreadsheet:
    try:
        return gc.open(name)
    except gspread.exceptions.SpreadsheetNotFound:
        logger.info(f"Spreadsheet '{name}' not found — creating new")
        return gc.create(name)


def write_tab(spreadsheet: gspread.Spreadsheet, tab_name: str, df: pd.DataFrame) -> None:
    try:
        ws = spreadsheet.worksheet(tab_name)
        ws.clear()
    except gspread.exceptions.WorksheetNotFound:
        ws = spreadsheet.add_worksheet(title=tab_name, rows=len(df) + 1, cols=len(df.columns))

    data = [df.columns.tolist()] + df.fillna("").astype(str).values.tolist()
    ws.update(data)
    logger.info(f"  Tab '{tab_name}' written — {len(df):,} rows x {len(df.columns)} cols")


def main() -> None:
    latest_folder = get_latest_folder(SOURCE_BASE)

    global logger
    logger = setup_logger(latest_folder.name)

    logger.info("=" * 60)
    logger.info("export_to_sheets — started")
    logger.info(f"Source        → {latest_folder}")
    logger.info(f"Spreadsheet   → {SPREADSHEET_NAME}")
    logger.info(f"Log           → {LOG_BASE / latest_folder.name / 'export_to_sheets.log'}")
    logger.info("=" * 60)

    dfs = load_parquet_files(latest_folder)
    logger.info(f"Loaded {len(dfs)} parquet files")

    kpis = compute_kpis(dfs["fact_sales"], dfs["fact_returns"])
    logger.info("KPIs computed:")
    for k, v in kpis.items():
        logger.info(f"  {k:<30} {v:>12,.2f}")

    kpis_df        = build_kpis_df(kpis)
    kpis_wide_df   = build_kpis_wide_df(kpis)
    sales_detail   = build_sales_detail(dfs["fact_sales"], dfs)
    returns_detail = build_returns_detail(dfs["fact_returns"], dfs)
    logger.info(f"sales_detail   — {len(sales_detail):,} rows")
    logger.info(f"returns_detail — {len(returns_detail):,} rows")

    logger.info("Authenticating with Google Sheets...")
    gc = gspread.oauth(credentials_filename=str(CREDS_FILE))

    spreadsheet = get_or_create_spreadsheet(gc, SPREADSHEET_NAME)
    logger.info(f"Spreadsheet URL: {spreadsheet.url}")

    write_tab(spreadsheet, "kpis", kpis_df)
    write_tab(spreadsheet, "kpis_wide", kpis_wide_df)
    write_tab(spreadsheet, "sales_detail", sales_detail)
    write_tab(spreadsheet, "returns_detail", returns_detail)

    logger.info("=" * 60)
    logger.info("SUMMARY — 4 tabs written to Google Sheets")
    logger.info(f"  [OK] kpis           — {len(kpis_df)} rows")
    logger.info(f"  [OK] kpis_wide      — 1 row x {len(kpis_wide_df.columns)} cols")
    logger.info(f"  [OK] sales_detail   — {len(sales_detail):,} rows")
    logger.info(f"  [OK] returns_detail — {len(returns_detail):,} rows")
    logger.info(f"Open → {spreadsheet.url}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
