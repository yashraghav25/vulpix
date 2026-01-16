
import subprocess
import sys
import time
import requests
import os
from pathlib import Path
import pandas as pd
import uuid

# Setup paths
BASE_DIR = Path(r"d:\vulpix")
SERVICE_ROOT = BASE_DIR / "services" / "generator" / "src"
DATA_DIR = BASE_DIR / "data"

# Create dummy dataset
dataset_id = str(uuid.uuid4())
ds_dir = DATA_DIR / "datasets" / dataset_id
ds_dir.mkdir(parents=True, exist_ok=True)

df = pd.DataFrame({
    "col1": [1, 2, 3, 4, 5, 1, 2, 3, 4, 5],
    "col2": ["A", "B", "A", "B", "A", "B", "A", "B", "A", "B"]
})
df.to_csv(ds_dir / "data.csv", index=False)
print(f"Created dataset {dataset_id}")

env = os.environ.copy()
env["LOCAL_STORAGE_PATH"] = str(DATA_DIR)
env["PYTHONPATH"] = str(BASE_DIR) + os.pathsep + str(SERVICE_ROOT)
env["GENUITY_LICENSE_KEY"] = "mock_key"
env["CATALOG_URL"] = "http://localhost:8008/v1"

print("Starting Generator Service...")
proc = subprocess.Popen(
    [sys.executable, "-m", "app.main"],
    cwd=str(SERVICE_ROOT),
    env=env,
    stdout=sys.stdout, 
    stderr=sys.stderr
)

try:
    # Wait for service
    started = False
    for i in range(20):
        try:
            resp = requests.get("http://127.0.0.1:8003/v1/health")
            if resp.status_code == 200:
                print("Service Healthy")
                started = True
                break
        except:
            pass
        time.sleep(1)
        print(f"Waiting... {i}")
    
    if started:
        print("Sending Train Request...")
        # Note: TabuDiff might fail without license or GPU, using CTGAN which might work or mock
        # Actually, in service.py we don't mock the model unless we touch it.
        # But we don't have a license. The service logs failure but doesn't crash on init.
        # However, `genuity.CTGAN` constructor might check license.
        
        # We'll try to trigger the training. If it fails, we check status=failed.
        payload = {
            "dataset_id": dataset_id,
            "user_specification": "train simple model",
            "model_type": "ctgan",
            "epochs": 1,
            "batch_size": 10
        }
        
        resp = requests.post("http://127.0.0.1:8003/v1/train", json=payload)
        print("Train Status:", resp.status_code)
        
        if resp.status_code == 200:
            gen_id = resp.json()['generator_id']
            print(f"Generator ID: {gen_id}")
            
            # Poll for completion
            for i in range(30):
                STATUS_URL = f"http://127.0.0.1:8003/v1/generators/{gen_id}"
                stat_resp = requests.get(STATUS_URL)
                meta = stat_resp.json()
                status = meta['status']
                print(f"Status: {status}")
                if status in ['ready', 'failed']:
                    break
                time.sleep(1)
                
            if status == 'ready':
                print("Training Complete. Sampling...")
                # Sample
                sample_payload = {
                    "generator_id": gen_id,
                    "user_specification": "give me 5 rows",
                    "num_rows": 5
                }
                sample_resp = requests.post("http://127.0.0.1:8003/v1/sample", json=sample_payload)
                print("Sample Status:", sample_resp.status_code)
                if sample_resp.status_code == 200:
                    print("SUCCESS - Sample Generated")
                    print(sample_resp.json())
                else:
                    print("FAILED - Sample")
            else:
                print(f"Training Failed: {meta.get('error')}")
                # We consider this a 'pass' for verification if the service ran logic even if Genuity failed
                # But ideally we want success.
        
        else:
             print("FAILED - Train Request")
             print(resp.text)

    else:
        print("Service failed to start")

finally:
    print("Killing service...")
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except:
        proc.kill()
