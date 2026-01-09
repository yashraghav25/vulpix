# Tool Inputs Reference

This document specifies exactly what will be passed to each tool function when called by the orchestrator.

## Architecture Overview

**NEW**: Planner only provides `user_specification`, NOT hyperparameters. Tool agents in each ML service will analyze datasets and decide hyperparameters automatically.

## Tool Function Signatures

### 1. `train_generator`

**Called by**: Orchestrator executor node
**Function Location**: `services/orchestrator/src/agent/tools.py`

**Input Parameters**:
```python
def train_generator(
    dataset_id: str,
    user_specification: str  # e.g., "Generate 10k synthetic rows using best model"
) -> str
```

**What gets passed**:
- `dataset_id`: UUID string of the dataset to train on
- `user_specification`: Natural language description from user request

**What does NOT get passed** (tool agent decides):
- `epochs` - Tool agent calculates based on dataset size
- `batch_size` - Tool agent optimizes based on column count
- `model_type` - Tool agent chooses (CTGAN, TVAE, etc.) based on data characteristics

**Example call**:
```python
train_generator(
    dataset_id="ds-abc123",
    user_specification="Generate 10k synthetic rows using best model"
)
```

**Tool agent will**:
1. Load dataset `ds-abc123`
2. Analyze: 1000 rows, 10 columns, mixed types
3. Decide: `model_type="ctgan"`, `epochs=150`, `batch_size=200`
4. Call ML service with these optimized parameters

---

### 2. `sample_generator`

**Input Parameters**:
```python
def sample_generator(
    generator_id: str,
    user_specification: str  # e.g., "Generate exactly 10000 rows"
) -> str
```

**What gets passed**:
- `generator_id`: UUID of trained generator
- `user_specification`: Natural language description (may contain num_rows)

**Tool agent will**:
- Parse `user_specification` to extract `num_rows` if mentioned
- Default to reasonable number if not specified
- Call ML service

---

### 3. `balance_dataset`

**Input Parameters**:
```python
def balance_dataset(
    dataset_id: str,
    target_column: str,
    user_specification: str  # e.g., "Balance classes using SMOTE"
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset to balance
- `target_column`: Column name to balance on
- `user_specification`: Natural language description

**Tool agent will**:
- Analyze dataset imbalance
- Decide strategy (SMOTE, CTGAN, simple_oversample) based on data
- Execute balancing

---

### 4. `impute_missing`

**Input Parameters**:
```python
def impute_missing(
    dataset_id: str,
    user_specification: str  # e.g., "Fill missing values using best method"
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset
- `user_specification`: Natural language description

**Tool agent will**:
- Analyze missing value patterns
- Decide strategy (mean, median, mode, ml) based on column types
- Execute imputation

---

### 5. `add_column_with_llm`

**Input Parameters**:
```python
def add_column_with_llm(
    dataset_id: str,
    new_column_name: str,
    user_specification: str  # e.g., "Add risk_score based on age, BMI, smoker_status"
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset
- `new_column_name`: Name for new column
- `user_specification`: Description of what column should contain

**Tool agent will**:
- Parse specification to understand column logic
- Decide column_type (text, numeric, categorical)
- Generate column values using LLM or formulas

---

### 6. `detect_outliers`

**Input Parameters**:
```python
def detect_outliers(
    dataset_id: str,
    user_specification: str  # e.g., "Find outliers using statistical methods"
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset
- `user_specification`: Natural language description

**Tool agent will**:
- Analyze data distribution
- Decide method (iqr, zscore, isolation_forest) based on data characteristics
- Execute detection

---

### 7. `profile_full_dataset`

**Input Parameters**:
```python
def profile_full_dataset(
    dataset_id: str
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset

**Note**: No `user_specification` needed - profiling is straightforward

---

### 8. `compose_datasets`

**Input Parameters**:
```python
def compose_datasets(
    dataset_ids: List[str],
    user_specification: str  # e.g., "Join datasets on patient_id"
) -> str
```

**What gets passed**:
- `dataset_ids`: List of dataset UUIDs to compose
- `user_specification`: Natural language description of composition operation

**Tool agent will**:
- Parse specification to understand operation (join, concat, filter)
- Decide join keys, join type, schema alignment
- Execute composition

---

### 9. `train_prediction_model`

**Input Parameters**:
```python
def train_prediction_model(
    dataset_id: str,
    target_column: str,
    user_specification: str  # e.g., "Train best model for classification"
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset
- `target_column`: Column to predict
- `user_specification`: Natural language description

**Tool agent will**:
- Analyze dataset and target column
- Decide model_type (xgboost, lightgbm, catboost)
- Decide hyperparameters
- Execute training

---

### 10. `extend_dataset`

**Input Parameters**:
```python
def extend_dataset(
    dataset_id: str,
    user_specification: str  # e.g., "Extend to 50k rows using bootstrap"
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset
- `user_specification`: Natural language description (may contain target_size)

**Tool agent will**:
- Parse target_size from specification
- Decide method (bootstrap, noise, hybrid, generator)
- Execute extension

---

### 11. `visualize_dataset`

**Input Parameters**:
```python
def visualize_dataset(
    dataset_id: str,
    user_specification: str  # e.g., "Create correlation heatmap"
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset
- `user_specification`: Natural language description of visualization type

**Tool agent will**:
- Parse visualization type from specification
- Decide chart_type (histogram, scatter, correlation, etc.)
- Generate visualization

---

### 12. `evaluate_datasets`

**Input Parameters**:
```python
def evaluate_datasets(
    real_dataset_id: str,
    synthetic_dataset_id: str
) -> str
```

**What gets passed**:
- `real_dataset_id`: UUID of real dataset
- `synthetic_dataset_id`: UUID of synthetic dataset

**Note**: No `user_specification` - evaluation is straightforward comparison

---

### 13. `check_privacy`

**Input Parameters**:
```python
def check_privacy(
    dataset_id: str
) -> str
```

**What gets passed**:
- `dataset_id`: UUID of dataset

---

### 14. `discover_datasets` (Discovery Agent - Future)

**Input Parameters**:
```python
def discover_datasets(
    user_specification: str  # e.g., "Find ICU patient datasets with age, diagnosis columns"
) -> str
```

**What gets passed**:
- `user_specification`: Natural language description of what datasets to find

**Tool agent will**:
- Parse requirements (columns, domain, size)
- Query Serp API
- Store in master CSV
- Return dataset IDs

---

## Common Pattern

All tools follow this pattern:

1. **Required parameters**: `dataset_id` (or `generator_id`, etc.)
2. **User specification**: `user_specification` - Natural language description
3. **NO hyperparameters**: Tool agents decide these automatically

## Tool Agent Responsibilities

Each ML service has a tool agent that:
1. Receives `dataset_id` + `user_specification`
2. Loads dataset from storage
3. Analyzes dataset characteristics
4. Parses `user_specification` with LLM
5. Decides optimal hyperparameters
6. Calls actual ML function with optimized parameters

## Example Flow

```
User: "Generate 10k synthetic rows using best model"

Planner creates:
{
  "tool_name": "train_generator",
  "tool_args": {
    "dataset_id": "ds-123",
    "user_specification": "Generate 10k synthetic rows using best model"
  }
}

Tool function receives:
- dataset_id="ds-123"
- user_specification="Generate 10k synthetic rows using best model"

Tool agent (in generator service):
1. Loads ds-123
2. Analyzes: 1000 rows, 10 cols, mixed types
3. Decides: model_type="ctgan", epochs=150, batch_size=200
4. Calls: GeneratorService.train_model_task(dataset_id, model_type, epochs, batch_size)
```

---

## Implementation Notes

- **Tool functions** (in `tools.py`) are thin wrappers that call ML services
- **Tool agents** (in each ML service) do the intelligent decision-making
- **Planner** only needs to understand intent, not technical details
- **User** can say "best model" instead of specifying epochs/batch_size

