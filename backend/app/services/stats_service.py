from collections import defaultdict
from datetime import date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.mail import EmailLog
from app.models.profile import ImportanceLevel
from app.models.system import MailDailyStat


def refresh_day(db: Session, client_id: int, day: date) -> None:
    """Recount one client's day (UTC) from email_logs. Safe to call repeatedly."""
    start = datetime.combine(day, datetime.min.time())
    end = datetime.combine(day + timedelta(days=1), datetime.min.time())
    final_importance = func.coalesce(
        EmailLog.importance_override_id,
        EmailLog.importance_level_id,
    )

    rows = db.execute(
        select(
            EmailLog.department_id,
            EmailLog.routing_status,
            func.coalesce(EmailLog.sentiment_override, EmailLog.sentiment),
            ImportanceLevel.name,
        )
        .outerjoin(ImportanceLevel, ImportanceLevel.id == final_importance)
        .where(
            EmailLog.client_id == client_id,
            EmailLog.received_at >= start,
            EmailLog.received_at < end,
        )
    ).all()

    agg = defaultdict(
        lambda: {
            "received": 0,
            "routed": 0,
            "general": 0,
            "failed": 0,
            "positive": 0,
            "negative": 0,
            "neutral": 0,
            "imp": defaultdict(int),
        }
    )

    for dept_id, routing, sentiment, level in rows:
        stats = agg[dept_id or 0]
        stats["received"] += 1
        stats[
            "routed"
            if routing == "Sent"
            else "general"
            if routing == "General"
            else "failed"
        ] += 1
        if sentiment:
            stats[sentiment.lower()] += 1
        if level:
            stats["imp"][level] += 1

    db.execute(
        delete(MailDailyStat).where(
            MailDailyStat.client_id == client_id,
            MailDailyStat.stat_date == day,
        )
    )

    for dept_id, stats in agg.items():
        db.add(
            MailDailyStat(
                stat_date=day,
                client_id=client_id,
                department_id=dept_id,
                received=stats["received"],
                routed=stats["routed"],
                general=stats["general"],
                failed=stats["failed"],
                positive=stats["positive"],
                negative=stats["negative"],
                neutral=stats["neutral"],
                by_importance=dict(stats["imp"]),
            )
        )

    db.commit()