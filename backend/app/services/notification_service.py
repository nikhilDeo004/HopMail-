from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.types import utcnow
from app.models.notify import Notification, NotificationPrefs
from app.models.user import User
from app.services import mailer


def get_prefs(db: Session, user_id: int) -> NotificationPrefs:
    prefs = db.get(NotificationPrefs, user_id)
    if not prefs:
        prefs = NotificationPrefs(user_id=user_id)
        db.add(prefs)
        db.commit()
        db.refresh(prefs)
    return prefs


def admins(db: Session) -> list[User]:
    return list(
        db.scalars(
            select(User).where(User.role == "Admin", User.is_active.is_(True))
        )
    )


def notify(
    db: Session,
    user_ids: list[int],
    type_: str,
    title: str,
    body: str | None = None,
    link: str | None = None,
    client_id: int | None = None,
    email_log_id: int | None = None,
    email_text: str | None = None,
) -> None:
    """Create notifications and queue enabled emails for tracked delivery."""
    for uid in set(user_ids):
        user = db.get(User, uid)
        if not user or not user.is_active:
            continue

        prefs = get_prefs(db, uid)
        wants_mail = (
            (type_ == "ImportantMail" and prefs.email_important)
            or (type_ == "NegativeMail" and prefs.email_negative)
            or type_ in (
                "RequestPending",
                "AccessDecision",
                "SystemError",
                "Invite",
                "JobDone",
                "ContactMessage",
            )
        )
        should_email = bool(email_text and wants_mail)
        should_record = prefs.inapp_enabled or prefs.digest != "Off" or should_email
        if not should_record:
            continue

        db.add(
            Notification(
                user_id=uid,
                client_id=client_id,
                type=type_,
                title=title[:150],
                body=(email_text or body or "")[:500],
                link=link,
                email_log_id=email_log_id,
                email_delivery_status="Pending" if should_email else "NotRequested",
                email_attempts=0,
            )
        )

    db.commit()

def send_due_digests(db: Session, now: datetime | None = None) -> dict:
    """Send due digests only when SMTP is configured; leave skipped digests due."""
    now = now or utcnow()
    sent = 0
    failed = 0
    skipped = 0

    smtp_configured = bool(
        settings.SMTP_USER.strip() and settings.SMTP_PASSWORD.strip()
    )

    prefs_rows = db.scalars(
        select(NotificationPrefs).where(
            NotificationPrefs.digest.in_(("Daily", "Weekly"))
        )
    )

    for prefs in prefs_rows:
        user = db.get(User, prefs.user_id)
        if not user or not user.is_active:
            continue

        interval = (
            timedelta(days=1)
            if prefs.digest == "Daily"
            else timedelta(days=7)
        )
        anchor = prefs.last_digest_sent_at or prefs.updated_at
        if anchor is None:
            anchor = now - interval

        if now < anchor + interval:
            continue

        notifications = list(
            db.scalars(
                select(Notification)
                .where(
                    Notification.user_id == user.id,
                    Notification.created_at > anchor,
                    Notification.created_at <= now,
                )
                .order_by(Notification.created_at.asc())
            )
        )
        if not notifications:
            continue

        # Keep the digest due. Do not treat development logging as delivery.
        if not smtp_configured:
            skipped += 1
            continue

        period = "Daily" if prefs.digest == "Daily" else "Weekly"
        lines = [
            f"Your HopMail {period.lower()} digest contains "
            f"{len(notifications)} notification(s).",
            "",
        ]

        for notification in notifications:
            lines.append(notification.title)
            if notification.body:
                lines.append(notification.body)
            if notification.link:
                lines.append(
                    f"Open: {settings.FRONTEND_URL.rstrip('/')}{notification.link}"
                )
            lines.append("")

        delivered = mailer.send_mail(
            user.email,
            f"Your HopMail {period} Digest",
            "\n".join(lines),
        )

        if delivered:
            prefs.last_digest_sent_at = now
            sent += 1
        else:
            failed += 1

    db.commit()
    return {"sent": sent, "failed": failed, "skipped": skipped}


def unread_count(db: Session, user_id: int) -> int:
    from sqlalchemy import func

    return (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )
