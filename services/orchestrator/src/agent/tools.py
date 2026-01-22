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
        logger.error(f"Request failed to {url}: {e}")
        return {"error": str(e)}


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Dataset balanced. Summary: {resp.get('summary', 'No summary')}. Dataset ID: {resp.get('dataset_id')}. URL: {resp.get('dataset_url')}. New counts: {resp.get('new_counts', {})}. Trace: {resp.get('trace', [])}"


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Column added. Summary: {resp.get('summary', 'No summary')}. Dataset ID: {resp.get('dataset_id')}. URL: {resp.get('dataset_url')}. Trace: {resp.get('trace', [])}"


# ==============================================================================
# TOOL 3: GENERATOR SERVICE
# ==============================================================================

def train_generator(dataset_url: str, user_id: str, user_specification: str) -> str:
    """
    Train a synthetic data generator model.
    The service agent will select model type (CTGAN, TVAE, TabuDiff, Copula) and hyperparameters.
    """
    payload = {
        "dataset_url": dataset_url,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{GENERATOR_URL}/train", payload)
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Generator training started. Generator ID: {resp.get('generator_id')}. Status: {resp.get('status')}"


def sample_generator(generator_id: str, user_id: str, user_specification: str) -> str:
    """
    Generate synthetic data from a trained generator.
    The service agent will determine number of rows to generate.
    """
    payload = {
        "generator_id": generator_id,
        "user_id": user_id,
        "user_specification": user_specification
    }
    resp = _post(f"{GENERATOR_URL}/sample", payload)
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Data generated. Summary: {resp.get('summary', 'No summary')}. Dataset ID: {resp.get('dataset_id')}. URL: {resp.get('dataset_url')}. Rows: {resp.get('rows_generated')}. Trace: {resp.get('trace', [])}"


def check_generator_status(generator_id: str) -> str:
    """Check if generator training is complete."""
    resp = _get(f"{GENERATOR_URL}/generators/{generator_id}")
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Status: {resp.get('status')}. Progress: {resp.get('progress', 'N/A')}"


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Imputation complete. Dataset ID: {resp.get('dataset_id')}. URL: {resp.get('dataset_url')}. Cells imputed: {resp.get('cells_imputed')}"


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Model trained. Artifact ID: {resp.get('model_id')}. Artifact URL: {resp.get('model_url')}. Metrics: {resp.get('metrics')}"


def predict_with_model(model_id: str, dataset_url: str, user_id: str) -> str:
    """Make predictions using a trained model on new data."""
    payload = {
        "model_id": model_id,
        "dataset_url": dataset_url,
        "user_id": user_id
    }
    resp = _post(f"{MODELING_URL}/predict", payload)
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Predictions complete. Dataset ID: {resp.get('dataset_id')}. URL: {resp.get('dataset_url')}"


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Outlier detection complete. Dataset ID: {resp.get('dataset_id')}. URL: {resp.get('dataset_url')}. Outliers found: {resp.get('outlier_count')}"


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Privacy evaluation complete. Risk level: {resp.get('risk_level')}. Score: {resp.get('privacy_score')}. Details: {resp.get('metrics')}"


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    return (
        f"Profile complete. Rows: {resp.get('row_count')}. Columns: {resp.get('column_count')}. "
        f"PII detected: {resp.get('pii_detected', False)}. Missing: {resp.get('missing_percentage', 0):.1f}%"
    )


def evaluate_synthetic_quality(real_dataset_url: str, synthetic_dataset_url: str) -> str:
    """Compare synthetic data quality against real data."""
    payload = {
        "real_dataset_url": real_dataset_url,
        "synthetic_dataset_url": synthetic_dataset_url
    }
    resp = _post(f"{PROFILE_URL}/evaluate", payload)
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Quality evaluation complete. Overall score: {resp.get('overall_score', 0):.4f}. Metrics: {resp.get('metrics')}"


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Dataset extended. Summary: {resp.get('summary', 'No summary')}. Dataset ID: {resp.get('dataset_id')}. URL: {resp.get('dataset_url')}. Rows added: {resp.get('rows_added')}. Trace: {resp.get('trace', [])}"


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
    if "error" in resp:
        return f"Error: {resp['error']}"
    
    # Handle multiple artifacts (e.g. from 'all' mode)
    artifacts = resp.get('artifacts')
    if artifacts:
        # Format list of artifacts
        artifacts_desc = "; ".join([f"{a['type']} (ID: {a['artifact_id']})" for a in artifacts])
        return (
            f"Visualizations created. Mode: {resp.get('chart_type')}. "
            f"Summary: {resp.get('summary', 'No summary')}. "
            f"Artifacts Created: [{artifacts_desc}]. "
            f"Trace: {resp.get('trace', [])}"
        )

    metadata = resp.get('metadata', {})
    meta_str = f"Timestamp: {metadata.get('timestamp')}. Thread ID: {metadata.get('thread_id')}."
    
    return f"Visualization created. Summary: {resp.get('summary', 'No summary')}. Artifact ID: {resp.get('artifact_id')}. Artifact URL: {resp.get('artifact_url')}. Type: {resp.get('chart_type')}. {meta_str} Trace: {resp.get('trace', [])}"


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
            "Supports strategies: simple oversampling, SMOTE (synthetic minority oversampling), TabuDiff (deep learning), hybrid. "
            "Args: dataset_url (GCS URL), user_id, user_specification (describe target column, preferred strategy, quality vs speed preference)."
        ),
        "func": balance_dataset
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 2. COLUMN LLM ADDER - AI-generated column creation
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "add_column_with_llm",
        "description": (
            "Add a new column to the dataset using LLM-based value generation. "
            "Use when user wants to derive new features, categorize existing data, or generate synthetic attributes. "
            "Args: dataset_url, user_id, user_specification (new column name, logic for generating values, example outputs)."
        ),
        "func": add_column_with_llm
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 3. GENERATOR SERVICE - Synthetic data generation
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "train_generator",
        "description": (
            "Train a synthetic data generation model on a dataset. "
            "Models available: CTGAN (tabular GAN), TVAE (variational autoencoder), TabuDiff (diffusion model), Copula (statistical). "
            "After training, use sample_generator to create synthetic rows. "
            "Args: dataset_url, user_id, user_specification (model type preference, quality level, training time budget)."
        ),
        "func": train_generator
    },
    {
        "name": "sample_generator",
        "description": (
            "Generate synthetic data rows from a trained generator model. "
            "Use after train_generator has completed. Specify how many rows to generate. "
            "Args: generator_id (from train_generator), user_id, user_specification (number of rows, constraints, conditions)."
        ),
        "func": sample_generator
    },
    {
        "name": "check_generator_status",
        "description": (
            "Check if a generator model is still training or ready. "
            "Use when train_generator was started and you need to verify completion before sampling. "
            "Args: generator_id."
        ),
        "func": check_generator_status
    },

    # ─────────────────────────────────────────────────────────────────────────
    # 4. IMPUTER SERVICE - Missing value handling
    # ─────────────────────────────────────────────────────────────────────────
    {
        "name": "impute_missing",
        "description": (
            "Fill in missing values (NaN, null) in a dataset using intelligent imputation. "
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
            "Identify and optionally handle outliers/anomalies in a dataset. "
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
            "Expand a dataset by generating additional synthetic rows that match the original distribution. "
            "Useful for: increasing training data size, handling small datasets, privacy-preserving data sharing. "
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
            "Types: histogram, scatter, correlation, box plot, pie, bar, distribution comparison. "
            "Can set user_specification to 'generate all charts' to create a comprehensive suite of visualizations at once. "
            "Returns image artifact(s) (JPG/PNG). "
            "Args: dataset_url, user_id, user_specification (chart type, columns to visualize, title, flavors)."
        ),
        "func": visualize_dataset
    }
]

