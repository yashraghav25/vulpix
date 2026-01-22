import requests
import json

api_key = "AIzaSyAUl_i935JYJ0_nBmx3AERF4GOWFkM5mvo"
url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"

print(f"Checking available models for key ending in ...{api_key[-5:]}")
try:
    response = requests.get(url)
    if response.status_code == 200:
        models = response.json().get('models', [])
        print(f"✅ success! Found {len(models)} models.")
        for m in models:
            if 'generateContent' in m.get('supportedGenerationMethods', []):
                print(f" - {m['name']} ({m['displayName']})")
    else:
        print(f"❌ Failed to list models. Status: {response.status_code}")
        print(response.text)
except Exception as e:
    print(f"❌ Error: {e}")
