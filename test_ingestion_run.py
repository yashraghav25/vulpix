
import subprocess
import sys
import time
import requests
import os
from pathlib import Path
import pandas as pd
import shutil

# Setup paths
BASE_DIR = Path(r"d:\vulpix")
SERVICE_ROOT = BASE_DIR / "services" / "ingestion" / "src"
DATA_DIR = BASE_DIR / "data"

# Create dummy CSV
test_csv_path = "test_ingestion_run.csv"
df = pd.DataFrame({
    "name": ["Alice", "Bob", "Charlie"],
    "age": [25, 30, 35],
    "city": ["NY", "SF", "LA"]
})
df.to_csv(test_csv_path, index=False)

env = os.environ.copy()
env["LOCAL_STORAGE_PATH"] = str(DATA_DIR)
env["PYTHONPATH"] = str(BASE_DIR) + os.pathsep + str(SERVICE_ROOT)
env["GENUITY_LICENSE_KEY"] = "mock_key" # Genuity needs a key, even if mock

# Ensure catalog URL points to something or handle failure gracefully (Service logs warning)
env["CATALOG_URL"] = "http://localhost:8008/v1" 

print("Starting Ingestion Service...")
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
            resp = requests.get("http://127.0.0.1:8001/v1/health")
            if resp.status_code == 200:
                print("Service Healthy")
                started = True
                break
        except:
            pass
        time.sleep(1)
        print(f"Waiting... {i}")
    
    if started:
        print("Sending Upload Request...")
        with open(test_csv_path, 'rb') as f:
            files = {'file': (test_csv_path, f, 'text/csv')}
            data = {'name': 'Test Ingestion Dataset', 'user_id': 'tester'}
            
            resp = requests.post("http://127.0.0.1:8001/v1/upload", files=files, data=data)
            
        print("Status:", resp.status_code)
        print("Response:", resp.json())
        
        if resp.status_code == 200:
             print("SUCCESS")
             result = resp.json()
             if result['row_count'] == 3 and result['column_count'] == 3:
                 print("Metadata Correct")
             else:
                 print("Metadata Mismatch")
        else:
             print("FAILED")
             
    else:
        print("Service failed to start")

finally:
    print("Killing service...")
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except:
        proc.kill()
        
    if os.path.exists(test_csv_path):
        os.remove(test_csv_path)
