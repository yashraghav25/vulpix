import os
import requests
import sys

# Define Service URLs (Must match tools.py / .env but hardcoded for verification of Ports)
# Using defaults from my analysis of what SHOULD be running
SERVICES = {
    "Orchestrator": "http://localhost:8000/v1",
    "Ingestion": "http://localhost:8001/v1",
    "Profile": "http://localhost:8002/v1",
    "Generator": "http://localhost:8003/v1", # Changed to 8003 to match .env
    "Privacy": "http://localhost:8004/v1", # Changed to 8004 to match .env
    "Balancing": "http://localhost:8007/v1", # .env says 8007
    "Imputer": "http://localhost:8005/v1", # .env says 8005
    "Outlier": "http://localhost:8006/v1", # .env says 8006
    "RowExtension": "http://localhost:8008/v1", # .env says 8008
    "Modeling": "http://localhost:8009/v1", # .env says 8009
    "Visualization": "http://localhost:8010/v1", # .env says 8010
    "Composer": "http://localhost:8011/v1", # .env says 8011
    "ColumnLLM": "http://localhost:8012/v1", # .env says 8012
    "Catalog": "http://localhost:8014/v1", # .env says 8014
}

def check_service(name, url):
    health_url = f"{url}/health"
    print(f"Checking {name} at {health_url}...", end=" ")
    try:
        resp = requests.get(health_url, timeout=5)
        if resp.status_code == 200:
            print("✅ OK")
            return True
        else:
            print(f"❌ Failed: {resp.status_code} - {resp.text}")
            return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("Starting Service Verification...")
    results = {}
    for name, url in SERVICES.items():
        results[name] = check_service(name, url)

    print("\nSummary:")
    all_pass = True
    for name, success in results.items():
        status = "PASS" if success else "FAIL"
        if not success: all_pass = False
        print(f"{name}: {status}")

    if all_pass:
        print("\nAll services operational.")
        sys.exit(0)
    else:
        print("\nSome services failed.")
        sys.exit(1)
