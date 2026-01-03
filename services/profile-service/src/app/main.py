"""Entry point for Profile Service"""
from fastapi import FastAPI
from .api.routes import router

app = FastAPI(title="Genuity Profile & Evaluation Service", version="1.0.0")
app.include_router(router)
