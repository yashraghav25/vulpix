"""Tool Definitions wrapping Microservices"""
import os
import requests
import logging
from typing import Dict, Any, Optional, List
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
CATALOG_URL = os.getenv("CATALOG_URL", "http://catalog:8008/v1")
DISCOVERY_URL = os.getenv("DISCOVERY_URL", "http://discovery-agent:8015/v1")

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

@tool
def list_datasets() -> str:
    """List all available datasets in the catalog. Returns a summary string."""
    resp = _get(f"{CATALOG_URL}/datasets")
    if "error" in resp:
        return f"Error listing datasets: {resp['error']}"
    
    datasets = resp if isinstance(resp, list) else []
    if not datasets:
        return "No datasets found in catalog."
        
    summary = "Available Datasets:\n"
    for ds in datasets:
        summary += f"- ID: {ds.get('dataset_id')}, Name: {ds.get('name')}, Rows: {ds.get('row_count')}\n"
    return summary

@tool
def search_datasets(query: str = None, tags: List[str] = None) -> str:
    """Search for datasets by name or tags."""
    payload = {"query": query, "tags": tags}
    resp = _post(f"{CATALOG_URL}/search", payload)
    if "error" in resp:
        return f"Error searching: {resp['error']}"
    return str(resp)

@tool
def get_dataset_info(dataset_id: str) -> str:
    """Get detailed info about a specific dataset."""
    resp = _get(f"{CATALOG_URL}/datasets/{dataset_id}")
    if "error" in resp:
        return f"Error details: {resp['error']}"
    return str(resp)

@tool
def ingest_from_url(url: str, name: str = None) -> str:
    """Ingest a dataset from a public URL (CSV/Parquet)."""
    payload = {"url": url, "name": name}
    resp = _post(f"{INGESTION_URL}/ingest_url", payload)
    if "error" in resp:
        return f"Error ingestion: {resp['error']}"
    return f"Ingested. ID: {resp['dataset_id']}, Rows: {resp['row_count']}"

@tool
def balance_dataset(dataset_id: str, target_column: str, user_specification: str) -> str:
    """Balance a dataset's target column based on user specification."""
    payload = {
        "dataset_id": dataset_id,
        "target_column": target_column,
        "user_specification": user_specification
    }
    resp = _post(f"{BALANCING_URL}/balance", payload)
    if "error" in resp:
        return f"Error balancing: {resp['error']}"
    return f"Success. Balanced Dataset ID: {resp['dataset_id']}. New Counts: {resp['new_counts']}"

@tool
def impute_missing(dataset_id: str, user_specification: str) -> str:
    """Impute missing values based on user specification."""
    payload = {"dataset_id": dataset_id, "user_specification": user_specification}
    resp = _post(f"{IMPUTER_URL}/impute", payload)
    if "error" in resp:
        return f"Error imputing: {resp['error']}"
    return f"Imputation Configured. New Dataset ID: {resp.get('imputed_dataset_id', 'unknown')}. Cells imputed: {resp.get('cells_imputed')}"

@tool
def add_column_with_llm(dataset_id: str, new_column_name: str, user_specification: str) -> str:
    """Add a new column based on user specification."""
    payload = {
        "dataset_id": dataset_id,
        "new_column_name": new_column_name,
        "user_specification": user_specification
    }
    resp = _post(f"{COLUMN_LLM_URL}/columns", payload)
    if "error" in resp:
        return f"Error adding column: {resp['error']}"
    return f"Success. New Column '{new_column_name}' added. New Dataset ID: {resp.get('dataset_id')}"

@tool
def detect_outliers(dataset_id: str, user_specification: str) -> str:
    """Detect outliers based on user specification."""
    payload = {
        "dataset_id": dataset_id,
        "user_specification": user_specification
    }
    resp = _post(f"{OUTLIER_URL}/detect", payload)
    if "error" in resp:
        return f"Error detecting outliers: {resp['error']}"
    return f"Detected {resp['outlier_count']} outliers. Flagged Dataset ID: {resp['flagged_dataset_id']}"

@tool
def compose_datasets(dataset_ids: List[str], user_specification: str) -> str:
    """Join or Concat datasets based on user specification."""
    payload = {
        "dataset_ids": dataset_ids,
        "user_specification": user_specification
    }
    resp = _post(f"{COMPOSER_URL}/compose", payload)
    if "error" in resp:
        return f"Error composing: {resp['error']}"
    return f"Composition successful. New Dataset ID: {resp.get('dataset_id')}"

@tool
def train_generator(dataset_id: str, user_specification: str) -> str:
    """Train a synthetic data generator based on user specification."""
    payload = {
        "dataset_id": dataset_id,
        "user_specification": user_specification
    }
    resp = _post(f"{GENERATOR_URL}/train", payload)
    if "error" in resp:
        return f"Error training: {resp['error']}"
    return f"Training started. Generator ID: {resp['generator_id']}"

@tool
def check_generator_status(generator_id: str) -> str:
    """Check if a generator model is finished training."""
    resp = _get(f"{GENERATOR_URL}/generators/{generator_id}")
    if "error" in resp:
        return f"Error checking status: {resp['error']}"
    return f"Status: {resp.get('status')}. Message: {resp.get('message', '')}"

@tool
def sample_generator(generator_id: str, user_specification: str) -> str:
    """Sample rows from a trained generator based on user specification."""
    payload = {
        "generator_id": generator_id,
        "user_specification": user_specification
    }
    resp = _post(f"{GENERATOR_URL}/sample", payload)
    if "error" in resp:
        return f"Error sampling: {resp['error']}"
    return f"Sampled successfully. New Dataset ID: {resp['dataset_id']}"

@tool
def profile_full_dataset(dataset_id: str) -> str:
    """Get detailed profile statistics and PII scan for a dataset."""
    payload = {"dataset_id": dataset_id}
    resp = _post(f"{PROFILE_URL}/profile", payload)
    if "error" in resp:
        return f"Error profiling: {resp['error']}"
    pii = resp.get("pii_detected", False)
    cols = resp.get("columns", [])
    return f"Rows: {resp.get('row_count')}. PII Detected: {pii}. Columns: {len(cols)}. Summary available."

@tool
def evaluate_datasets(real_dataset_id: str, synthetic_dataset_id: str) -> str:
    """Compare quality of synthetic data vs real data."""
    payload = {
        "real_dataset_id": real_dataset_id,
        "synthetic_dataset_id": synthetic_dataset_id
    }
    resp = _post(f"{PROFILE_URL}/evaluate", payload)
    if "error" in resp:
        return f"Error evaluating: {resp['error']}"
    return f"Overall Quality Score: {resp.get('overall_score', 0):.4f}. Metrics: {resp.get('metrics')}"

@tool
def check_privacy(dataset_id: str) -> str:
    """Check privacy risk of a dataset (basic check)."""
    payload = {"dataset_id": dataset_id}
    resp = _post(f"{PROFILE_URL}/privacy_check", payload)
    if "error" in resp:
        return f"Error checking privacy: {resp['error']}"
    return f"Privacy Risk Score: {resp.get('risk_score')} (0=Low, 1=High). Details: {resp.get('privacy_metrics')}"

@tool
def visualize_dataset(dataset_id: str, user_specification: str) -> str:
    """Generate a visualization (chart) based on user specification."""
    payload = {
        "dataset_id": dataset_id,
        "user_specification": user_specification
    }
    resp = _post(f"{VISUALIZATION_URL}/visualize", payload)
    if "error" in resp:
        return f"Error visualizing: {resp['error']}"
    return f"Visualization created. ID: {resp.get('visualization_id')}. Type: {resp.get('chart_type')}"

@tool
def train_prediction_model(dataset_id: str, target_column: str, user_specification: str) -> str:
    """Train a predictive model (AutoML) based on user specification."""
    payload = {
        "dataset_id": dataset_id,
        "target_column": target_column,
        "user_specification": user_specification
    }
    resp = _post(f"{MODELING_URL}/train", payload)
    if "error" in resp:
        return f"Error training model: {resp['error']}"
    return f"Model trained. ID: {resp['model_id']}. Metrics: {resp.get('metrics')}"

@tool
def predict_with_model(model_id: str, data: List[Dict[str, Any]]) -> str:
    """Make predictions using a trained model. data: list of records."""
    payload = {"model_id": model_id, "data": data}
    resp = _post(f"{MODELING_URL}/predict", payload)
    if "error" in resp:
        return f"Error predicting: {resp['error']}"
    return f"Predictions: {resp['predictions']}"

@tool
def extend_dataset(dataset_id: str, user_specification: str) -> str:
    """Extend dataset size based on user specification."""
    payload = {
        "dataset_id": dataset_id,
        "user_specification": user_specification
    }
    resp = _post(f"{EXTENSION_URL}/extend", payload)
    if "error" in resp:
        return f"Error extending: {resp['error']}"
    return f"Dataset extended. New ID: {resp['extended_dataset_id']}. Added {resp['augmented_rows']} rows."

@tool
def discover_datasets(query: str, user_specification: str) -> str:
    """Search for external datasets based on query and intent."""
    payload = {"query": query, "user_specification": user_specification}
    resp = _post(f"{DISCOVERY_URL}/discover", payload)
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Found datasets: {resp['results']}"

@tool
def evaluate_privacy_risks(real_dataset_id: str, synthetic_dataset_id: str) -> str:
    """Deep privacy evaluation of synthetic data."""
    payload = {
        "real_dataset_id": real_dataset_id,
        "synthetic_dataset_id": synthetic_dataset_id
    }
    resp = _post(f"{PRIVACY_EVAL_URL}/evaluate", payload)
    if "error" in resp:
        return f"Error: {resp['error']}"
    return f"Privacy Assessment: Risk={resp.get('risk_level')}. Score={resp.get('privacy_score')}"

# Registry for the Planner
TOOL_REGISTRY = [
    {"name": "list_datasets", "description": "List available datasets.", "func": list_datasets},
    {"name": "search_datasets", "description": "Search by query/tags.", "func": search_datasets},
    {"name": "ingest_from_url", "description": "Ingest from URL.", "func": ingest_from_url},
    {"name": "get_dataset_info", "description": "Get dataset schema/details.", "func": get_dataset_info},
    {"name": "profile_full_dataset", "description": "Stat profile + PII check.", "func": profile_full_dataset},
    {"name": "balance_dataset", "description": "Balance classes. Args: dataset_id, target_column, user_specification.", "func": balance_dataset},
    {"name": "impute_missing", "description": "Fill missing values. Args: dataset_id, user_specification.", "func": impute_missing},
    {"name": "add_column_with_llm", "description": "Add new column with LLM. Args: dataset_id, new_column_name, user_specification.", "func": add_column_with_llm},
    {"name": "detect_outliers", "description": "Flag outliers. Args: dataset_id, user_specification.", "func": detect_outliers},
    {"name": "compose_datasets", "description": "Join/Concat datasets. Args: dataset_ids, user_specification.", "func": compose_datasets},
    {"name": "train_generator", "description": "Train synthetic model. Args: dataset_id, user_specification.", "func": train_generator},
    {"name": "check_generator_status", "description": "Check training status. Args: generator_id.", "func": check_generator_status},
    {"name": "sample_generator", "description": "Generate synthetic data. Args: generator_id, user_specification.", "func": sample_generator},
    {"name": "evaluate_datasets", "description": "Synthetic vs Real quality check. Args: real_dataset_id, synthetic_dataset_id.", "func": evaluate_datasets},
    {"name": "check_privacy", "description": "Basic privacy/PII check. Args: dataset_id.", "func": check_privacy},
    {"name": "visualize_dataset", "description": "Generate charts. Args: dataset_id, user_specification.", "func": visualize_dataset},
    {"name": "train_prediction_model", "description": "Train Predictive Model. Args: dataset_id, target_column, user_specification.", "func": train_prediction_model},
    {"name": "predict_with_model", "description": "Predict with model. Args: model_id, data.", "func": predict_with_model},
    {"name": "extend_dataset", "description": "Augment dataset. Args: dataset_id, user_specification.", "func": extend_dataset},
    {"name": "discover_datasets", "description": "Search external datasets. Args: query, user_specification.", "func": discover_datasets},
    {"name": "evaluate_privacy_risks", "description": "Deep privacy audit. Args: real_dataset_id, synthetic_dataset_id.", "func": evaluate_privacy_risks}
]
