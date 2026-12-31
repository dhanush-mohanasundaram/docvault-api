from fastapi import FastAPI

from app.api.v1.router import api_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    description="Enterprise Document Management and AI Retrieval Platform",
    version=settings.app_version,
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/")
async def root():
    return {
        "message": "Welcome to DocVault API",
        "status": "running",
        "version": settings.app_version,
    }