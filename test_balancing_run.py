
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
SERVICE_ROOT = BASE_DIR / "services" / "balancing" / "src"
DATA_DIR = BASE_DIR / "data"
DATASETS_DIR = DATA_DIR / "datasets"

# Create dummy dataset
dataset_id = str(uuid.uuid4())
ds_dir = DATASETS_DIR / dataset_id
ds_dir.mkdir(parents=True, exist_ok=True)

df = pd.DataFrame({
    "feature": range(100),
    "target": ["A"]*90 + ["B"]*10
})
df.to_csv(ds_dir / "data.csv", index=False)
print(f"Created test dataset {dataset_id}")

env = os.environ.copy()
env["LOCAL_STORAGE_PATH"] = str(DATA_DIR)
env["PYTHONPATH"] = str(BASE_DIR) + os.pathsep + str(SERVICE_ROOT)

print("Starting Balancing Service...")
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
            resp = requests.get("http://127.0.0.1:8005/v1/health")
            if resp.status_code == 200:
                print("Service Healthy")
                started = True
                break
        except:
            pass
        time.sleep(1)
        print(f"Waiting... {i}")
    
    if started:
        print("Sending Balance Request (TabuDiff)...")
        payload = {
            "dataset_id": dataset_id,
            "target_column": "target",
            "user_specification": "balance using tabudiff"
        }
        
        # Note: Tool agent logic in routes.py usually handles 'user_specification' to decide strategy.
        # But we want to test the full flow including generic 'user_specification'.
        # The route calls `agent.analyze_and_decide`.
        
        resp = requests.post("http://127.0.0.1:8005/v1/balance", json=payload)
        print("Status:", resp.status_code)
        print("Response:", resp.json())
        
        if resp.status_code != 200:
             print("FAILED")
        else:
             print("SUCCESS")
             
    else:
        print("Service failed to start")

finally:
    print("Killing service...")
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except:
        proc.kill()
