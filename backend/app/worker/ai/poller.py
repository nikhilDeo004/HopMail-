import logging
import json

from googleapiclient.errors import HttpError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.types import utcnow
from app.models.client import Client
from app.models.system import ErrorLog
from app.worker.log_writer import save_gmail_batch
from app.worker.mail_reader import GmailReaderError, fetch_new_messages


logger = logging.getLogger(__name__)


def _safe_error_details(exc: Exception) -> tuple[str, int | None, str | None]:
    """Return a useful Gmail API error without logging credentials or mail data."""
    # HopMail's own reader errors carry fixed, secret-free messages
    # (for example a mismatched mailbox), so show them as they are.
    if isinstance(exc, GmailReaderError):
        return str(exc), None, None
    if not isinstance(exc, HttpError):
        return f"Gmail polling failed ({type(exc).__name__})", None, None

    status = getattr(getattr(exc, "resp", None), "status", None)
    reason = None
    message = None
    try:
        payload = json.loads(exc.content.decode("utf-8"))
        error = payload.get("error") or {}
        message = error.get("message")
        api_errors = error.get("errors") or []
        reason = ",".join(
            sorted(
                {
                    str(item.get("reason"))
                    for item in api_errors
                    if item.get("reason")
                }
            )
        ) or None
    except (AttributeError, UnicodeDecodeError, ValueError, TypeError):
        pass

    details = [f"Gmail API HTTP {status or 'error'}"]
    if reason:
        details.append(f"reason={reason}")
    if message:
        details.append(str(message).replace("\n", " ")[:180])
    return ": ".join(details), status, reason


def poll_active_gmail_clients(db: Session) -> dict[str, int]:
    """Fetch and save new Gmail messages for every active connected client."""
    client_ids = db.scalars(
        select(Client.id)
        .where(
            Client.status == "Active",
            Client.mail_provider == "gmail_oauth",
            Client.mail_token_enc.is_not(None),
        )
        .order_by(Client.id)
    ).all()

    result = {
        "clients_checked": 0,
        "messages_saved": 0,
        "clients_failed": 0,
    }

    for client_id in client_ids:
        result["clients_checked"] += 1
        client = db.get(Client, client_id)

        if client is None:
            continue

        try:
            batch = fetch_new_messages(db, client)
            result["messages_saved"] += save_gmail_batch(db, client, batch)

        except Exception as exc:
            db.rollback()
            safe_error, http_status, api_reason = _safe_error_details(exc)
            logger.error(
                "Gmail polling failed for client_id=%s http_status=%s reason=%s detail=%s",
                client_id,
                http_status,
                api_reason,
                safe_error,
            )

            client = db.get(Client, client_id)
            if client is not None:
                previous_error = client.last_error
                client.last_error = safe_error[:255]

                if previous_error != client.last_error:
                    db.add(
                        ErrorLog(
                            client_id=client_id,
                            source="worker",
                            level="error",
                            message=client.last_error,
                            created_at=utcnow(),
                        )
                    )

                try:
                    db.commit()
                except Exception as save_exc:
                    db.rollback()
                    logger.error(
                        "Could not save Gmail polling error for "
                        "client_id=%s error_type=%s",
                        client_id,
                        type(save_exc).__name__,
                    )

            result["clients_failed"] += 1

    return result
