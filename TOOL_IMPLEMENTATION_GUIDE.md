# Tool Implementation Guide for ML Team

This document specifies exactly what parameters each tool function will receive when called by the orchestrator. **You need to implement the tool agents that will analyze datasets and decide hyperparameters.**

## Architecture Overview

**Key Change**: Tools now receive `user_specification` instead of hyperparameters. Each ML service must have a tool agent that:
1. Analyzes the dataset
2. Parses the user specification
3. Decides optimal hyperparameters
4. Calls the actual ML function

---

## Tool Functions - What They Receive

### 1. `train_generator`

**Location**: `services/orchestrator/src/agent/tools.py`

**Function Signature** (to be updated):
```python
def train_generator(
    dataset_id: str,
    user_specification: str  # ✅ NEW - replaces epochs, batch_size, model_type
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"
- `user_specification`: "Generate 10k synthetic rows using best model"

**What You Need to Implement**:
1. **Tool Agent** (`services/generator/src/app/core/tool_agent.py`):
   ```python
   class GeneratorToolAgent:
       def analyze_and_decide(
           self,
           dataset_id: str,
           user_specification: str
       ) -> Dict[str, Any]:
           # 1. Load dataset
           df = storage.load_dataframe(f"datasets/{dataset_id}/data.parquet")

           # 2. Analyze dataset
           analysis = {
               "row_count": len(df),
               "column_count": len(df.columns),
               "numeric_cols": len(df.select_dtypes(include=['number']).columns),
               "categorical_cols": len(df.select_dtypes(include=['object']).columns),
               "missing_ratio": df.isnull().sum().sum() / (len(df) * len(df.columns))
           }

           # 3. Parse user_specification with LLM
           # Extract: num_rows, model preference, etc.

           # 4. Decide hyperparameters
           decision = {
               "model_type": "ctgan",  # Based on data characteristics
               "epochs": 150,          # Calculated: 1000 rows → 150 epochs
               "batch_size": 200,      # Optimized for column count
               "num_rows": 10000       # From user_specification
           }

           return decision
   ```

2. **Update Service Route** (`services/generator/src/app/api/routes.py`):
   ```python
   @router.post("/train", response_model=TrainResponse)
   async def train_generator(request: TrainRequest):
       # Tool agent analyzes and decides
       agent = GeneratorToolAgent()
       decision = agent.analyze_and_decide(
           request.dataset_id,
           request.user_specification
       )

       # Call actual training with optimized params
       service.train_model_task(
           dataset_id=request.dataset_id,
           model_type=decision["model_type"],
           epochs=decision["epochs"],
           batch_size=decision["batch_size"]
       )
   ```

3. **Update Schema** (`services/generator/src/app/models/schemas.py`):
   ```python
   class TrainRequest(BaseModel):
       dataset_id: str
       user_specification: str  # ✅ NEW - replaces epochs, batch_size, model_type
   ```

---

### 2. `sample_generator`

**Function Signature**:
```python
def sample_generator(
    generator_id: str,
    user_specification: str  # e.g., "Generate exactly 10000 rows"
) -> str
```

**What You Receive**:
- `generator_id`: "gen-xyz789"
- `user_specification`: "Generate exactly 10000 rows"

**What You Need to Implement**:
- Tool agent parses `user_specification` to extract `num_rows`
- If not specified, use default (e.g., 1000)
- Call ML service with `num_rows`

---

### 3. `balance_dataset`

**Function Signature**:
```python
def balance_dataset(
    dataset_id: str,
    target_column: str,
    user_specification: str  # e.g., "Balance classes using SMOTE"
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"
- `target_column`: "label"
- `user_specification`: "Balance classes using SMOTE"

**What You Need to Implement**:
- Tool agent analyzes class imbalance
- Decides strategy (SMOTE, CTGAN, simple_oversample) based on:
  - Imbalance ratio
  - Dataset size
  - Column types
- Calls ML service with decided strategy

---

### 4. `impute_missing`

**Function Signature**:
```python
def impute_missing(
    dataset_id: str,
    user_specification: str  # e.g., "Fill missing values using best method"
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"
- `user_specification`: "Fill missing values using best method"

**What You Need to Implement**:
- Tool agent analyzes missing value patterns
- Decides strategy (mean, median, mode, ml) based on:
  - Column types
  - Missing percentage
  - Data distribution
- Calls ML service

---

### 5. `add_column_with_llm`

**Function Signature**:
```python
def add_column_with_llm(
    dataset_id: str,
    new_column_name: str,
    user_specification: str  # e.g., "Add risk_score based on age, BMI, smoker_status"
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"
- `new_column_name`: "risk_score"
- `user_specification`: "Add risk_score based on age, BMI, smoker_status"

**What You Need to Implement**:
- Tool agent parses specification
- Decides column_type (text, numeric, categorical)
- Generates column using LLM or formulas
- Validates generated values

---

### 6. `detect_outliers`

**Function Signature**:
```python
def detect_outliers(
    dataset_id: str,
    user_specification: str  # e.g., "Find outliers using statistical methods"
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"
- `user_specification`: "Find outliers using statistical methods"

**What You Need to Implement**:
- Tool agent analyzes data distribution
- Decides method (iqr, zscore, isolation_forest) based on:
  - Data distribution
  - Column types
  - Dataset size
- Calls ML service

---

### 7. `profile_full_dataset`

**Function Signature**:
```python
def profile_full_dataset(
    dataset_id: str
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"

**Note**: No `user_specification` needed - profiling is straightforward

---

### 8. `compose_datasets`

**Function Signature**:
```python
def compose_datasets(
    dataset_ids: List[str],
    user_specification: str  # e.g., "Join datasets on patient_id"
) -> str
```

**What You Receive**:
- `dataset_ids`: ["ds-123", "ds-456"]
- `user_specification`: "Join datasets on patient_id"

**What You Need to Implement**:
- Tool agent parses specification
- Decides:
  - Operation type (join, concat, filter)
  - Join keys
  - Join type (inner, left, etc.)
  - Schema alignment strategy
- Calls ML service

---

### 9. `train_prediction_model`

**Function Signature**:
```python
def train_prediction_model(
    dataset_id: str,
    target_column: str,
    user_specification: str  # e.g., "Train best model for classification"
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"
- `target_column`: "label"
- `user_specification`: "Train best model for classification"

**What You Need to Implement**:
- Tool agent analyzes dataset and target
- Decides:
  - Model type (xgboost, lightgbm, catboost)
  - Task type (classification/regression)
  - Hyperparameters
- Calls ML service

---

### 10. `extend_dataset`

**Function Signature**:
```python
def extend_dataset(
    dataset_id: str,
    user_specification: str  # e.g., "Extend to 50k rows using bootstrap"
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"
- `user_specification`: "Extend to 50k rows using bootstrap"

**What You Need to Implement**:
- Tool agent parses target_size from specification
- Decides method (bootstrap, noise, hybrid, generator)
- Calls ML service

---

### 11. `visualize_dataset`

**Function Signature**:
```python
def visualize_dataset(
    dataset_id: str,
    user_specification: str  # e.g., "Create correlation heatmap"
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"
- `user_specification`: "Create correlation heatmap"

**What You Need to Implement**:
- Tool agent parses visualization type
- Decides chart_type (histogram, scatter, correlation, etc.)
- Generates visualization

---

### 12. `evaluate_datasets`

**Function Signature**:
```python
def evaluate_datasets(
    real_dataset_id: str,
    synthetic_dataset_id: str
) -> str
```

**What You Receive**:
- `real_dataset_id`: "ds-real123"
- `synthetic_dataset_id`: "ds-synth456"

**Note**: No `user_specification` - evaluation is straightforward comparison

---

### 13. `check_privacy`

**Function Signature**:
```python
def check_privacy(
    dataset_id: str
) -> str
```

**What You Receive**:
- `dataset_id`: "ds-abc123"

---

## Summary: What Each Tool Receives

| Tool | Parameters | user_specification? |
|------|-----------|---------------------|
| `train_generator` | `dataset_id`, `user_specification` | ✅ Yes |
| `sample_generator` | `generator_id`, `user_specification` | ✅ Yes |
| `balance_dataset` | `dataset_id`, `target_column`, `user_specification` | ✅ Yes |
| `impute_missing` | `dataset_id`, `user_specification` | ✅ Yes |
| `add_column_with_llm` | `dataset_id`, `new_column_name`, `user_specification` | ✅ Yes |
| `detect_outliers` | `dataset_id`, `user_specification` | ✅ Yes |
| `profile_full_dataset` | `dataset_id` | ❌ No |
| `compose_datasets` | `dataset_ids`, `user_specification` | ✅ Yes |
| `train_prediction_model` | `dataset_id`, `target_column`, `user_specification` | ✅ Yes |
| `extend_dataset` | `dataset_id`, `user_specification` | ✅ Yes |
| `visualize_dataset` | `dataset_id`, `user_specification` | ✅ Yes |
| `evaluate_datasets` | `real_dataset_id`, `synthetic_dataset_id` | ❌ No |
| `check_privacy` | `dataset_id` | ❌ No |

---

## Implementation Checklist for Each ML Service

For each service that receives `user_specification`:

1. ✅ Create `tool_agent.py` in `src/app/core/`
2. ✅ Implement `analyze_and_decide()` method
3. ✅ Update service route to use tool agent
4. ✅ Update request schema to include `user_specification`
5. ✅ Remove hardcoded hyperparameters from schemas
6. ✅ Test with sample datasets

---

## Example: Complete Implementation for Generator Service

### 1. Tool Agent (`services/generator/src/app/core/tool_agent.py`)

```python
import os
import pandas as pd
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from typing import Dict, Any
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent.parent.parent / 'libs' / 'common' / 'src'))
from common.storage import get_storage

class GeneratorToolAgent:
    def __init__(self):
        self.storage = get_storage()
        self.llm = self._get_llm()

    def _get_llm(self):
        api_key = os.getenv("GEMINI_API_KEY")
        return ChatGoogleGenerativeAI(model="gemini-pro", google_api_key=api_key, temperature=0)

    def analyze_and_decide(
        self,
        dataset_id: str,
        user_specification: str
    ) -> Dict[str, Any]:
        """Analyze dataset and decide optimal hyperparameters"""

        # 1. Load dataset
        df = self.storage.load_dataframe(f"datasets/{dataset_id}/data.parquet")

        # 2. Analyze dataset characteristics
        analysis = {
            "row_count": len(df),
            "column_count": len(df.columns),
            "numeric_cols": len(df.select_dtypes(include=['number']).columns),
            "categorical_cols": len(df.select_dtypes(include=['object']).columns),
            "missing_ratio": df.isnull().sum().sum() / (len(df) * len(df.columns)) if len(df) > 0 else 0
        }

        # 3. LLM decides hyperparameters
        prompt = f"""
        Analyze this dataset and user request to decide optimal hyperparameters.

        Dataset Analysis:
        - Rows: {analysis['row_count']}
        - Columns: {analysis['column_count']}
        - Numeric columns: {analysis['numeric_cols']}
        - Categorical columns: {analysis['categorical_cols']}
        - Missing ratio: {analysis['missing_ratio']:.2%}

        User Request: {user_specification}

        Decide:
        1. model_type: "ctgan" | "tvae" | "copula" | "tabudiff" | "masked_predictor"
        2. epochs: integer (calculate based on dataset size)
        3. batch_size: integer (optimize for column count)
        4. num_rows: integer (extract from user_specification if mentioned)

        Return JSON:
        {{
            "model_type": "...",
            "epochs": 0,
            "batch_size": 0,
            "num_rows": 0
        }}
        """

        parser = JsonOutputParser()
        chain = self.llm | parser
        decision = chain.invoke(prompt)

        return decision
```

### 2. Update Route (`services/generator/src/app/api/routes.py`)

```python
from ..core.tool_agent import GeneratorToolAgent

@router.post("/train", response_model=TrainResponse)
async def train_generator(
    request: TrainRequest,
    background_tasks: BackgroundTasks,
    service: GeneratorService = Depends(get_service)
):
    """Start a generator training job"""
    try:
        # Tool agent analyzes and decides
        agent = GeneratorToolAgent()
        decision = agent.analyze_and_decide(
            request.dataset_id,
            request.user_specification
        )

        # Create training request with decided parameters
        train_request = TrainRequest(
            dataset_id=request.dataset_id,
            model_type=decision["model_type"],
            epochs=decision["epochs"],
            batch_size=decision["batch_size"]
        )

        gen_id = service.start_training(train_request)
        background_tasks.add_task(service.train_model_task, train_request, gen_id)

        return TrainResponse(
            generator_id=gen_id,
            status="pending",
            message=f"Training started with {decision['model_type']} ({decision['epochs']} epochs, batch_size={decision['batch_size']})"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
```

### 3. Update Schema (`services/generator/src/app/models/schemas.py`)

```python
class TrainRequest(BaseModel):
    dataset_id: str
    user_specification: str  # ✅ NEW - replaces epochs, batch_size, model_type
    # Optional: Can still accept overrides if needed
    model_type: Optional[str] = None
    epochs: Optional[int] = None
    batch_size: Optional[int] = None
```

---

## Next Steps

1. **Update tool functions** in `services/orchestrator/src/agent/tools.py` to pass `user_specification` instead of hyperparameters
2. **Implement tool agents** in each ML service
3. **Update ML service schemas** to accept `user_specification`
4. **Update ML service routes** to use tool agents
5. **Test** with sample datasets

The orchestrator and schemas are ready. You just need to implement the tool agents and update the ML service endpoints!

