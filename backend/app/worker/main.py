import logging
from datetime import datetime, timedelta

from apscheduler.schedulers.blocking import BlockingScheduler

from app.db.session import SessionLocal
from app.services import error_log_service
from app.services.notification_service import send_due_digests
from app.services.settings_service import get_int
from app.worker.ai.poller import poll_active_gmail_clients
from app.worker.cleanup import cleanup_expired_records
from app.worker.email_alerts import deliver_pending_alert_emails
from app.worker.forward_retry import retry_failed_forwards
from app.worker.reanalyzer import process_one_reanalysis_job, requeue_interrupted_jobs


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def run_poll_cycle() -> None:
    db = SessionLocal()
    try:
        poll_result = poll_active_gmail_clients(db)
        logger.info("Gmail polling cycle completed: %s", poll_result)
    except Exception:
        db.rollback()
        logger.exception("Background worker cycle failed")
    finally:
        db.close()


def run_reanalysis_cycle() -> None:
    # Its own job: a long reanalysis must never hold up polling for new mail.
    db = SessionLocal()
    try:
        if process_one_reanalysis_job(db):
            logger.info("Processed one queued reanalysis job")
    except Exception:
        db.rollback()
        logger.exception("Reanalysis cycle failed")
    finally:
        db.close()


def refresh_poll_interval(scheduler: BlockingScheduler) -> None:
    db = SessionLocal()
    try:
        interval_seconds = max(5, get_int(db, "poll_interval_seconds"))
    except Exception:
        db.rollback()
        logger.exception("Could not read the Gmail polling interval")
        return
    finally:
        db.close()

    job = scheduler.get_job("gmail_poll")
    if job is None:
        return

    current_interval = int(job.trigger.interval.total_seconds())
    if current_interval != interval_seconds:
        scheduler.reschedule_job(
            "gmail_poll",
            trigger="interval",
            seconds=interval_seconds,
        )
        logger.info(
            "Updated Gmail polling interval to %s seconds",
            interval_seconds,
        )


def run_email_alert_cycle() -> None:
    db = SessionLocal()
    try:
        result = deliver_pending_alert_emails(db)
        if result["checked"]:
            logger.info("Notification email delivery cycle completed: %s", result)
    except Exception:
        db.rollback()
        logger.exception("Notification email delivery cycle failed")
    finally:
        db.close()


def run_forward_retry_cycle() -> None:
    db = SessionLocal()
    try:
        result = retry_failed_forwards(db)
        if result["checked"]:
            logger.info("Forwarding retry cycle completed: %s", result)
    except Exception:
        db.rollback()
        logger.exception("Forwarding retry cycle failed")
    finally:
        db.close()


def run_cleanup_cycle() -> None:
    db = SessionLocal()
    try:
        result = cleanup_expired_records(db)
        logger.info("Expired-record cleanup completed: %s", result)
    except Exception:
        db.rollback()
        logger.exception("Expired-record cleanup failed")
    finally:
        db.close()


def run_error_log_cleanup() -> None:
    # Error logs are kept for today and yesterday only.
    db = SessionLocal()
    try:
        removed = error_log_service.purge_old(db)
        if removed:
            logger.info("Removed %s error log(s) older than yesterday", removed)
    except Exception:
        db.rollback()
        logger.exception("Error-log cleanup failed")
    finally:
        db.close()


def run_digest_cycle() -> None:
    db = SessionLocal()
    try:
        result = send_due_digests(db)
        logger.info("Notification digest cycle completed: %s", result)
    except Exception:
        db.rollback()
        logger.exception("Notification digest cycle failed")
    finally:
        db.close()


def main() -> None:
    db = SessionLocal()
    try:
        interval_seconds = max(5, get_int(db, "poll_interval_seconds"))
        requeued = requeue_interrupted_jobs(db)
        if requeued:
            logger.info("Requeued %s reanalysis job(s) interrupted by a restart", requeued)
    finally:
        db.close()

    scheduler = BlockingScheduler()

    scheduler.add_job(
        run_poll_cycle,
        trigger="interval",
        seconds=interval_seconds,
        next_run_time=datetime.now(),
        max_instances=1,
        coalesce=True,
        id="gmail_poll",
        replace_existing=True,
    )
    scheduler.add_job(
        refresh_poll_interval,
        trigger="interval",
        seconds=60,
        args=[scheduler],
        next_run_time=datetime.now() + timedelta(seconds=60),
        max_instances=1,
        coalesce=True,
        id="refresh_poll_interval",
        replace_existing=True,
    )
    scheduler.add_job(
        run_email_alert_cycle,
        trigger="interval",
        seconds=30,
        next_run_time=datetime.now(),
        max_instances=1,
        coalesce=True,
        id="notification_email_delivery",
        replace_existing=True,
    )
    scheduler.add_job(
        run_reanalysis_cycle,
        trigger="interval",
        seconds=30,
        next_run_time=datetime.now() + timedelta(seconds=10),
        max_instances=1,
        coalesce=True,
        id="reanalysis",
        replace_existing=True,
    )
    scheduler.add_job(
        run_forward_retry_cycle,
        trigger="interval",
        minutes=5,
        next_run_time=datetime.now() + timedelta(minutes=1),
        max_instances=1,
        coalesce=True,
        id="forward_retry",
        replace_existing=True,
    )
    scheduler.add_job(
        run_digest_cycle,
        trigger="interval",
        hours=1,
        next_run_time=datetime.now(),
        max_instances=1,
        coalesce=True,
        id="notification_digest",
        replace_existing=True,
    )
    scheduler.add_job(
        run_cleanup_cycle,
        trigger="cron",
        hour=3,
        minute=15,
        max_instances=1,
        coalesce=True,
        id="expired_record_cleanup",
        replace_existing=True,
    )
    scheduler.add_job(
        run_error_log_cleanup,
        trigger="interval",
        hours=1,
        next_run_time=datetime.now(),
        max_instances=1,
        coalesce=True,
        id="error_log_cleanup",
        replace_existing=True,
    )

    logger.info(
        "Starting background worker; Gmail polling interval is %s seconds",
        interval_seconds,
    )
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Background worker stopped")


if __name__ == "__main__":
    main()