# Gold Standard Service Reference

This document defines the **Mandatory Architecture & Best Practices** for all Vulpix microservices. It unifies the statistical rigor of the `Balancing Service` with the engineering hardening of the `Column LLM Adder`.

---

## 1. Feature Checklist (The "Golden Standard")

Any service processed by the Orchestrator MUST meet these criteria.

| Category | Feature | Source | Criticality |
| :--- | :--- | :--- | :--- |
| **Architecture** | **GCS URL Support** | Core | 🔴 MANDATORY |
| **Architecture** | **Centralized Data Service Upload** | Core | 🔴 MANDATORY |
| **Safety** | **Sanitization Block** | Balancing | 🔴 MANDATORY |
| **Safety** | **Input Sanitization** | Column Adder | 🔴 MANDATORY |
| **Resilience** | **Network Retries** | Column Adder | 🟠 HIGH |
| **Resilience** | **Performance Caps** | Balancing | 🟠 HIGH |
| **Resilience** | **Collision Avoidance** | Column Adder | 🟠 HIGH |
| **Feedback** | **Trace Logging** | Balancing | 🔴 MANDATORY |
| **Feedback** | **LLM Summary** | Balancing | 🔴 MANDATORY |
| **Logic** | **Context Truncation** | Column Adder | 🟡 MEDIUM |
| **Logic** | **Regex Extraction** | Column Adder | 🟡 MEDIUM |

---

## 2. Detailed Specifications

### A. Architectural Standards
1.  **GCS URLs Only:** Services must accept `dataset_url` (Signed URL) and return a new `dataset_url`. Do not pass raw CSV data in JSON payloads.
2.  **Centralized Storage:** All artifacts must be uploaded via the `Data Service`.
    *   *Endpoint:* `http://data-service:8000/upload`
    *   *Payload:* `{user_id, data (csv_string), filename}`

### B. Safety & Hardening
1.  **Sanitization Block:**
    *   **Memory Guard:** Check `len(df) > 1M`. If true, log warning or force safety mode.
    *   **Garbage Collection:** Drop columns that are 100% empty (`dropna(axis=1, how='all')`).
    *   **Validation:** If a target column is specified, ensure it exists and drop rows where it is NaN.
2.  **Input Sanitization:**
    *   **Strict Naming:** Enforce `[a-z0-9_]` for new column names or filenames. Block SQLi/Path Traversal.
3.  **Collision Avoidance:**
    *   If a user adds column "score" and "score" exists, **auto-rename** to "score_1". Never overwrite user data silently.

### C. Resilience & Performance
1.  **Network Retries:**
    *   Wrap all `requests.get` and `requests.post` in a retry loop (3 attempts).
    *   Handle `ConnectionError` and `Timeout` gracefully.
2.  **Performance Caps (Tiered Downgrades):**
    *   **Small Data (<20k):** Use Premium/Heavy strategies (e.g., `TabuDiff`, `IterativeImputer`).
    *   **Medium Data (<100k):** Use Standard strategies (e.g., `SMOTE`, `MeanImputation`).
    *   **Large Data (>100k):** Use Fast strategies (e.g., `RandomOversample`, `SimpleFill`).
    *   **Massive Data (>1M):** Force Safety Mode or Fail Fast.

### D. User Feedback Loop
1.  **Trace Logging:**
    *   Maintain a `trace = []` list throughout execution.
    *   Log every major decision: *"Downgraded strategy...", "Renamed column...", "Imputed 50 rows..."*
2.  **LLM Summary:**
    *   At the end of execution, send the `trace` + basic metadata (rows, cols) to an LLM.
    *   *Prompt:* "Summarize this operation... Output 1 professional sentence."
    *   *Result:* The user sees a human-readable explanation, not just "Done".

---

## 3. Implementation Reference (Copy-Paste Ready)

### A. The Sanitization Block
```python
# 1. Memory Safety Check
MAX_ROWS = 1_000_000
if len(df) > MAX_ROWS:
    logger.warning(f"Dataset large ({len(df)}). Operations might be slow.")
    trace.append(f"Performance: Large dataset ({len(df)} rows)")

# 2. Drop entirely empty columns to prevent processing noise
df.dropna(axis=1, how='all', inplace=True)
```

### B. Network Retry Logic
```python
def _request_with_retry(self, method, url, **kwargs):
    """Execute HTTP request with simple retry logic (3 retries)"""
    import time
    from requests.exceptions import RequestException
    for attempt in range(3):
        try:
            response = requests.request(method, url, **kwargs)
            response.raise_for_status()
            return response
        except RequestException as e:
            if attempt == 2:
                raise e
            logger.warning(f"Request failed (attempt {attempt+1}/3): {e}. Retrying...")
            time.sleep(1)
```

### C. LLM Hardening (Context & Parsing)
```python
# Context Truncation
val = str(row[col])
if len(val) > 500:
    val = val[:497] + "..."  # Prevent Token Overflow

# Regex JSON Extraction
import re
import json
match = re.search(r'\[.*\]', content, re.DOTALL)
if match:
    values = json.loads(match.group(0))
```

### D. Collision Avoidance
```python
original_name = new_column_name
counter = 1
while new_column_name in df.columns:
    new_column_name = f"{original_name}_{counter}"
    counter += 1

if new_column_name != original_name:
     trace.append(f"Renamed column to '{new_column_name}' to avoid overwrite")
```

### E. Performance Safety Caps (Balancing Example)
```python
if len(df) > 200_000:
    strategy = 'simple_undersample'
    trace.append("Downgraded to Simple Undersample (Rows > 200k)")
elif len(df) > 100_000:
    strategy = 'simple_oversample'
    trace.append("Downgraded to Simple Oversample (Rows > 100k)")
```

### F. Summary Generation Pattern
```python
def _generate_summary(self, trace: list, metadata: str) -> str:
    prompt = f"""Summarize this operation based on the trace.
Trace: {trace}
Context: {metadata}
Output a concise professional sentence."""
    return self.llm.invoke(prompt).content
```
