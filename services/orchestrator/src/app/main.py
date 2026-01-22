import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv() # In Docker, we might be at a shallower depth or ENVs are injected directly
"""Entry point for Orchestrator Service"""

# Setup structured logging BEFORE any other imports that might log
from common.structured_logging import setup_structured_logging, CorrelationMiddleware
setup_structured_logging("orchestrator")

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api.routes import router

app = FastAPI(title="Genuity Orchestrator (LangGraph)", version="1.0.0")

# Add correlation ID middleware first (outermost)
app.add_middleware(CorrelationMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)


