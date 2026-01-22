import requests
import json
import sys

# Configure stdout to handle utf-8
sys.stdout.reconfigure(encoding='utf-8')

api_key = "AIzaSyAUl_i935JYJ0_nBmx3AERF4GOWFkM5mvo"
url = f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}"

with open("model_list.txt", "w", encoding="utf-8") as f:
    try:
        response = requests.get(url)
        if response.status_code == 200:
            models = response.json().get('models', [])
            f.write(f"Found {len(models)} models:\n")
            for m in models:
                if 'generateContent' in m.get('supportedGenerationMethods', []):
                    f.write(f"{m['name']}\n")
        else:
            f.write(f"Failed. Status: {response.status_code}\n{response.text}")
    except Exception as e:
        f.write(f"Error: {e}")

print("Done writing to model_list.txt")
