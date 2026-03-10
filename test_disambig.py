import asyncio
import json
import httpx
from colorama import init, Fore

init(autoreset=True)

async def test_disambiguation():
    url = "http://localhost:8000/v1/chat/stream"
    
    # Payload with multiple datasets in the input list, but we'll use a mocked Thread context if possible, 
    # or just send a prompt that is ambiguous to see if the Orchestrator requests disambiguation.
    # Actually, we can just send multiple dataset_urls OR we can realize that currently
    # the endpoint accepts `dataset_url` (single) and puts it in the thread state. 
    # Let's send a request and mock the state to have multiple.
    # To do this E2E, we can hit the endpoint twice with two different datasets to the SAME thread,
    # then ask a generic question.
    
    thread_id = "test_disambig_thread_999"
    user_id = "test_user"
    
    print(Fore.CYAN + "Uploading Dataset A (Customer Data)...")
    async with httpx.AsyncClient() as client:
        req1 = {
            "input": "Here is the customer data.",
            "thread_id": thread_id,
            "user_id": user_id,
            "dataset_url": "https://storage.googleapis.com/test-bucket/customers.csv",
        }
        await client.post(url, json=req1, timeout=60.0)

    print(Fore.CYAN + "Uploading Dataset B (Sales Data)...")
    async with httpx.AsyncClient() as client:
        req2 = {
            "input": "Here is the sales data.",
            "thread_id": thread_id,
            "user_id": user_id,
            "dataset_url": "https://storage.googleapis.com/test-bucket/sales.csv",
        }
        await client.post(url, json=req2, timeout=60.0)
        
    print(Fore.CYAN + "Asking an ambiguous question...")
    async with httpx.AsyncClient() as client:
        req3 = {
            "input": "run EDA on the data",
            "thread_id": thread_id,
            "user_id": user_id
        }
        async with client.stream("POST", url, json=req3, timeout=60.0) as response:
            async for chunk in response.aiter_text():
                if chunk.strip():
                    print(chunk.strip())
                    
asyncio.run(test_disambiguation())
