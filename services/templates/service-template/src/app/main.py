from fastapi import FastAPI
from app.api import routes

app = FastAPI(title="Service Name", version="1.0.0")

app.include_router(routes.router, prefix="/v1")

@app.get("/health")
async def health_check():
    return {"status": "ok"}
