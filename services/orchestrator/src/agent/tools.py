"""Tool Definitions wrapping Microservices"""
import os
import requests
import logging
from typing import Dict, Any, Optional
from langchain_core.tools import tool

logger = logging.getLogger(__name__)

# Service URLs (configurable via env vars)
INGESTION_URL = os.getenv("INGESTION_URL", "http://ingestion:8001/v1")
PROFILE_URL = os.getenv("PROFILE_URL", "http://profile-service:8002/v1")
GENERATOR_URL = os.getenv("GENERATOR_URL", "http://generator:8003/v1")
BALANCING_URL = os.getenv("BALANCING_URL", "http://balancing:8005/v1")
COLUMN_LLM_URL = os.getenv("COLUMN_LLM_URL", "http://column-llm-adder:8006/v1")
IMPUTER_URL = os.getenv("IMPUTER_URL", "http://imputer:8007/v1")
OUTLIER_URL = os.getenv("OUTLIER_URL", "http://outlier-detector:8009/v1")
COMPOSER_URL = os.getenv("COMPOSER_URL", "http://composer:8004/v1")
VISUALIZATION_URL = os.getenv("VISUALIZATION_URL", "http://visualization-service:8010/v1")
MODELING_URL = os.getenv("MODELING_URL", "http://modeling:8011/v1")
EXTENSION_URL = os.getenv("EXTENSION_URL", "http://row-extension:8012/v1")
PRIVACY_EVAL_URL = os.getenv("PRIVACY_EVAL_URL", "http://privacy-evaluator:8013/v1")

# --- Helper ---
def _post(url: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    try:
        resp = requests.post(url, json=payload, timeout=60)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed to {url}: {e}")
        return {"error": str(e)}

def _get(url: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
    try:
        resp = requests.get(url, params=params, timeout=60)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        logger.error(f"Request failed to {url}: {e}")
        return {"error": str(e)}

# --- Tools ---

def list_datasets() -> str:
    """List all available datasets in the catalog. Returns a summary string."""
    resp = _get(f"{CATALOG_URL}/datasets")
    if "error" in resp:
        return f"Error listing datasets: {resp['error']}"
    
    # Format nicely for LLM
    datasets = resp if isinstance(resp, list) else []
    if not datasets:
        return "No datasets found in catalog."
        
    summary = "Available Datasets:\n"
    for ds in datasets:
        summary += f"- ID: {ds.get('dataset_id')}, Name: {ds.get('name')}, Rows: {ds.get('row_count')}\n"
    return summary

def search_datasets(query: str = None, tags: list = None) -> str:
    """Search for datasets by name or tags."""
    payload = {"query": query, "tags": tags}
    resp = _post(f"{CATALOG_URL}/search", payload)
    if "error" in resp:
        return f"Error searching: {resp['error']}"
    return str(resp)

def get_dataset_info(dataset_id: str) -> str:
    """Get detailed info about a specific dataset."""
    resp = _get(f"{CATALOG_URL}/datasets/{dataset_id}")
    if "error" in resp:
        return f"Error details: {resp['error']}"
    return str(resp)

def ingest_from_url(url: str, name: str = None) -> str:
    """Ingest a dataset from a public URL (CSV/Parquet)."""
    payload = {"url": url, "name": name}
    resp = _post(f"{INGESTION_URL}/ingest_url", payload)
    if "error" in resp:
        return f"Error ingestion: {resp['error']}"
    return f"Ingested. ID: {resp['dataset_id']}, Rows: {resp['row_count']}"

def balance_dataset(dataset_id: str, target_column: str, strategy: str = "simple_oversample") -> str:
    """Balance a dataset's target column. Strategies: 'smote', 'ctgan', 'simple_oversample'."""
    payload = {
        "dataset_id": dataset_id,
        "target_column": target_column,
        "strategy": strategy
    }
    resp = _post(f"{BALANCING_URL}/balance", payload)
    if "error" in resp:
        return f"Error balancing: {resp['error']}"
    return f"Success. Balanced Dataset ID: {resp['dataset_id']}. New Counts: {resp['new_counts']}"

def impute_missing(dataset_id: str, strategy: str = "auto") -> str:
    """Impute missing values. strategy: 'auto', 'mean', 'median', 'mode', 'ml'."""
    payload = {"dataset_id": dataset_id, "strategy": strategy}
    resp = _post(f"{IMPUTER_URL}/impute", payload)
    if "error" in resp:
        return f"Error imputing: {resp['error']}"
    return f"Imputation Configured. New Dataset ID: {resp.get('imputed_dataset_id', 'unknown')}. Cells imputed: {resp.get('cells_imputed')}"

def add_column_with_llm(dataset_id: str, new_column_name: str, description: str, column_type: str = "text") -> str:
    """Add a new column using LLM or formula. column_type: 'text', 'numeric', 'categorical'."""
    payload = {
        "dataset_id": dataset_id,
        "new_column_name": new_column_name,
        "new_column_description": description,
        "column_type": column_type
    }
    resp = _post(f"{COLUMN_LLM_URL}/columns", payload)
    if "error" in resp:
        return f"Error adding column: {resp['error']}"
    return f"Success. New Column '{new_column_name}' added. New Dataset ID: {resp}"

def detect_outliers(dataset_id: str, method: str = "zscore") -> str:
    """Detect outliers using 'iqr', 'zscore', or 'isolation_forest'."""
    payload = {
        "dataset_id": dataset_id,
        "method": method
    }
    resp = _post(f"{OUTLIER_URL}/detect", payload)
    if "error" in resp:
        return f"Error detecting outliers: {resp['error']}"
    return f"Detected {resp['outlier_count']} outliers. Flagged Dataset ID: {resp['flagged_dataset_id']}"

def compose_datasets(operation: str, dataset_ids: list, join_config: dict = None) -> str:
    """Join or Concat datasets. operation: 'join' or 'concat'."""
    payload = {"operation_type": operation}
    if operation == "concat":
        payload["concat_config"] = {"dataset_ids": dataset_ids, "axis": 0}
    elif operation == "join":
        payload["join_config"] = join_config
        
    resp = _post(f"{COMPOSER_URL}/compose", payload)
    if "error" in resp:
        return f"Error composing: {resp['error']}"
    return f"Composition successful. New Dataset ID: {resp}"

def train_generator(dataset_id: str, model_type: str = "ctgan", epochs: int = 10, batch_size: int = 300) -> str:
    """Train a synthetic data generator. model_type: 'ctgan', 'copula', 'tvae', 'tabudiff', 'masked_predictor'."""
    payload = {
        "dataset_id": dataset_id,
        "model_type": model_type,
        "epochs": epochs,
        "batch_size": batch_size
    }
    resp = _post(f"{GENERATOR_URL}/train", payload)
    if "error" in resp:
        return f"Error training: {resp['error']}"
    return f"Training started. Generator ID: {resp['generator_id']}"

def check_generator_status(generator_id: str) -> str:
    """Check if a generator model is finished training."""
    resp = _get(f"{GENERATOR_URL}/generators/{generator_id}")
    if "error" in resp:
        return f"Error checking status: {resp['error']}"
    return f"Status: {resp.get('status')}. Message: {resp.get('message', '')}"

def sample_generator(generator_id: str, num_rows: int) -> str:
    """Sample rows from a trained generator."""
    payload = {
        "generator_id": generator_id,
        "num_rows": num_rows
    }
    resp = _post(f"{GENERATOR_URL}/sample", payload)
    if "error" in resp:
        return f"Error sampling: {resp['error']}"
    return f"Sampled {num_rows} rows. New Dataset ID: {resp['dataset_id']}"

def profile_full_dataset(dataset_id: str) -> str:
    """Get detailed profile statistics and PII scan for a dataset."""
    payload = {"dataset_id": dataset_id}
    resp = _post(f"{PROFILE_URL}/profile", payload)
    if "error" in resp:
        return f"Error profiling: {resp['error']}"
    summary = resp.get("summary_stats", {})
    pii = resp.get("pii_detected", False)
    cols = resp.get("columns", [])
    return f"Rows: {resp.get('row_count')}. PII Detected: {pii}. Columns: {len(cols)}. Summary available."

def evaluate_datasets(real_dataset_id: str, synthetic_dataset_id: str) -> str:
    """Compare quality of synthetic data vs real data."""
    payload = {
        "real_dataset_id": real_dataset_id,
        "synthetic_dataset_id": synthetic_dataset_id
    }
    resp = _post(f"{PROFILE_URL}/evaluate", payload)
    if "error" in resp:
        return f"Error evaluating: {resp['error']}"
    return f"Overall Quality Score: {resp['overall_score']:.4f}. Metrics: {resp['metrics']}"

def check_privacy(dataset_id: str) -> str:
    """Check privacy risk of a dataset (basic check)."""
    payload = {
        "dataset_id": dataset_id
    }
    resp = _post(f"{PROFILE_URL}/privacy_check", payload)
    if "error" in resp:
        return f"Error checking privacy: {resp['error']}"
    return f"Privacy Risk Score: {resp['risk_score']} (0=Low, 1=High). Details: {resp['privacy_metrics']}"

# --- New Tools ---

def visualize_dataset(dataset_id: str, chart_type: str = "auto", columns: list = None) -> str:
    """
    Generate a visualization (chart) for a dataset.
    chart_type: 'auto', 'histogram', 'scatter', 'bar', 'correlation', 'boxplot'.
    Returns metadata about the generated chart.
    """
    payload = {
        "dataset_id": dataset_id,
        "chart_type": chart_type,
        "columns": columns
    }
    resp = _post(f"{VISUALIZATION_URL}/visualize", payload)
    if "error" in resp:
        return f"Error visualizing: {resp['error']}"
    return f"Visualization created. Type: {resp['chart_type']}. Path: {resp['storage_path']}"

def generate_dataset_report(dataset_id: str) -> str:
    """
    Generate a comprehensive AI report for the dataset with multiple graphs.
    Returns the report path and summary.
    """
    resp = _post(f"{VISUALIZATION_URL}/report", {"dataset_id": dataset_id})
    if "error" in resp:
        return f"Error generating report: {resp['error']}"
    return f"Report Generated. ID: {resp['report_id']}. Charts: {resp.get('charts_generated')}. Analysis: {resp.get('analysis_preview')}"

def train_prediction_model(dataset_id: str, target_column: str, task_type: str = "classification", model_type: str = "xgboost") -> str:
    """
    Train a predictive model (AutoML).
    task_type: 'classification' or 'regression'.
    model_type: 'xgboost', 'random_forest'.
    Returns model metrics and ID.
    """
    payload = {
        "dataset_id": dataset_id,
        "target_column": target_column,
        "task_type": task_type,
        "model_type": model_type
    }
    resp = _post(f"{MODELING_URL}/train", payload)
    if "error" in resp:
        return f"Error training model: {resp['error']}"
    metrics = resp.get('metrics', {})
    return f"Model trained. ID: {resp['model_id']}. Metrics: {metrics}"

def predict_with_model(model_id: str, data: list) -> str:
    """
    Make predictions using a trained model.
    data: list of dictionaries representing rows.
    """
    payload = {
        "model_id": model_id,
        "data": data
    }
    resp = _post(f"{MODELING_URL}/predict", payload)
    if "error" in resp:
        return f"Error predicting: {resp['error']}"
    return f"Predictions: {resp['predictions']}"

def extend_dataset(dataset_id: str, target_size: int, method: str = "bootstrap") -> str:
    """
    Extend dataset size using bootstrapping, noise, or generative models.
    method: 'bootstrap', 'noise', 'hybrid', 'generator'.
    """
    payload = {
        "dataset_id": dataset_id,
        "target_size": target_size,
        "method": method
    }
    resp = _post(f"{EXTENSION_URL}/extend", payload)
    if "error" in resp:
        return f"Error extending: {resp['error']}"
    return f"Dataset extended. New ID: {resp['extended_dataset_id']}. Added {resp['augmented_rows']} rows."

def evaluate_privacy_risks(real_dataset_id: str, synthetic_dataset_id: str) -> str:
    """
    Deep privacy evaluation of synthetic data.
    """
    payload = {
        "real_dataset_id": real_dataset_id,
        "synthetic_dataset_id": synthetic_dataset_id
    }
    resp = _post(f"{PRIVACY_EVAL_URL}/evaluate", payload)
    if "error" in resp:
        return f"Error evaluating privacy: {resp['error']}"
    return f"Privacy Assessment: Risk={resp['risk_level']}. Score={resp['privacy_score']}. Recommendation: {resp['recommendation']}"


# Registry of available tools for the Planner
TOOL_REGISTRY = [
    {
        "name": "list_datasets",
        "description": "See what datasets are available.",
        "func": list_datasets
    },
    {
        "name": "search_datasets",
        "description": "Search datasets by text query or tags. Args: query, tags.",
        "func": search_datasets
    },
    {
        "name": "ingest_from_url",
        "description": "Download and ingest dataset from URL. Args: url, name(optional).",
        "func": ingest_from_url
    },
    {
        "name": "get_dataset_info",
        "description": "Get schema and details of a dataset.",
        "func": get_dataset_info
    },
    {
        "name": "profile_full_dataset",
        "description": "Get detailed stats and PII check for a dataset. Args: dataset_id.",
        "func": profile_full_dataset
    },
    {
        "name": "balance_dataset",
        "description": "Balance class distribution. Args: dataset_id, target_column, strategy (smote/ctgan).",
        "func": balance_dataset
    },
    {
        "name": "impute_missing",
        "description": "Fill missing values. Args: dataset_id, strategy (auto/mean/ml).",
        "func": impute_missing
    },
    {
        "name": "add_column_with_llm",
        "description": "Add a new column. Args: dataset_id, new_column_name, description, column_type (text/numeric).",
        "func": add_column_with_llm
    },
    {
        "name": "detect_outliers",
        "description": "Flag outliers. Args: dataset_id, method (iqr/zscore).",
        "func": detect_outliers
    },
    {
        "name": "compose_datasets",
        "description": "Join/Concat datasets. Args: operation (join/concat), dataset_ids (list), join_config (dict).",
        "func": compose_datasets
    },
    {
        "name": "train_generator",
        "description": "Train a synthetic model. Args: dataset_id, model_type (ctgan), epochs, batch_size.",
        "func": train_generator
    },
    {
        "name": "check_generator_status",
        "description": "Check if generator training is done. Args: generator_id.",
        "func": check_generator_status
    },
    {
        "name": "sample_generator",
        "description": "Generate synthetic data from a trained model. Args: generator_id, num_rows.",
        "func": sample_generator
    },
    {
        "name": "evaluate_datasets",
        "description": "Compare real vs synthetic dataset quality. Args: real_dataset_id, synthetic_dataset_id.",
        "func": evaluate_datasets
    },
    {
        "name": "check_privacy",
        "description": "Check privacy risk (PII, duplicates). Args: dataset_id.",
        "func": check_privacy
    },
    {
        "name": "visualize_dataset",
        "description": "Generate charts. Args: dataset_id, chart_type (auto/histogram/scatter/bar/correlation).",
        "func": visualize_dataset
    },
    {
        "name": "generate_dataset_report",
        "description": "Generate comprehensive report (AI analysis + graphs). Args: dataset_id.",
        "func": generate_dataset_report
    },
    {
        "name": "train_prediction_model",
        "description": "Train basic ML model (AutoML). Args: dataset_id, target_column, task_type (classification/regression).",
        "func": train_prediction_model
    },
    {
        "name": "predict_with_model",
        "description": "Predict using trained model. Args: model_id, data (list of records).",
        "func": predict_with_model
    },
    {
        "name": "extend_dataset",
        "description": "Augment dataset with bootstrap/noise. Args: dataset_id, target_size, method.",
        "func": extend_dataset
    },
    {
        "name": "evaluate_privacy_risks",
        "description": "Deep privacy evaluation (risk score, recommendation). Args: real_dataset_id, synthetic_dataset_id.",
        "func": evaluate_privacy_risks
    }
]
