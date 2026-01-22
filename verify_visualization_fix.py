
import os
import sys
import time
import json
import threading
import requests
import subprocess
import pandas as pd
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path

# Configuration
PORT_SERVICE = 8010
PORT_MOCK = 8090
HOST = "localhost"
BASE_DIR = Path(r"d:\finall-vulpix\vulpix")
SERVICE_ROOT = BASE_DIR / "services" / "visualization-service" / "src"
LIBS_DIR = BASE_DIR / "libs"

# Dummy Data
CSV_PATH = "data.csv"
df = pd.DataFrame({
    "A": range(100),
    "B": [x * 2 for x in range(100)],
    "C": ["cat", "dog", "mouse", "cat"] * 25
})
df.to_csv(CSV_PATH, index=False)

# Mock Server for Data Service & File Hosting
class MockHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/data.csv":
            self.send_response(200)
            self.send_header('Content-type', 'text/csv')
            self.end_headers()
            with open(CSV_PATH, 'rb') as f:
                self.wfile.write(f.read())
        elif self.path == "/v1/health":
             self.send_response(200)
             self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        if self.path == "/v1/upload-artifact":
            content_length = int(self.headers['Content-Length'])
            body = self.rfile.read(content_length)
            # Just acknowledge
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({
                "artifact_id": "mock-artifact-123",
                "artifact_url": "http://mock-storage/artifact.png"
            }).encode())
        else:
            self.send_response(404)
            self.end_headers()

def run_mock_server():
    server = HTTPServer((HOST, PORT_MOCK), MockHandler)
    print(f"Mock server running on {PORT_MOCK}...")
    server.serve_forever()

# Main Verification Logic
def main():
    # 1. Start Mock Server
    mock_thread = threading.Thread(target=run_mock_server, daemon=True)
    mock_thread.start()
    
    # 2. Start Visualization Service
    print("Starting Visualization Service...")
    env = os.environ.copy()
    # Add common lib src to path so 'import common' works
    common_lib_path = LIBS_DIR / "common" / "src"
    env["PYTHONPATH"] = str(BASE_DIR) + os.pathsep + str(LIBS_DIR) + os.pathsep + str(common_lib_path) + os.pathsep + str(SERVICE_ROOT)
    env["DATA_SERVICE_URL"] = f"http://{HOST}:{PORT_MOCK}/v1"
    
    # Run uvicorn directly on custom port
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", HOST, "--port", str(PORT_SERVICE)],
        cwd=str(SERVICE_ROOT),
        env=env,
        stdout=sys.stdout, 
        stderr=sys.stderr,
        text=True
    )
    
    try:
        # Wait for service health
        service_url = f"http://{HOST}:{PORT_SERVICE}/v1"
        healthy = False
        for i in range(30):
            try:
                resp = requests.get(f"{service_url}/health", timeout=1)
                if resp.status_code == 200:
                    healthy = True
                    print("Service is Healthy!")
                    break
            except Exception:
                pass
            time.sleep(1)
            print(".", end="", flush=True)
        print()
        
        if not healthy:
            print("Service failed to start.")
            # If stdout is sys.stdout, we don't capture logs here, they are already printed
            return

        # TEST 1: Fix for 422 - No user_specification
        print("\n--- Test 1: No user_specification ---")
        payload1 = {
            "dataset_url": f"http://{HOST}:{PORT_MOCK}/data.csv",
            "user_id": "test-user"
        }
        resp1 = requests.post(f"{service_url}/visualize", json=payload1)
        if resp1.status_code == 200:
            print("SUCCESS: Request passed without user_specification.")
            print(resp1.json())
        else:
            print(f"FAILED: {resp1.status_code} {resp1.text}")

        # TEST 2: All Charts
        print("\n--- Test 2: Chart Type 'all' ---")
        payload2 = {
            "dataset_url": f"http://{HOST}:{PORT_MOCK}/data.csv",
            "user_id": "test-user",
            "chart_type": "all",
            "user_specification": "give me everything"
        }
        resp2 = requests.post(f"{service_url}/visualize", json=payload2, timeout=60)
        if resp2.status_code == 200:
            data2 = resp2.json()
            artifacts = data2.get("artifacts")
            if artifacts and len(artifacts) > 1:
                print(f"SUCCESS: Generated {len(artifacts)} artifacts.")
                print([a['type'] for a in artifacts])
                
                # Verify Pie is there
                types = [a['type'] for a in artifacts]
                if 'pie' in types:
                    print("Pie chart verified.")
                else:
                    print("WARNING: Pie chart not found in results.")
            else:
                print("FAILED: Did not return multiple artifacts.")
                print(data2)
        else:
            print(f"FAILED: {resp2.status_code} {resp2.text}")

        # TEST 3: Specific Pie Chart
        print("\n--- Test 3: Specific Pie Chart ---")
        payload3 = {
            "dataset_url": f"http://{HOST}:{PORT_MOCK}/data.csv",
            "user_id": "test-user",
            "chart_type": "pie",
            "user_specification": "pie chart"
        }
        resp3 = requests.post(f"{service_url}/visualize", json=payload3)
        if resp3.status_code == 200:
            print("SUCCESS: Pie chart generated.")
            print(resp3.json())
        else:
            print(f"FAILED: {resp3.status_code} {resp3.text}")

    finally:
        print("\nStopping Service...")
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except:
            proc.kill()

if __name__ == "__main__":
    main()
