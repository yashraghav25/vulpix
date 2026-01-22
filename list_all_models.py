import requests
import json
import time

api_key = "AIzaSyAUl_i935JYJ0_nBmx3AERF4GOWFkM5mvo"
url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"

print(f"Checking available models...")
try:
    response = requests.get(url)
    if response.status_code == 200:
        models = response.json().get('models', [])
        print(f"✅ Found {len(models)} models:")
        for m in models:
            if 'generateContent' in m.get('supportedGenerationMethods', []):
                print(f"Model ID: {m['name']}")
    else:
        print(f"❌ Failed. Status: {response.status_code}")
except Exception as e:
    print(f"❌ Error: {e}")
