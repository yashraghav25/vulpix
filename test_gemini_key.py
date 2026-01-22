import os
import sys
from langchain_google_genai import ChatGoogleGenerativeAI

api_key = "AIzaSyAUl_i935JYJ0_nBmx3AERF4GOWFkM5mvo"

candidates = [
    "gemini-1.5-flash", 
    "gemini-1.5-flash-latest",
    "gemini-1.5-flash-001",
    "gemini-1.5-flash-002",
    "gemini-2.0-flash-exp",
    "gemini-pro"
]

print(f"Testing API Key: {api_key[:10]}...")

for model in candidates:
    print(f"\n--- Testing Model: {model} ---")
    try:
        llm = ChatGoogleGenerativeAI(
            model=model,
            google_api_key=api_key,
            temperature=0.1
        )
        response = llm.invoke("Hello")
        print(f"✅ SUCCESS with {model}!")
        print(f"Response: {response.content}")
        # Save the winner to a file so we can read it if output is garbled
        with open("valid_model.txt", "w") as f:
            f.write(model)
        break
    except Exception as e:
        print(f"❌ Failed {model}")
        # Only print short error
        err_str = str(e)
        if "404" in err_str:
            print("Error: 404 Not Found")
        else:
            print(f"Error: {err_str[:100]}...")
