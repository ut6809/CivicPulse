"""Admin and isolated demo evaluator authentication API routes."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.data.seed_bhilai import seed_bhilai_demo_data
from backend.database import get_db, get_demo_db, init_demo_db
from backend.schemas.api_schemas import AuthLoginIn, AuthTokenOut
from backend.services.auth_service import (
    AuthContext,
    authenticate_admin,
    authenticate_demo_evaluator,
    create_access_token,
    ensure_demo_evaluator,
    get_auth_context,
)
from backend.services.rate_limiter import extract_client_ip, get_rate_limiter


router = APIRouter(prefix="/api/auth", tags=["auth"])


def _rate_limit_login(request: Request) -> None:
    settings = get_settings()
    get_rate_limiter().check(
        scope="auth_login",
        key=extract_client_ip(request),
        max_requests=settings.rate_limit_login_max,
        window_seconds=settings.rate_limit_window_seconds,
    )


@router.post("/login", response_model=AuthTokenOut)
def admin_login(
    payload: AuthLoginIn,
    request: Request,
    live_db: Session = Depends(get_db),
    demo_db: Session = Depends(get_demo_db),
):
    """Verify credentials against hashed passwords and issue scoped JWT."""
    _rate_limit_login(request)
    settings = get_settings()
    username = payload.username.strip()

    user = authenticate_admin(live_db, username, payload.password)
    if user is not None:
        token = create_access_token(user, scope="live")
        return AuthTokenOut(
            access_token=token,
            expires_in_minutes=settings.jwt_expire_minutes,
            username=user.username,
            role=user.role,
            scope="live",
        )

    if settings.enable_demo_sandbox and username == settings.demo_evaluator_username:
        init_demo_db()
        seed_bhilai_demo_data(demo_db)
        demo_user = authenticate_demo_evaluator(demo_db, username, payload.password)
        if demo_user is not None:
            token = create_access_token(demo_user, scope="demo")
            return AuthTokenOut(
                access_token=token,
                expires_in_minutes=min(settings.jwt_expire_minutes, 120),
                username=demo_user.username,
                role=demo_user.role,
                scope="demo",
            )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid admin credentials.",
    )


@router.post("/demo-login", response_model=AuthTokenOut)
def demo_evaluator_login(
    request: Request,
    demo_db: Session = Depends(get_demo_db),
):
    """Issue a least-privilege JWT bound exclusively to the isolated synthetic demo DB."""
    _rate_limit_login(request)
    settings = get_settings()
    if not settings.enable_demo_sandbox:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo sandbox is disabled.",
        )

    init_demo_db()
    demo_user = ensure_demo_evaluator(demo_db)
    seed_bhilai_demo_data(demo_db)
    token = create_access_token(demo_user, scope="demo")
    return AuthTokenOut(
        access_token=token,
        expires_in_minutes=min(settings.jwt_expire_minutes, 120),
        username=demo_user.username,
        role=demo_user.role,
        scope="demo",
    )


@router.get("/me")
def get_admin_profile(ctx: AuthContext = Depends(get_auth_context)):
    """Return authenticated operator identity and database scope."""
    return {
        "id": ctx.user.id,
        "username": ctx.user.username,
        "role": ctx.user.role,
        "scope": ctx.scope,
    }
