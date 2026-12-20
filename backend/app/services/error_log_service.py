"""Error logs are kept for two days: today and yesterday.

"Day" means a calendar day in HopMail's platform time zone, so a download made
today always contains today's and yesterday's errors and nothing older. The
worker deletes everything older every hour.
"""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd
from sqlalchemy import Select, delete, select
from sqlalchemy.orm import Session

from app.db.types import utcnow
from app.models.system import ErrorLog


PLATFORM_TZ = "Asia/Kolkata"
RETENTION_DAYS = 2  # today + yesterday

EXPORT_COLUMNS = {
    "created_at": f"Time ({PLATFORM_TZ})",
    "level": "Level",
    "source": "Source",
    "client_id": "Client ID",
    "message": "Message",
    "id": "Log ID",
}


def kept_days(now: datetime | None = None) -> tuple[date, date]:
    """(oldest day kept, today) in the platform time zone."""
    tz = ZoneInfo(PLATFORM_TZ)
    today = (now or utcnow()).replace(tzinfo=timezone.utc).astimezone(tz).date()
    return today - timedelta(days=RETENTION_DAYS - 1), today


def window_start(now: datetime | None = None) -> datetime:
    """Start of yesterday in the platform time zone, as naive UTC."""
    first_day, _ = kept_days(now)
    local_midnight = datetime.combine(first_day, time.min, tzinfo=ZoneInfo(PLATFORM_TZ))
    return local_midnight.astimezone(timezone.utc).replace(tzinfo=None)


def purge_old(db: Session, now: datetime | None = None) -> int:
    """Delete error logs from before yesterday. Returns how many were removed."""
    removed = db.execute(
        delete(ErrorLog).where(ErrorLog.created_at < window_start(now))
    ).rowcount or 0
    db.commit()
    return removed


def filtered(
    client_id: int | None = None,
    source: str | None = None,
    now: datetime | None = None,
) -> Select:
    """Error logs still inside the two-day window, newest first."""
    query = select(ErrorLog).where(ErrorLog.created_at >= window_start(now))
    if client_id is not None:
        query = query.where(ErrorLog.client_id == client_id)
    if source is not None:
        query = query.where(ErrorLog.source == source)
    return query.order_by(ErrorLog.created_at.desc(), ErrorLog.id.desc())


def export_frames(
    db: Session,
    client_id: int | None = None,
    source: str | None = None,
    now: datetime | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(summary, logs) tables for the CSV / Excel download."""
    tz = ZoneInfo(PLATFORM_TZ)
    logs = db.scalars(filtered(client_id, source, now)).all()
    rows = [
        {
            "created_at": item.created_at.replace(tzinfo=timezone.utc)
            .astimezone(tz)
            .strftime("%Y-%m-%d %H:%M:%S"),
            "level": item.level,
            "source": item.source,
            "client_id": item.client_id,
            "message": item.message,
            "id": item.id,
        }
        for item in logs
    ]
    table = pd.DataFrame(rows, columns=list(EXPORT_COLUMNS))
    table["client_id"] = table["client_id"].astype("Int64")  # 3, not 3.0
    table = table.rename(columns=EXPORT_COLUMNS)

    first_day, today = kept_days(now)
    by_day = {first_day: 0, today: 0}
    for row in rows:
        day = date.fromisoformat(row["created_at"][:10])
        by_day[day] = by_day.get(day, 0) + 1
    summary = pd.DataFrame(
        [
            ["Today", today.strftime("%d %b %Y"), by_day[today]],
            ["Yesterday", first_day.strftime("%d %b %Y"), by_day[first_day]],
            ["Total", "", len(rows)],
        ],
        columns=["Day", "Date", "Errors"],
    )
    return summary, table
