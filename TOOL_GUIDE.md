# TOOL_GUIDE.md — Vulpix Orchestrator Tool Reference

> This guide documents exactly what each microservice returns, what the orchestrator wrapper passes through,
> and what SHOULD vs SHOULD NOT be shown in the frontend ResultCards.
>
> Source of truth: microservice `schemas.py` files + orchestrator `tools.py` wrappers.

---

## Quick Reference: Service URLs

| Tool Function               | Service              | Endpoint        | Port  |
|-----------------------------|----------------------|-----------------|-------|
| `balance_dataset`           | `balancing`          | `/v1/balance`   | 8005  |
| `add_column_with_llm`       | `column-llm-adder`  | `/v1/add-column` | 8006 |
| `generate_synthetic_data`   | `generator`          | `/v1/generate`  | 8003  |
| `impute_missing`            | `imputer`            | `/v1/impute`    | 8007  |
| `train_prediction_model`    | `modeling`           | `/v1/train`     | 8011  |
| `predict_with_model`        | `modeling`           | `/v1/predict`   | 8011  |
| `detect_outliers`           | `outlier-detector`   | `/v1/detect`    | 8008  |
| `evaluate_privacy`          | `privacy-evaluator`  | `/v1/evaluate`  | 8013  |
| `extend_dataset`            | `row-extension`      | `/v1/extend`    | 8012  |
| `visualize_dataset`         | `visualization-service` | `/v1/visualize` | 8010 |
| `analyze_dataset_eda`       | `eda-service`        | `/v1/analyze`   | 8014  |
| `query_dataset_sql`         | `sql-service`        | `/v1/query`     | 8015  |
| `detect_pii`                | `pii-service`        | `/v1/detect`    | 8016  |
| `sanitize_pii`              | `pii-service`        | `/v1/sanitize`  | 8016  |
| `generate_dataset_insights` | `insights-service`   | `/v1/insights`  | 8017  |
| `process_codebox`           | `codebox`            | `/v1/execute`   | 8019  |
| `join_datasets`             | `join-service`       | `/v1/join`      | 8018  |

---

## TOOL 1: balance_dataset

### Microservice Response (`BalanceResponse`)
```
dataset_id:       str
dataset_url:      str       # GCS signed URL of balanced dataset
original_counts:  dict      # e.g. {"no": 869, "yes": 130}
new_counts:       dict      # e.g. {"no": 499, "yes": 499}
message:          str
summary:          str       # LLM-generated narrative
trace:            list[str]
```

### What Orchestrator Currently Passes in `metrics`
```python
"metrics": {
    "new_counts": resp.get("new_counts", {}),
    "old_counts": resp.get("old_counts", {}),     # ❌ WRONG KEY — microservice uses "original_counts"
    "method": resp.get("method") or resp.get("strategy"),  # ❌ NOT IN RESPONSE — not returned by microservice
    "target_column": resp.get("target_column"),    # ❌ NOT IN RESPONSE — not returned by microservice
}
```

### ⚠️ Fixes Needed in `tools.py`
```python
"metrics": {
    "new_counts": resp.get("new_counts", {}),
    "original_counts": resp.get("original_counts", {}),  # ← correct key
}
# "method" and "target_column" are NOT available from microservice
```

### What to Show in Frontend
- ✅ **Before/After bar** using `original_counts` → `new_counts`
- ✅ `summary` text (as output_summary)
- ❌ Don't show method/strategy (not available)
- ❌ Don't show target_column (not available)

---

## TOOL 2: add_column_with_llm

### Microservice Response
```
dataset_id:   str
dataset_url:  str       # GCS URL of augmented dataset
summary:      str
trace:        list[str]
```

### What Orchestrator Currently Passes in `metrics`
```python
# Nothing — no metrics dict set
```

### What to Show in Frontend
- ✅ `summary` text only
- ✅ Trace log (if available)
- Nothing else — this tool just returns a dataset

---

## TOOL 3: generate_synthetic_data

### Microservice Response (`GenerateResponse`)
```
dataset_id:     str
dataset_url:    str       # GCS URL of synthetic dataset
rows_generated: int       # e.g. 5000
model_type:     str       # ctgan, tvae, copula, tabudiff
message:        str
summary:        str
trace:          list[str]
```

### What Orchestrator Currently Passes in `metrics`
```python
"metrics": {
    "rows_generated": resp.get("rows_generated"),
    "model_type": resp.get("model_type"),
    "training_time": resp.get("training_time"),  # ❌ NOT IN RESPONSE
}
```

### ⚠️ Fixes Needed
```python
"metrics": {
    "rows_generated": resp.get("rows_generated"),
    "model_type": resp.get("model_type"),
}
# "training_time" is NOT returned by the generator microservice
```

### What to Show in Frontend
- ✅ `rows_generated` as a metric pill
- ✅ `model_type` as a metric pill
- ✅ `summary` text
- ❌ Don't show training_time (not available)

---

## TOOL 4: impute_missing

### Microservice Response (`ImputeResponse`)
```
dataset_id:     str
dataset_url:    str
cells_imputed:  int       # e.g. 342
missing_before: Dict[str, int]  # e.g. {"age": 50, "income": 12}
message:        str
summary:        str
trace:          list[str]
```

### What Orchestrator Currently Passes in `metrics`
```python
"metrics": {
    "cells_imputed": resp.get("cells_imputed"),
    "strategy_used": resp.get("strategy_used"),     # ❌ NOT IN RESPONSE
    "columns_affected": resp.get("columns_affected"),# ❌ NOT IN RESPONSE
    "missing_before": resp.get("missing_before"),    # ✅ Available (Dict per column)
    "missing_after": resp.get("missing_after"),      # ❌ NOT IN RESPONSE
}
```

### ⚠️ Fixes Needed
```python
"metrics": {
    "cells_imputed": resp.get("cells_imputed"),
    "missing_before": resp.get("missing_before"),  # ✅ Dict[str, int] — available
}
# strategy_used, columns_affected, missing_after are NOT in the response schema
```

### What to Show in Frontend
- ✅ `cells_imputed` as a metric pill
- ✅ `missing_before` as a per-column bar chart (before only, no "after")
- ✅ `summary` text
- ❌ Don't show strategy_used, columns_affected, missing_after

---

## TOOL 5: train_prediction_model

### Microservice Response (`TrainResponse`)
```
model_id:       str
model_url:      str       # GCS URL of .pkl model
metrics:        Dict[str, Any]  # e.g. {"accuracy": 0.92, "f1": 0.88, "precision": 0.91}
task_type:      str       # "classification" or "regression"
model_type:     str       # "xgboost", "random_forest", etc.
target_column:  str       # e.g. "diabetes"
message:        str
summary:        str
trace:          list[str]
```

> **IMPORTANT**: The `metrics` field from microservice is a Dict with model performance metrics.
> However, the orchestrator wrapper accesses `resp.get("model_architecture")` and
> `resp.get("performance_metric")` which are NOT top-level fields.
> The actual metrics are inside `resp["metrics"]` dict.

### What Orchestrator Currently Passes in `metrics`
```python
"metrics": {
    "model_type": resp.get("model_type"),               # ✅ Available
    "model_architecture": resp.get("model_architecture"),# ❌ NOT A FIELD — maybe intended "model_type"
    "performance_metric": resp.get("performance_metric"),# ❌ NOT A FIELD — metrics are in resp["metrics"] dict
    "target_column": resp.get("target_column"),          # ✅ Available
    "training_time": resp.get("training_time"),          # ❌ NOT IN RESPONSE
    "feature_importance": resp.get("feature_importance"),# ❌ NOT IN RESPONSE
    "train_test_split": resp.get("train_test_split"),    # ❌ NOT IN RESPONSE
}
```

### ⚠️ Fixes Needed
```python
model_metrics = resp.get("metrics", {})  # This is the Dict with accuracy, f1, etc.
"metrics": {
    "model_type": resp.get("model_type"),
    "task_type": resp.get("task_type"),
    "target_column": resp.get("target_column"),
    "accuracy": model_metrics.get("accuracy"),
    "f1": model_metrics.get("f1"),
    "precision": model_metrics.get("precision"),
    "recall": model_metrics.get("recall"),
    "r2": model_metrics.get("r2"),
    "rmse": model_metrics.get("rmse"),
}
```

### What to Show in Frontend
- ✅ **Model Card**: model_type, task_type, target_column
- ✅ **Performance metrics**: accuracy/F1/precision/recall (for classification) or R²/RMSE (for regression)
- ✅ `summary` text
- ❌ Don't show feature_importance (not available)
- ❌ Don't show training_time (not available)
- ❌ Don't show train_test_split (not available)

---

## TOOL 6: detect_outliers

### Microservice Response (`OutlierResponse`)
```
dataset_id:         str
dataset_url:        str
outlier_count:      int       # e.g. 47
total_rows:         int       # e.g. 1000
outlier_percentage: float     # e.g. 4.7
outliers_by_column: Dict[str, int]  # e.g. {"age": 12, "income": 35}
action_taken:       str       # "flagged", "removed", "capped"
message:            str
summary:            str
trace:              list[str]
```

### What Orchestrator Currently Passes in `metrics`
```python
"metrics": {
    "outlier_count": resp.get("outlier_count"),            # ✅
    "action_taken": resp.get("action_taken"),              # ✅
    "method": resp.get("method") or resp.get("detection_method"), # ❌ NOT IN RESPONSE
    "total_rows": resp.get("total_rows"),                  # ✅
    "columns_checked": resp.get("columns_checked"),        # ❌ NOT IN RESPONSE
}
```

### ⚠️ Fixes Needed
```python
"metrics": {
    "outlier_count": resp.get("outlier_count"),
    "total_rows": resp.get("total_rows"),
    "outlier_percentage": resp.get("outlier_percentage"),  # ✅ Available
    "outliers_by_column": resp.get("outliers_by_column"),  # ✅ Available — Dict[str, int]
    "action_taken": resp.get("action_taken"),
}
```

### What to Show in Frontend
- ✅ `outlier_count` / `total_rows` as metric pills
- ✅ `outlier_percentage` as a highlighted metric
- ✅ `outliers_by_column` as a per-column bar chart
- ✅ `action_taken` as a pill
- ✅ `summary` text
- ❌ Don't show method (not available)

---

## TOOL 7: evaluate_privacy

### Microservice Response
```
risk_level:     str       # e.g. "low", "medium", "high"
privacy_score:  float
metrics:        Dict      # Detailed privacy metrics
summary:        str
trace:          list[str]
```

### What to Show in Frontend
- ✅ `risk_level` as a colored pill (green/yellow/red)
- ✅ `privacy_score` as a metric
- ✅ `summary` text

---

## TOOL 8: extend_dataset

### Microservice Response
```
dataset_id:   str
dataset_url:  str
rows_added:   int
summary:      str
trace:        list[str]
```

### What to Show in Frontend
- ✅ `rows_added` as a metric pill
- ✅ `summary` text

---

## TOOL 9: visualize_dataset

### Microservice Response (`VisualizationResponse`)
```
artifact_id:   str | None
artifact_url:  str | None     # Single chart URL
artifacts:     Dict | None    # Multiple charts — Dict of {name: {id, url, type, ...}}
chart_type:    str            # e.g. "histogram", "scatter", "correlation"
columns_used:  list[str]      # e.g. ["age", "income"]
message:       str
summary:       str
trace:         list[str]
metadata:      Dict | None
```

### What Orchestrator Currently Passes in `metrics`
```python
"metrics": {
    "chart_count": len(chart_artifacts),
    "chart_urls": chart_urls[:6],  # ← These are GCS signed URLs of chart images
}
```

### What to Show in Frontend
- ✅ `chart_type` as a pill
- ✅ `columns_used` as pills
- ✅ **Chart thumbnails** using `chart_urls` — render as `<img>` tags
- ❌ Do NOT dump chart_urls as text (current bug — they're showing as raw strings)
- ✅ `summary` text

### ⚠️ Current Bug
Chart URLs are dumped as metric pills (raw text) instead of rendered as image thumbnails.
The `GenericMetricsPills` component needs to SKIP `chart_urls` and the `ChartThumbnails`
sub-component needs to handle rendering them. The `chart_urls` key IS in the skip list
for GenericMetricsPills — if still showing, check that `ToolSpecificDetails` is matching.

---

## TOOL 10: analyze_dataset_eda

### Microservice Response (`EDAResponse`)
```
summary:      str
analyses:     Dict[str, Any]  # Detailed analysis results (stats, correlations, etc.)
dataset_url:  str
dataset_id:   str
artifacts:    Dict[str, Any]  # e.g. {"correlation_heatmap": {id, url, ...}, "dist_age": {id, url, ...}}
trace:        list[str]
```

### What Orchestrator Currently Passes in `metrics`
```python
"metrics": {
    "analyses_run": len(eda_artifacts),
    "chart_urls": chart_urls[:6],  # Extracted from artifacts dict
}
```

### What to Show in Frontend
- ✅ `analyses_run` as a metric pill
- ✅ **Chart thumbnails** using `chart_urls` — same as visualize
- ✅ `summary` text
- ❌ Do NOT dump chart_urls as text
- ❌ Don't try to parse `analyses` dict — too complex for cards

---

## TOOL 11: query_dataset_sql

### Microservice Response (`SQLResponse`)
```
summary:          str
columns:          list[str]          # e.g. ["age", "income", "diabetes"]
rows:             list[Dict[str,Any]] # e.g. [{"age": 45, "income": 50000}, ...]
row_count:        int
query_executed:   str                # e.g. "SELECT * FROM data LIMIT 10"
dataset_id:       str
dataset_url:      str
trace:            list[str]
```

### What Orchestrator Currently Passes in `metrics`
```python
"metrics": {
    "rows_returned": len(rows),
    "query_executed": resp.get("query_executed"),
    "columns": resp.get("columns"),          # ✅ list[str]
    "preview_rows": rows_capped[:8],         # ✅ First 8 rows as dicts
}
```

### What to Show in Frontend
- ✅ **Mini data table** using `columns` + `preview_rows` — render as `<table>`
- ✅ `query_executed` as a code-formatted pill
- ✅ `rows_returned` as a pill
- ✅ `summary` text
- ❌ Do NOT dump preview_rows as JSON text

---

## TOOL 12: detect_pii

### Microservice Response (`PIIDetectResponse`)
```
pii_detected: bool
pii_columns:  list[str]       # e.g. ["email", "phone", "ssn"]
reasons:      Dict[str, str]  # e.g. {"email": "Contains email pattern", ...}
summary:      str
dataset_url:  str
dataset_id:   str
```

### What to Show in Frontend
- ✅ `pii_detected` as a boolean badge (green/red)
- ✅ `pii_columns` listed as pills
- ✅ `reasons` as a small key-value table
- ✅ `summary` text

---

## TOOL 13: sanitize_pii

### Microservice Response (`PIISanitizeResponse`)
```
pii_detected:     bool
pii_columns:      list[str]
reasons:          Dict[str, str]
columns_removed:  list[str]      # e.g. ["email", "phone"]
dataset_url:      str            # GCS URL of sanitized dataset
dataset_id:       str
summary:          str
trace:            list[str]
```

### What to Show in Frontend
- ✅ `columns_removed` as red pills
- ✅ `pii_columns` as warning pills
- ✅ `summary` text

---

## TOOL 14: generate_dataset_insights

### Microservice Response (`InsightsResponse`)
```
insights: str     # Full narrative text (long markdown)
focus:    str     # Focus area, e.g. "general overview"
summary:  str
trace:    list[str]
```

### What to Show in Frontend
- ✅ `summary` text (as output_summary)
- ✅ `insights` can be shown expanded (but it's long — consider truncation)
- ✅ Focus area as a pill

---

## TOOL 15: process_codebox

### What the Service Returns
Variable — depends on code executed. May include:
```
output:       str       # stdout from code execution
dataset_url:  str       # If code produced a dataset
artifacts:    Dict      # If code produced files
summary:      str
trace:        list[str]
```

### What to Show in Frontend
- ✅ `summary` text
- ✅ Code output in a monospace block (if available)
- ✅ Trace log

---

## TOOL 16: join_datasets

### What the Service Returns
```
dataset_id:  str
dataset_url: str
summary:     str
trace:       list[str]
```

### What to Show in Frontend
- ✅ `summary` text only

---

## Frontend Rendering Rules

### DO show:
1. **Summary text** for every tool — always visible, not truncated
2. **Metric pills** for simple key-value data (rows_generated, model_type, etc.)
3. **Before/After bars** when both before and after data exists (balance, impute)
4. **Mini data tables** for SQL results (columns + rows)
5. **Chart thumbnails** for visualize/EDA (as `<img>` tags, never as raw URLs)
6. **Model card grid** for train_prediction_model (type, accuracy, target)

### DO NOT show:
1. ❌ Chart URLs as text — render them or skip them
2. ❌ Empty objects like `old_counts: {}` — filter out empty/null metrics
3. ❌ Complex nested objects as JSON strings
4. ❌ Fields that don't exist in the microservice response
5. ❌ Internal IDs (dataset_id, model_id)

### Metric Filtering Rules
Always filter metrics before rendering pills:
```typescript
// Skip these keys — they're handled by specific sub-components
const SKIP_KEYS = ['chart_urls', 'preview_rows', 'columns', 'original_counts',
                   'old_counts', 'new_counts', 'outliers_by_column',
                   'missing_before', 'missing_after', 'feature_importance',
                   'train_test_split', 'reasons', 'pii_columns', 'columns_removed'];

// Skip null, undefined, empty strings, empty objects/arrays
function shouldShowMetric(key: string, value: any): boolean {
    if (SKIP_KEYS.includes(key)) return false;
    if (value === null || value === undefined || value === '') return false;
    if (typeof value === 'object' && Object.keys(value).length === 0) return false;
    if (Array.isArray(value) && value.length === 0) return false;
    return true;
}
```
