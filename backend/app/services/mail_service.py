from datetime import date, datetime, time, timedelta, timezone
import hashlib
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.core.scope import Scope, apply_scope
from app.db.types import utcnow
from app.models.client import Client, Department
from app.models.mail import EmailLog, EmailUserState, MailFeedback
from app.models.profile import ImportanceLevel
from app.models.user import User
from app.schemas.mail import FeedbackIn, MailFilter, StateIn
from app.services import stats_service
from app.services.audit_service import audit
from app.services.department_gmail import (
    find_thread_id as find_department_gmail_thread_id,
    move_message_to_inbox,
)
from app.worker.forwarder import forward_email
from app.worker.mail_reader import (
    GmailReaderError,
    _build_gmail_service,
    fetch_message_by_id,
)


FINAL_SENT = func.coalesce(EmailLog.sentiment_override, EmailLog.sentiment)
FINAL_IMP = func.coalesce(
    EmailLog.importance_override_id,
    EmailLog.importance_level_id,
)


def _local_day_start(day: date, tz: str | None) -> datetime:
    """Midnight of a calendar day in the company's time zone, as naive UTC.

    received_at is stored in UTC, but people pick days on the Mails page in
    their own time zone (the same days the Analytics charts use).
    """
    try:
        zone = ZoneInfo(tz or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo("UTC")
    local_midnight = datetime.combine(day, time.min, tzinfo=zone)
    return local_midnight.astimezone(timezone.utc).replace(tzinfo=None)


def _company_tz(db: Session, scope: Scope) -> str:
    client = db.get(Client, scope.client_id) if scope.client_id else None
    return client.timezone if client and client.timezone else "UTC"


def _base(user: User, scope: Scope, f: MailFilter, columns: list, tz: str | None = "UTC"):
    stmt = (
        select(*columns)
        .select_from(EmailLog)
        .outerjoin(Department, Department.id == EmailLog.department_id)
        .outerjoin(ImportanceLevel, ImportanceLevel.id == FINAL_IMP)
        .outerjoin(
            EmailUserState,
            and_(
                EmailUserState.email_log_id == EmailLog.id,
                EmailUserState.user_id == user.id,
            ),
        )
    )
    stmt = apply_scope(stmt, EmailLog, scope)

    if not scope.is_dept_head and f.department_id is not None:
        stmt = stmt.where(
            EmailLog.department_id.is_(None)
            if f.department_id == 0
            else EmailLog.department_id == f.department_id
        )

    if f.sentiment:
        stmt = stmt.where(FINAL_SENT == f.sentiment)

    if f.importance_id:
        stmt = stmt.where(FINAL_IMP == f.importance_id)

    if f.status:
        stmt = stmt.where(EmailLog.routing_status == f.status)

    if f.needs_review is not None:
        stmt = stmt.where(EmailLog.needs_review.is_(f.needs_review))

    if f.spam is not None:
        stmt = stmt.where(EmailLog.is_spam.is_(f.spam))

    if f.unread is True:
        stmt = stmt.where(
            or_(
                EmailUserState.is_read.is_(None),
                EmailUserState.is_read.is_(False),
            )
        )
    elif f.unread is False:
        stmt = stmt.where(EmailUserState.is_read.is_(True))

    if f.starred is True:
        stmt = stmt.where(EmailUserState.is_starred.is_(True))
    elif f.starred is False:
        stmt = stmt.where(
            or_(
                EmailUserState.is_starred.is_(None),
                EmailUserState.is_starred.is_(False),
            )
        )

    if f.date_from:
        stmt = stmt.where(EmailLog.received_at >= _local_day_start(f.date_from, tz))

    if f.date_to:
        stmt = stmt.where(
            EmailLog.received_at < _local_day_start(f.date_to + timedelta(days=1), tz)
        )

    if f.q:
        like = f"%{f.q.strip()}%"
        stmt = stmt.where(
            or_(
                EmailLog.subject.like(like),
                EmailLog.sender.like(like),
            )
        )

    return stmt


def _item(row) -> dict:
    log, dept_name, lvl_name, lvl_color, is_read, is_starred = row
    return {
        "id": log.id,
        "subject": log.subject,
        "sender": log.sender,
        "sender_name": log.sender_name,
        "department": (
            {"id": log.department_id, "name": dept_name}
            if log.department_id
            else None
        ),
        "sentiment": log.sentiment_override or log.sentiment,
        "sentiment_ai": log.sentiment,
        "sentiment_confidence": log.sentiment_confidence,
        "importance": (
            {
                "id": log.importance_override_id or log.importance_level_id,
                "name": lvl_name,
                "color": lvl_color,
            }
            if lvl_name
            else None
        ),
        "importance_confidence": log.importance_confidence,
        "dept_confidence": log.dept_confidence,
        "dept_reason": log.dept_reason,
        "dept_source": log.dept_source,
        "local_dept_confidence": log.local_dept_confidence,
        "llm_dept_confidence": log.llm_dept_confidence,
        "department_disagreement": log.department_disagreement,
        "received_at": log.received_at,
        "routing_status": log.routing_status,
        "analysis_status": log.analysis_status,
        "needs_review": log.needs_review,
        "is_spam": log.is_spam,
        "has_attachments": log.has_attachments,
        "is_read": bool(is_read),
        "is_starred": bool(is_starred),
        "overridden": bool(
            log.overridden_by
            or log.sentiment_override
            or log.importance_override_id
        ),
    }


COLS = [
    EmailLog,
    Department.name,
    ImportanceLevel.name,
    ImportanceLevel.color,
    EmailUserState.is_read,
    EmailUserState.is_starred,
]


def list_mails(db: Session, user: User, scope: Scope, f: MailFilter) -> dict:
    tz = _company_tz(db, scope)
    stmt = _base(user, scope, f, COLS, tz)
    direction = (lambda column: column.asc()) if f.order == "asc" else (
        lambda column: column.desc()
    )

    if f.sort == "importance":
        null_rank_order = case(
            (ImportanceLevel.rank_order.is_(None), 1),
            else_=0,
        )
        stmt = stmt.order_by(
            null_rank_order.asc(),
            direction(ImportanceLevel.rank_order),
            direction(EmailLog.received_at),
            EmailLog.id.desc(),
        )
    elif f.sort == "sentiment":
        stmt = stmt.order_by(
            direction(FINAL_SENT),
            EmailLog.received_at.desc(),
            EmailLog.id.desc(),
        )
    else:
        stmt = stmt.order_by(
            direction(EmailLog.received_at),
            EmailLog.id.desc(),
        )

    rows = db.execute(
        stmt.limit(f.size).offset((f.page - 1) * f.size)
    ).all()
    total = db.scalar(_base(user, scope, f, [func.count(EmailLog.id)], tz))

    return {
        "items": [_item(row) for row in rows],
        "total": total or 0,
        "page": f.page,
        "size": f.size,
    }


def get_mail(db: Session, user: User, scope: Scope, mail_id: int) -> dict:
    stmt = _base(user, scope, MailFilter(), COLS).where(
        EmailLog.id == mail_id
    )
    row = db.execute(stmt).first()
    if not row:
        raise HTTPException(404, "Mail not found")

    log = row[0]
    item = _item(row)
    item.update(
        {
            "sentiment_reason": log.sentiment_reason,
            "importance_reason": log.importance_reason,
            "profile_id": log.profile_id,
            "llm_model": log.llm_model,
            "error_text": log.error_text,
            "dept_label": log.dept_label,
            "dept_reason": log.dept_reason,
            "dept_source": log.dept_source,
            "local_dept_confidence": log.local_dept_confidence,
            "llm_dept_confidence": log.llm_dept_confidence,
            "department_disagreement": log.department_disagreement,
            "forwarded": bool(log.forwarded_message_id),
        }
    )
    return item


def _own_log(
    db: Session,
    user: User,
    scope: Scope,
    mail_id: int,
) -> EmailLog:
    stmt = apply_scope(
        select(EmailLog).where(EmailLog.id == mail_id),
        EmailLog,
        scope,
    )
    log = db.scalar(stmt)
    if not log:
        raise HTTPException(404, "Mail not found")
    return log


def feedback(
    db: Session,
    user: User,
    scope: Scope,
    mail_id: int,
    body: FeedbackIn,
) -> dict:
    log = _own_log(db, user, scope, mail_id)

    requested_department = None
    department_change = False
    if body.department_id is not None:
        if user.role != "ClientHead":
            raise HTTPException(403, "Only the Client Head can correct a department")

        requested_id = None if body.department_id == 0 else body.department_id
        department_change = requested_id != log.department_id
        if department_change:
            if requested_id is not None:
                requested_department = db.get(Department, requested_id)
                if (
                    requested_department is None
                    or requested_department.client_id != log.client_id
                    or not requested_department.is_active
                ):
                    raise HTTPException(404, "Department not found")

                if not log.gmail_message_id:
                    raise HTTPException(
                        409,
                        "The original Gmail message is unavailable, so it cannot be routed",
                    )

    if body.correction_keywords and (
        not department_change or requested_department is None
    ):
        raise HTTPException(
            422,
            "Correction keywords can only be added while routing mail to a department",
        )
    if department_change and requested_department is not None:
        # A General mail has no department label to learn from. Require the
        # Client Head to supply the phrase that should help route similar mail.
        if log.department_id is None and not body.correction_keywords:
            raise HTTPException(
                422,
                "Add at least one keyword or phrase that identifies this department",
            )

        existing_keywords = list(requested_department.routing_keywords or [])
        known_keywords = {str(value).strip().casefold() for value in existing_keywords}
        appended_keywords = [
            keyword
            for keyword in body.correction_keywords
            if keyword.casefold() not in known_keywords
        ]
        if len(existing_keywords) + len(appended_keywords) > 50:
            raise HTTPException(
                422,
                "This department already has 50 routing keywords. Remove one before adding another.",
            )
        if appended_keywords:
            requested_department.routing_keywords = existing_keywords + appended_keywords

    current_importance_id = (
        log.importance_override_id or log.importance_level_id
    )
    importance = None
    importance_change = False
    if body.importance_id is not None:
        importance = db.get(ImportanceLevel, body.importance_id)
        if (
            importance is None
            or importance.profile.client_id != log.client_id
        ):
            raise HTTPException(404, "Importance level not found")
        importance_change = body.importance_id != current_importance_id

    sentiment_change = (
        body.sentiment is not None
        and body.sentiment != (log.sentiment_override or log.sentiment)
    )

    if not sentiment_change and not importance_change and not department_change:
        raise HTTPException(422, "Nothing to change")

    if sentiment_change:
        old_sentiment = log.sentiment_override or log.sentiment
        db.add(
            MailFeedback(
                email_log_id=log.id,
                client_id=log.client_id,
                user_id=user.id,
                field="sentiment",
                old_value=old_sentiment,
                new_value=body.sentiment,
                subject_snapshot=(log.subject or "")[:255],
            )
        )
        log.sentiment_override = body.sentiment

    if importance_change and importance is not None:
        old = (
            db.get(ImportanceLevel, current_importance_id)
            if current_importance_id
            else None
        )
        db.add(
            MailFeedback(
                email_log_id=log.id,
                client_id=log.client_id,
                user_id=user.id,
                field="importance",
                old_value=old.name if old else None,
                new_value=importance.name,
                subject_snapshot=(log.subject or "")[:255],
            )
        )
        log.importance_override_id = importance.id

    if department_change:
        old_department = (
            db.get(Department, log.department_id)
            if log.department_id
            else None
        )
        if log.ai_dept_label is None:
            log.ai_dept_label = old_department.name if old_department else "General"
        new_name = requested_department.name if requested_department else "General"
        db.add(
            MailFeedback(
                email_log_id=log.id,
                client_id=log.client_id,
                user_id=user.id,
                field="department",
                old_value=old_department.name if old_department else "General",
                new_value=new_name,
                subject_snapshot=(log.subject or "")[:255],
            )
        )
        log.department_id = requested_department.id if requested_department else None
        log.dept_label = requested_department.name if requested_department else None
        # A route correction starts a new delivery attempt, even if the old
        # department already received a copy. Clear the active Gmail ID so the
        # forwarder can send to the newly selected destination.
        log.forwarded_message_id = None
        log.forward_route_version = (log.forward_route_version or 0) + 1
        if requested_department is None:
            log.routing_status = "General"
            log.error_text = None
        else:
            log.routing_status = "Failed"
            log.error_text = "Department corrected; forwarding pending"
            # A new department deserves a fresh set of automatic retries.
            log.forward_attempts = 0

    log.overridden_by = user.id
    log.overridden_at = utcnow()
    log.needs_review = False
    db.commit()

    if log.received_at:
        stats_service.refresh_day(db, log.client_id, log.received_at.date())

    if department_change and requested_department is not None:
        try:
            return retry_forwarding(db, user, scope, mail_id)
        except HTTPException as exc:
            if exc.status_code in (409, 502):
                raise HTTPException(
                    502,
                    "Department correction was saved, but forwarding failed. "
                    "Review the routing error and retry forwarding.",
                ) from exc
            raise

    return get_mail(db, user, scope, mail_id)


def confirm_department(
    db: Session,
    user: User,
    scope: Scope,
    mail_id: int,
) -> dict:
    """Record explicit human confirmation as a positive calibration example."""
    if user.role != "ClientHead":
        raise HTTPException(403, "Only the Client Head can confirm a department")
    log = _own_log(db, user, scope, mail_id)
    department = db.get(Department, log.department_id) if log.department_id else None
    label = department.name if department else "General"
    existing = db.scalar(
        select(MailFeedback.id).where(
            MailFeedback.email_log_id == log.id,
            MailFeedback.field == "department",
            MailFeedback.old_value == label,
            MailFeedback.new_value == label,
        )
    )
    if existing is None:
        db.add(MailFeedback(
            email_log_id=log.id,
            client_id=log.client_id,
            user_id=user.id,
            field="department",
            old_value=label,
            new_value=label,
            subject_snapshot=(log.subject or "")[:255],
        ))
    # A confirmed mail has been reviewed, so it leaves the review queue.
    if existing is None or log.needs_review:
        log.overridden_by = user.id
        log.overridden_at = utcnow()
        log.needs_review = False
        db.commit()
    return get_mail(db, user, scope, mail_id)

def set_state(
    db: Session,
    user: User,
    scope: Scope,
    mail_id: int,
    body: StateIn,
) -> dict:
    log = _own_log(db, user, scope, mail_id)
    state = db.get(EmailUserState, (user.id, log.id))

    if not state:
        state = EmailUserState(
            user_id=user.id,
            email_log_id=log.id,
            is_read=False,
            is_starred=False,
        )
        db.add(state)

    if body.is_read is not None:
        state.is_read = body.is_read
    if body.is_starred is not None:
        state.is_starred = body.is_starred

    db.commit()
    return {"is_read": state.is_read, "is_starred": state.is_starred}


def gmail_link(
    db: Session,
    user: User,
    scope: Scope,
    mail_id: int,
) -> dict:
    """Build the Gmail URL only after checking the user's mail scope."""
    log = _own_log(db, user, scope, mail_id)
    client = db.get(Client, log.client_id)

    if client is None:
        raise HTTPException(404, "Client not found")

    if user.role == "ClientHead":
        account = client.general_mail or client.main_mail
        gmail_id = log.gmail_message_id
        message_id = log.message_id
        fragment = (
            f"#all/{gmail_id}"
            if gmail_id
            else "#search/rfc822msgid%3A"
            f"{quote((message_id or '').strip('<>'), safe='')}"
        )
    else:
        department = (
            db.get(Department, log.department_id)
            if log.department_id
            else None
        )
        if department is None or not log.forwarded_message_id:
            raise HTTPException(
                404,
                "This mail was not forwarded to your mailbox",
            )

        account = department.dept_mail
        # Gmail API message IDs belong to the sender's mailbox. The recipient
        # has a different internal ID, so use the actual RFC Message-ID from
        # the sent copy to find the delivered message in the recipient inbox.
        source_id = log.gmail_message_id or log.message_id
        digest = hashlib.sha256(f"{client.id}:{source_id}".encode("utf-8")).hexdigest()
        forwarded_rfc_id = f"hopmail-{digest}@hopmail.local"
        try:
            sent_copy = (
                _build_gmail_service(db, client)
                .users()
                .messages()
                .get(
                    userId="me",
                    id=log.forwarded_message_id,
                    format="metadata",
                    metadataHeaders=["Message-ID"],
                )
                .execute()
            )
            headers = sent_copy.get("payload", {}).get("headers", [])
            actual_id = next(
                (
                    header.get("value", "")
                    for header in headers
                    if header.get("name", "").casefold() == "message-id"
                ),
                "",
            ).strip().strip("<>")
            if actual_id:
                forwarded_rfc_id = actual_id
        except Exception:
            # Preserve a usable link if the connected sender mailbox is
            # temporarily unavailable. New forwards use this deterministic ID.
            pass
        recipient_gmail_thread_id = find_department_gmail_thread_id(
            db,
            user,
            forwarded_rfc_id,
        )
        if not recipient_gmail_thread_id:
            raise HTTPException(404, "The forwarded message was not found in your connected Gmail account")
        move_message_to_inbox(db, user, forwarded_rfc_id)
        fragment = f"#all/{quote(recipient_gmail_thread_id, safe='')}"

    return {
        "url": (
            f"https://mail.google.com/mail/"
            f"?authuser={quote(account)}{fragment}"
        )
    }


def retry_forwarding(
    db: Session,
    user: User,
    scope: Scope,
    mail_id: int,
) -> dict:
    """Retry failed department forwarding without exposing raw error details."""
    if user.role != "ClientHead":
        raise HTTPException(403, "Only the Client Head can retry forwarding")

    email_log = _own_log(db, user, scope, mail_id)

    # Gmail may have accepted the forward before the worker saved its status.
    if email_log.forwarded_message_id:
        if email_log.routing_status != "Sent":
            email_log.routing_status = "Sent"
            email_log.error_text = None
            db.commit()
        return get_mail(db, user, scope, mail_id)

    if email_log.routing_status != "Failed":
        raise HTTPException(409, "Only failed mail forwarding can be retried")

    if email_log.department_id is None:
        raise HTTPException(409, "This message has no department to forward to")

    if not email_log.gmail_message_id:
        raise HTTPException(409, "The original Gmail message ID is unavailable")

    client = db.get(Client, email_log.client_id)
    if client is None:
        raise HTTPException(404, "Client not found")

    audit(
        db,
        user.id,
        "mail.forward.retry",
        client.id,
        "email_logs",
        email_log.id,
        old={"routing_status": email_log.routing_status},
    )

    try:
        message = fetch_message_by_id(db, client, email_log.gmail_message_id)
        forward_email(db, client, email_log, message)

        # A non-raising forward_email call can still mark routing as Failed,
        # for example when the department is missing or inactive.
        if (
            email_log.routing_status != "Sent"
            or not email_log.forwarded_message_id
        ):
            db.commit()
            raise HTTPException(
                409,
                "The message could not be forwarded. Check its routing details.",
            )

        db.commit()

    except HTTPException:
        raise
    except Exception as exc:
        db.rollback()

        email_log = db.get(EmailLog, mail_id)
        if email_log is not None:
            email_log.routing_status = "Failed"
            email_log.error_text = (
                f"Manual forwarding retry failed ({type(exc).__name__})"
            )[:255]
            db.commit()

        raise HTTPException(
            502,
            "Forwarding retry failed. Check the mail error details and try again.",
        ) from exc

    return get_mail(db, user, scope, mail_id)
