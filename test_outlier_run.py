
import pandas as pd
import os
from pathlib import Path
import time
import subprocess
import requests
import sys

# Setup paths
BASE_DIR = Path(r"d:\vulpix")
DATA_DIR = BASE_DIR / "data"
DATASETS_DIR = DATA_DIR / "datasets"
MOCK_ID = "mock-consumer-id"
MOCK_DATA_DIR = DATASETS_DIR / MOCK_ID

MOCK_DATA_DIR.mkdir(parents=True, exist_ok=True)

# Create dummy consumers data with outliers
# Context: consumers.csv
df = pd.DataFrame({
    "consumer_id": range(1, 101),
    "age": [25, 30, 35, 40, 22, 28, 33, 45, 29, 31] * 10,
    "spending_score": [50] * 100
})
# Inject outliers
df.loc[0, "age"] = 150  # Age Outlier
df.loc[1, "spending_score"] = 5000 # Spending Outlier

parquet_path = MOCK_DATA_DIR / "data.csv"
df.to_csv(parquet_path, index=False)
print(f"Created mock dataset at {parquet_path}")

# Set env vars for the service
env = os.environ.copy()
env["LOCAL_STORAGE_PATH"] = str(DATA_DIR)
# We assume .env is loaded by main.py, so we don't need to manually pass secrets if they are in d:\vulpix\.env

# Service Root
SERVICE_ROOT = BASE_DIR / "services" / "outlier-detector" / "src"

print("Starting Outlier Detector Service...")
# Add SERVICE_ROOT to PYTHONPATH so we can run 'app.main'
env["PYTHONPATH"] = str(BASE_DIR) + os.pathsep + str(SERVICE_ROOT)

# Start service as module
proc = subprocess.Popen(
    [sys.executable, "-m", "app.main"],
    cwd=str(SERVICE_ROOT),
    env=env,
    stdout=sys.stdout, 
    stderr=sys.stderr
)

try:
    # Wait for service to start
    started = False
    for i in range(20):
        try:
            resp = requests.get("http://127.0.0.1:8009/v1/health")
            if resp.status_code == 200:
                print("Service is healthy!")
                started = True
                break
        except requests.exceptions.ConnectionError:
            pass
        time.sleep(1)
        print(f"Waiting for service... {i+1}/20")
    
    if not started:
        print("Service failed to start within timeout.")
    else:
        # Test the endpoint
        print("Sending detect request...")
        payload = {
            "dataset_id": MOCK_ID,
            "user_specification": "detect outliers in this dataset where it is consumers.csv",
        }
        
        try:
            resp = requests.post("http://127.0.0.1:8009/v1/detect", json=payload)
            print("Status Code:", resp.status_code)
            print("Response:", resp.json())
        except Exception as e:
            print(f"Request failed: {e}")

finally:
    print("Killing service...")
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
