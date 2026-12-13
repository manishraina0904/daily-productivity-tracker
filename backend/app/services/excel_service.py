from __future__ import annotations

import datetime as dt
import hashlib
import io
import math
import re
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
import xlrd
from dateutil import parser as date_parser

from app.schemas import ExcelPreviewResponse, ParsedActivityRow

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAY_ABBREV = {
    "mon": "Monday",
    "monday": "Monday",
    "tue": "Tuesday",
    "tues": "Tuesday",
    "tuesday": "Tuesday",
    "wed": "Wednesday",
    "wednesday": "Wednesday",
    "thu": "Thursday",
    "thur": "Thursday",
    "thurs": "Thursday",
    "thursday": "Thursday",
    "fri": "Friday",
    "friday": "Friday",
    "sat": "Saturday",
    "saturday": "Saturday",
    "sun": "Sunday",
    "sunday": "Sunday",
    "daily": "Daily",
    "everyday": "Daily",
    "every day": "Daily",
    "all": "Daily",
    "all days": "Daily",
}

FIELD_SYNONYMS: dict[str, list[str]] = {
    "date": ["date", "schedule date", "scheduled date", "calendar date", "full date", "dt"],
    "day": ["day", "day of week", "weekday", "days"],
    "start_time": ["start time", "start", "from", "begin", "starts", "start_time"],
    "end_time": ["end time", "end", "to", "finish", "ends", "end_time"],
    "activity": ["activity", "task", "title", "subject", "activity name", "task name", "name"],
    "category": ["category", "type", "group", "tag", "bucket", "area"],
    "description": ["description", "what to do", "details", "instructions", "task details", "summary"],
    "priority": ["priority", "importance", "urgency", "prio"],
    "expected_output": ["expected output", "output", "deliverable", "goal", "outcome", "target"],
    "duration": ["duration", "planned duration", "length", "minutes", "hours", "hrs", "time"],
    "recurring": ["recurring", "recurrence", "repeat", "frequency", "schedule type"],
    "notes": ["notes", "note", "remarks", "comments", "comment"],
}


def compute_file_sha256(file_bytes: bytes) -> str:
    return hashlib.sha256(file_bytes).hexdigest()


def read_master_timetable_file(path: str | Path) -> tuple[bytes, str]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Master Excel timetable not found at '{p}'.")
    return p.read_bytes(), p.name


def _is_missing(val: Any) -> bool:
    return val is None or (isinstance(val, float) and math.isnan(val))


def read_excel_sheets(file_bytes: bytes, filename: str) -> tuple[list[str], dict[str, list[list[Any]]]]:
    lower = filename.lower()
    if lower.endswith(".xls") and not lower.endswith(".xlsx"):
        book = xlrd.open_workbook(file_contents=file_bytes)
        sheets = list(book.sheet_names())
        data: dict[str, list[list[Any]]] = {}
        for s_name in sheets:
            sheet = book.sheet_by_name(s_name)
            rows: list[list[Any]] = []
            for r_idx in range(sheet.nrows):
                row_vals: list[Any] = []
                for c_idx in range(sheet.ncols):
                    cell = sheet.cell(r_idx, c_idx)
                    if cell.ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                        row_vals.append(None)
                    elif cell.ctype == xlrd.XL_CELL_DATE:
                        row_vals.append(xlrd.xldate_as_datetime(cell.value, book.datemode))
                    elif cell.ctype == xlrd.XL_CELL_BOOLEAN:
                        row_vals.append(bool(cell.value))
                    else:
                        row_vals.append(cell.value)
                rows.append(row_vals)
            data[s_name] = rows
        return sheets, data

    wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True, read_only=True)
    try:
        sheets = list(wb.sheetnames)
        data = {}
        for sheet in sheets:
            ws = wb[sheet]
            rows: list[list[Any]] = []
            for row in ws.iter_rows(values_only=True):
                rows.append(list(row))
            data[sheet] = rows
        return sheets, data
    finally:
        wb.close()


def _clean_cell_str(val: Any) -> str:
    if _is_missing(val):
        return ""
    return str(val).strip()


def detect_header_row(rows: list[list[Any]]) -> int:
    best_idx = 0
    best_score = -1
    all_keywords = {kw for kws in FIELD_SYNONYMS.values() for kw in kws}
    for idx, row in enumerate(rows[:15]):
        non_empty = [_clean_cell_str(c).lower() for c in row if _clean_cell_str(c)]
        if len(non_empty) < 2:
            continue
        score = 0
        for cell in non_empty:
            normalized = re.sub(r"[_-]+", " ", cell).strip()
            if normalized in all_keywords:
                score += 3
            elif any(kw in normalized for kw in ("date", "day", "start", "end", "activity", "task", "category", "time")):
                score += 1
        if score > best_score:
            best_score = score
            best_idx = idx
    return best_idx


def suggest_column_mapping(columns: list[str]) -> dict[str, str | None]:
    mapping: dict[str, str | None] = {field: None for field in FIELD_SYNONYMS}
    used_cols: set[str] = set()

    for field, synonyms in FIELD_SYNONYMS.items():
        for col in columns:
            if col in used_cols:
                continue
            norm = re.sub(r"[_-]+", " ", col).strip().lower()
            if norm in synonyms:
                mapping[field] = col
                used_cols.add(col)
                break

    for field, synonyms in FIELD_SYNONYMS.items():
        if mapping[field] is not None:
            continue
        for col in columns:
            if col in used_cols:
                continue
            norm = re.sub(r"[_-]+", " ", col).strip().lower()
            if any(syn in norm for syn in synonyms):
                mapping[field] = col
                used_cols.add(col)
                break

    return mapping


def _extract_table(rows: list[list[Any]], header_row: int) -> tuple[list[str], list[dict[str, Any]]]:
    if not rows or header_row >= len(rows):
        return [], []
    raw_headers = rows[header_row]
    columns: list[str] = []
    seen: dict[str, int] = {}
    for i, h in enumerate(raw_headers):
        label = _clean_cell_str(h) or f"Column_{i + 1}"
        if label in seen:
            seen[label] += 1
            label = f"{label}_{seen[label]}"
        else:
            seen[label] = 1
        columns.append(label)

    records: list[dict[str, Any]] = []
    for raw in rows[header_row + 1 :]:
        if not any(_clean_cell_str(c) for c in raw):
            continue
        rec: dict[str, Any] = {}
        for idx, col in enumerate(columns):
            val = raw[idx] if idx < len(raw) else None
            if isinstance(val, dt.datetime):
                rec[col] = val.strftime("%H:%M") if val.year in (1899, 1900) else val.isoformat()
            elif isinstance(val, dt.time):
                rec[col] = val.strftime("%H:%M")
            elif isinstance(val, dt.date):
                rec[col] = val.isoformat()
            else:
                rec[col] = None if _is_missing(val) else val
        records.append(rec)
    return columns, records


def normalize_date_value(val: Any) -> dt.date | None:
    if _is_missing(val):
        return None
    if isinstance(val, dt.datetime):
        if val.year in (1899, 1900):
            return None
        return val.date()
    if isinstance(val, dt.date):
        return val
    if isinstance(val, (int, float)):
        num = float(val)
        if 20000 <= num <= 80000:
            base = dt.date(1899, 12, 30)
            return base + dt.timedelta(days=int(num))
        return None

    s = str(val).strip()
    if not s:
        return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T.*)?", s):
        try:
            return dt.date.fromisoformat(s[:10])
        except ValueError:
            return None
    try:
        parsed = date_parser.parse(s, dayfirst=False, fuzzy=False)
        if 1990 <= parsed.year <= 2100:
            return parsed.date()
    except Exception:
        try:
            parsed = date_parser.parse(s, dayfirst=True, fuzzy=False)
            if 1990 <= parsed.year <= 2100:
                return parsed.date()
        except Exception:
            return None
    return None


def normalize_time_value(val: Any) -> str | None:
    if _is_missing(val):
        return None
    if isinstance(val, dt.datetime):
        return f"{val.hour:02d}:{val.minute:02d}"
    if isinstance(val, dt.time):
        return f"{val.hour:02d}:{val.minute:02d}"
    if isinstance(val, (int, float)):
        num = float(val)
        if 0 <= num < 1:
            total_minutes = round(num * 24 * 60)
            hh, mm = divmod(total_minutes % (24 * 60), 60)
            return f"{hh:02d}:{mm:02d}"
        if 1 <= num <= 2400 and num == int(num):
            s = str(int(num)).zfill(4)
            hh, mm = int(s[:2]), int(s[2:])
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                return f"{hh:02d}:{mm:02d}"

    s = str(val).strip()
    if not s:
        return None

    if re.fullmatch(r"\d{1,2}\.\d{2}", s):
        s = s.replace(".", ":")

    am_pm_match = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?(?::\d{2})?\s*([AaPp][Mm])", s)
    if am_pm_match:
        hh = int(am_pm_match.group(1))
        mm = int(am_pm_match.group(2) or 0)
        meridiem = am_pm_match.group(3).upper()
        if not (1 <= hh <= 12 and 0 <= mm <= 59):
            return None
        if meridiem == "AM":
            hh = 0 if hh == 12 else hh
        else:
            hh = 12 if hh == 12 else hh + 12
        return f"{hh:02d}:{mm:02d}"

    h24_match = re.fullmatch(r"(\d{1,2}):(\d{2})(?::\d{2})?", s)
    if h24_match:
        hh = int(h24_match.group(1))
        mm = int(h24_match.group(2))
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return f"{hh:02d}:{mm:02d}"
        return None

    return None


def time_to_minutes(hhmm: str) -> int:
    hh, mm = map(int, hhmm.split(":"))
    return hh * 60 + mm


def parse_duration_minutes(val: Any, is_hours_col: bool = False) -> int | None:
    if _is_missing(val):
        return None
    if isinstance(val, (int, float)):
        v = float(val)
        if v <= 0:
            return None
        return round(v * 60) if is_hours_col else round(v)
    s = str(val).strip().lower()
    if not s:
        return None
    hr_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hour|hours)", s)
    min_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:m|min|mins|minute|minutes)", s)
    total = 0.0
    if hr_match:
        total += float(hr_match.group(1)) * 60
    if min_match:
        total += float(min_match.group(1))
    if hr_match or min_match:
        return round(total) if total > 0 else None
    if re.fullmatch(r"\d+(?:\.\d+)?", s):
        num = float(s)
        return round(num * 60) if is_hours_col else round(num)
    return None


def expand_days(raw_day: str) -> list[str]:
    clean = raw_day.strip()
    if not clean:
        return ["Daily"]
    low = clean.lower()
    if low in ("weekdays", "mon-fri", "monday-friday", "mon - fri"):
        return WEEKDAYS[:5]
    if low in ("weekend", "weekends", "sat-sun", "saturday-sunday"):
        return WEEKDAYS[5:]
    if low in WEEKDAY_ABBREV:
        return [WEEKDAY_ABBREV[low]]
    parts = [p.strip() for p in re.split(r"[,;/]+", clean) if p.strip()]
    resolved: list[str] = []
    for p in parts:
        pl = p.lower()
        if pl in WEEKDAY_ABBREV:
            resolved.append(WEEKDAY_ABBREV[pl])
        else:
            resolved.append(p.title())
    return resolved or ["Daily"]


def normalize_priority(raw: Any) -> tuple[str, str | None]:
    s = _clean_cell_str(raw).lower()
    if not s:
        return "Medium", None
    if s in ("high", "h", "urgent", "critical", "p1"):
        return "High", None
    if s in ("medium", "med", "m", "normal", "p2"):
        return "Medium", None
    if s in ("low", "l", "p3"):
        return "Low", None
    return "Medium", f"Unrecognized priority '{raw}', defaulted to Medium."


def normalize_recurrence(raw: Any, day_of_week: str, has_explicit_date: bool) -> str:
    if has_explicit_date:
        s = _clean_cell_str(raw).lower()
        if s in ("daily", "weekly"):
            return s.title()
        return "Dated"
    s = _clean_cell_str(raw).lower()
    if s in ("daily", "everyday", "every day"):
        return "Daily"
    if s in ("weekly", "every week", "week"):
        return "Weekly"
    if s in ("once", "one-time", "one time", "single"):
        return "Once"
    return "Daily" if day_of_week == "Daily" else "Weekly"


def parse_master_excel_workbook(file_bytes: bytes, filename: str = "master_timetable.xlsx") -> ExcelPreviewResponse:
    """Parse all timetable sheets from the project's master Excel workbook, skipping Instructions/helper tabs."""
    sheets, data = read_excel_sheets(file_bytes, filename)
    if not sheets:
        raise ValueError("Master Excel workbook contains no sheets.")

    parsed_rows: list[ParsedActivityRow] = []
    global_warnings: list[str] = []
    sheets_processed: list[str] = []
    seen_keys: dict[tuple[str, str, str, str], int] = {}
    row_counter = 0

    for cur_sheet in sheets:
        # Skip non-timetable documentation/instructions sheets automatically
        if cur_sheet.strip().lower() in ("instructions", "readme", "guide", "help"):
            continue

        rows_raw = data[cur_sheet]
        cur_header_row = detect_header_row(rows_raw)
        columns, records = _extract_table(rows_raw, cur_header_row)
        if not columns or not records:
            global_warnings.append(f"Sheet '{cur_sheet}' is empty and was skipped.")
            continue

        cur_mapping = suggest_column_mapping(columns)
        # Ensure this sheet actually has timetable columns (start_time + end_time + activity)
        if not (cur_mapping.get("activity") and cur_mapping.get("start_time") and cur_mapping.get("end_time")):
            global_warnings.append(f"Sheet '{cur_sheet}' lacks Start Time / End Time / Activity columns and was skipped.")
            continue

        sheets_processed.append(cur_sheet)

        for rec in records:
            def get_mapped(field: str) -> Any:
                col = cur_mapping.get(field)
                return rec.get(col) if col else None

            raw_date = get_mapped("date")
            raw_day = _clean_cell_str(get_mapped("day"))
            parsed_date = normalize_date_value(raw_date)
            date_error: str | None = None
            date_warn: str | None = None

            if cur_mapping.get("date"):
                if raw_date is not None and _clean_cell_str(raw_date) != "":
                    if parsed_date is None:
                        date_error = f"Invalid date value '{raw_date}'."
                elif not raw_day:
                    date_error = "Missing date."

            if parsed_date is not None:
                days = [parsed_date.strftime("%A")]
            else:
                days = expand_days(raw_day)

            raw_start = get_mapped("start_time")
            raw_end = get_mapped("end_time")
            activity_name = _clean_cell_str(get_mapped("activity"))
            category = _clean_cell_str(get_mapped("category"))
            description = _clean_cell_str(get_mapped("description"))
            priority_val, prio_warn = normalize_priority(get_mapped("priority"))
            expected_output = _clean_cell_str(get_mapped("expected_output"))
            raw_duration = get_mapped("duration")
            raw_recurring = get_mapped("recurring")
            notes = _clean_cell_str(get_mapped("notes"))

            for day in days:
                row_counter += 1
                errors: list[str] = []
                warnings: list[str] = []

                if date_error:
                    errors.append(date_error)
                if date_warn:
                    warnings.append(date_warn)

                if day not in WEEKDAYS and day != "Daily":
                    errors.append(f"Invalid day '{day}'. Expected Monday-Sunday or Daily.")

                if not activity_name:
                    errors.append("Missing activity name.")

                start_hhmm = normalize_time_value(raw_start)
                end_hhmm = normalize_time_value(raw_end)

                if not start_hhmm:
                    errors.append(f"Invalid or missing start time ({raw_start!r}).")
                if not end_hhmm:
                    errors.append(f"Invalid or missing end time ({raw_end!r}).")

                duration_mins = 0
                crosses_midnight = False
                if start_hhmm and end_hhmm:
                    s_min = time_to_minutes(start_hhmm)
                    e_min = time_to_minutes(end_hhmm)
                    if e_min == s_min:
                        errors.append(f"End time ({end_hhmm}) cannot equal start time ({start_hhmm}).")
                    elif e_min < s_min:
                        crosses_midnight = True
                        duration_mins = (24 * 60 - s_min) + e_min
                        warnings.append(
                            f"Activity extends across midnight ({start_hhmm} -> {end_hhmm}, {duration_mins} min)."
                        )
                    else:
                        duration_mins = e_min - s_min

                    if duration_mins > 0:
                        dur_col_name = (cur_mapping.get("duration") or "").lower()
                        excel_dur = parse_duration_minutes(raw_duration, is_hours_col=("hour" in dur_col_name or "hr" in dur_col_name))
                        if excel_dur is not None and abs(excel_dur - duration_mins) > 1:
                            warnings.append(
                                f"Duration column ({excel_dur} min) differs from Start/End span ({duration_mins} min); using {duration_mins} min."
                            )

                if not category:
                    category = "General"
                    warnings.append("Missing category; defaulted to 'General'.")
                if prio_warn:
                    warnings.append(prio_warn)

                recurrence = normalize_recurrence(raw_recurring, day, parsed_date is not None)

                # Deduplicate identical rows automatically so duplicate tasks are never created
                date_or_day = parsed_date.isoformat() if parsed_date else day
                dup_key = (date_or_day, start_hhmm or "", end_hhmm or "", activity_name.lower())
                if dup_key in seen_keys and activity_name:
                    global_warnings.append(
                        f"Duplicate activity '{activity_name}' ({date_or_day} {start_hhmm}-{end_hhmm}) skipped (already present at row #{seen_keys[dup_key]})."
                    )
                    continue
                if activity_name and not errors:
                    seen_keys[dup_key] = row_counter

                parsed_rows.append(
                    ParsedActivityRow(
                        row_index=row_counter,
                        sheet_name=cur_sheet,
                        schedule_date=parsed_date,
                        day_of_week=day,
                        start_time=start_hhmm or "00:00",
                        end_time=end_hhmm or "00:00",
                        crosses_midnight=crosses_midnight,
                        planned_duration_minutes=duration_mins,
                        activity_name=activity_name,
                        category=category,
                        description=description,
                        priority=priority_val,
                        expected_output=expected_output,
                        recurrence_rule=recurrence,
                        notes=notes,
                        warnings=warnings,
                        errors=errors,
                    )
                )

    valid_rows = [r for r in parsed_rows if not r.errors]
    error_count = len(parsed_rows) - len(valid_rows)
    warning_count = sum(1 for r in parsed_rows if r.warnings)

    all_dates = sorted({r.schedule_date for r in valid_rows if r.schedule_date is not None})
    if not parsed_rows:
        global_warnings.append("No data rows were detected across the master Excel sheets.")

    return ExcelPreviewResponse(
        rows=parsed_rows,
        valid_count=len(valid_rows),
        error_count=error_count,
        warning_count=warning_count,
        sheets_processed=sheets_processed,
        unique_dates_count=len(all_dates),
        date_range_start=all_dates[0] if all_dates else None,
        date_range_end=all_dates[-1] if all_dates else None,
        global_warnings=global_warnings,
    )


def extract_weekly_focus(file_bytes: bytes, filename: str = "master_timetable.xlsx") -> dict[str, dict[str, str]]:
    """Extract Day -> {interview_prep_focus, project_focus} from an optional 'Weekly focus' sheet."""
    try:
        sheets, data = read_excel_sheets(file_bytes, filename)
    except Exception:
        return {}
    focus_sheet = next((s for s in sheets if "weekly focus" in s.lower()), None)
    if not focus_sheet:
        return {}
    rows_raw = data[focus_sheet]
    header_idx = 0
    for idx, row in enumerate(rows_raw[:10]):
        cells = [_clean_cell_str(c).lower() for c in row if _clean_cell_str(c)]
        if any("day" == c for c in cells) and len(cells) >= 2:
            header_idx = idx
            break
    cols, records = _extract_table(rows_raw, header_idx)
    if not cols:
        return {}
    day_col = next((c for c in cols if c.lower().strip() == "day"), cols[0])
    interview_col = next((c for c in cols if "interview" in c.lower()), cols[1] if len(cols) > 1 else None)
    project_col = next((c for c in cols if "project" in c.lower()), cols[2] if len(cols) > 2 else None)
    out: dict[str, dict[str, str]] = {}
    for rec in records:
        raw_day = _clean_cell_str(rec.get(day_col))
        if not raw_day:
            continue
        norm_days = expand_days(raw_day)
        for d in norm_days:
            out[d] = {
                "interview_prep_focus": _clean_cell_str(rec.get(interview_col)) if interview_col else "",
                "project_focus": _clean_cell_str(rec.get(project_col)) if project_col else "",
            }
    return out


SAMPLE_ROWS = [
    ("Monday", "10:00", "10:15", "Morning Setup", "Personal Development", "Prepare workspace", "Medium", "Workspace ready", "15 min", "Daily", "Clean desk and plan top 3 goals"),
    ("Monday", "10:15", "11:15", "Job Applications", "Career & Job Search", "Search AI/ML vacancies and apply", "High", "3-5 applications", "60 min", "Daily", "Tailor resume per role"),
    ("Monday", "11:15", "12:00", "HR Outreach", "HR Emails & Networking", "Send personalized recruiter emails", "High", "5 emails", "45 min", "Daily", "Track outreach in CRM"),
    ("Monday", "12:00", "13:00", "Networking", "HR Emails & Networking", "LinkedIn networking and follow-ups", "Medium", "3 connections", "60 min", "Daily", "Engage with AI builders"),
    ("Monday", "13:00", "14:00", "Lunch", "Meals", "Meal and relaxation", "Low", "Complete meal", "60 min", "Daily", "Step away from screens"),
    ("Monday", "14:00", "16:00", "AI Project Development", "AI/ML Project Development", "Implement project features", "High", "Working feature", "120 min", "Daily", "Deep focus block"),
    ("Monday", "16:00", "18:00", "Claude Learning", "Claude Courses & Certification", "Complete lessons and exercises", "High", "Course progress", "120 min", "Daily", "Write summary notes"),
    ("Monday", "18:00", "19:00", "Evening Rest", "Breaks & Rest", "Walk and relax", "Low", "Refresh", "60 min", "Daily", "Outdoor walk"),
    ("Monday", "19:00", "20:00", "Project Development", "AI/ML Project Development", "Testing, documentation and improvements", "High", "Tested feature", "60 min", "Daily", "Commit clean PR"),
    ("Monday", "20:00", "20:30", "Dinner", "Meals", "Dinner", "Low", "Complete meal", "30 min", "Daily", "Hydrate"),
    ("Monday", "20:30", "22:00", "Interview Preparation", "Technical Interview Preparation", "Python, SQL, DSA and GenAI interviews", "High", "Interview practice", "90 min", "Daily", "Solve 2 medium problems"),
    ("Monday", "22:00", "22:30", "Daily Review", "Personal Development", "Review achievements and plan tomorrow", "Medium", "Daily report", "30 min", "Daily", "Complete Daily Review form"),
]


def build_template_workbook_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Timetable"

    headers = [
        "Date",
        "Day",
        "Start Time",
        "End Time",
        "Activity",
        "Category",
        "Description",
        "Priority",
        "Expected Output",
        "Duration",
        "Recurring",
        "Notes",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(color="F8FAFC", bold=True, size=11)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for row in SAMPLE_ROWS:
        ws.append(["", *row])

    widths = [14, 14, 12, 12, 26, 30, 38, 12, 24, 12, 12, 32]
    for idx, w in enumerate(widths, start=1):
        col_letter = openpyxl.utils.get_column_letter(idx)
        ws.column_dimensions[col_letter].width = w

    guide = wb.create_sheet(title="Instructions")
    guide.append(["Field", "Accepted Values / Notes"])
    guide.append(["Date (Optional)", "Specific calendar date (YYYY-MM-DD, e.g. 2026-01-15) for full-year date-specific schedules. Leave blank for weekday/daily recurring rows."])
    guide.append(["Day", "Monday..Sunday, Daily, Weekdays, or comma-separated days (derived automatically if Date is set)."])
    guide.append(["Start Time / End Time", "24h (14:00), 12h (02:00 PM), or Excel Time cells. Midnight-crossing intervals (e.g. 23:00 to 01:00) are supported."])
    guide.append(["Priority", "High, Medium, or Low"])
    guide.append(["Recurring", "Dated (when Date is set), Daily, Weekly, or Once"])
    guide.column_dimensions["A"].width = 24
    guide.column_dimensions["B"].width = 88

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf.getvalue()
