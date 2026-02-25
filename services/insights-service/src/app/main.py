"""Entry point for Insights Service"""
import os
import logging
from dotenv import load_dotenv

load_dotenv()

try:
    from common.structured_logging import setup_structured_logging, CorrelationMiddleware
    setup_structured_logging("insights-service")
    HAS_COMMON = True
except ImportError:
    logging.basicConfig(level=logging.INFO)
    HAS_COMMON = False

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api.routes import router

app = FastAPI(
    title="Insights Service",
    description="LLM-powered business narrative and insight generation from datasets",
    version="1.0.0"
)

if HAS_COMMON:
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
    return {"service": "insights-service", "version": "1.0.0", "status": "running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8017)
