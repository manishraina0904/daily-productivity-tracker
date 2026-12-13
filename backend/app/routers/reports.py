from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import AuditLog, User
from app.schemas import (
    AuditLogResponse,
    CompletionReportCreate,
    CompletionReportResponse,
    CompletionReportUpdate,
    SubmitReportResult,
)
from app.services.session_service import submit_completion_report, update_completion_report

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post("/session/{session_id}", response_model=SubmitReportResult, status_code=status.HTTP_201_CREATED)
def submit_report(
    session_id: int,
    payload: CompletionReportCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return submit_completion_report(db, current_user, session_id, payload)


@router.patch("/{report_id}", response_model=CompletionReportResponse)
def edit_report(
    report_id: int,
    payload: CompletionReportUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    report = update_completion_report(db, current_user, report_id, payload)
    return CompletionReportResponse.model_validate(report)


@router.get("/{report_id}/audit", response_model=list[AuditLogResponse])
def report_audit_history(
    report_id: int,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    return (
        db.query(AuditLog)
        .filter(
            AuditLog.user_id == current_user.id,
            AuditLog.entity_type == "completion_report",
            AuditLog.entity_id == report_id,
        )
        .order_by(AuditLog.created_at.desc())
        .all()
    )
