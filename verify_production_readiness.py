import sys
import os
import io
import pandas as pd
import logging
from unittest.mock import MagicMock, patch

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("ProductionVerify")

# Paths to services
SERVICES_ROOT = r"d:\vulpix\services"
sys.path.append(os.path.join(SERVICES_ROOT, "generator", "src"))
sys.path.append(os.path.join(SERVICES_ROOT, "imputer", "src"))

# Import Services dynamic loading to avoid conflicts
import importlib.util

def load_service(name, path):
    spec = importlib.util.spec_from_file_location(f"{name}_service", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"app.core.{name}_service"] = module
    spec.loader.exec_module(module)
    return module

# Load Imputer Service Class
imputer_spec = importlib.util.spec_from_file_location("imputer_service", os.path.join(SERVICES_ROOT, "imputer", "src", "app", "core", "service.py"))
imputer_mod = importlib.util.module_from_spec(imputer_spec)
imputer_spec.loader.exec_module(imputer_mod)
ImputationService = imputer_mod.ImputerService

# Load Generator Service Class
gen_spec = importlib.util.spec_from_file_location("generator_service", os.path.join(SERVICES_ROOT, "generator", "src", "app", "core", "service.py"))
gen_mod = importlib.util.module_from_spec(gen_spec)
gen_spec.loader.exec_module(gen_mod)
GenerationService = gen_mod.GeneratorService


# DATASETS
DATASETS = {
    "data.csv": r"d:\vulpix\data.csv",
    "dataset_diperbaiki.csv": r"d:\vulpix\dataset_diperbaiki.csv",
    "wine_quality.csv": r"d:\vulpix\wine_quality_merged.csv"
}

# FILE MOCKER
def mock_requests(method, url, **kwargs):
    """Mock requests to serve local files"""
    # 1. Handle Downloads (GET)
    if method.upper() == "GET":
        filename = url.replace("gcs://", "")
        if filename in DATASETS:
            path = DATASETS[filename]
            logger.info(f"MOCK download: Reading {path}")
            if os.path.exists(path):
                with open(path, 'r') as f:
                    content = f.read()
                resp = MagicMock()
                resp.status_code = 200
                resp.text = content
                return resp
            else:
                logger.error(f"File not found: {path}")
                raise ValueError("File not found")
    
    # 2. Handle Uploads (POST)
    if method.upper() == "POST" and "upload" in url:
        logger.info(f"MOCK upload to {url}")
        # Log payload details
        data_body = kwargs.get("data", {})
        df_csv = data_body.get("data", "")
        fn = data_body.get("filename", "unknown")
        
        # Parse CSV to check quality
        try:
           df = pd.read_csv(io.StringIO(df_csv))
           logger.info(f"UPLOADED '{fn}': {len(df)} rows, {len(df.columns)} columns")
           if df.isnull().sum().sum() > 0:
               logger.warning(f"  -> Contains {df.isnull().sum().sum()} missing values!")
           else:
               logger.info("  -> Clean (0 missing values)")
        except:
            logger.warning("  -> Could not parse uploaded CSV")

        resp = MagicMock()
        resp.status_code = 200
        resp.json.return_value = {
            "dataset_id": f"mock_id_{fn}",
            "dataset_url": f"gcs://{fn}_processed"
        }
        return resp
    
    # Default fallthrough
    raise ValueError(f"Unhandled mock request: {method} {url}")


def run_verification():
    logger.info("Starting Production Verification...")
    
    # Initialize Services
    try:
        imputer = ImputationService()
        generator = GenerationService()
        logger.info("Services initialized successfully.")
    except Exception as e:
        logger.error(f"Service init failed: {e}")
        return

    # Mock requests globally for instances
    imputer._request_with_retry = mock_requests
    generator._request_with_retry = mock_requests
    
    # TEST 1: IMPUTER on data.csv (Auto)
    logger.info("\n--- TEST 1: Imputer on data.csv (Strategy: Auto) ---")
    try:
        res = imputer.impute_missing_values("gcs://data.csv", "user_test", strategy="auto")
        print(f"Result: {res['message']}")
        print(f"Summary: {res.get('summary')}")
        print(f"Trace: {res.get('trace')}")
    except Exception as e:
        logger.error(f"Test 1 Failed: {e}")

    # TEST 2: IMPUTER on wine_quality.csv (ML - Large dataset check)
    logger.info("\n--- TEST 2: Imputer on wine_quality.csv (Strategy: ML) ---")
    try:
        res = imputer.impute_missing_values("gcs://wine_quality.csv", "user_test", strategy="ml")
        print(f"Result: {res['message']}")
        print(f"Summary: {res.get('summary')}")
        trace_str = str(res.get('trace', []))
        if "large" in trace_str.lower() or "downgraded" in trace_str.lower():
            logger.info("SUCCESS: Large dataset handling triggered.")
    except Exception as e:
        logger.error(f"Test 2 Failed: {e}")

    # TEST 3: GENERATOR on dataset_diperbaiki.csv (CTGAN)
    logger.info("\n--- TEST 3: Generator on dataset_diperbaiki.csv (CTGAN) ---")
    try:
        # 1. Start Training
        gid = generator.start_training("gcs://dataset_diperbaiki.csv", "user_test", "ctgan")
        logger.info(f"Training started: ID {gid}")
        
        # 2. Train Synchronously
        generator.train_model(gid)
        
        # 3. Check Status
        status = generator.get_status(gid)
        logger.info(f"Training Status: {status['status']}")
        
        if status['status'] == 'failed':
            logger.error(f"Training Failed: {status.get('error')}")
            logger.info(f"Trace: {status.get('trace')}")
        else:
            logger.info("Training Success!")
            # 4. Generate Samples
            samples = generator.sample(gid, 50)
            logger.info(f"Generated {len(samples)} samples.")
            
    except Exception as e:
        logger.error(f"Test 3 Failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    run_verification()
