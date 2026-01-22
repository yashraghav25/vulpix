import os
import sys
from langchain_google_genai import ChatGoogleGenerativeAI

api_key = "AIzaSyAUl_i935JYJ0_nBmx3AERF4GOWFkM5mvo"
model = "gemini-3-flash"

print(f"Testing Model: {model}")

try:
    llm = ChatGoogleGenerativeAI(
        model=model,
        google_api_key=api_key,
        temperature=0.1
    )
    print("Invoking model...")
    response = llm.invoke("Hello, say 'Test Successful' if you work.")
    print(f"\n✅ SUCCESS with {model}!")
    print(f"Response: {response.content}")
except Exception as e:
    print(f"\n❌ FAILED {model}")
    print(f"Error: {e}")
