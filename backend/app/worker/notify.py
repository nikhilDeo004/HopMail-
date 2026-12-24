from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.client import Client, Department
from app.models.mail import EmailLog
from app.models.notify import Notification
from app.models.profile import ImportanceLevel
from app.models.user import User
from app.services.notification_service import get_prefs


def create_mail_notifications(db: Session, email_log: EmailLog) -> int:
    """Create in-app notifications and queue enabled alert emails.

    The caller commits the transaction. Email delivery is handled by the
    background worker after this notification record has been saved.
    """
    sentiment = email_log.sentiment_override or email_log.sentiment
    level_id = email_log.importance_override_id or email_log.importance_level_id
    level = db.get(ImportanceLevel, level_id) if level_id else None

    if level and level.notify:
        notification_type = "ImportantMail"
        title = f"{level.name} mail: {email_log.subject or '(no subject)'}"
    elif sentiment == "Negative":
        notification_type = "NegativeMail"
        title = f"Negative mail: {email_log.subject or '(no subject)'}"
    else:
        return 0

    client = db.get(Client, email_log.client_id)
    if client is None:
        return 0

    department = (
        db.get(Department, email_log.department_id)
        if email_log.department_id
        else None
    )

    recipients = {client.head_user_id}
    if department:
        recipients.add(department.head_user_id)

    body = f"From {email_log.sender or 'Unknown sender'}"
    if department:
        body += f" · Department: {department.name}"
    else:
        body += " · Sent to General"

    created = 0

    for user_id in recipients:
        if user_id is None:
            continue

        user = db.get(User, user_id)
        if user is None or not user.is_active:
            continue

        prefs = get_prefs(db, user_id)
        email_preference_enabled = (
            prefs.email_important
            if notification_type == "ImportantMail"
            else prefs.email_negative
        )
        email_enabled = email_preference_enabled

        existing = db.scalar(
            select(Notification.id).where(
                Notification.user_id == user_id,
                Notification.email_log_id == email_log.id,
                Notification.type == notification_type,
            )
        )
        if existing is not None:
            continue

        base = "/department/mails" if user.role == "DeptHead" else "/client/mails"
        link = f"{base}?open={email_log.id}"

        # Keep a row for in-app display, digest delivery, or email retry tracking.
        should_record = prefs.inapp_enabled or prefs.digest != "Off" or email_enabled
        if not should_record:
            continue

        db.add(
            Notification(
                user_id=user_id,
                client_id=email_log.client_id,
                type=notification_type,
                title=title[:150],
                body=body[:500],
                email_log_id=email_log.id,
                link=link,
                email_delivery_status="Pending" if email_enabled else "NotRequested",
                email_attempts=0,
            )
        )

        if prefs.inapp_enabled:
            created += 1

    return created