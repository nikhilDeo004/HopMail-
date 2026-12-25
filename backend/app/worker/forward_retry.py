import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.client import Client
from app.models.mail import EmailLog
from app.services.settings_service import get_int
from app.worker.forwarder import forward_email
from app.worker.mail_reader import fetch_message_by_id


logger = logging.getLogger(__name__)


def retry_failed_forwards(db: Session, batch_size: int = 10) -> dict[str, int]:
    """Retry failed department forwards, up to the Admin's retry_forward_times.

    Each attempt is counted and committed before Gmail is contacted, so a crash
    can never cause unlimited retries. forward_email keeps its own guards and
    its Gmail Sent-folder check, so a retry never sends the same forward twice.
    """
    max_attempts = get_int(db, "retry_forward_times")
    if max_attempts <= 0:
        return {"checked": 0, "sent": 0, "failed": 0}

    candidates = list(
        db.scalars(
            select(EmailLog)
            .join(Client, Client.id == EmailLog.client_id)
            .where(
                EmailLog.routing_status == "Failed",
                EmailLog.forwarded_message_id.is_(None),
                EmailLog.department_id.is_not(None),
                EmailLog.gmail_message_id.is_not(None),
                EmailLog.analysis_status == "Done",
                EmailLog.forward_attempts < max_attempts,
                Client.status == "Active",
                Client.mail_token_enc.is_not(None),
            )
            .order_by(EmailLog.processed_at, EmailLog.id)
            .limit(max(1, min(batch_size, 100)))
            .with_for_update(skip_locked=True)
        )
    )

    sent = 0
    failed = 0
    for email_log in candidates:
        email_log_id = email_log.id
        email_log.forward_attempts = (email_log.forward_attempts or 0) + 1
        attempt = email_log.forward_attempts
        db.commit()

        try:
            client = db.get(Client, email_log.client_id)
            message = fetch_message_by_id(db, client, email_log.gmail_message_id)
            forward_email(db, client, email_log, message)
            db.commit()
        except Exception as exc:
            db.rollback()
            email_log = db.get(EmailLog, email_log_id)
            if email_log is not None:
                email_log.routing_status = "Failed"
                email_log.error_text = (
                    f"Forwarding retry {attempt} of {max_attempts} failed "
                    f"({type(exc).__name__})"
                )[:255]
                db.commit()
            logger.warning(
                "Automatic forwarding retry failed for email_log_id=%s (%s)",
                email_log_id,
                type(exc).__name__,
            )
            failed += 1
            continue

        if email_log.routing_status == "Sent":
            sent += 1
        else:
            failed += 1

    return {"checked": len(candidates), "sent": sent, "failed": failed}
