from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import User
from app.services.export_service import export_full_json_backup, export_sessions_csv, export_workbook_bytes
from app.services.timetable_service import get_user_today

router = APIRouter(prefix="/exports", tags=["exports"])


@router.get("/excel")
def download_excel_report(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
):
    today = get_user_today(current_user)
    end_d = end_date or today
    start_d = start_date or (end_d - timedelta(days=29))
    content = export_workbook_bytes(db, current_user, start_d, end_d)
    filename = f"productivity_report_{start_d.isoformat()}_to_{end_d.isoformat()}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/csv")
def download_csv_report(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
):
    today = get_user_today(current_user)
    end_d = end_date or today
    start_d = start_date or (end_d - timedelta(days=29))
    csv_text = export_sessions_csv(db, current_user, start_d, end_d)
    filename = f"productivity_sessions_{start_d.isoformat()}_to_{end_d.isoformat()}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/backup")
def download_full_backup(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    json_text = export_full_json_backup(db, current_user)
    today = get_user_today(current_user)
    filename = f"productivity_os_backup_{today.isoformat()}.json"
    return Response(
        content=json_text,
        media_type="application/json; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
