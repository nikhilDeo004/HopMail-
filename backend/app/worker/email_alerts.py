import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.types import utcnow
from app.models.notify import Notification, NotificationPrefs
from app.models.user import User
from app.services.mailer import send_alert


logger = logging.getLogger(__name__)

MAX_EMAIL_ATTEMPTS = 5


def deliver_pending_alert_emails(
    db: Session,
    batch_size: int = 25,
) -> dict[str, int]:
    """Send queued notification emails and record each delivery result."""
    # Prevent development-mode mail logging from being counted as a real send.
    # Leave queued emails pending so the worker can deliver them once SMTP is set.
    if not settings.SMTP_USER.strip() or not settings.SMTP_PASSWORD.strip():
        return {
            "checked": 0,
            "sent": 0,
            "failed": 0,
            "skipped": 0,
        }

    query = (
        select(Notification)
        .where(
            Notification.email_delivery_status.in_(("Pending", "Failed")),
            Notification.email_attempts < MAX_EMAIL_ATTEMPTS,
        )
        .order_by(Notification.created_at, Notification.id)
        .limit(max(1, min(batch_size, 100)))
        .with_for_update(skip_locked=True)
    )

    notifications = list(db.scalars(query))

    sent_count = 0
    failed_count = 0
    skipped_count = 0

    for notification in notifications:
        user = db.get(User, notification.user_id)

        if user is None or not user.is_active:
            notification.email_delivery_status = "NotRequested"
            notification.email_last_error = "User is missing or inactive"
            skipped_count += 1
            db.commit()
            continue

        prefs = db.get(NotificationPrefs, user.id)
        if notification.type == "ImportantMail":
            email_enabled = prefs.email_important if prefs else True
        elif notification.type == "NegativeMail":
            email_enabled = prefs.email_negative if prefs else True
        elif notification.type in {
            "RequestPending",
            "AccessDecision",
            "Invite",
            "SystemError",
            "JobDone",
            "ContactMessage",
        }:
            email_enabled = True
        else:
            email_enabled = False

        if not email_enabled:
            notification.email_delivery_status = "NotRequested"
            notification.email_last_error = None
            skipped_count += 1
            db.commit()
            continue

        notification.email_attempts += 1

        link = notification.link or ""
        if link.startswith("/"):
            link = f"{settings.FRONTEND_URL.rstrip('/')}{link}"

        text = notification.title
        if notification.body:
            text += f"\n{notification.body}"
        if link:
            text += f"\nOpen HopMail: {link}"

        try:
            delivered = send_alert(user.email, notification.title, text)
        except Exception:
            logger.exception(
                "Notification email delivery raised an exception "
                "for notification_id=%s",
                notification.id,
            )
            delivered = False

        if delivered:
            notification.email_delivery_status = "Sent"
            notification.email_sent_at = utcnow()
            notification.email_last_error = None
            sent_count += 1
        else:
            notification.email_delivery_status = "Failed"
            notification.email_last_error = "SMTP delivery failed"
            failed_count += 1

        # Persist each result so a later worker cycle can retry failures.
        db.commit()

    return {
        "checked": len(notifications),
        "sent": sent_count,
        "failed": failed_count,
        "skipped": skipped_count,
    }
