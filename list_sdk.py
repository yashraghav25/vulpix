import os
import google.generativeai as genai

api_key = "AIzaSyAUl_i935JYJ0_nBmx3AERF4GOWFkM5mvo"
genai.configure(api_key=api_key)

print("Listing models...")
try:
    for m in genai.list_models():
        if 'generateContent' in m.supported_generation_methods:
            print(f"- {m.name}")
except Exception as e:
    print(f"Error: {e}")
