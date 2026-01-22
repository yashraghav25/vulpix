"""Entry point for Column LLM Adder Service"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Setup structured logging BEFORE other imports
from common.structured_logging import setup_structured_logging, CorrelationMiddleware
setup_structured_logging("column-llm-adder")

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api.routes import router

app = FastAPI(
    title="Column LLM Adder Service",
    description="Add LLM-generated columns to datasets",
    version="1.0.0"
)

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


@app.get("/")
async def root():
    return {
        "service": "column-llm-adder",
        "version": "1.0.0",
        "status": "running"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8006)
