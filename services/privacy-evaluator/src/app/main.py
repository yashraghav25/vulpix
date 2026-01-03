from fastapi import FastAPI
from .api import routes

app = FastAPI(title="Privacy Evaluator Service", version="1.0.0")

app.include_router(routes.router)

@app.get("/health")
async def health_check():
    return {"status": "healthy"}
