import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.types import utcnow
from app.models.client import Client
from app.models.mail import AnalysisJob, EmailLog
from app.models.profile import ClassificationProfile
from app.models.system import ErrorLog
from app.worker.analysis import analyze_email
from app.worker.mail_reader import fetch_message_by_id


logger = logging.getLogger(__name__)


def _job_emails(db: Session, job: AnalysisJob) -> list[EmailLog]:
    statement = select(EmailLog).where(
        EmailLog.client_id == job.client_id,
        EmailLog.gmail_message_id.is_not(None),
    )

    if job.scope_from is not None:
        statement = statement.where(EmailLog.received_at >= job.scope_from)

    if job.scope_to is not None:
        statement = statement.where(EmailLog.received_at <= job.scope_to)

    return list(db.scalars(statement.order_by(EmailLog.received_at, EmailLog.id)))


def requeue_interrupted_jobs(db: Session) -> int:
    """Put jobs left "Running" by a stopped worker back in the queue.

    Only Queued jobs are ever picked up, so without this a job interrupted by
    a restart would show "Running" forever. Its counters start again because
    the whole range is processed again (re-analysing a mail is safe).
    """
    jobs = list(db.scalars(select(AnalysisJob).where(AnalysisJob.status == "Running")))
    for job in jobs:
        job.status = "Queued"
        job.done = 0
        job.failed = 0
    db.commit()
    return len(jobs)


def process_one_reanalysis_job(db: Session) -> bool:
    """Process one queued job; return whether a job was found."""
    job = db.scalar(
        select(AnalysisJob)
        .where(AnalysisJob.status == "Queued")
        .order_by(AnalysisJob.created_at, AnalysisJob.id)
        .limit(1)
    )
    if job is None:
        return False

    job.status = "Running"
    db.commit()

    job_id = job.id
    job = db.get(AnalysisJob, job_id)
    if job is None:
        return True

    client = db.get(Client, job.client_id)
    profile = db.get(ClassificationProfile, job.profile_id)

    if client is None or profile is None:
        job.status = "Failed"
        job.finished_at = utcnow()
        db.add(
            ErrorLog(
                client_id=job.client_id,
                source="worker",
                level="error",
                message=f"Reanalysis job {job_id} has no client or profile",
            )
        )
        db.commit()
        return True

    emails = _job_emails(db, job)
    job.total = len(emails)
    db.commit()

    for email_log in emails:
        email_log_id = email_log.id

        try:
            message = fetch_message_by_id(
                db,
                client,
                email_log.gmail_message_id,
            )
            analyze_email(
                db,
                client,
                email_log,
                message.body_text,
                profile_override=profile,
                keep_routing=True,
            )

            job = db.get(AnalysisJob, job_id)
            if job is None:
                return True

            job.done += 1
            db.commit()

        except Exception as exc:
            db.rollback()
            error_type = type(exc).__name__
            logger.error(
                "Reanalysis failed for job_id=%s email_log_id=%s "
                "error_type=%s",
                job_id,
                email_log_id,
                error_type,
            )

            job = db.get(AnalysisJob, job_id)
            email_log = db.get(EmailLog, email_log_id)

            if email_log is not None:
                email_log.analysis_status = "Failed"
                email_log.error_text = f"Reanalysis failed ({error_type})"

            if job is not None:
                job.failed += 1
                db.add(
                    ErrorLog(
                        client_id=job.client_id,
                        source="worker",
                        level="error",
                        message=(
                            f"Reanalysis failed for email {email_log_id} "
                            f"(error type: {error_type})"
                        ),
                    )
                )

            db.commit()

    job = db.get(AnalysisJob, job_id)
    if job is None:
        return True

    job.status = "Done" if job.failed == 0 else "Failed"
    job.finished_at = utcnow()
    db.commit()
    return True