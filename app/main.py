from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.config import get_settings, load_rules
from app.core.database import create_db_and_tables


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize database tables and validate rules.yaml on startup."""
    load_rules()
    create_db_and_tables()
    yield


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="인바디 체성분 기반 RPG 피트니스 앱 API",
    lifespan=lifespan,
)


@app.get("/health", tags=["system"])
def health_check() -> dict[str, str]:
    """Basic health check endpoint."""
    return {"status": "ok", "app": settings.app_name}
