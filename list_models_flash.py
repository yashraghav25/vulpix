import requests
import json

api_key = "AIzaSyAUl_i935JYJ0_nBmx3AERF4GOWFkM5mvo"
url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"

print(f"Checking available models for key ending in ...{api_key[-5:]}")
try:
    response = requests.get(url)
    if response.status_code == 200:
        models = response.json().get('models', [])
        found = False
        print("Found Flash models:")
        for m in models:
            name = m['name']
            if 'flash' in name.lower():
                print(f" - {name}")
                found = True
        if not found:
            print("❌ No 'flash' models found!")
            print("First 5 models for reference:")
            for m in models[:5]:
                print(f" - {m['name']}")
    else:
        print(f"❌ Failed to list models. Status: {response.status_code}")
except Exception as e:
    print(f"❌ Error: {e}")
