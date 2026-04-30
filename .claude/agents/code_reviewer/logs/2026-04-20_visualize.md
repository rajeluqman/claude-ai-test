# Code Review: visualize.py

**Date:** 2026-04-20  
**File:** `/workspaces/claude-ai-test/.claude/skills/visualize/scripts/visualize.py`  
**Reviewer:** Claude Code — Code Quality Agent  
**Focus:** ETL/Data Pipeline standards per CLAUDE.md and project conventions

---

## Executive Summary

**Overall Quality:** 7/10 — Good functional implementation with solid logging and error handling, but significant architectural and portability issues prevent production readiness.

**Critical Issues:** 4 (hardcoded paths, configuration management)  
**Major Issues:** 3 (missing docstrings, type hints, logger re-assignment)  
**Minor Issues:** 6 (naming, magic numbers, DRY violations)

---

## Critical Issues

### 1. Hardcoded Absolute Paths — Lines 12-14

**Severity:** HIGH — Breaks portability and violates CLAUDE.md conventions  
**Issue:** All paths are hardcoded as absolute paths with `/workspaces/claude-ai-test/` prefix.

```python
# Line 12-14: ANTI-PATTERN
SOURCE_BASE = Path("/workspaces/claude-ai-test/.claude/skills/migrate/data")
VIZ_BASE    = Path("/workspaces/claude-ai-test/.claude/skills/visualize/visualizations")
LOG_BASE    = Path("/workspaces/claude-ai-test/.claude/skills/visualize/logs")
```

**Violation:** CLAUDE.md § "Never Do" — "Do not hardcode secrets, paths, or schema names"

**Impact:**
- Script fails if project is cloned to different location
- Not portable across CI/CD, Docker, or different environments
- Makes testing and deployment brittle

**Solution:**
```python
from pathlib import Path
import os

# Option A: Use environment variables
SOURCE_BASE = Path(os.getenv("MIGRATE_DATA_PATH", ".claude/skills/migrate/data"))
VIZ_BASE    = Path(os.getenv("VIZ_OUTPUT_PATH", ".claude/skills/visualize/visualizations"))
LOG_BASE    = Path(os.getenv("VIZ_LOG_PATH", ".claude/skills/visualize/logs"))

# Option B: Relative to script location
SCRIPT_DIR = Path(__file__).parent.parent
SOURCE_BASE = SCRIPT_DIR / "../migrate/data"
VIZ_BASE    = SCRIPT_DIR / "../visualizations"
LOG_BASE    = SCRIPT_DIR / "../logs"

# Option C: Combination (environment overrides defaults)
def get_config_path(env_var: str, default: str) -> Path:
    return Path(os.getenv(env_var, default))

SOURCE_BASE = get_config_path("MIGRATE_DATA_PATH", ".claude/skills/migrate/data")
```

**Recommendation:** Use Option A (environment variables) for production, Option B (relative paths) for development.

---

### 2. Missing Function Docstrings — Lines 21, 36, 43, 48, 61, 71, 79, 85, 111-188

**Severity:** HIGH — Violates CLAUDE.md coding standards checklist  
**Issue:** Core pipeline functions lack docstrings with Args, Returns, Raises sections.

```python
# Line 21: MISSING DOCSTRING
def setup_logger(timestamp: str) -> logging.Logger:
    # No docstring — what does this do? Why needed? When called?

# Line 36: MISSING DOCSTRING
def get_latest_folder(base: Path) -> Path:
    # No docstring

# Line 43: MISSING DOCSTRING
def load_parquet_files(folder: Path) -> dict[str, pd.DataFrame]:
    # No docstring
```

**Violation:** CLAUDE.md § Conventions — "Docstring present — Args, Returns, Raises"

**Solution:**
```python
def setup_logger(timestamp: str) -> logging.Logger:
    """
    Configure logging with file and console handlers.
    
    Args:
        timestamp: Directory name for log storage (typically source data timestamp)
    
    Returns:
        Configured logger instance for the module
    
    Raises:
        OSError: If log directory cannot be created
    """
    ...

def get_latest_folder(base: Path) -> Path:
    """
    Find the most recent timestamped folder in a directory.
    
    Args:
        base: Directory to search
    
    Returns:
        Path to the latest folder (alphabetically sorted)
    
    Raises:
        FileNotFoundError: If no folders exist in base directory
    """
    ...
```

**Recommendation:** Add docstrings following Google/NumPy style before next commit.

---

### 3. Logger Global State Mutation — Line 195

**Severity:** HIGH — Anti-pattern for testing and concurrency  
**Issue:** Function reassigns module-level `logger` variable, violating immutability.

```python
# Line 18: Logger initialized
logger = logging.getLogger(__name__)

# Line 195: GLOBAL STATE MUTATION
def main() -> None:
    ...
    global logger
    logger = setup_logger(latest_folder.name)  # Reassigns module-level logger
```

**Impact:**
- Makes unit testing difficult (logger state persists between tests)
- Breaks concurrent execution if script runs in async context
- Hides the true logger initialization point
- Violates single responsibility principle

**Solution:**

Option A: Return logger from setup and pass through functions:
```python
def main() -> None:
    latest_folder = get_latest_folder(SOURCE_BASE)
    run_timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    
    # Setup logger WITHOUT mutation
    app_logger = setup_logger(latest_folder.name)
    
    # Pass logger to functions
    dfs = load_parquet_files(latest_folder)
    app_logger.info(f"Loaded {len(dfs)} parquet files")
```

Option B: Create logger instance per execution (dependency injection):
```python
class VisualizationPipeline:
    def __init__(self, logger: logging.Logger):
        self.logger = logger
    
    def run(self) -> None:
        self.logger.info("Started")
        ...
```

**Recommendation:** Use Option A (thread-safe, testable, simpler).

---

### 4. Missing Type Hints on Multiple Functions — Lines 111-188

**Severity:** MEDIUM-HIGH — Violates CLAUDE.md "Type hints on all functions"  
**Issue:** All chart generation functions lack return type hints.

```python
# Lines 111-188: MISSING RETURN TYPE
def _chart_sales_trend(sales: pd.DataFrame) -> plt.Figure:  # ✓ Good
    ...

def _chart_sales_by_store(sales: pd.DataFrame) -> plt.Figure:  # ✓ Good
    ...

# BUT several functions at module level lack hints
def build_charts(sales: pd.DataFrame, returns: pd.DataFrame, out_dir: Path) -> list[str]:  # ✓ Good
    ...
```

Actually, inspection shows return types ARE present. However:

**Issue:** `build_charts` function uses bare `Exception` catch (line 104), which is too broad.

**Solution:** Specify exception types:
```python
# Line 104: TOO BROAD
except Exception as exc:  # Catches everything including SystemExit

# Better:
except (ValueError, FileNotFoundError, KeyError) as exc:
    logger.warning(f"FAILED chart: {name} — {exc}")
    failed.append(name)
except MemoryError:
    logger.critical(f"Out of memory building {name}")
    raise
```

---

## Major Issues

### 5. Logger Setup Called with Source Timestamp, Not Run Timestamp — Line 196

**Severity:** MEDIUM — Confusing log organization  
**Issue:** Logger setup uses `latest_folder.name` (source timestamp) instead of run timestamp.

```python
# Lines 193-196
run_timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

global logger
logger = setup_logger(latest_folder.name)  # Uses source timestamp, not run timestamp!
```

**Impact:**
- Log files grouped by source data timestamp, not run time
- Multiple runs on same source data overwrite logs
- Makes audit trail less clear

**Expected behavior** (from code comment at line 198-199):
```python
# WHAT: Nest run timestamp under source timestamp
# WHY: Distinguish multiple runs on the same source data
```

**Solution:**
```python
def main() -> None:
    latest_folder = get_latest_folder(SOURCE_BASE)
    run_timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    
    # Setup logger WITH run timestamp, not source timestamp
    app_logger = setup_logger(f"{latest_folder.name}/{run_timestamp}")
```

This aligns with comment intent (line 198-199).

---

### 6. Missing Validation of Column Existence — Lines 49-50, 62-68, 72-76

**Severity:** MEDIUM — Data quality risk  
**Issue:** Code assumes columns exist without validation.

```python
# Line 49-50: Assumes 'net_amount' exists
def compute_kpis(sales_df: pd.DataFrame, returns_df: pd.DataFrame) -> dict[str, float]:
    total_sales   = sales_df["net_amount"].sum()
    total_returns = returns_df["refund_amount"].sum()
    # If columns missing → KeyError, no clear message
```

**Impact:**
- If upstream pipeline changes schema, error is cryptic
- Should fail fast with helpful message

**Solution:**
```python
def compute_kpis(sales_df: pd.DataFrame, returns_df: pd.DataFrame) -> dict[str, float]:
    """Compute KPIs from sales and returns data."""
    required_cols_sales = ["net_amount", "store_sk", "product_sk", "customer_sk"]
    required_cols_returns = ["refund_amount"]
    
    missing_sales = set(required_cols_sales) - set(sales_df.columns)
    missing_returns = set(required_cols_returns) - set(returns_df.columns)
    
    if missing_sales or missing_returns:
        raise ValueError(
            f"Missing columns in sales: {missing_sales}, returns: {missing_returns}"
        )
    
    total_sales = sales_df["net_amount"].sum()
    ...
```

---

### 7. No Explicit Dependency Check — Line 210

**Severity:** MEDIUM — Violates pipeline conventions  
**Issue:** Code assumes parquet files exist without checking.

```python
# Line 210: No validation
dfs = load_parquet_files(latest_folder)
logger.info(f"Loaded {len(dfs)} parquet files")
# What if parquet files are missing? What if only 3/6 load?
```

**Impact:**
- Silent failure if upstream pipeline (migrate skill) didn't run
- Should explicitly validate all required files loaded

**Solution:**
```python
def load_parquet_files(folder: Path) -> dict[str, pd.DataFrame]:
    """Load parquet files from data folder."""
    names = ["fact_sales", "fact_returns", "dim_date", "dim_store", "dim_product", "dim_customer"]
    dfs = {}
    missing = []
    
    for name in names:
        filepath = folder / f"{name}.parquet"
        if not filepath.exists():
            missing.append(name)
        else:
            dfs[name] = pd.read_parquet(filepath)
    
    if missing:
        raise FileNotFoundError(
            f"Missing parquet files: {missing}. "
            f"Ensure migrate skill completed successfully."
        )
    
    return dfs
```

---

## Minor Issues

### 8. Magic Numbers in Chart Sizing — Lines 113, 123, 133, 143, 153, 163, 173, 183

**Severity:** LOW — Code quality  
**Issue:** Chart dimensions hardcoded (figsize values).

```python
# Line 113: Magic number
fig, ax = plt.subplots(figsize=(12, 4))

# Line 143: Different magic number
fig, ax = plt.subplots(figsize=(8, 6))
```

**Solution:**
```python
# At module level
CHART_SIZE_WIDE = (12, 4)
CHART_SIZE_TALL = (8, 6)
CHART_SIZE_DEFAULT = (8, 5)

def _chart_sales_trend(sales: pd.DataFrame) -> plt.Figure:
    fig, ax = plt.subplots(figsize=CHART_SIZE_WIDE)
```

---

### 9. DRY Violation in Chart Functions — Lines 111-188

**Severity:** MEDIUM — Code duplication  
**Issue:** Chart functions repeat similar merge logic for dimensions.

```python
# Lines 62-68: build_sales_detail
df = sales_df.merge(dfs["dim_date"][["date_sk", "date"]], on="date_sk", how="left")
df = df.merge(dfs["dim_store"][["store_sk", "store_name"]], on="store_sk", how="left")
df = df.merge(dfs["dim_product"][["product_sk", "product_name"]], on="product_sk", how="left")
df = df.merge(dfs["dim_customer"][["customer_sk", "first_name", "last_name"]], on="customer_sk", how="left")

# Lines 72-76: build_returns_detail (REPEATED with slight variation)
df = returns_df.merge(dfs["dim_date"][["date_sk", "date"]], on="date_sk", how="left")
df = df.merge(dfs["dim_store"][["store_sk", "store_name"]], on="store_sk", how="left")
df = df.merge(dfs["dim_product"][["product_sk", "product_name"]], on="product_sk", how="left")
```

**Solution:**
```python
def _merge_dimensions(df: pd.DataFrame, dfs: dict[str, pd.DataFrame], 
                     include_customer: bool = False) -> pd.DataFrame:
    """Merge dimension tables into fact data."""
    df = df.merge(dfs["dim_date"][["date_sk", "date"]], on="date_sk", how="left")
    df = df.merge(dfs["dim_store"][["store_sk", "store_name"]], on="store_sk", how="left")
    df = df.merge(dfs["dim_product"][["product_sk", "product_name"]], on="product_sk", how="left")
    
    if include_customer:
        df = df.merge(dfs["dim_customer"][["customer_sk", "first_name", "last_name"]], 
                     on="customer_sk", how="left")
        df["customer_name"] = df["first_name"] + " " + df["last_name"]
        df = df.drop(columns=["first_name", "last_name"])
    
    df["date"] = pd.to_datetime(df["date"])
    return df

def build_sales_detail(sales_df: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    return _merge_dimensions(sales_df, dfs, include_customer=True)

def build_returns_detail(returns_df: pd.DataFrame, dfs: dict[str, pd.DataFrame]) -> pd.DataFrame:
    return _merge_dimensions(returns_df, dfs, include_customer=False)
```

---

### 10. Non-Standard Logging Header Format — Lines 202-208

**Severity:** LOW — Minor style issue  
**Issue:** Uses multiple lines of separator logging instead of structured format.

```python
# Lines 202-208: Decorative but unstructured
logger.info("=" * 60)
logger.info("visualize — started")
logger.info(f"Source    → {latest_folder}")
```

**Better approach:**
```python
logger.info(
    "Pipeline started",
    extra={
        "source": latest_folder,
        "run_id": run_timestamp,
        "output": out_dir,
    }
)
# Or use structured logging if available:
logger.info("visualize pipeline started", extra={
    "event": "pipeline_start",
    "source_path": str(latest_folder),
    "run_timestamp": run_timestamp,
})
```

---

### 11. Incomplete Rename in build_sales_detail — Line 66

**Severity:** LOW — Technical debt  
**Issue:** Concatenates first/last name without null handling.

```python
# Line 66: Potential concatenation with None
df["customer_name"] = df["first_name"] + " " + df["last_name"]
# If either is NULL, result is NULL instead of concatenating non-null parts
```

**Solution:**
```python
df["customer_name"] = (df["first_name"].fillna("") + " " + 
                       df["last_name"].fillna("")).str.strip()
```

---

### 12. Inconsistent Chart Colors — Lines 154, 164, 174, 184

**Severity:** LOW — UX consistency  
**Issue:** Chart colors hardcoded without theme consistency.

```python
# Line 154: "tomato"
sns.lineplot(..., color="tomato")

# Line 184: "steelblue"
sns.barplot(..., color="steelblue")

# No consistent color palette
```

**Solution:**
```python
# Define palette
PALETTE = {
    "sales": "muted",      # From theme
    "returns": "tomato",
    "reason": "steelblue",
}

def _chart_returns_trend(returns: pd.DataFrame) -> plt.Figure:
    ...
    sns.lineplot(..., color=PALETTE["returns"])
```

---

## Security Review

### Positive Findings
- No hardcoded credentials
- No raw file path concatenation with user input
- Uses `Path` (safe) instead of `os.path` (vulnerable to injection)
- No SQL queries or database calls

### Concerns
- Paths are absolute and hardcoded (portability, not security per se)
- No input validation on DataFrame columns (data quality risk)
- `except Exception` catches too broadly (could mask serious issues)

---

## Testing Recommendations

1. **Unit Tests Missing:**
   - `compute_kpis()` with edge cases (empty DataFrame, zero rows, NaN values)
   - `load_parquet_files()` with missing files
   - `build_sales_detail()` with NULL dimensions

2. **Integration Tests:**
   - Full pipeline with sample data
   - Verify chart files generated and not corrupt
   - Verify log entries match expected format

3. **Example test structure:**
```python
# tests/test_visualize.py
import pytest
from pathlib import Path
import pandas as pd
from visualize import compute_kpis, load_parquet_files, build_sales_detail

def test_compute_kpis_basic():
    sales = pd.DataFrame({
        "net_amount": [100, 200, 300],
        "store_sk": [1, 1, 2],
        "product_sk": [1, 2, 1],
        "customer_sk": [1, 2, 3],
    })
    returns = pd.DataFrame({"refund_amount": [50, 25]})
    
    kpis = compute_kpis(sales, returns)
    assert kpis["total_sales"] == 600.0
    assert kpis["total_returns"] == 75.0

def test_compute_kpis_empty():
    with pytest.raises(ValueError):
        compute_kpis(pd.DataFrame(), pd.DataFrame())

def test_load_parquet_files_missing():
    with pytest.raises(FileNotFoundError):
        load_parquet_files(Path("/nonexistent"))
```

---

## Summary Table

| Issue # | Category | Severity | Lines | Actionable? |
|---------|----------|----------|-------|------------|
| 1 | Hardcoded Paths | CRITICAL | 12-14 | Yes — use environment vars |
| 2 | Missing Docstrings | CRITICAL | Multiple | Yes — add per CLAUDE.md |
| 3 | Global Logger Mutation | CRITICAL | 195 | Yes — pass logger as parameter |
| 4 | Bare Exception Handling | MEDIUM | 104 | Yes — catch specific types |
| 5 | Log Timestamp Confusion | MEDIUM | 196 | Yes — use run_timestamp |
| 6 | No Column Validation | MEDIUM | 49-50 | Yes — validate before use |
| 7 | No Dependency Check | MEDIUM | 210 | Yes — verify all files loaded |
| 8 | Magic Chart Numbers | LOW | Multiple | Yes — use constants |
| 9 | Code Duplication | MEDIUM | 62-76 | Yes — extract helper function |
| 10 | Unstructured Logging | LOW | 202-208 | Optional — structural improvement |
| 11 | NULL String Concat | LOW | 66 | Yes — use fillna() |
| 12 | Color Inconsistency | LOW | Multiple | Yes — centralize palette |

---

## Recommended Next Steps

1. **Phase 1 (Blocking for production):**
   - Fix hardcoded paths (Issue #1)
   - Fix global logger mutation (Issue #3)
   - Add column validation (Issue #6)
   - Add dependency check (Issue #7)

2. **Phase 2 (Before merge to main):**
   - Add all missing docstrings (Issue #2)
   - Fix exception handling (Issue #4)
   - Add unit tests

3. **Phase 3 (Code quality improvements):**
   - Extract DRY functions (Issue #9)
   - Add magic number constants (Issue #8)
   - Improve string concatenation (Issue #11)

---

**Review Status:** Complete  
**Recommendation:** Request revisions before deploying to production. Current code is functional but has architectural concerns that will cause issues at scale or when moving between environments.
