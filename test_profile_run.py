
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
SERVICE_ROOT = BASE_DIR / "services" / "profile-service" / "src"
DATA_DIR = BASE_DIR / "data"

# Create dummy dataset
dataset_id = str(uuid.uuid4())
ds_dir = DATA_DIR / "datasets" / dataset_id
ds_dir.mkdir(parents=True, exist_ok=True)

df = pd.DataFrame({
    "age": [25, 30, 35, 40],
    "city": ["NY", "SF", "LA", "NY"],
    "email": ["a@b.com", "c@d.com", "e@f.com", "g@h.com"]
})
df.to_csv(ds_dir / "data.csv", index=False)
print(f"Created dataset {dataset_id}")

env = os.environ.copy()
env["LOCAL_STORAGE_PATH"] = str(DATA_DIR)
env["PYTHONPATH"] = str(BASE_DIR) + os.pathsep + str(SERVICE_ROOT)
env["GENUITY_LICENSE_KEY"] = "mock_key" # Should work as I only log failure now if reused, but this service handles it gracefully too hopefully

print("Starting Profile Service...")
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
            resp = requests.get("http://127.0.0.1:8002/v1/health")
            if resp.status_code == 200:
                print("Service Healthy")
                started = True
                break
        except:
            pass
        time.sleep(1)
        print(f"Waiting... {i}")
    
    if started:
        print("Sending Profile Request...")
        payload = {"dataset_id": dataset_id}
        resp = requests.post("http://127.0.0.1:8002/v1/profile", json=payload)
        
        print("Status:", resp.status_code)
        
        if resp.status_code == 200:
             print("SUCCESS - Profile: OK")
             print(resp.json())
        else:
             print("FAILED - Profile")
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
