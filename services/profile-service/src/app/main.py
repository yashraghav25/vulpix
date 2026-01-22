"""Entry point for Profile Service"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Setup structured logging BEFORE other imports
from common.structured_logging import setup_structured_logging, CorrelationMiddleware
setup_structured_logging("profile-service")

import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api.routes import router

app = FastAPI(
    title="Profile Service",
    description="Dataset profiling, quality evaluation, and privacy assessment",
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
        "service": "profile-service",
        "version": "1.0.0",
        "status": "running"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
