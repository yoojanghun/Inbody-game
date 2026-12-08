import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import text
from sqlmodel import Session

from app.api.errors import register_exception_handlers
from app.api.limiter import limiter
from app.api.routers import (
    activity,
    auth,
    bosses,
    character,
    events,
    inbody,
    notifications,
    quests,
)
from app.config import get_rules, get_settings
from app.db import tables as _tables  # noqa: F401
from app.db.session import create_db_and_tables, get_session

logger = logging.getLogger("inbody_rpg.access")

MAX_BODY_BYTES = 64 * 1024  # 64 KB


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Validate config/rules.yaml and ensure DB tables exist on startup."""
    cfg = get_settings()
    secret = cfg.jwt_secret.get_secret_value()
    if not secret:
        raise RuntimeError("JWT_SECRET environment variable must be set.")
    if cfg.environment == "production":
        if len(secret) < 32:
            raise RuntimeError("JWT_SECRET must be at least 32 characters in production.")
        if "*" in cfg.cors_origins:
            raise RuntimeError("Wildcard CORS origin is forbidden in production.")
    get_rules()
    create_db_and_tables()
    yield


settings = get_settings()
is_prod = settings.environment == "production"

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="인바디 체성분 기반 RPG 피트니스 앱 API",
    lifespan=lifespan,
    docs_url=None if is_prod else "/docs",
    redoc_url=None if is_prod else "/redoc",
    openapi_url=None if is_prod else "/openapi.json",
)

app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def request_guard_and_logging_middleware(request: Request, call_next):
    content_length = request.headers.get("content-length")
    if content_length is not None and int(content_length) > MAX_BODY_BYTES:
        return JSONResponse(
            status_code=413,
            content={
                "error": {
                    "code": "PAYLOAD_TOO_LARGE",
                    "message": "요청 크기가 64KB를 초과했습니다.",
                }
            },
        )

    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    start = time.perf_counter()

    response = await call_next(request)

    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    # 건강 수치/비밀번호는 절대 로깅하지 않음
    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%s",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


register_exception_handlers(app)

for router in (
    auth.router,
    inbody.router,
    activity.router,
    character.router,
    bosses.router,
    quests.router,
    events.router,
    notifications.router,
):
    app.include_router(router)


@app.get("/health", tags=["system"])
def health_check(session: Session = Depends(get_session)) -> dict[str, str]:
    """Health check endpoint including a DB connectivity ping."""
    session.exec(text("SELECT 1"))
    return {"status": "ok", "app": settings.app_name, "db": "ok"}
