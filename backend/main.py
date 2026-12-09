"""CivicPulse FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.api.routes_admin import router as admin_router
from backend.api.routes_auth import router as auth_router
from backend.api.routes_public import router as public_router
from backend.config import UPLOADS_DIR, get_settings
from backend.data.seed_bhilai import seed_bhilai_demo_data
from backend.database import (
    DemoSessionLocal,
    SessionLocal,
    init_db,
    init_demo_db,
)
from backend.services.auth_service import (
    ensure_demo_evaluator,
    ensure_provisioned_admin,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Validate production security, initialize schemas, and opt-in seed demo DB only."""
    settings = get_settings()
    settings.validate_production_security()

    init_db()
    db = SessionLocal()
    try:
        ensure_provisioned_admin(db)
        if settings.seed_demo_data and not settings.is_production:
            seed_bhilai_demo_data(db)
    finally:
        db.close()

    if settings.enable_demo_sandbox:
        init_demo_db()
        demo_db = DemoSessionLocal()
        try:
            ensure_demo_evaluator(demo_db)
            seed_bhilai_demo_data(demo_db)
        finally:
            demo_db.close()

    yield


def create_app(run_lifespan: bool = True) -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="CivicPulse — Autonomous Civic Intelligence Platform",
        version="1.0.0",
        lifespan=lifespan if run_lifespan else None,
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")

    app.include_router(public_router)
    app.include_router(auth_router)
    app.include_router(admin_router)

    return app


app = create_app()
