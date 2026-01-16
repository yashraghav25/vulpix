import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root
env_path = Path(__file__).resolve().parents[4] / '.env'
load_dotenv(dotenv_path=env_path)
"""FastAPI application entry point for Ingestion Service"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import logging

from .api.routes import router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="Genuity Ingestion Service",
    description="Data ingestion and preprocessing service using Genuity library",
    version="0.1.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router)


@app.on_event("startup")
async def startup_event():
    """Initialize service on startup"""
    logger.info("🚀 Starting Ingestion Service...")
    
    # Pre-initialize service to validate Genuity license
    from .api.routes import get_service
    try:
        svc = get_service()
        logger.info("✅ Genuity license activated successfully")
    except Exception as e:
        logger.error(f"❌ Failed to initialize service: {e}")
        raise


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("👋 Shutting down Ingestion Service...")


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "ingestion",
        "version": "0.1.0",
        "status": "running",
        "endpoints": {
            "upload": "POST /v1/upload",
            "health": "GET /v1/health",
            "docs": "GET /docs"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)

