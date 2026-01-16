import requests
import os
import glob
import json

BASE_URL = "http://localhost:8001/v1/upload"  # Ingestion service
FILES_DIR = "d:/vulpix/datasets/sample"

def ingest_file(filepath):
    filename = os.path.basename(filepath)
    print(f"Ingesting {filename}...")
    
    try:
        with open(filepath, 'rb') as f:
            files = {'file': (filename, f, 'text/csv')}
            response = requests.post(BASE_URL, files=files)
            
        if response.status_code == 200:
            print(f"Success: {json.dumps(response.json(), indent=2)}")
        else:
            print(f"Failed ({response.status_code}): {response.text}")
    except Exception as e:
        print(f"Error: {e}")

# Ingest all CSVs in the sample directory
for filepath in glob.glob(os.path.join(FILES_DIR, "*.csv")):
    ingest_file(filepath)
