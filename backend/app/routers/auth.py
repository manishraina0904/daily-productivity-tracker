import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    ensure_owner_account,
    get_current_user,
    get_or_create_personal_owner,
    hash_password,
    seed_default_categories,
    verify_password,
)
from app.database import get_db
from app.models import User
from app.schemas import (
    AuthTokenResponse,
    UserLoginRequest,
    UserProfileUpdate,
    UserRegisterRequest,
    UserResponse,
)
from app.services.timetable_service import sync_master_timetable

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_to_response(user: User) -> UserResponse:
    try:
        prefs = json.loads(user.notification_preferences or "{}")
    except Exception:
        prefs = {}
    return UserResponse(
        id=user.id,
        name=user.name,
        email=user.email,
        timezone=user.timezone,
        notification_preferences=prefs,
        created_at=user.created_at,
    )


@router.post("/direct", response_model=AuthTokenResponse)
def direct_access(db: Annotated[Session, Depends(get_db)]):
    """Direct single-user access without email/password prompt."""
    user = get_or_create_personal_owner(db)
    try:
        sync_master_timetable(db, user)
    except Exception:
        pass
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=_user_to_response(user))


@router.get("/bootstrap-status")
def bootstrap_status(db: Annotated[Session, Depends(get_db)]):
    ensure_owner_account(db)
    has_owner = db.query(User).count() > 0
    return {"has_owner": has_owner, "registration_enabled": not has_owner}


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Annotated[Session, Depends(get_db)]):
    ensure_owner_account(db)
    if db.query(User).count() > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled. This is a single-user Personal Productivity OS.",
        )

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        timezone=payload.timezone or "UTC",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    seed_default_categories(db, user.id)
    try:
        sync_master_timetable(db, user)
    except Exception:
        pass
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=_user_to_response(user))


@router.post("/login", response_model=AuthTokenResponse)
def login(payload: UserLoginRequest, db: Annotated[Session, Depends(get_db)]):
    ensure_owner_account(db)
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    try:
        sync_master_timetable(db, user)
    except Exception:
        pass
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(access_token=token, user=_user_to_response(user))


@router.get("/me", response_model=UserResponse)
def get_me(current_user: Annotated[User, Depends(get_current_user)]):
    return _user_to_response(current_user)


@router.patch("/profile", response_model=UserResponse)
def update_profile(
    payload: UserProfileUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    if payload.name is not None:
        current_user.name = payload.name.strip()
    if payload.timezone is not None:
        current_user.timezone = payload.timezone
    if payload.notification_preferences is not None:
        try:
            existing_prefs = json.loads(current_user.notification_preferences or "{}")
        except Exception:
            existing_prefs = {}
        existing_prefs.update(payload.notification_preferences)
        current_user.notification_preferences = json.dumps(existing_prefs)

    db.commit()
    db.refresh(current_user)
    return _user_to_response(current_user)
