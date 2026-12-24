from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.types import utcnow
from app.models.client import Client
from app.models.mail import EmailLog
from app.models.system import ErrorLog
from app.worker.analysis import analyze_email
from app.worker.forwarder import forward_email
from app.worker.mail_reader import GmailBatch, GmailMessage
from app.worker.notify import create_mail_notifications


def _analyze_safely(
    db: Session,
    client: Client,
    email_log: EmailLog,
    message: GmailMessage,
) -> EmailLog | None:
    """Analyze one message and record a safe failure if analysis raises."""
    email_log_id = email_log.id

    try:
        analyze_email(db, client, email_log, message.body_text)
        db.commit()
        return email_log
    except Exception as exc:
        db.rollback()

        email_log = db.get(EmailLog, email_log_id)
        if email_log is None:
            return None

        error_type = type(exc).__name__
        email_log.analysis_status = "Failed"
        email_log.needs_review = True
        email_log.error_text = f"Analysis failed ({error_type})"[:255]

        db.add(
            ErrorLog(
                client_id=client.id,
                source="worker",
                level="error",
                message=(
                    f"Analysis failed for email_log_id={email_log_id} "
                    f"(error type: {error_type})"
                ),
                created_at=utcnow(),
            )
        )
        db.commit()
        return email_log


def _forward_safely(
    db: Session,
    client: Client,
    email_log: EmailLog,
    message: GmailMessage,
) -> EmailLog | None:
    """Record a forwarding failure without blocking the Gmail cursor."""
    email_log_id = email_log.id

    try:
        forward_email(db, client, email_log, message)
        return email_log
    except Exception as exc:
        db.rollback()

        email_log = db.get(EmailLog, email_log_id)
        if email_log is None:
            return None

        error_type = type(exc).__name__
        email_log.routing_status = "Failed"
        email_log.error_text = f"Forwarding failed ({error_type})"[:255]

        db.add(
            ErrorLog(
                client_id=client.id,
                source="worker",
                level="error",
                message=(
                    f"Forwarding failed for email_log_id={email_log_id} "
                    f"(error type: {error_type})"
                ),
                created_at=utcnow(),
            )
        )
        db.commit()
        return email_log


def save_gmail_batch(db: Session, client: Client, batch: GmailBatch) -> int:
    """Save, analyze, notify, and route messages before advancing the cursor."""
    saved_count = 0

    try:
        for message in batch.messages:
            email_log = db.scalar(
                select(EmailLog).where(
                    EmailLog.client_id == client.id,
                    EmailLog.gmail_message_id == message.gmail_message_id,
                )
            )

            if email_log is None:
                email_log = EmailLog(
                    client_id=client.id,
                    message_id=message.message_id,
                    gmail_message_id=message.gmail_message_id,
                    gmail_thread_id=message.gmail_thread_id,
                    subject=message.subject,
                    sender=message.sender,
                    sender_name=message.sender_name,
                    has_attachments=message.has_attachments,
                    received_at=message.received_at,
                    routing_status="General",
                    analysis_status="Pending",
                )
                db.add(email_log)
                db.flush()
                saved_count += 1

                # Persist the Pending record so a failed analysis can be
                # recorded against it without losing the source message.
                db.commit()

            if email_log.analysis_status == "Pending":
                email_log = _analyze_safely(
                    db,
                    client,
                    email_log,
                    message,
                )

            if email_log is None or email_log.analysis_status != "Done":
                continue

            if (
                not email_log.forwarded_message_id
                and email_log.routing_status != "Failed"
            ):
                email_log = _forward_safely(
                    db,
                    client,
                    email_log,
                    message,
                )

            if email_log is not None:
                create_mail_notifications(db, email_log)
                db.commit()

        client.gmail_history_id = batch.history_id
        client.last_polled_at = utcnow()
        client.last_error = None
        db.commit()

        return saved_count
    except Exception:
        db.rollback()
        raise