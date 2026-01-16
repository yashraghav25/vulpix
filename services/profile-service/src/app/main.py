import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
env_path = Path(__file__).resolve().parents[4] / '.env'
load_dotenv(dotenv_path=env_path)
"""Entry point for Profile Service"""
from fastapi import FastAPI
from .api.routes import router

app = FastAPI(title="Genuity Profile & Evaluation Service", version="1.0.0")
app.include_router(router)

@app.get("/v1/health")
def health_check():
    return {"status": "healthy", "service": "profile-service"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)

