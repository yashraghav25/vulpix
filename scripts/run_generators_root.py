import sys
import os
import pandas as pd
import requests
from unittest.mock import MagicMock, patch

# Add src to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'services', 'generator', 'src'))
from app.core.service import GeneratorService

# Root Directory
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

def run_generators_local():
    print(f"Running Generators on CSVs in {ROOT_DIR}")
    
    # 1. Map Model to CSV
    # We have: data.csv, dataset_diperbaiki.csv, wine_quality_merged.csv
    tasks = [
        {"model": "ctgan", "file": "data.csv"},
        {"model": "tvae", "file": "dataset_diperbaiki.csv"},
        {"model": "tabudiff", "file": "wine_quality_merged.csv"}
    ]
    
    service = GeneratorService()
    
    # Mock Requests to read local file instead of URL
    def side_effect_get(url, timeout=120):
        # URL will be passed as "file:///..." or just filename
        filename = url.replace("file://", "")
        filepath = os.path.join(ROOT_DIR, filename)
        
        if not os.path.exists(filepath):
             # Fallback: maybe just filename passed
             filepath = os.path.join(ROOT_DIR, os.path.basename(url))
        
        print(f"  [MockNetwork] Reading local file: {filepath}")
        
        with open(filepath, 'r') as f:
            content = f.read()
            
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = content
        return mock_resp
    
    # Mock Upload to avoid real backend
    def side_effect_post(url, data=None, timeout=120):
        print(f"  [MockNetwork] Uploading result to {url}")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"dataset_id": "test_id", "dataset_url": "test_url"}
        return mock_resp

    with patch('app.core.service.requests.request') as mock_req:
        def side_effect_request(method, url, **kwargs):
            if method == "GET":
                return side_effect_get(url)
            elif method == "POST":
                return side_effect_post(url, kwargs.get('data'))
            return MagicMock()
            
        mock_req.side_effect = side_effect_request

        for task in tasks:
            model = task["model"]
            filename = task["file"]
            print(f"\n--- Running {model.upper()} on {filename} ---")
            
            try:
                # 1. Start Training
                gid = service.start_training(filename, "user_123", model, epochs=500) # Low epochs for speed
                print(f"  Job Started: {gid}")
                
                # 2. Train (Sync)
                service.train_model(gid)
                
                # 3. Check Status
                status = service.get_status(gid)
                print(f"  Training Status: {status['status']}")
                if status['status'] == 'failed':
                    print(f"  Error: {status['error']}")
                    if 'trace' in status:
                        print(f"  Trace: {status['trace']}")
                    continue
                
                print(f"  Summary: {status.get('summary')}")
                
                # 4. Generate Sample
                res = service.sample(gid, "user_123", num_rows=10)
                print(f"  Sampling Success: {res['rows_generated']} rows generated.")
                if 'trace' in res:
                    print(f"  Trace: {res['trace']}")

            except Exception as e:
                print(f"  FAILED: {e}")
                import traceback
                traceback.print_exc()

if __name__ == "__main__":
    run_generators_local()
