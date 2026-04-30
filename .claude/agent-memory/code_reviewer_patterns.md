# Code Reviewer Memory & Patterns

**Last Updated:** 2026-04-20  
**Reviews Conducted:** 1

---

## Skills Reviewed

### 1. Migrate Skill (2026-04-20)
**File:** `convert_to_parquet.py`  
**Quality:** 8.5/10  
**Status:** APPROVED  

**Key Findings:**
- Strong logging implementation (dual handlers, timestamp-based organization)
- Excellent per-file error isolation (doesn't stop batch on individual failures)
- Type hints present on all function signatures
- Missing comprehensive docstrings (Args/Returns/Raises)
- Global logger reassignment antipattern (fixable in ~15 min)
- basicConfig() side effects (common Python trap)

---

## Project-Wide Patterns

### Strengths Observed
1. **Logging Architecture**
   - Consistent use of `logging` module
   - Timestamp-based log organization
   - Separate INFO/WARNING levels appropriately
   - Dual handlers (file + console) standard

2. **Error Strategy**
   - Batch operations with per-item isolation
   - Collect failures, don't stop on first error
   - Summary reporting (succeeded vs failed)

3. **Code Organization**
   - Single responsibility per function
   - Pathlib for cross-platform paths
   - Centralized configuration (paths at module top)
   - Type hints on signatures

### Weakness Patterns
1. **Docstrings**
   - Missing on utility functions
   - Need: Args, Returns, Raises sections
   - **Template:**
     ```python
     def function(arg1: Type, arg2: Type) -> ReturnType:
         """One-line summary.
         
         Args:
             arg1: Description
             arg2: Description
         
         Returns:
             Description of return value
         
         Raises:
             ErrorType: When this condition occurs
         """
     ```

2. **Logger Initialization**
   - Antipattern: `logger = logging.getLogger(__name__)` at module level, then reassigned globally in main()
   - Better: Pass logger as parameter to functions
   - **Issue:** Makes functions untestable in isolation

3. **basicConfig() Usage**
   - Only works if called before any logger configured
   - Better approach: Manually set handlers on logger object
   - **Why:** More explicit, works with multiple invocations

4. **Path Hardcoding**
   - Currently: Paths hardcoded in module constants (acceptable)
   - Future: Consider env vars for cross-environment deployments

---

## Conventions Compliance Checklist

### High Compliance Areas
- ✅ snake_case naming conventions
- ✅ Type hints on function signatures
- ✅ No `print()` statements
- ✅ Error handling with try-except
- ✅ Clear logging hierarchy (INFO/WARNING)

### Needs Improvement
- ⚠️ Docstrings (missing Args/Returns/Raises)
- ⚠️ Global state mutations (logger reassignment)
- ⚠️ basicConfig() antipattern
- ⚠️ No unit tests in tests/ directory

---

## Recommendations for Future Reviews

1. **Always check:**
   - Docstrings on public functions
   - Logger initialization pattern
   - Exception handling completeness
   - Type hint coverage

2. **Common issues to watch:**
   - Global state mutation
   - logging.basicConfig() usage
   - Missing empty/edge case validation
   - hardcoded environment-specific values

3. **Quality gates:**
   - All functions must have docstrings
   - Type hints on all function signatures
   - At least one try-except block for external I/O

---

## Testing Strategy

### Current Coverage
- No unit tests found in migrate skill
- Functional testing via execution log (100% success)
- Real data validation (6 files, 7,533 rows)

### Recommended Minimal Test Suite
```python
# tests/test_migrate_convert.py
import pytest
from pathlib import Path
import pandas as pd

def test_convert_csv_to_parquet_success(tmp_path):
    """Test successful conversion of valid CSV."""
    
def test_convert_csv_to_parquet_empty_source(tmp_path):
    """Test error handling for empty source folder."""
    
def test_convert_csv_to_parquet_malformed_csv(tmp_path):
    """Test error handling for malformed CSV."""
    
def test_get_latest_folder(tmp_path):
    """Test folder detection by timestamp."""
```

---

## Architecture Observations

### Skill Pattern
- **Type:** ETL utility
- **Trigger:** Called by other skills or manual invocation
- **Input:** Timestamped folder from fetchAPI
- **Output:** Parquet files in mirrors structure
- **Logging:** Timestamp-based subdirectories
- **Error Model:** Collect and report, not fail-fast

### Data Flow
```
fetchAPI (CSV output)
    ↓
LATEST TIMESTAMPED FOLDER
    ↓
convert_csv_to_parquet()
    ├─ per-file try-except (isolated failures)
    └─ summary report (successes + failures)
    ↓
migrate/data/TIMESTAMP/
    ├─ *.parquet files
    └─ logs/TIMESTAMP/convert_to_parquet.log
```

### Integration Points
- Reads from: `.claude/skills/fetchAPI/data/`
- Writes to: `.claude/skills/migrate/data/`
- Logs to: `.claude/skills/migrate/logs/`
- Used by: visualize skill (downstream)

