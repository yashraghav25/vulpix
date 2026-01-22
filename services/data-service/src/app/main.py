"""FastAPI application for Data Service"""
# Setup structured logging BEFORE other imports
from common.structured_logging import setup_structured_logging, CorrelationMiddleware
setup_structured_logging("data-service")

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

from .api.routes import router

app = FastAPI(
    title="Data Service",
    description="Handles all GCS operations, PII detection, and schema inference",
    version="1.0.0"
)

# Add correlation ID middleware first (outermost)
app.add_middleware(CorrelationMiddleware)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(router)

@app.get("/")
async def root():
    return {
        "service": "data-service",
        "version": "1.0.0",
        "status": "running"
    }
