import os
import sys
import time
import json
import uuid
import requests
import subprocess
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

VIS_PORT = 8017
VIS_URL = f"http://127.0.0.1:{VIS_PORT}/v1"
MOCK_DATA_PORT = 8018

class MockDataHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass # Suppress logs
        
    def do_POST(self):
        if self.path.endswith("/upload-artifact"):
            content_len = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_len)
            
            print(f"\n[MockData] Received POST to {self.path}")
            if b'name="thread_id"' in body:
                print("[MockData] SUCCESS: Found 'thread_id' field in payload")
                if b'test-thread-PROPAGATION' in body:
                     print("[MockData] SUCCESS: Found correct thread_id value")
                else:
                     print(f"[MockData] FAILURE: Incorrect thread_id value.")
            else:
                 print("[MockData] FAILURE: 'thread_id' field MISSING in payload")

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            metadata = {
                "timestamp": datetime.utcnow().isoformat(),
                "original_filename": "test.png"
            }
            if b'test-thread-PROPAGATION' in body:
                metadata["thread_id"] = "test-thread-PROPAGATION"

            resp = {
                "artifact_id": f"art-{uuid.uuid4()}",
                "artifact_url": "http://gcs/fake-artifact.png",
                "metadata": metadata
            }
            self.wfile.write(json.dumps(resp).encode())
            return

        self.send_error(404)

    def do_GET(self):
        # Allow any GET (for data.csv or health)
        self.send_response(200)
        self.send_header('Content-type', 'text/csv')
        self.end_headers()
        self.wfile.write(b"age,height\n25,180\n30,175")

def run_test():
    server = HTTPServer(('localhost', MOCK_DATA_PORT), MockDataHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    
    print(f"Mock Data Service running on {MOCK_DATA_PORT}")
    
    env = os.environ.copy()
    env["PYTHONPATH"] = os.path.abspath(os.path.join(os.getcwd(), 'services/visualization-service/src')) + os.pathsep + os.path.abspath(os.path.join(os.getcwd(), 'libs/common/src'))
    env["DATA_SERVICE_URL"] = f"http://localhost:{MOCK_DATA_PORT}/v1"
    
    # Start Visualization Service with output capture to see errors if any
    print(f"Starting Visualization Service on {VIS_PORT}...")
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", str(VIS_PORT)],
        cwd=os.path.join(os.getcwd(), "services/visualization-service/src"),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    time.sleep(5) 
    
    try:
        print("\n--- Sending Request WITH Thread ID ---")
        payload = {
            "dataset_url": f"http://localhost:{MOCK_DATA_PORT}/v1/data.csv",
            "user_id": "test_user",
            "chart_type": "histogram",
            "columns": ["age"]
        }
        resp = requests.post(
            f"{VIS_URL}/visualize", 
            json=payload, 
            headers={"X-Thread-ID": "test-thread-PROPAGATION"}
        )
        print(f"Response status: {resp.status_code}")
        if resp.status_code == 200:
            data = resp.json()
            print(f"Response Keys: {data.keys()}")
            if "metadata" in data and data["metadata"].get("thread_id") == "test-thread-PROPAGATION":
                print("SUCCESS: Metadata contains correct thread_id")
            else:
                 print(f"FAILURE: Metadata missing or incorrect: {data.get('metadata')}")
        else:
            print(f"Error Response: {resp.text}")
            # print stderr from process
            headers = proc.stderr.read()
            #print(f"Service Stderr: {headers.decode('utf-8', errors='ignore')}")

    except Exception as e:
        print(f"Test Exception: {e}")
    finally:
        proc.terminate()
        server.shutdown()

if __name__ == "__main__":
    run_test()
