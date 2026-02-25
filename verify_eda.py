import requests
import json
import uuid

URL = "http://localhost:8014/v1/analyze"
PAYLOAD = {
    "dataset_url": "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/iris.csv",
    "user_specification": "full overview",
    "user_id": "debug_user"
}

try:
    resp = requests.post(URL, json=PAYLOAD, timeout=60)
    data = resp.json()
    if data.get("error"):
        print("ERROR DETAILS:")
        print(f"Error: {data.get('error')}")
        print("Traceback:")
        print(data.get('traceback'))
    else:
        print("SUCCESS:")
        artifacts = data.get("artifacts", {})
        print(f"Artifacts Count: {len(artifacts)}")
        if isinstance(artifacts, list):
             print("WARNING: Artifacts is a LIST (Old format)")
        else:
             print("Artifacts is a DICT (New format)")
             missing_fields = []
             for key, art in artifacts.items():
                  if "id" not in art: missing_fields.append(f"{key}:id")
                  if "name" not in art: missing_fields.append(f"{key}:name")
                  print(f"- [{key}] {art.get('name')} ({art.get('type')}) ID={art.get('id')}")
             
             if missing_fields:
                 print(f"ERROR: Missing fields: {missing_fields}")
             else:
                 print("ALL ARTIFACTS HAVE ID AND NAME")
        
        print("Summary:")
        print(data.get("summary")[:100] + "...")
except Exception as e:
    print(f"Request failed: {e}")
