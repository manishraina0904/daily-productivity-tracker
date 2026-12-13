from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth import ensure_owner_account
from app.config import get_settings
from app.database import SessionLocal, ensure_schema
from app.routers import (
    analytics,
    auth,
    categories,
    exports,
    leave,
    reports,
    reviews,
    sessions,
    timetable,
)
from app.services.timetable_service import sync_master_timetable

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_schema()
    db = SessionLocal()
    try:
        owner = ensure_owner_account(db)
        if owner:
            try:
                sync_master_timetable(db, owner)
            except Exception:
                pass
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    db_url = settings.effective_database_url
    return {
        "status": "ok",
        "app": settings.app_name,
        "database_backend": "postgresql" if db_url.startswith("postgresql") else "sqlite",
        "ephemeral_tmp_sqlite": db_url.startswith("sqlite:////tmp"),
    }


app.include_router(auth.router, prefix="/api")
app.include_router(categories.router, prefix="/api")
app.include_router(timetable.router, prefix="/api")
app.include_router(leave.router, prefix="/api")
app.include_router(sessions.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(reviews.router, prefix="/api")
app.include_router(exports.router, prefix="/api")
