"""Admin and isolated demo evaluator authentication, bcrypt hashing, and JWT verification."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db, get_demo_db
from backend.models.tables import User


bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class AuthContext:
    """Authenticated operator context bound to either live DB or isolated demo DB."""

    user: User
    scope: str  # "live" or "demo"
    db: Session

    @property
    def is_demo(self) -> bool:
        return self.scope == "demo" or self.user.role == "demo_evaluator"


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except Exception:
        return False


def _ensure_user(db: Session, username: str, password: str, role: str) -> User:
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        user = User(
            username=username,
            password_hash=hash_password(password),
            role=role,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    elif user.role != role or not verify_password(password, user.password_hash):
        user.role = role
        user.password_hash = hash_password(password)
        db.commit()
        db.refresh(user)
    return user


def ensure_provisioned_admin(db: Session) -> User:
    """Ensure the configured live admin user exists and matches env credentials."""
    settings = get_settings()
    return _ensure_user(db, settings.admin_username, settings.admin_password, role="admin")


def ensure_demo_evaluator(demo_db: Session) -> User:
    """Ensure the least-privilege demo evaluator exists inside the isolated demo DB only."""
    settings = get_settings()
    return _ensure_user(
        demo_db,
        settings.demo_evaluator_username,
        settings.demo_evaluator_password,
        role="demo_evaluator",
    )


def authenticate_admin(db: Session, username: str, password: str) -> Optional[User]:
    """Authenticate a live admin user against hashed credentials in SQLite."""
    ensure_provisioned_admin(db)
    user = db.query(User).filter(User.username == username, User.role == "admin").first()
    if not user or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def authenticate_demo_evaluator(
    demo_db: Session, username: str, password: str
) -> Optional[User]:
    """Authenticate a demo evaluator strictly against the isolated demo database."""
    ensure_demo_evaluator(demo_db)
    user = (
        demo_db.query(User)
        .filter(User.username == username, User.role == "demo_evaluator")
        .first()
    )
    if not user or not user.is_active:
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


def create_access_token(user: User, scope: str = "live") -> str:
    """Create a signed JWT token scoped to either 'live' or 'demo'."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire_minutes = (
        min(settings.jwt_expire_minutes, 120)
        if scope == "demo"
        else settings.jwt_expire_minutes
    )
    exp = now + timedelta(minutes=expire_minutes)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "scope": scope,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def _decode_token(credentials: Optional[HTTPAuthorizationCredentials]) -> dict:
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    settings = get_settings()
    try:
        return jwt.decode(
            credentials.credentials,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please log in again.",
        ) from exc
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc


def get_auth_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    live_db: Session = Depends(get_db),
    demo_db: Session = Depends(get_demo_db),
) -> AuthContext:
    """Verify JWT and bind least-privilege demo users exclusively to the isolated demo DB."""
    payload = _decode_token(credentials)
    username: Optional[str] = payload.get("username")
    role: Optional[str] = payload.get("role")
    scope: str = payload.get("scope", "live")

    if not username or role not in {"admin", "demo_evaluator"}:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    if role == "demo_evaluator" or scope == "demo":
        settings = get_settings()
        if not settings.enable_demo_sandbox:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Demo sandbox is disabled.",
            )
        if role != "demo_evaluator" or scope != "demo":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Demo credentials cannot access live admin scope.",
            )
        user = (
            demo_db.query(User)
            .filter(
                User.username == username,
                User.role == "demo_evaluator",
                User.is_active.is_(True),
            )
            .first()
        )
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Demo session invalid or expired.",
            )
        return AuthContext(user=user, scope="demo", db=demo_db)

    user = (
        live_db.query(User)
        .filter(User.username == username, User.role == "admin", User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin user not found or inactive.",
        )
    return AuthContext(user=user, scope="live", db=live_db)


def get_current_admin(ctx: AuthContext = Depends(get_auth_context)) -> User:
    """Backward-compatible dependency returning authenticated operator."""
    return ctx.user
