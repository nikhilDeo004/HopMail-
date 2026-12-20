import re
from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.analytics import make_report
from app.core.config import settings
from app.core.deps import get_current_user, require_role
from app.core.scope import Scope
from app.core.security import hash_password
from app.db.session import get_db
from app.db.types import utcnow
from app.models.client import AccessRequest, Client, Department
from app.models.mail import AnalysisJob, EmailLog, MailFeedback
from app.models.notify import Notification
from app.models.system import AuditLog, ContactMessage, ErrorLog, LlmUsageLog
from app.models.user import User
from app.schemas.email import EmailAddress250
from app.schemas.names import Name100
from app.services import approval_service
from app.services import error_log_service as es
from app.services import table_export
from app.services import auth_service
from app.services import client_service as cs
from app.services import analytics_service as an
from app.services import profile_service as ps
from app.services import settings_service as ss
from app.services.audit_service import audit
from app.services.mailer import verify_smtp_connection


router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_role("Admin"))],
)


class DecisionIn(BaseModel):
    note: str | None = None


class AccessIn(BaseModel):
    status: str


@router.get("/requests")
def requests(
    status: str | None = "Pending",
    db: Session = Depends(get_db),
):
    return approval_service.list_requests(db, status)


@router.post("/requests/{rid}/approve")
def approve(
    rid: int,
    body: DecisionIn,
    admin: User = Depends(require_role("Admin")),
    db: Session = Depends(get_db),
):
    return approval_service.decide(db, rid, admin, True, body.note)


@router.post("/requests/{rid}/reject")
def reject(
    rid: int,
    body: DecisionIn,
    admin: User = Depends(require_role("Admin")),
    db: Session = Depends(get_db),
):
    return approval_service.decide(db, rid, admin, False, body.note)


@router.patch("/clients/{cid}/access")
def access(
    cid: int,
    body: AccessIn,
    admin: User = Depends(require_role("Admin")),
    db: Session = Depends(get_db),
):
    return approval_service.set_client_access(db, admin, cid, body.status)


@router.delete("/clients/{cid}", status_code=204)
def remove_client(
    cid: int,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cs.remove_client(db, admin, cid)
    return None


ADMIN = Scope(role="Admin")


@router.get("/dashboard")
def admin_dashboard(db: Session = Depends(get_db)):
    now = datetime.utcnow()
    since = now - timedelta(days=7)
    today = datetime.combine(now.date(), datetime.min.time())
    clients = []

    for client in db.scalars(select(Client).order_by(Client.company_name)):
        today_count = db.scalar(
            select(func.count())
            .select_from(EmailLog)
            .where(
                EmailLog.client_id == client.id,
                EmailLog.received_at >= today,
            )
        )
        total = db.scalar(
            select(func.count())
            .select_from(EmailLog)
            .where(EmailLog.client_id == client.id)
        )
        clients.append(
            {
                "id": client.id,
                "company_name": client.company_name,
                "main_mail": client.main_mail,
                "status": client.status,
                "mails_today": today_count or 0,
                "mails_total": total or 0,
                "last_polled_at": client.last_polled_at,
                "last_error": client.last_error,
            }
        )

    df = an.load_frame(db, ADMIN, since.date(), now.date())

    total_clients = db.scalar(
        select(func.count()).select_from(Client)
    ) or 0
    active_clients = db.scalar(
        select(func.count())
        .select_from(Client)
        .where(Client.status == "Active")
    ) or 0
    total_users = db.scalar(
        select(func.count()).select_from(User)
    ) or 0

    return {
        "clients": clients,
        "stats": {
            "active_clients": active_clients,
            "total_clients": total_clients,
            "total_users": total_users,
        },
        "pending_requests": db.scalar(
            select(func.count())
            .select_from(AccessRequest)
            .where(AccessRequest.status == "Pending")
        ) or 0,
        "kpis": an.kpis(df),
        "sentiment": an.sentiment_counts(df),
        "errors_24h": db.scalar(
            select(func.count())
            .select_from(ErrorLog)
            .where(ErrorLog.created_at >= now - timedelta(days=1))
        ) or 0,
        "llm_failures_24h": db.scalar(
            select(func.count())
            .select_from(LlmUsageLog)
            .where(
                LlmUsageLog.created_at >= now - timedelta(days=1),
                LlmUsageLog.status != "ok",
            )
        ) or 0,
    }

@router.get("/clients")
def clients_list(db: Session = Depends(get_db)):
    return admin_dashboard(db)["clients"]


@router.get("/clients/{cid}")
def client_detail(cid: int, db: Session = Depends(get_db)):
    client = db.get(Client, cid)
    if not client:
        raise HTTPException(404, "Client not found")

    departments = db.scalars(
        select(Department).where(
            Department.client_id == cid,
            Department.is_active.is_(True),
        )
    )
    profile = ps.get_active(db, cid)
    df = an.load_frame(db, ADMIN, None, None, None, cid)

    return {
        "id": client.id,
        "company_name": client.company_name,
        "main_mail": client.main_mail,
        "general_mail": client.general_mail,
        "status": client.status,
        "mail_provider": client.mail_provider,
        "last_polled_at": client.last_polled_at,
        "last_error": client.last_error,
        "departments": [
            {
                "id": department.id,
                "name": department.name,
                "dept_mail": department.dept_mail,
                "head_user_id": department.head_user_id,
            }
            for department in departments
        ],
        "profile": ps.to_dict(profile) if profile else None,
        "kpis": an.kpis(df),
        "sentiment": an.sentiment_counts(df),
        "importance": an.importance_counts(df),
    }


@router.get("/analytics")
def admin_analytics(
    date_from: date | None = None,
    date_to: date | None = None,
    db: Session = Depends(get_db),
):
    """Return platform operations metrics, without client mail-content analytics."""
    now = datetime.utcnow()
    end_day = date_to or now.date()
    start_day = date_from or end_day - timedelta(days=29)
    if start_day > end_day:
        raise HTTPException(422, "date_from must be on or before date_to")

    start_at = datetime.combine(start_day, datetime.min.time())
    end_at = datetime.combine(end_day + timedelta(days=1), datetime.min.time())
    poll_interval = max(5, ss.get_int(db, "poll_interval_seconds"))
    stale_after_seconds = max(180, poll_interval * 4)
    stale_before = now - timedelta(seconds=stale_after_seconds)

    def count(model, *conditions) -> int:
        return int(
            db.scalar(
                select(func.count()).select_from(model).where(*conditions)
            )
            or 0
        )

    clients = list(db.scalars(select(Client).order_by(Client.company_name)))
    active_clients = [client for client in clients if client.status == "Active"]
    connected_clients = [
        client
        for client in active_clients
        if client.mail_provider and client.mail_token_enc
    ]
    stale_clients = [
        client
        for client in connected_clients
        if client.last_polled_at is None or client.last_polled_at < stale_before
    ]
    polling_error_clients = [
        client for client in connected_clients if client.last_error
    ]

    attention_clients = []
    for client in active_clients:
        connected = bool(client.mail_provider and client.mail_token_enc)
        issues = []
        if not connected:
            issues.append("Mailbox disconnected")
        else:
            if client.last_error:
                issues.append("Polling error")
            if client.last_polled_at is None or client.last_polled_at < stale_before:
                issues.append("Polling is stale")
        if issues:
            attention_clients.append(
                {
                    "id": client.id,
                    "company_name": client.company_name,
                    "issues": issues,
                    "last_polled_at": client.last_polled_at,
                }
            )

    latest_poll = max(
        (client.last_polled_at for client in connected_clients if client.last_polled_at),
        default=None,
    )
    worker_status = (
        "No connected inboxes"
        if not connected_clients
        else "Active"
        if latest_poll and latest_poll >= stale_before
        else "Stale"
    )

    mail_window = (
        EmailLog.gmail_message_id.is_not(None),
        EmailLog.received_at >= start_at,
        EmailLog.received_at < end_at,
    )
    received = count(EmailLog, *mail_window)
    routed = count(EmailLog, *mail_window, EmailLog.routing_status == "Sent")
    routing_failed = count(
        EmailLog, *mail_window, EmailLog.routing_status == "Failed"
    )
    routing_failure_rows = db.execute(
        select(
            Client.id,
            Client.company_name,
            func.count(EmailLog.id).label("failure_count"),
        )
        .join(EmailLog, EmailLog.client_id == Client.id)
        .where(*mail_window, EmailLog.routing_status == "Failed")
        .group_by(Client.id, Client.company_name)
        .order_by(func.count(EmailLog.id).desc(), Client.company_name)
        .limit(20)
    ).all()
    general = count(EmailLog, *mail_window, EmailLog.routing_status == "General")
    pending_analysis = count(
        EmailLog,
        EmailLog.gmail_message_id.is_not(None),
        EmailLog.analysis_status == "Pending",
    )
    needs_review = count(EmailLog, *mail_window, EmailLog.needs_review.is_(True))
    review_client_rows = db.execute(
        select(
            Client.id,
            Client.company_name,
            func.count(EmailLog.id).label("review_count"),
        )
        .join(EmailLog, EmailLog.client_id == Client.id)
        .where(*mail_window, EmailLog.needs_review.is_(True))
        .group_by(Client.id, Client.company_name)
        .order_by(func.count(EmailLog.id).desc(), Client.company_name)
        .limit(20)
    ).all()
    analyzed = count(EmailLog, *mail_window, EmailLog.analysis_status == "Done")

    retry_requests = count(
        AuditLog,
        AuditLog.action == "mail.forward.retry",
        AuditLog.created_at >= start_at,
        AuditLog.created_at < end_at,
    )

    feedback_rows = db.execute(
        select(
            MailFeedback.email_log_id,
            MailFeedback.new_value,
            EmailLog.ai_dept_label,
            MailFeedback.created_at,
            MailFeedback.id,
        )
        .join(EmailLog, EmailLog.id == MailFeedback.email_log_id)
        .where(
            MailFeedback.field == "department",
            EmailLog.gmail_message_id.is_not(None),
            MailFeedback.created_at >= start_at,
            MailFeedback.created_at < end_at,
        )
        .order_by(MailFeedback.created_at.desc(), MailFeedback.id.desc())
    ).all()
    latest_feedback = {}
    for email_log_id, final_label, ai_label, created_at, _feedback_id in feedback_rows:
        latest_feedback.setdefault(email_log_id, (final_label, ai_label, created_at))
    reviewed = len(latest_feedback)
    scored_feedback = [
        (final_label, ai_label, created_at)
        for final_label, ai_label, created_at in latest_feedback.values()
        if ai_label is not None
    ]
    corrections = sum(
        1
        for final_label, ai_label, _created_at in scored_feedback
        if (ai_label or "").strip().casefold()
        != (final_label or "General").strip().casefold()
    )
    accuracy = (
        round((len(scored_feedback) - corrections) * 100 / len(scored_feedback), 1)
        if scored_feedback
        else None
    )
    quality_by_day = {}
    for final_label, ai_label, created_at in scored_feedback:
        day = created_at.date().isoformat()
        bucket = quality_by_day.setdefault(
            day,
            {"date": day, "reviewed": 0, "correct": 0, "corrections": 0},
        )
        correct = (ai_label or "").strip().casefold() == (
            final_label or "General"
        ).strip().casefold()
        bucket["reviewed"] += 1
        bucket["correct"] += int(correct)
        bucket["corrections"] += int(not correct)
    accuracy_trend = [
        {
            "date": day["date"],
            "accuracy_percent": round(day["correct"] * 100 / day["reviewed"], 1),
            "reviewed": day["reviewed"],
            "corrections": day["corrections"],
        }
        for day in sorted(quality_by_day.values(), key=lambda row: row["date"])
    ]

    notify_window = (
        Notification.created_at >= start_at,
        Notification.created_at < end_at,
    )
    notifications = {
        "sent": count(
            Notification, *notify_window, Notification.email_delivery_status == "Sent"
        ),
        "failed": count(
            Notification, *notify_window, Notification.email_delivery_status == "Failed"
        ),
        "pending": count(
            Notification, *notify_window, Notification.email_delivery_status == "Pending"
        ),
    }

    day_rows = db.execute(
        select(
            func.date(EmailLog.received_at).label("day"),
            func.count(EmailLog.id).label("messages"),
            func.count(func.distinct(EmailLog.client_id)).label("clients"),
        )
        .where(*mail_window)
        .group_by(func.date(EmailLog.received_at))
        .order_by(func.date(EmailLog.received_at))
    ).all()
    usage_by_day = [
        {"date": day.isoformat(), "messages": messages, "clients": clients_count}
        for day, messages, clients_count in day_rows
    ]

    active_users = int(
        db.scalar(
            select(func.count(func.distinct(User.id))).where(
                User.is_active.is_(True),
                User.last_login_at >= start_at,
                User.last_login_at < end_at,
            )
        )
        or 0
    )
    user_activity_rows = db.execute(
        select(
            func.date(User.last_login_at).label("day"),
            func.count(func.distinct(User.id)).label("users"),
        )
        .where(
            User.is_active.is_(True),
            User.last_login_at >= start_at,
            User.last_login_at < end_at,
        )
        .group_by(func.date(User.last_login_at))
        .order_by(func.date(User.last_login_at))
    ).all()
    queued_jobs = count(
        AnalysisJob,
        AnalysisJob.status.in_(("Queued", "Running")),
    )
    failed_jobs = count(
        AnalysisJob,
        AnalysisJob.status == "Failed",
        AnalysisJob.created_at >= start_at,
        AnalysisJob.created_at < end_at,
    )
    llm_failures = count(
        LlmUsageLog,
        LlmUsageLog.created_at >= start_at,
        LlmUsageLog.created_at < end_at,
        LlmUsageLog.status != "ok",
    )
    avg_llm_latency = db.scalar(
        select(func.avg(LlmUsageLog.latency_ms)).where(
            LlmUsageLog.created_at >= start_at,
            LlmUsageLog.created_at < end_at,
            LlmUsageLog.status == "ok",
            LlmUsageLog.latency_ms.is_not(None),
        )
    )

    return {
        "period": {"date_from": start_day, "date_to": end_day},
        "health": {
            "active_clients": len(active_clients),
            "connected_inboxes": len(connected_clients),
            "stale_inboxes": len(stale_clients),
            "polling_errors": len(polling_error_clients),
            "worker_status": worker_status,
            "worker_status_basis": "Recent polling activity from connected inboxes",
            "last_poll_at": latest_poll,
            "pending_analysis": pending_analysis,
            "queued_reanalysis_jobs": queued_jobs,
            "failed_reanalysis_jobs": failed_jobs,
            "attention_clients": attention_clients[:20],
            "attention_clients_total": len(attention_clients),
            "stale_after_seconds": stale_after_seconds,
        },
        "routing": {
            "received": received,
            "forwarded": routed,
            "failed": routing_failed,
            "general": general,
            "retry_requests": retry_requests,
            "clients_with_failures": [
                {
                    "id": client_id,
                    "company_name": company_name,
                    "failure_count": failure_count,
                }
                for client_id, company_name, failure_count in routing_failure_rows
            ],
            "success_percent": round(routed * 100 / (routed + routing_failed), 1)
            if routed + routing_failed
            else None,
        },
        "ai_quality": {
            "analyzed": analyzed,
            "uncertain": needs_review,
            "human_reviewed": reviewed,
            "human_corrections": corrections,
            "reviewed_accuracy_percent": accuracy,
            "reviewed_accuracy_sample_size": len(scored_feedback),
            "department_accuracy_trend": accuracy_trend,
            "clients_needing_review": [
                {
                    "id": client_id,
                    "company_name": company_name,
                    "review_count": review_count,
                }
                for client_id, company_name, review_count in review_client_rows
            ],
            "llm_failures": llm_failures,
            "avg_llm_latency_ms": round(float(avg_llm_latency), 1)
            if avg_llm_latency is not None
            else None,
        },
        "notifications": notifications,
        "usage": {
            "active_clients": len(active_clients),
            "clients_with_mail": int(
                db.scalar(
                    select(func.count(func.distinct(EmailLog.client_id))).where(
                        *mail_window
                    )
                )
                or 0
            ),
            "active_users": active_users,
            "messages_received": received,
            "by_day": usage_by_day,
            "users_by_day": [
                {"date": day.isoformat(), "users": users}
                for day, users in user_activity_rows
            ],
        },
    }


@router.get("/report")
def admin_report(
    format: str,
    date_from: date | None = None,
    date_to: date | None = None,
    client_id: int | None = None,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return make_report(
        db, admin, ADMIN, format, date_from, date_to, None, client_id
    )


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    return ss.all_settings(db)


@router.put("/settings")
def put_settings(
    body: dict,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Check every value first so an invalid entry saves nothing.
    for key, value in body.items():
        try:
            ss.validate_setting(key, value)
        except ValueError as exc:
            raise HTTPException(422, f"Invalid setting {key}: {exc}")

    for key, value in body.items():
        ss.set_setting(db, key, str(value), admin.id)

    audit(db, admin.id, "settings.update", None, "settings", None, new=body)
    return ss.all_settings(db)

@router.get("/email-delivery-status")
def email_delivery_status(db: Session = Depends(get_db)):
    pending = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.email_delivery_status == "Pending")
        )
        or 0
    )
    failed = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.email_delivery_status == "Failed")
        )
        or 0
    )

    return {
        "smtp_configured": bool(
            settings.SMTP_USER.strip() and settings.SMTP_PASSWORD.strip()
        ),
        "pending_alert_emails": pending,
        "failed_alert_emails": failed,
    }


@router.post("/test-smtp")
def test_smtp():
    if not settings.SMTP_USER.strip() or not settings.SMTP_PASSWORD.strip():
        raise HTTPException(
            status_code=503,
            detail="SMTP credentials are not configured",
        )

    if not verify_smtp_connection():
        raise HTTPException(
            status_code=502,
            detail="SMTP connection or authentication failed",
        )

    return {"ok": True, "message": "SMTP connection verified"}



@router.get("/error-logs")
def error_logs(
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    client_id: int | None = Query(None, ge=1),
    source: str | None = Query(None, pattern="^(api|worker|llm|mailer|oauth)$"),
    db: Session = Depends(get_db),
):
    # Only today's and yesterday's errors exist (see error_log_service).
    query = es.filtered(client_id, source).limit(size).offset((page - 1) * size)
    return [
        {
            "id": error.id,
            "client_id": error.client_id,
            "source": error.source,
            "level": error.level,
            "message": error.message,
            "created_at": error.created_at,
        }
        for error in db.scalars(query)
    ]


@router.get("/error-logs/export")
def export_error_logs(
    format: str = Query(..., pattern="^(csv|xlsx)$"),
    client_id: int | None = Query(None, ge=1),
    source: str | None = Query(None, pattern="^(api|worker|llm|mailer|oauth)$"),
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download today's and yesterday's error logs as CSV or Excel."""
    export_time = utcnow()
    summary, logs = es.export_frames(db, client_id, source, export_time)
    first_day, today = es.kept_days(export_time)
    filters = [f"Source: {source}" if source else "", f"Client: #{client_id}" if client_id else ""]
    shown = "; ".join(item for item in filters if item) or "All sources and clients"
    metadata = [
        ("Date range", f"{first_day:%d %b %Y} to {today:%d %b %Y}"),
        ("Filters", shown),
        ("Timezone", es.PLATFORM_TZ),
    ]

    if format == "csv":
        data = table_export.to_csv(logs, metadata)
    else:
        data = table_export.to_xlsx(
            [("Summary", summary), ("Error logs", logs)],
            title="HopMail error logs",
            subtitle=(
                f"{first_day:%d %b %Y} to {today:%d %b %Y} ({es.PLATFORM_TZ}) · {shown}"
            ),
        )

    audit(
        db,
        admin.id,
        "error_logs_export",
        client_id=client_id,
        entity_type="error_logs",
        new={"format": format, "source": source, "rows": len(logs)},
    )
    return table_export.file_response(data, format, f"error-logs_{first_day}_{today}")


@router.get("/audit-logs")
def audit_logs(
    page: int = Query(1, ge=1),
    size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = (
        select(AuditLog, User.name, User.email)
        .outerjoin(User, User.id == AuditLog.actor_user_id)
        .order_by(AuditLog.created_at.desc())
        .limit(size)
        .offset((page - 1) * size)
    )

    rows = db.execute(query).all()

    return [
        {
            "id": item.id,
            "actor": item.actor_user_id,
            "actor_name": actor_name,
            "actor_email": actor_email,
            "client_id": item.client_id,
            "action": item.action,
            "entity": f"{item.entity_type}:{item.entity_id}",
            "created_at": item.created_at,
        }
        for item, actor_name, actor_email in rows
    ]


@router.get("/llm-usage")
def llm_usage(db: Session = Depends(get_db)):
    since = datetime.utcnow() - timedelta(days=7)
    rows = db.execute(
        select(
            LlmUsageLog.model,
            LlmUsageLog.status,
            func.count(),
            func.avg(LlmUsageLog.latency_ms),
        )
        .where(LlmUsageLog.created_at >= since)
        .group_by(LlmUsageLog.model, LlmUsageLog.status)
    ).all()

    return [
        {
            "model": model,
            "status": status,
            "calls": count,
            "avg_latency_ms": int(avg_latency or 0),
        }
        for model, status, count, avg_latency in rows
    ]


@router.get("/notification-emails/failed")
def failed_notification_emails(
    size: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(Notification, User.email, Client.company_name)
        .join(User, User.id == Notification.user_id)
        .outerjoin(Client, Client.id == Notification.client_id)
        .where(Notification.email_delivery_status == "Failed")
        .order_by(Notification.created_at.desc())
        .limit(size)
    ).all()

    return [
        {
            "id": notification.id,
            "client_id": notification.client_id,
            "company_name": company_name,
            "recipient": user_email,
            "title": notification.title,
            "attempts": notification.email_attempts,
            "last_error": notification.email_last_error,
            "created_at": notification.created_at,
        }
        for notification, user_email, company_name in rows
    ]


@router.post("/notification-emails/{nid}/retry")
def retry_notification_email(
    nid: int,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notification = db.get(Notification, nid)
    if notification is None:
        raise HTTPException(404, "Notification email not found")

    if notification.email_delivery_status != "Failed":
        raise HTTPException(409, "Only failed notification emails can be retried")

    old_values = {
        "email_delivery_status": notification.email_delivery_status,
        "email_attempts": notification.email_attempts,
    }

    notification.email_delivery_status = "Pending"
    notification.email_attempts = 0
    notification.email_last_error = None
    notification.email_sent_at = None
    db.commit()

    audit(
        db,
        admin.id,
        "notification.email.retry",
        notification.client_id,
        "notifications",
        notification.id,
        old=old_values,
        new={
            "email_delivery_status": "Pending",
            "email_attempts": 0,
        },
    )

    return {
        "id": notification.id,
        "email_delivery_status": notification.email_delivery_status,
    }



@router.get("/users")
def admin_users(db: Session = Depends(get_db)):
    users = db.scalars(
        select(User).where(User.role == "Admin")
    )
    return [
        {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "is_active": user.is_active,
            "last_login_at": user.last_login_at,
        }
        for user in users
    ]


class NewAdminIn(BaseModel):
    name: Name100
    email: EmailAddress250
    password: str = Field(min_length=8, max_length=32)

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
            raise ValueError("Password must contain at least one letter and one number")
        return value


@router.post("/users", status_code=201)
def add_admin(
    body: NewAdminIn,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.scalar(select(User.id).where(User.email == body.email.lower())):
        raise HTTPException(409, "Email already exists")

    user = User(
        name=body.name,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        role="Admin",
        is_verified=True,
    )
    db.add(user)
    db.commit()

    audit(db, admin.id, "admin.create", None, "users", user.id)
    return {"id": user.id}

@router.delete("/users/{uid}", status_code=204)
def remove_admin(
    uid: int,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if uid == admin.id:
        raise HTTPException(409, "You cannot remove yourself")

    user = db.get(User, uid)
    if not user or user.role != "Admin":
        raise HTTPException(404, "Admin not found")

    if user.is_active:
        active_admins = list(
            db.scalars(
                select(User)
                .where(
                    User.role == "Admin",
                    User.is_active.is_(True),
                )
                .order_by(User.id)
                .with_for_update()
            )
        )

        if len(active_admins) <= 1:
            raise HTTPException(
                409,
                "You cannot deactivate the last active Admin",
            )

        user.is_active = False
        # End the removed admin's sessions as well (saved by audit's commit).
        auth_service._revoke_all_refresh_without_commit(db, user.id)
        audit(
            db,
            admin.id,
            "admin.deactivate",
            None,
            "users",
            user.id,
            old={"is_active": True},
            new={"is_active": False},
        )

    return None

# ---------------------------------------------------------------- website messages

MESSAGE_STATUSES = ("New", "Read", "Archived")


class MessageStatusIn(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def known_status(cls, value: str) -> str:
        if value not in MESSAGE_STATUSES:
            raise ValueError("Status must be New, Read or Archived")
        return value


def _message_out(item: ContactMessage) -> dict:
    return {
        "id": item.id,
        "kind": item.kind,
        "name": item.name,
        "email": item.email,
        "message": item.message,
        "status": item.status,
        "created_at": item.created_at,
        "read_at": item.read_at,
    }


@router.get("/messages")
def contact_messages(
    box: str = Query("inbox", pattern="^(inbox|new|archived|all)$"),
    kind: str | None = Query(None, pattern="^(contact|newsletter)$"),
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = select(ContactMessage)
    if box == "inbox":
        query = query.where(ContactMessage.status != "Archived")
    elif box == "new":
        query = query.where(ContactMessage.status == "New")
    elif box == "archived":
        query = query.where(ContactMessage.status == "Archived")
    if kind is not None:
        query = query.where(ContactMessage.kind == kind)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = db.scalars(
        query.order_by(ContactMessage.created_at.desc(), ContactMessage.id.desc())
        .limit(size)
        .offset((page - 1) * size)
    ).all()

    counts = dict(
        db.execute(
            select(ContactMessage.status, func.count()).group_by(ContactMessage.status)
        ).all()
    )
    return {
        "items": [_message_out(item) for item in items],
        "total": total,
        "page": page,
        "size": size,
        "counts": {
            "new": counts.get("New", 0),
            "inbox": counts.get("New", 0) + counts.get("Read", 0),
            "archived": counts.get("Archived", 0),
        },
    }


@router.get("/messages/unread-count")
def contact_messages_unread(db: Session = Depends(get_db)):
    count = db.scalar(
        select(func.count()).select_from(ContactMessage).where(ContactMessage.status == "New")
    )
    return {"count": count or 0}


@router.patch("/messages/{mid}")
def update_contact_message(
    mid: int,
    body: MessageStatusIn,
    admin: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(ContactMessage, mid)
    if item is None:
        raise HTTPException(404, "Message not found")

    old = item.status
    item.status = body.status
    if body.status == "New":
        item.read_at = None
        item.read_by_user_id = None
    elif item.read_at is None:
        item.read_at = utcnow()
        item.read_by_user_id = admin.id
    db.commit()

    if old != body.status:
        audit(
            db,
            admin.id,
            "contact_message_status",
            entity_type="contact_message",
            entity_id=item.id,
            old={"status": old},
            new={"status": body.status},
        )
    return _message_out(item)
