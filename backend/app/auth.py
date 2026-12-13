from datetime import datetime, timedelta, timezone
from typing import Annotated

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Category, User

settings = get_settings()
bearer_scheme = HTTPBearer(auto_error=False)

DEFAULT_CATEGORIES = [
    ("Career & Job Search", "#3b82f6", False),
    ("HR Emails & Networking", "#6366f1", False),
    ("AI/ML Project Development", "#8b5cf6", False),
    ("Claude Courses & Certification", "#06b6d4", False),
    ("Technical Interview Preparation", "#10b981", False),
    ("Python & DSA Practice", "#14b8a6", False),
    ("Research & New Project Ideas", "#f59e0b", False),
    ("Personal Development", "#ec4899", False),
    ("Meals", "#84cc16", True),
    ("Breaks & Rest", "#64748b", True),
]


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: int, email: str, expires_delta: timedelta | None = None) -> str:
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def seed_default_categories(db: Session, user_id: int) -> None:
    existing = db.query(Category).filter(Category.user_id == user_id).count()
    if existing > 0:
        return
    for idx, (name, color, is_break) in enumerate(DEFAULT_CATEGORIES):
        db.add(
            Category(
                user_id=user_id,
                name=name,
                color=color,
                is_break=is_break,
                sort_order=idx,
            )
        )
    db.commit()


def get_or_create_personal_owner(db: Session) -> User:
    """Return the single personal owner account, creating it automatically if the database is empty."""
    existing = db.query(User).order_by(User.id.asc()).first()
    if existing:
        seed_default_categories(db, existing.id)
        return existing
    owner = User(
        name=settings.owner_name or "Manish",
        email=(settings.owner_email or "manish@personal.os").lower().strip(),
        password_hash=hash_password(settings.owner_password or "personal-os-direct-access"),
        timezone=settings.owner_timezone or "Asia/Kolkata",
    )
    db.add(owner)
    db.commit()
    db.refresh(owner)
    seed_default_categories(db, owner.id)
    return owner


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    if credentials is None or not credentials.credentials:
        return get_or_create_personal_owner(db)
    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        user_id = int(payload["sub"])
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def ensure_owner_account(db: Session) -> User | None:
    """Seed single personal owner account automatically if OWNER_EMAIL & OWNER_PASSWORD are set and DB has no users."""
    existing = db.query(User).first()
    if existing:
        return existing
    if not (settings.owner_email and settings.owner_password):
        return None
    owner = User(
        name=settings.owner_name or "Manish",
        email=settings.owner_email.lower().strip(),
        password_hash=hash_password(settings.owner_password),
        timezone=settings.owner_timezone or "Asia/Kolkata",
    )
    db.add(owner)
    db.commit()
    db.refresh(owner)
    seed_default_categories(db, owner.id)
    return owner
