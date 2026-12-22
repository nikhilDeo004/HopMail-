from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_scope, require_role
from app.core.scope import Scope
from app.db.session import get_db
from app.models.client import Client
from app.models.system import ReportExport
from app.models.user import User
from app.services import analytics_service as an
from app.services import report_service as rs
from app.services import table_export


router = APIRouter(prefix="/analytics", tags=["analytics"])
Who = Depends(require_role("ClientHead", "DeptHead"))

MEDIA = table_export.MEDIA


@router.get("", dependencies=[Who])
def analytics(
    date_from: date | None = None,
    date_to: date | None = None,
    department_id: int | None = None,
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return an.build_analytics(db, scope, date_from, date_to, department_id)


@router.get("/report", dependencies=[Who])
def report(
    format: str,
    date_from: date | None = None,
    date_to: date | None = None,
    department_id: int | None = None,
    user: User = Depends(get_current_user),
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return make_report(
        db,
        user,
        scope,
        format,
        date_from,
        date_to,
        department_id,
        None,
    )


def make_report(
    db,
    user,
    scope,
    fmt,
    date_from,
    date_to,
    department_id,
    client_id,
):
    if fmt not in MEDIA:
        raise HTTPException(422, "format must be csv, xlsx or pdf")

    df = an.load_frame(
        db,
        scope,
        date_from,
        date_to,
        department_id,
        client_id,
    )
    _, _, d1, d2 = an.parse_range(
        date_from,
        date_to,
        an._tz(db, scope, client_id),
    )
    report_timezone = an._tz(db, scope, client_id)
    filters = []
    departments = an.departments_for(db, scope, client_id)
    resolved_client_id = client_id or scope.client_id
    if resolved_client_id is not None:
        client = db.get(Client, resolved_client_id)
        client_label = client.company_name if client else f"#{resolved_client_id}"
        filters.append(f"Client: {client_label}")
    if scope.is_dept_head:
        department = next(
            (item for item in departments if item.id == scope.department_id),
            None,
        )
        filters.append(
            f"Department: {department.name if department else 'assigned department'}"
        )
    elif department_id is not None:
        department = next(
            (item for item in departments if item.id == department_id),
            None,
        )
        label = "General" if department_id == 0 else (
            department.name if department else f"Department #{department_id}"
        )
        filters.append(f"Department: {label}")
    else:
        filters.append("All departments")
    filter_text = "; ".join(filters)
    metadata = [
        ("Date range", f"{d1} to {d2}"),
        ("Filters", filter_text),
        ("Timezone", report_timezone),
    ]
    subtitle = f"{d1} to {d2} · {filter_text} · Timezone: {report_timezone}"

    if fmt == "csv":
        data = rs.to_csv(df, metadata)
    elif fmt == "xlsx":
        data = rs.to_xlsx(df, subtitle)
    else:
        data = rs.to_pdf(df, "HopMail Analytics Report", subtitle)

    db.add(
        ReportExport(
            user_id=user.id,
            client_id=client_id or scope.client_id,
            format=fmt,
            params={
                "from": str(d1),
                "to": str(d2),
                "department_id": department_id,
                "filters": filter_text,
                "timezone": report_timezone,
            },
        )
    )
    db.commit()

    return table_export.file_response(
        data,
        fmt,
        f"HopMail_Analytics_Report_{d1}_to_{d2}",
    )
