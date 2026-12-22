from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.scope import Scope, apply_scope
from app.models.client import Client, Department
from app.models.mail import EmailLog
from app.models.profile import ImportanceLevel
from app.services.mail_service import FINAL_IMP, FINAL_SENT


SENTS = ["Positive", "Negative", "Neutral"]


def _zone(tz: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(tz or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def parse_range(
    date_from: date | None,
    date_to: date | None,
    tz: str | None = "UTC",
) -> tuple[datetime, datetime, date, date]:
    """Turn calendar days in the company's time zone into a UTC [start, end) window.

    received_at is stored in UTC, but people pick days in their own time zone,
    and the charts group mail by local day. Both must use the same days.
    """
    zone = _zone(tz)
    d_to = date_to or datetime.now(zone).date()
    d_from = date_from or d_to - timedelta(days=29)
    if (d_to - d_from).days > 180:
        d_from = d_to - timedelta(days=180)

    def utc_midnight(day: date) -> datetime:
        local_midnight = datetime.combine(day, time.min, tzinfo=zone)
        return local_midnight.astimezone(timezone.utc).replace(tzinfo=None)

    return (
        utc_midnight(d_from),
        utc_midnight(d_to + timedelta(days=1)),
        d_from,
        d_to,
    )


def load_frame(
    db: Session,
    scope: Scope,
    date_from: date | None,
    date_to: date | None,
    department_id: int | None = None,
    client_id: int | None = None,
) -> pd.DataFrame:
    start, end, _, _ = parse_range(date_from, date_to, _tz(db, scope, client_id))

    stmt = (
        select(
            EmailLog.id,
            EmailLog.client_id,
            EmailLog.subject,
            EmailLog.sender,
            EmailLog.received_at,
            EmailLog.department_id,
            Department.name.label("department"),
            EmailLog.routing_status,
            EmailLog.analysis_status,
            FINAL_SENT.label("sentiment"),
            ImportanceLevel.name.label("importance"),
            ImportanceLevel.rank_order.label("rank"),
            ImportanceLevel.color.label("color"),
            EmailLog.needs_review,
            EmailLog.is_spam,
        )
        .select_from(EmailLog)
        .outerjoin(Department, Department.id == EmailLog.department_id)
        .outerjoin(ImportanceLevel, ImportanceLevel.id == FINAL_IMP)
        .where(
            EmailLog.received_at >= start,
            EmailLog.received_at < end,
        )
    )

    stmt = apply_scope(stmt, EmailLog, scope, client_id)

    if department_id is not None and not scope.is_dept_head:
        stmt = stmt.where(
            EmailLog.department_id.is_(None)
            if department_id == 0
            else EmailLog.department_id == department_id
        )

    rows = db.execute(stmt).all()
    cols = [
        "id",
        "client_id",
        "subject",
        "sender",
        "received_at",
        "department_id",
        "department",
        "routing_status",
        "analysis_status",
        "sentiment",
        "importance",
        "rank",
        "color",
        "needs_review",
        "is_spam",
    ]
    df = pd.DataFrame([tuple(row) for row in rows], columns=cols)
    df["department"] = df["department"].fillna("General")
    return df


def _tz(db: Session, scope: Scope, client_id: int | None) -> str:
    cid = client_id or scope.client_id
    client = db.get(Client, cid) if cid else None
    return client.timezone if client else "UTC"


def kpis(df: pd.DataFrame) -> dict:
    if df.empty:
        return dict(
            received=0,
            routed=0,
            general=0,
            failed=0,
            important=0,
            negative=0,
            positive=0,
            neutral=0,
            pending_analysis=0,
            needs_review=0,
        )

    return {
        "received": int(len(df)),
        "routed": int((df.routing_status == "Sent").sum()),
        "general": int((df.routing_status == "General").sum()),
        "failed": int((df.routing_status == "Failed").sum()),
        "important": int((df["rank"] == 1).sum()),
        "negative": int((df.sentiment == "Negative").sum()),
        "positive": int((df.sentiment == "Positive").sum()),
        "neutral": int((df.sentiment == "Neutral").sum()),
        "pending_analysis": int((df.analysis_status == "Pending").sum()),
        "needs_review": int(df.needs_review.sum()),
    }


def by_department(
    df: pd.DataFrame,
    depts: list[Department],
    include_general: bool,
) -> list[dict]:
    out = []

    for dept in depts:
        part = df[df.department_id == dept.id] if not df.empty else df
        out.append(
            {
                "id": dept.id,
                "client_id": dept.client_id,
                "name": dept.name,
                **kpis(part),
            }
        )

    if include_general:
        part = df[df.department_id.isna()] if not df.empty else df
        out.append({"id": 0, "name": "General", **kpis(part)})

    return out


def sentiment_counts(df: pd.DataFrame) -> dict:
    return {
        sentiment: int((df.sentiment == sentiment).sum()) if not df.empty else 0
        for sentiment in SENTS
    }


def importance_counts(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []

    grouped = (
        df.dropna(subset=["importance"])
        .groupby(["importance", "color", "rank"])
        .size()
        .reset_index(name="count")
    )

    return [
        {
            "name": row.importance,
            "color": row.color,
            "rank": int(row["rank"]),
            "count": int(row["count"]),
        }
        for _, row in grouped.sort_values("rank").iterrows()
    ]


def _local(df: pd.DataFrame, tz: str) -> pd.Series:
    return pd.to_datetime(df.received_at).dt.tz_localize("UTC").dt.tz_convert(tz)


def sentiment_trend(df: pd.DataFrame, tz: str) -> list[dict]:
    if df.empty:
        return []

    temp = df.assign(day=_local(df, tz).dt.date.astype(str))
    temp = temp[temp.sentiment.notna()]
    pivot = temp.pivot_table(
        index="day",
        columns="sentiment",
        values="id",
        aggfunc="count",
        fill_value=0,
    )

    for sentiment in SENTS:
        if sentiment not in pivot.columns:
            pivot[sentiment] = 0

    return [
        {
            "date": index,
            **{sentiment: int(row[sentiment]) for sentiment in SENTS},
        }
        for index, row in pivot.sort_index().iterrows()
    ]


def volume(
    df: pd.DataFrame,
    tz: str,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    if df.empty:
        return {
            "by_day": (
                [
                    {
                        "date": (date_from + timedelta(days=offset)).isoformat(),
                        "count": 0,
                    }
                    for offset in range((date_to - date_from).days + 1)
                ]
                if date_from and date_to and date_to >= date_from
                else []
            ),
        }

    local = _local(df, tz)
    daily_counts = local.dt.date.astype(str).value_counts()
    if date_from and date_to and date_to >= date_from:
        by_day = [
            {
                "date": (date_from + timedelta(days=offset)).isoformat(),
                "count": int(
                    daily_counts.get(
                        (date_from + timedelta(days=offset)).isoformat(),
                        0,
                    )
                ),
            }
            for offset in range((date_to - date_from).days + 1)
        ]
    else:
        by_day = [
            {"date": day, "count": int(count)}
            for day, count in daily_counts.sort_index().items()
        ]

    return {
        "by_day": by_day,
    }


def importance_by_department(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []

    temp = df.dropna(subset=["importance"])
    pivot = temp.pivot_table(
        index="department",
        columns="importance",
        values="id",
        aggfunc="count",
        fill_value=0,
    )

    return [
        {
            "department": index,
            **{column: int(value) for column, value in row.items()},
        }
        for index, row in pivot.iterrows()
    ]


def sentiment_by_department(df: pd.DataFrame) -> list[dict]:
    if df.empty:
        return []

    analyzed = df.dropna(subset=["sentiment"])
    if analyzed.empty:
        return []

    pivot = analyzed.pivot_table(
        index="department",
        columns="sentiment",
        values="id",
        aggfunc="count",
        fill_value=0,
    )
    for sentiment in SENTS:
        if sentiment not in pivot.columns:
            pivot[sentiment] = 0

    return [
        {
            "department": department,
            **{sentiment: int(row[sentiment]) for sentiment in SENTS},
        }
        for department, row in pivot.sort_index().iterrows()
    ]


def top_senders(df: pd.DataFrame, n: int = 10) -> list[dict]:
    if df.empty:
        return []

    return [
        {"sender": sender, "count": int(count)}
        for sender, count in df.sender.value_counts().head(n).items()
    ]

def departments_for(
    db: Session,
    scope: Scope,
    client_id: int | None,
) -> list[Department]:
    cid = client_id if client_id is not None else scope.client_id

    query = select(Department).where(Department.is_active.is_(True))

    if cid is not None:
        query = query.where(Department.client_id == cid)
    elif not scope.is_admin:
        return []

    if scope.is_dept_head:
        query = query.where(Department.id == scope.department_id)

    return list(db.scalars(query.order_by(Department.name)))


def build_analytics(
    db: Session,
    scope: Scope,
    date_from,
    date_to,
    department_id=None,
    client_id=None,
) -> dict:
    df = load_frame(db, scope, date_from, date_to, department_id, client_id)
    tz = _tz(db, scope, client_id)
    _, _, d_from, d_to = parse_range(date_from, date_to, tz)
    depts = departments_for(db, scope, client_id)
    filter_parts = []
    resolved_client_id = client_id or scope.client_id
    if resolved_client_id is not None:
        client = db.get(Client, resolved_client_id)
        client_label = client.company_name if client else f"#{resolved_client_id}"
        filter_parts.append(f"Client: {client_label}")
    if scope.is_dept_head:
        selected_department = next(
            (department for department in depts if department.id == scope.department_id),
            None,
        )
        filter_parts.append(
            f"Department: {selected_department.name if selected_department else 'assigned department'}"
        )
    elif department_id is not None:
        selected_department = next(
            (department for department in depts if department.id == department_id),
            None,
        )
        department_name = (
            "General"
            if department_id == 0
            else selected_department.name
            if selected_department
            else f"Department #{department_id}"
        )
        filter_parts.append(f"Department: {department_name}")
    else:
        filter_parts.append("All departments")
    filters = "; ".join(filter_parts)

    return {
        "range": {"from": str(d_from), "to": str(d_to)},
        "timezone": tz,
        "filters": filters,
        "kpis": kpis(df),
        "by_department": by_department(
            df,
            depts,
            include_general=not scope.is_dept_head and department_id is None,
        ),
        "sentiment": sentiment_counts(df),
        "importance": importance_counts(df),
        "sentiment_trend": sentiment_trend(df, tz),
        "sentiment_by_department": sentiment_by_department(df),
        "volume": volume(df, tz, d_from, d_to),
        "importance_by_department": importance_by_department(df),
        "top_senders": top_senders(df),
    }


def dashboard(
    db: Session,
    scope: Scope,
    date_from,
    date_to,
) -> dict:
    data = build_analytics(db, scope, date_from, date_to)
    df = load_frame(db, scope, date_from, date_to)

    if df.empty:
        attention = df
    else:
        attention = (
            df[(df["rank"] == 1) | (df.sentiment == "Negative")]
            .sort_values("received_at", ascending=False)
            .head(10)
        )

    data["attention"] = (
        [
            {
                "id": int(row.id),
                "subject": row.subject,
                "department": row.department,
                "sentiment": row.sentiment,
                "importance": row.importance,
                "color": row.color,
                "received_at": row.received_at,
            }
            for row in attention.itertuples()
        ]
        if not attention.empty
        else []
    )

    return data
