"""Tool Definitions wrapping Microservices - GCS URL Pattern"""
import os
import json
import requests
import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

# Service URLs (configurable via env vars)
BALANCING_URL = os.getenv("BALANCING_URL", "http://balancing:8005/v1")
COLUMN_LLM_URL = os.getenv("COLUMN_LLM_URL", "http://column-llm-adder:8006/v1")
GENERATOR_URL = os.getenv("GENERATOR_URL", "http://generator:8003/v1")
IMPUTER_URL = os.getenv("IMPUTER_URL", "http://imputer:8007/v1")
MODELING_URL = os.getenv("MODELING_URL", "http://modeling:8011/v1")
OUTLIER_URL = os.getenv("OUTLIER_URL", "http://outlier-detector:8008/v1")
PRIVACY_EVAL_URL = os.getenv("PRIVACY_EVAL_URL", "http://privacy-evaluator:8013/v1")
PROFILE_URL = os.getenv("PROFILE_URL", "http://profile-service:8002/v1")
EXTENSION_URL = os.getenv("EXTENSION_URL", "http://row-extension:8012/v1")
VISUALIZATION_URL = os.getenv("VISUALIZATION_URL", "http://visualization-service:8010/v1")

# VulChat Services (integrated)
EDA_URL = os.getenv("EDA_URL", "http://eda-service:8014/v1")
SQL_URL = os.getenv("SQL_URL", "http://sql-service:8015/v1")
PII_URL = os.getenv("PII_URL", "http://pii-service:8016/v1")
INSIGHTS_URL = os.getenv("INSIGHTS_URL", "http://insights-service:8017/v1")
JOIN_URL = os.getenv("JOIN_URL", "http://join-service:8018/v1")
CODEBOX_URL = os.getenv("CODEBOX_URL", "http://codebox:8019/v1")


# --- HTTP Helpers with Correlation ID Propagation ---

def _get_correlation_headers() -> Dict[str, str]:
    """Get headers for propagating correlation ID and trace context."""
    headers = {}
    try:
        from common.structured_logging import get_request_id, get_trace
        request_id = get_request_id()
        if request_id and request_id != 'no-request-id':
            headers["X-Request-ID"] = request_id
        trace = get_trace()
        if trace:
            headers["X-Trace-Context"] = json.dumps(trace)
    except ImportError:
        pass  # structured_logging not available
    return headers


def _post(url: str, payload: Dict[str, Any], thread_id: str = None) -> Dict[str, Any]:
    """POST request with error handling and correlation ID propagation."""
    # Ensure user_specification is a string (LLMs often send JSON objects)
    if "user_specification" in payload and isinstance(payload["user_specification"], (dict, list)):
        payload["user_specification"] = json.dumps(payload["user_specification"])

    try:
        headers = _get_correlation_headers()
        if thread_id:
            headers["X-Thread-ID"] = thread_id
        resp = requests.post(url, json=payload, timeout=120, headers=headers)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        error_details = str(e)
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_details = f"{e} - Body: {e.response.text}"
            except:
                pass
        logger.error(f"Request failed to {url}: {error_details}")
        return {"error": error_details}


def _get(url: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
    """GET request with error handling and correlation ID propagation."""
    try:
        headers = _get_correlation_headers()
        resp = requests.get(url, params=params, timeout=60, headers=headers)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed to {url}: {e}")
        return {"error": str(e)}


# ==============================================================================
# TOOL 1: BALANCING SERVICE
# ==============================================================================

def balance_dataset(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Balance a dataset's class distribution.
    The service agent will infer target_column and strategy from user_specification.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{BALANCING_URL}/balance", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
    
    formatted = {
        "summary": f"Dataset balanced. {resp.get('summary', '')}".strip(),
        "trace": resp.get('trace', []),
        "metrics": {"new_counts": resp.get('new_counts', {})}
    }
    if resp.get("dataset_url"):
        formatted["datasets"] = {
            "balanced_output": {
                "dataset_id": resp.get("dataset_id", "unknown"),
                "url": resp.get("dataset_url"),
                "tool_name": "balance_dataset",
                "description": "Balanced version of dataset"
            }
        }
    return formatted


# ==============================================================================
# TOOL 2: COLUMN LLM ADDER
# ==============================================================================

def add_column_with_llm(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Add a new column to dataset using LLM-based generation.
    The service agent will infer column name and generation logic from user_specification.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{COLUMN_LLM_URL}/add-column", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    formatted = {
        "summary": f"Column added. {resp.get('summary', '')}".strip(),
        "trace": resp.get('trace', [])
    }
    if resp.get("dataset_url"):
        formatted["datasets"] = {
            "augmented_output": {
                "dataset_id": resp.get("dataset_id", "unknown"),
                "url": resp.get("dataset_url"),
                "tool_name": "add_column_with_llm",
                "description": "Dataset with new LLM-generated column"
            }
        }
    return formatted


# ==============================================================================
# TOOL 3: GENERATOR SERVICE (UNIFIED)
# ==============================================================================

def generate_synthetic_data(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Generate synthetic data rows from a dataset in one call.
    Trains a generator model and samples synthetic rows in a single synchronous operation.
    The service agent will select model type (CTGAN, TVAE, TabuDiff, Copula), hyperparameters, and row count.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{GENERATOR_URL}/generate", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    formatted = {
        "summary": f"Synthetic data generated ({resp.get('rows_generated')} rows using {resp.get('model_type')}). {resp.get('summary', '')}".strip(),
        "trace": resp.get('trace', [])
    }
    if resp.get("dataset_url"):
        formatted["datasets"] = {
            "synthetic_output": {
                "dataset_id": resp.get("dataset_id", "unknown"),
                "url": resp.get("dataset_url"),
                "tool_name": "generate_synthetic_data",
                "description": f"Synthetic dataset ({resp.get('rows_generated')} rows)"
            }
        }
    return formatted


# ==============================================================================
# TOOL 4: IMPUTER SERVICE
# ==============================================================================

def impute_missing(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Impute missing values in a dataset.
    The service agent will select imputation strategy (mean, median, mode, KNN, etc).
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{IMPUTER_URL}/impute", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    formatted = {
        "summary": f"Imputation complete ({resp.get('cells_imputed')} cells using {resp.get('strategy_used')}). {resp.get('summary', '')}".strip(),
        "trace": resp.get('trace', [])
    }
    if resp.get("dataset_url"):
        formatted["datasets"] = {
            "imputed_output": {
                "dataset_id": resp.get("dataset_id", "unknown"),
                "url": resp.get("dataset_url"),
                "tool_name": "impute_missing",
                "description": f"Imputed dataset ({resp.get('cells_imputed')} cells modified)"
            }
        }
    return formatted


# ==============================================================================
# TOOL 5: MODELING SERVICE
# ==============================================================================

def train_prediction_model(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Train a predictive model (classification or regression).
    The service agent will infer target column and select model type.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{MODELING_URL}/train", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    formatted = {
        "summary": f"Model trained successfully ({resp.get('model_architecture', 'unknown')}). Accuracy/R2: {resp.get('performance_metric', 'N/A')}",
        "trace": resp.get('trace', []),
        "datasets": {
            "model_training_input": {
                "dataset_id": "original",
                "url": dataset_url,
                "tool_name": "train_prediction_model",
                "description": f"Dataset used to train {resp.get('model_type', 'model')}"
            }
        },
        "artifacts": {
            "trained_model_artifact": {
                 "id": resp.get("model_id"),
                 "url": resp.get("model_url"),
                 "name": f"Trained {resp.get('model_type', 'ML Model')}",
                 "type": "model",
                 "filename": "model.pkl"
            }
        }
    }
    return formatted


def predict_with_model(model_id: str, dataset_url: str, user_id: str) -> str:
    """Make predictions using a trained model on new data."""
    payload = {
        "model_id": model_id,
        "dataset_url": dataset_url,
        "user_id": user_id
    }
    resp = _post(f"{MODELING_URL}/predict", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    formatted = {
        "summary": f"Predictions generated on {resp.get('rows_predicted', 'an unknown number of')} rows using model {model_id}.",
        "trace": resp.get('trace', []),
        "datasets": {
            "prediction_output": {
                "dataset_id": resp.get("dataset_id", "unknown"),
                "url": resp.get("dataset_url"),
                "tool_name": "predict_with_model",
                "description": "Dataset containing new predictions"
            }
        }
    }
    return formatted


# ==============================================================================
# TOOL 6: OUTLIER DETECTOR SERVICE
# ==============================================================================

def detect_outliers(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Detect and optionally handle outliers in a dataset.
    The service agent will select detection method (IQR, Z-score, Isolation Forest, etc).
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{OUTLIER_URL}/detect", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    formatted = {
        "summary": f"Outlier detection complete ({resp.get('outlier_count')} outliers detected). Action taken: {resp.get('action_taken')}. {resp.get('summary', '')}".strip(),
        "trace": resp.get('trace', [])
    }
    if resp.get("dataset_url"):
        formatted["datasets"] = {
            "outlier_output": {
                "dataset_id": resp.get("dataset_id", "unknown"),
                "url": resp.get("dataset_url"),
                "tool_name": "detect_outliers",
                "description": f"Dataset with outliers handled ({resp.get('action_taken')})"
            }
        }
    return formatted


# ==============================================================================
# TOOL 7: PRIVACY EVALUATOR SERVICE
# ==============================================================================

def evaluate_privacy(real_dataset_url: str, synthetic_dataset_url: str, user_id: str) -> str:
    """
    Evaluate privacy risks of synthetic data compared to real data.
    Checks for membership inference, attribute inference, etc.
    """
    payload = {
        "real_dataset_url": real_dataset_url,
        "synthetic_dataset_url": synthetic_dataset_url,
        "user_id": user_id
    }
    resp = _post(f"{PRIVACY_EVAL_URL}/evaluate", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
    return {
        "summary": f"Privacy evaluation complete. Risk level: {resp.get('risk_level')}. Score: {resp.get('privacy_score')}. Details: {resp.get('metrics')}",
        "trace": resp.get('trace', [])
    }


# ==============================================================================
# TOOL 8: PROFILE SERVICE
# ==============================================================================

def profile_dataset(dataset_url: str, user_id: str) -> str:
    """
    Generate a comprehensive profile/statistics of a dataset.
    Includes column stats, distributions, correlations, PII detection.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id
    }
    resp = _post(f"{PROFILE_URL}/profile", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
    return {
        "summary": f"Profile complete. Rows: {resp.get('row_count')}. Columns: {resp.get('column_count')}. PII detected: {resp.get('pii_detected', False)}. Missing: {resp.get('missing_percentage', 0):.1f}%",
        "trace": resp.get('trace', [])
    }


def evaluate_synthetic_quality(real_dataset_url: str, synthetic_dataset_url: str) -> str:
    """Compare synthetic data quality against real data."""
    payload = {
        "real_dataset_url": real_dataset_url,
        "synthetic_dataset_url": synthetic_dataset_url
    }
    resp = _post(f"{PROFILE_URL}/evaluate", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
    return {
        "summary": f"Quality evaluation complete. Overall score: {resp.get('overall_score', 0):.4f}. Metrics: {resp.get('metrics')}",
        "trace": resp.get('trace', [])
    }


# ==============================================================================
# TOOL 9: ROW EXTENSION SERVICE
# ==============================================================================

def extend_dataset(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Extend a dataset by generating additional rows.
    Uses synthetic generation to add more data while preserving distribution.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{EXTENSION_URL}/extend", payload)
    if resp.get("error"):
        return {"error": resp["error"]}

    formatted = {
        "summary": f"Dataset extended. Summary: {resp.get('summary', 'No summary')}. Rows added: {resp.get('rows_added')}.",
        "trace": resp.get('trace', []),
        "datasets": {
            "extended_output": {
                "dataset_id": resp.get("dataset_id", "unknown"),
                "url": resp.get("dataset_url"),
                "tool_name": "extend_dataset",
                "description": "Dataset expanded with synthetic rows"
            }
        }
    }
    return formatted


# ==============================================================================
# TOOL 10: VISUALIZATION SERVICE
# ==============================================================================

def visualize_dataset(dataset_url: str, user_id: str, user_specification: str, thread_id: str = None) -> str:
    """
    Generate visualizations/charts for a dataset.
    The service agent will determine chart type (histogram, scatter, correlation, etc).
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{VISUALIZATION_URL}/visualize", payload, thread_id=thread_id)
    if resp.get("error"):
        return {"error": resp["error"]}

    resp["datasets"] = {
        "visualized_dataset": {
            "dataset_id": "original",
            "url": dataset_url,
            "tool_name": "visualize_dataset",
            "description": "Original dataset used for visualization"
        }
    }
    return resp


# ==============================================================================
# TOOL 11: EDA SERVICE (from VulChat)
# ==============================================================================

def analyze_dataset_eda(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Perform exploratory data analysis on a dataset.
    Includes summary stats, correlation, distribution, outliers, hypothesis tests, and narrative.
    The service agent decides which analyses to run based on user_specification.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{EDA_URL}/analyze", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
    
    # Return full valid response for tool_executor_node to parse artifacts
    # Explicitly inject the input dataset so the orchestrator retains it
    if "datasets" not in resp:
        resp["datasets"] = {}
        
    resp["datasets"]["eda_input"] = {
        "dataset_id": resp.get("dataset_id", "unknown"),
        "url": dataset_url,
        "tool_name": "analyze_dataset_eda",
        "description": "Original dataset analyzed by EDA"
    }
    
    return resp


# ==============================================================================
# TOOL 12: SQL SERVICE (from VulChat)
# ==============================================================================

def query_dataset_sql(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Execute a natural-language SQL query against a dataset.
    The service translates user_specification to SQL and executes via DuckDB.
    Safe — blocks DROP/DELETE/UPDATE.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{SQL_URL}/query", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    rows_text = str(resp.get('rows', []))[:3000]
    formatted = {
        "summary": f"SQL executed: {resp.get('query_executed')}\nColumns: {resp.get('columns')}\nRows (showing max 3000 chars): {rows_text}",
        "trace": resp.get('trace', []),
        "datasets": {
            "sql_target": {
                "dataset_id": resp.get("dataset_id", "original"),
                "url": resp.get("dataset_url") or dataset_url,
                "tool_name": "query_dataset_sql",
                "description": "Dataset returned by SQL query"
            }
        }
    }
    return formatted


# ==============================================================================
# TOOL 13: PII SERVICE — detect (from VulChat)
# ==============================================================================

def detect_pii(dataset_url: str, user_id: str) -> str:
    """
    Detect PII (personally identifiable information) columns in a dataset.
    Read-only — does not modify the data.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id
    }
    resp = _post(f"{PII_URL}/detect", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
    return {
        "summary": f"PII detection complete. PII detected: {resp.get('pii_detected')}. Columns: {resp.get('pii_columns')}. Reasons: {resp.get('reasons')}",
        "trace": resp.get('trace', []),
        "datasets": {
            "pii_checked_dataset": {
                "dataset_id": resp.get("dataset_id", "original"),
                "url": resp.get("dataset_url") or dataset_url,
                "tool_name": "detect_pii",
                "description": "Original dataset checked for PII"
            }
        }
    }


# ==============================================================================
# TOOL 14: PII SERVICE — sanitize (from VulChat)
# ==============================================================================

def sanitize_pii(dataset_url: str, user_id: str, user_specification: str = "Remove all PII") -> str:
    """
    Detect and REMOVE PII columns from a dataset.
    Creates a new sanitized dataset with PII columns stripped out.
    Returns the new dataset URL.
    CRITICAL RULE: You MUST run sanitize_pii to remove PII BEFORE passing data into any 
    machine learning (train_prediction_model), data generation, or generic data manipulation tools 
    (process_codebox) to prevent system crashes and privacy leaks. (SQL queries are an exception 
    and may safely use the raw data if explicitly requested).
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{PII_URL}/sanitize", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    formatted = {
        "summary": f"PII sanitization complete. Summary: {resp.get('summary')}. Removed: {resp.get('columns_removed')}.",
        "trace": resp.get('trace', []),
        "datasets": {
            "sanitized_output": {
                "dataset_id": resp.get("dataset_id", "unknown"),
                "url": resp.get("dataset_url") or dataset_url,
                "tool_name": "sanitize_pii",
                "description": "Dataset with PII columns removed via Genuity Compliance"
            }
        }
    }
    return formatted


# ==============================================================================
# TOOL 15: INSIGHTS SERVICE (from VulChat)
# ==============================================================================

def generate_dataset_insights(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Generate business narrative and insights from a dataset using LLM.
    Produces human-readable analysis of trends, anomalies, and recommendations.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{INSIGHTS_URL}/generate", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    formatted = {
        "summary": f"Insights generated for {resp.get('focus', 'dataset')}:\n\n{resp.get('insights', 'No insights found.')}",
        "trace": resp.get('trace', []),
        "datasets": {
            "insights_target": {
                "dataset_id": "original",
                "url": dataset_url,
                "tool_name": "generate_dataset_insights",
                "description": "Dataset analyzed for insights"
            }
        }
    }
    return formatted


# ==============================================================================
# TOOL 16: JOIN SERVICE (from VulChat)
# ==============================================================================

def join_datasets(dataset_urls: list, user_id: str, user_specification: str) -> str:
    """
    Join 2-3 datasets on common columns.
    The service agent determines join keys and type (inner/left/right/outer).
    Returns a new merged dataset.
    """
    payload = {
        "dataset_urls": dataset_urls,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{JOIN_URL}/join", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
    
    formatted = {
        "summary": f"Join complete. Summary: {resp.get('summary')}. Rows: {resp.get('row_count')}.",
        "trace": resp.get('trace', []),
        "datasets": {}
    }
    if resp.get("dataset_url"):
         formatted["datasets"]["joined_output"] = {
             "dataset_id": resp.get("dataset_id", "unknown"),
             "url": resp.get("dataset_url"),
             "tool_name": "join_datasets",
             "description": "Dataset resulting from joining multiple datasets"
         }
    return formatted


# ==============================================================================
# TOOL 17: CODEBOX SERVICE 
# ==============================================================================

def process_codebox(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Fallback tool for open-ended data operations that aren't fulfilled by other tools.
    Generates and executes python code on the dataset using an LLM.
    Use this when the user asks for complex data engineering, specific column calculations,
    or arbitrary data manipulation steps that existing dedicated services don't cover.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{CODEBOX_URL}/process", payload)
    if resp.get("error"):
        return {"error": resp["error"]}
        
    return resp


# ==============================================================================
# TOOL REGISTRY - For Planner Discovery
# ==============================================================================

TOOL_REGISTRY = [
    # ─────────────────────────────────────────────────────────────────────────
    # 1. BALANCING SERVICE - Class distribution correction
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "balance_dataset",
        "description": (
            "Correct class imbalance in a dataset by oversampling minority classes or undersampling majority classes. "
            "ONLY USE THIS TOOL IF THE USER EXPLICITLY ASKS TO BALANCE OR FIX THE CLASS DISTRIBUTION OR UPSAMPLE/DOWNSAMPLE a column. "
            "DO NOT use this tool for general data generation, extending the dataset overall, or adding new columns. "
            "Supports strategies: simple oversampling, SMOTE (synthetic minority oversampling), TabuDiff (deep learning), hybrid. "
            "Args: dataset_url (GCS URL), user_id, user_specification (target column, preferred strategy, quality vs speed preference)."
        ),
        "func": balance_dataset
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 2. COLUMN LLM ADDER - AI-generated column creation
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "add_column_with_llm",
        "description": (
            "Add a new TEXT/CATEGORICAL column to the dataset using LLM-based value generation. "
            "CRITICAL LIMITATION: This tool ONLY works for text generation or simple categorization. "
            "DO NOT USE THIS TOOL IF THE USER ASKS FOR SPECIFIC MATHEMATICAL LOGIC, ARITHMETIC (e.g., adding/multiplying columns), OR NUMERIC CALCULATIONS. "
            "If the request involves complex or specific logical calculations, YOU MUST USE THE 'process_codebox' TOOL INSTEAD! "
            "Args: dataset_url, user_id, user_specification (new column name, logic for generating values, example outputs)."
        ),
        "func": add_column_with_llm
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 3. GENERATOR SERVICE - Synthetic data generation (UNIFIED)
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "generate_synthetic_data",
        "description": (
            "Generate completely new, synthetic rows meant to replace the original dataset, preserving statistical distributions. "
            "ONLY USE THIS TOOL IF THE USER WANTS TO CREATE A BRAND NEW SYNTHETIC DATASET OR MOCK DATASET. "
            "DO NOT use this tool to just add a few rows (use extend_dataset) or to fill missing values (use impute_missing). "
            "Models available: CTGAN (tabular GAN), TVAE (variational autoencoder), TabuDiff (diffusion model), Copula (statistical). "
            "Automatically selects best model based on dataset size. Returns synthetic dataset URL. "
            "Args: dataset_url, user_id, user_specification (model type preference, number of rows, quality level)."
        ),
        "func": generate_synthetic_data
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 4. IMPUTER SERVICE - Missing value handling
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "impute_missing",
        "description": (
            "Fill in missing values (NaN, null, empty strings) in an existing dataset using intelligent imputation. "
            "ONLY USE THIS TOOL FOR FILLING EXISTING BLANKS OR NANS. "
            "DO NOT use this to guess missing columns or create new data logic. "
            "Strategies: mean/median/mode (simple), KNN (neighbor-based), iterative (MICE), deep learning. "
            "Args: dataset_url, user_id, user_specification (strategy preference, columns to focus on)."
        ),
        "func": impute_missing
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 5. MODELING SERVICE - ML model training and prediction
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "train_prediction_model",
        "description": (
            "Train a machine learning model for classification or regression. "
            "Auto-selects best model type (RandomForest, XGBoost, LightGBM, LogisticRegression, etc.). "
            "Returns model artifact that can be used for predictions. "
            "Args: dataset_url, user_id, user_specification (target column, task type, metric to optimize)."
        ),
        "func": train_prediction_model
    },
    {
        "name": "predict_with_model",
        "description": (
            "Make predictions on new data using a trained model. "
            "Use after train_prediction_model has created a model. "
            "Args: model_id (from train_prediction_model), dataset_url (data to predict on), user_id."
        ),
        "func": predict_with_model
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 6. OUTLIER DETECTOR SERVICE - Anomaly detection
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "detect_outliers",
        "description": (
            "Identify and optionally handle existing outliers/anomalies in a dataset's numeric columns. "
            "ONLY USE THIS TOOL IF THE USER ASKS EXPLICITLY ABOUT FINDING OR REMOVING OUTLIERS, ANOMALIES, OR WEIRD VALUES. "
            "DO NOT use this to fix misspelled strings or logical errors. "
            "Methods: IQR (interquartile range), Z-score, Isolation Forest, Local Outlier Factor. "
            "Can flag, remove, or cap outliers based on user preference. "
            "Args: dataset_url, user_id, user_specification (detection method, handling action, columns to check)."
        ),
        "func": detect_outliers
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 7. PRIVACY EVALUATOR SERVICE - Privacy risk assessment
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "evaluate_privacy",
        "description": (
            "Assess privacy risks of synthetic data compared to real data. "
            "Checks for: membership inference risk, attribute inference risk, re-identification risk. "
            "Returns risk scores and recommendations. "
            "Args: real_dataset_url, synthetic_dataset_url, user_id."
        ),
        "func": evaluate_privacy
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 8. PROFILE SERVICE - Data profiling and quality evaluation
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "profile_dataset",
        "description": (
            "Generate comprehensive statistics and profile of a dataset. "
            "Includes: column types, distributions, missing values, correlations, PII detection. "
            "Use for initial data exploration and understanding. "
            "Args: dataset_url, user_id."
        ),
        "func": profile_dataset
    },
    {
        "name": "evaluate_synthetic_quality",
        "description": (
            "Compare quality of synthetic data against original real data. "
            "Metrics: statistical similarity, column correlation, distribution matching. "
            "Use after generating synthetic data to verify quality. "
            "Args: real_dataset_url, synthetic_dataset_url."
        ),
        "func": evaluate_synthetic_quality
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 9. ROW EXTENSION SERVICE - Dataset augmentation
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "extend_dataset",
        "description": (
            "Expand a dataset by generating additional synthetic rows that match the original distribution and appending them. "
            "ONLY USE THIS TOOL IF THE USER SPECIFICALLY WANTS TO ADD MORE SYNTHETIC ROWS TO THEIR EXISTING DATA. "
            "DO NOT use this tool if the user wants to add new COLUMNS (use add_column_with_llm or process_codebox). "
            "Useful for: increasing training data size, handling small datasets. "
            "Args: dataset_url, user_id, user_specification (number of rows to add, constraints)."
        ),
        "func": extend_dataset
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 10. VISUALIZATION SERVICE - Chart and plot generation
    # ─────────────────────────────────────────────────────────────────────────
    {
            "name": "visualize_dataset",
        "description": (
            "Create visualizations and charts from dataset. "
            "ONLY USE THIS TOOL TO DRAW, PLOT, OR VISUALIZE DATA INTO PIXELS. DO NOT use this to compute raw tabular values. "
            "Types: histogram, scatter, correlation, box plot, pie, bar, distribution comparison. "
            "Can set user_specification to 'generate all charts' to create a comprehensive suite of visualizations at once. "
            "Returns image artifact(s) (JPG/PNG). "
            "Args: dataset_url, user_id, user_specification (chart type, columns to visualize, title, flavors)."
        ),
        "func": visualize_dataset
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 11. EDA SERVICE — Exploratory Data Analysis (from VulChat)
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "analyze_dataset_eda",
        "description": (
            "Perform comprehensive exploratory data analysis on a dataset. "
            "Includes: summary statistics, correlation analysis, distribution analysis, outlier detection (IQR), "
            "hypothesis testing (t-test), normality test (Shapiro-Wilk), and natural language narrative insights. "
            "The service agent decides which analyses to run based on the user request. "
            "Args: dataset_url, user_id, user_specification (what to analyze, e.g. 'full overview', 'check outliers', 'test normality')."
        ),
        "func": analyze_dataset_eda
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 12. SQL SERVICE — Natural language SQL queries (from VulChat)
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "query_dataset_sql",
        "description": (
            "Execute a natural language query against a dataset using SQL. "
            "ONLY USE THIS TOOL IF THE USER ASKS A QUESTION THAT REQUIRES FILTERING, AGGREGATING, OR EXTRACTING DATA (e.g., 'What is the average X where Y > 10?'). "
            "DO NOT use this tool if the user wants to permanently ADD new columns to the dataset or permanently MODIFY existing values. "
            "Translates the user's request into a SQL query and executes it via DuckDB. "
            "Safe — blocks DROP/DELETE/UPDATE commands. Returns SQL results. "
            "Args: dataset_url, user_id, user_specification (the question or query)."
        ),
        "func": query_dataset_sql
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 13. PII SERVICE — PII detection and sanitization (from VulChat)
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "detect_pii",
        "description": (
            "Detect PII (personally identifiable information) columns in a dataset. "
            "Analyzes the data and column names to find sensitive info like names, emails, SSNs. "
            "Args: dataset_url, user_id."
        ),
        "func": detect_pii
    },
    {
        "name": "sanitize_pii",
        "description": (
            "Remove all PII columns from a dataset to make it safe for sharing or generation. "
            "Returns a new sanitized dataset. "
            "Args: dataset_url, user_id, user_specification (optional constraints)."
        ),
        "func": sanitize_pii
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 14. INSIGHTS SERVICE — Narrative business insights (from VulChat)
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "generate_dataset_insights",
        "description": (
            "Generate narrative business intelligence and insights from a dataset. "
            "Uses an LLM to explain trends, highlight anomalies, and provide actionable recommendations. "
            "Args: dataset_url, user_id, user_specification (what to focus the insights on)."
        ),
        "func": generate_dataset_insights
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 15. JOIN SERVICE — Multi-dataset merging (from VulChat)
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "join_datasets",
        "description": (
            "Join or merge 2 or 3 datasets together based on common columns. "
            "Automatically determines the best join keys if not specified. "
            "Args: dataset_urls (list of URLs), user_id, user_specification (join type e.g. 'left', 'inner' and specific keys if needed)."
        ),
        "func": join_datasets
    },

    # ─────────────────────────────────────────────────────────────────────────
    # ─────────────────────────────────────────────────────────────────────────
    # 16. CODEBOX SERVICE — Python code execution fallback
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "process_codebox",
        "description": (
            "Fallback tool for open-ended data operations that aren't fulfilled strictly by other tools. "
            "Generates and executes custom python code on the dataset using an LLM. "
            "CRITICAL: USE THIS TOOL WHENEVER THE USER ASKS TO: "
            "1. Perform mathematical operations on columns (add, subtract, multiply, calculate means across rows). "
            "2. Create new columns based on complex logic or arithmetic. "
            "3. Format text, split strings, or manipulate date strings in existing columns. "
            "4. Perform arbitrary data manipulation steps that existing dedicated services don't cover perfectly. "
            "Args: dataset_url, user_id, user_specification (detailed instructions of data operations)."
        ),
        "func": process_codebox
    }
]

