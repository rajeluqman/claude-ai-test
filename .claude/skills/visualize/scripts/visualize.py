import logging
from datetime import datetime
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

matplotlib.use("Agg")  # non-interactive backend — no display required

SOURCE_BASE = Path("/workspaces/claude-ai-test/.claude/skills/migrate/data")
VIZ_BASE    = Path("/workspaces/claude-ai-test/.claude/skills/visualize/visualizations")
LOG_BASE    = Path("/workspaces/claude-ai-test/.claude/skills/visualize/logs")

sns.set_theme(style="whitegrid", palette="muted")

logger = logging.getLogger(__name__)


def setup_logger(timestamp: str) -> logging.Logger:
    log_dir = LOG_BASE / timestamp
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "visualize.log"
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
    names = ["fact_sales", "fact_returns", "dim_date", "dim_store", "dim_product", "dim_customer"]
    return {name: pd.read_parquet(folder / f"{name}.parquet") for name in names}


def compute_kpis(sales_df: pd.DataFrame, returns_df: pd.DataFrame) -> dict[str, float]:
    total_sales   = sales_df["net_amount"].sum()
    total_returns = returns_df["refund_amount"].sum()
    return {
        "total_sales":            round(total_sales, 2),
        "total_returns":          round(total_returns, 2),
        "net_sales":              round(total_sales - total_returns, 2),
        "avg_sales_per_store":    round(total_sales / sales_df["store_sk"].nunique(), 2),
        "avg_sales_per_product":  round(total_sales / sales_df["product_sk"].nunique(), 2),
        "avg_sales_per_customer": round(total_sales / sales_df["customer_sk"].nunique(), 2),
    }


def build_sales_detail(sales_df: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    df = sales_df.merge(dfs["dim_date"][["date_sk", "date"]], on="date_sk", how="left")
    df = df.merge(dfs["dim_store"][["store_sk", "store_name"]], on="store_sk", how="left")
    df = df.merge(dfs["dim_product"][["product_sk", "product_name"]], on="product_sk", how="left")
    df = df.merge(dfs["dim_customer"][["customer_sk", "first_name", "last_name"]], on="customer_sk", how="left")
    df["customer_name"] = df["first_name"] + " " + df["last_name"]
    df["date"] = pd.to_datetime(df["date"])
    return df


def build_returns_detail(returns_df: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    df = returns_df.merge(dfs["dim_date"][["date_sk", "date"]], on="date_sk", how="left")
    df = df.merge(dfs["dim_store"][["store_sk", "store_name"]], on="store_sk", how="left")
    df = df.merge(dfs["dim_product"][["product_sk", "product_name"]], on="product_sk", how="left")
    df["date"] = pd.to_datetime(df["date"])
    return df


def save_chart(fig: plt.Figure, path: Path, name: str) -> None:
    fig.savefig(path, bbox_inches="tight", dpi=150)
    plt.close(fig)
    logger.info(f"  Saved: {name}")


def build_charts(sales: pd.DataFrame, returns: pd.DataFrame, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    # --- Sales trend over time ---
    trend = sales.groupby("date")["net_amount"].sum().reset_index()
    fig, ax = plt.subplots(figsize=(12, 4))
    sns.lineplot(data=trend, x="date", y="net_amount", ax=ax)
    ax.set_title("Sales Trend Over Time")
    ax.set_xlabel("Date")
    ax.set_ylabel("Net Amount")
    save_chart(fig, out_dir / "sales_trend.png", "sales_trend.png")

    # --- Sales by store ---
    by_store = sales.groupby("store_name")["net_amount"].sum().sort_values()
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(x=by_store.values, y=by_store.index, ax=ax)
    ax.set_title("Sales by Store")
    ax.set_xlabel("Net Amount")
    ax.set_ylabel("Store")
    save_chart(fig, out_dir / "sales_by_store.png", "sales_by_store.png")

    # --- Sales by product ---
    by_product = sales.groupby("product_name")["net_amount"].sum().sort_values()
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(x=by_product.values, y=by_product.index, ax=ax)
    ax.set_title("Sales by Product")
    ax.set_xlabel("Net Amount")
    ax.set_ylabel("Product")
    save_chart(fig, out_dir / "sales_by_product.png", "sales_by_product.png")

    # --- Sales by customer (top 10) ---
    by_customer = sales.groupby("customer_name")["net_amount"].sum().nlargest(10).sort_values()
    fig, ax = plt.subplots(figsize=(8, 6))
    sns.barplot(x=by_customer.values, y=by_customer.index, ax=ax)
    ax.set_title("Sales by Customer (Top 10)")
    ax.set_xlabel("Net Amount")
    ax.set_ylabel("Customer")
    save_chart(fig, out_dir / "sales_by_customer.png", "sales_by_customer.png")

    # --- Returns trend over time ---
    ret_trend = returns.groupby("date")["refund_amount"].sum().reset_index()
    fig, ax = plt.subplots(figsize=(12, 4))
    sns.lineplot(data=ret_trend, x="date", y="refund_amount", ax=ax, color="tomato")
    ax.set_title("Returns Trend Over Time")
    ax.set_xlabel("Date")
    ax.set_ylabel("Refund Amount")
    save_chart(fig, out_dir / "returns_trend.png", "returns_trend.png")

    # --- Returns by store ---
    ret_store = returns.groupby("store_name")["refund_amount"].sum().sort_values()
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(x=ret_store.values, y=ret_store.index, ax=ax, color="tomato")
    ax.set_title("Returns by Store")
    ax.set_xlabel("Refund Amount")
    ax.set_ylabel("Store")
    save_chart(fig, out_dir / "returns_by_store.png", "returns_by_store.png")

    # --- Returns by product ---
    ret_product = returns.groupby("product_name")["refund_amount"].sum().sort_values()
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(x=ret_product.values, y=ret_product.index, ax=ax, color="tomato")
    ax.set_title("Returns by Product")
    ax.set_xlabel("Refund Amount")
    ax.set_ylabel("Product")
    save_chart(fig, out_dir / "returns_by_product.png", "returns_by_product.png")

    # --- Returns by return reason ---
    ret_reason = returns.groupby("return_reason")["refund_amount"].sum().sort_values()
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.barplot(x=ret_reason.values, y=ret_reason.index, ax=ax, color="steelblue")
    ax.set_title("Returns by Return Reason")
    ax.set_xlabel("Refund Amount")
    ax.set_ylabel("Return Reason")
    save_chart(fig, out_dir / "returns_by_return_reason.png", "returns_by_return_reason.png")


def main() -> None:
    latest_folder = get_latest_folder(SOURCE_BASE)
    run_timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    global logger
    logger = setup_logger(latest_folder.name)

    # WHAT: Nest run timestamp under source timestamp
    # WHY: Distinguish multiple runs on the same source data
    out_dir = VIZ_BASE / latest_folder.name / run_timestamp

    logger.info("=" * 60)
    logger.info("visualize — started")
    logger.info(f"Source    → {latest_folder}")
    logger.info(f"Run       → {run_timestamp}")
    logger.info(f"Output    → {out_dir}")
    logger.info(f"Log       → {LOG_BASE / latest_folder.name / 'visualize.log'}")
    logger.info("=" * 60)

    dfs = load_parquet_files(latest_folder)
    logger.info(f"Loaded {len(dfs)} parquet files")

    kpis = compute_kpis(dfs["fact_sales"], dfs["fact_returns"])
    logger.info("KPIs computed:")
    for k, v in kpis.items():
        logger.info(f"  {k:<30} {v:>12,.2f}")

    sales_detail   = build_sales_detail(dfs["fact_sales"], dfs)
    returns_detail = build_returns_detail(dfs["fact_returns"], dfs)
    logger.info(f"sales_detail   — {len(sales_detail):,} rows")
    logger.info(f"returns_detail — {len(returns_detail):,} rows")

    logger.info("Building charts...")
    build_charts(sales_detail, returns_detail, out_dir)

    logger.info("=" * 60)
    logger.info("SUMMARY — 8 charts saved")
    logger.info(f"Output  → {out_dir}")
    for f in sorted(out_dir.glob("*.png")):
        logger.info(f"  [OK] {f.name}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
