from fastapi import HTTPException
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_LEVELS
from app.models.client import Client
from app.models.profile import ClassificationProfile, ImportanceLevel
from app.schemas.profile import LevelIn, ProfileIn
from app.services.audit_service import audit
from app.services.settings_service import get_int

from app.db.types import utcnow

def default_profile() -> ProfileIn:
    return ProfileIn(
        general_context="We are a company that sells products and services to business customers.",
        positive_desc="Thanks, compliments, successful deals, good feedback and happy customers.",
        negative_desc="Complaints, delays, refund or cancellation threats, angry or disappointed customers.",
        neutral_desc="Plain questions, information, routine updates and mails without a strong feeling.",
        levels=[
            LevelIn(
                name=level["name"],
                description=level["description"],
                color=level["color"],
                notify=level["notify"],
                is_default=level.get("is_default", False),
            )
            for level in DEFAULT_LEVELS
        ],
    )


def max_importance_levels(db: Session) -> int:
    """The Admin's limit (2–6). The schema already caps a profile at 6 levels."""
    return get_int(db, "max_importance_levels")


def create_version(
    db: Session,
    client_id: int,
    user_id: int,
    data: ProfileIn,
    activate: bool = True,
) -> ClassificationProfile:
    levels = list(data.levels)
    limit = max_importance_levels(db)
    if len(levels) > limit:
        raise HTTPException(422, f"At most {limit} importance levels are allowed")
    if not any(level.is_default for level in levels):
        levels[-1].is_default = True
    if sum(level.is_default for level in levels) > 1:
        raise HTTPException(422, "Only one level can be the default")

    last = (
        db.scalar(
            select(func.max(ClassificationProfile.version)).where(
                ClassificationProfile.client_id == client_id
            )
        )
        or 0
    )

    profile = ClassificationProfile(
        client_id=client_id,
        version=last + 1,
        general_context=data.general_context,
        positive_desc=data.positive_desc.strip(),
        negative_desc=data.negative_desc.strip(),
        neutral_desc=data.neutral_desc.strip(),
        change_note=data.change_note,
        created_by=user_id,
        is_active=False,
    )
    db.add(profile)
    db.flush()

    for rank, level in enumerate(levels, start=1):
        db.add(
            ImportanceLevel(
                profile_id=profile.id,
                name=level.name.strip(),
                description=level.description.strip(),
                rank_order=rank,
                color=level.color,
                notify=level.notify,
                is_default=level.is_default,
            )
        )

    db.flush()
    if activate:
        activate_profile(db, client_id, profile.id)

    db.commit()
    db.refresh(profile)
    audit(
        db,
        user_id,
        "profile.update",
        client_id,
        "classification_profiles",
        profile.id,
        new={
            "version": profile.version,
            "levels": [level.name for level in levels],
        },
    )
    return profile


def activate_profile(db: Session, client_id: int, profile_id: int) -> None:
    db.execute(
        update(ClassificationProfile)
        .where(ClassificationProfile.client_id == client_id)
        .values(is_active=False)
    )
    db.execute(
        update(ClassificationProfile)
        .where(ClassificationProfile.id == profile_id)
        .values(is_active=True)
    )
    db.get(Client, client_id).active_profile_id = profile_id


def get_active(db: Session, client_id: int) -> ClassificationProfile | None:
    return db.scalar(
        select(ClassificationProfile).where(
            ClassificationProfile.client_id == client_id,
            ClassificationProfile.is_active.is_(True),
        )
    )


def to_dict(profile: ClassificationProfile) -> dict:
    return {
        "id": profile.id,
        "version": profile.version,
        "is_active": profile.is_active,
        "general_context": profile.general_context,
        "positive_desc": profile.positive_desc,
        "negative_desc": profile.negative_desc,
        "neutral_desc": profile.neutral_desc,
        "change_note": profile.change_note,
        "created_at": profile.created_at,
        "levels": [
            {
                "id": level.id,
                "name": level.name,
                "description": level.description,
                "color": level.color,
                "rank_order": level.rank_order,
                "notify": level.notify,
                "is_default": level.is_default,
            }
            for level in profile.levels
        ],
    }


def list_versions(db: Session, client_id: int) -> list[dict]:
    rows = db.scalars(
        select(ClassificationProfile)
        .where(ClassificationProfile.client_id == client_id)
        .order_by(ClassificationProfile.version.desc())
    )
    return [
        {
            "id": profile.id,
            "version": profile.version,
            "is_active": profile.is_active,
            "change_note": profile.change_note,
            "created_at": profile.created_at,
        }
        for profile in rows
    ]


def restore(
    db: Session,
    client_id: int,
    version: int,
    user_id: int,
) -> ClassificationProfile:
    profile = db.scalar(
        select(ClassificationProfile).where(
            ClassificationProfile.client_id == client_id,
            ClassificationProfile.version == version,
        )
    )
    if not profile:
        raise HTTPException(404, "Version not found")

    data = ProfileIn(
        general_context=profile.general_context,
        positive_desc=profile.positive_desc,
        negative_desc=profile.negative_desc,
        neutral_desc=profile.neutral_desc,
        change_note=f"Restored from version {version}",
        levels=[
            LevelIn(
                name=level.name,
                description=level.description,
                color=level.color,
                notify=level.notify,
                is_default=level.is_default,
            )
            for level in profile.levels
        ],
    )
    return create_version(db, client_id, user_id, data)

def test_classification(db: Session, client_id: int, data) -> dict:
    """Classify sample text with a supplied or saved profile without saving results."""
    from app.models.client import Department
    from app.services.settings_service import get_int
    from app.worker.ai.fallback_sentiment import classify_sentiment
    from app.worker.analysis import _classify_importance
    from app.worker.cleaner import clean_email_text
    from app.worker.department_decision import classify_department_decision

    profile = data.profile or get_active(db, client_id) or default_profile()
    levels = list(profile.levels)

    max_chars = max(100, get_int(db, "max_body_chars"))
    body_text = clean_email_text(data.body, max_chars=max_chars)
    sample_text = clean_email_text(data.body, subject=data.subject, max_chars=max_chars)

    departments = list(
        db.scalars(
            select(Department).where(
                Department.client_id == client_id,
                Department.is_active.is_(True),
            )
        )
    )

    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(404, "Client not found")
    decision = classify_department_decision(
        db,
        client,
        profile,
        departments,
        subject=data.subject,
        body=body_text,
        combined_text=sample_text,
    )
    department_name = decision["department_name"]
    department_confidence = decision["confidence"]
    department_reason = decision["reason"]

    sentiment, sentiment_confidence, sentiment_reason = classify_sentiment(
        sample_text
    )
    importance, importance_confidence, importance_reason = _classify_importance(
        sample_text,
        levels,
    )

    result = decision["llm"]
    if result:
        sentiment = result["sentiment"]
        sentiment_confidence = result["sentiment_confidence"]
        sentiment_reason = result["sentiment_reason"]

        matched_level = next(
            (item for item in levels if item.name == result["importance"]),
            None,
        )
        if matched_level is not None:
            importance = matched_level
            importance_confidence = result["importance_confidence"]
            importance_reason = result["importance_reason"]

    expected_department = (data.department or "").strip()
    department_matches = (
        department_name.casefold() == expected_department.casefold()
        if expected_department and department_name
        else None
    )

    return {
        "department": {
            "name": department_name,
            "confidence": department_confidence,
            "reason": department_reason,
            "source": decision["source"],
            "local_confidence": decision["local_confidence"],
            "ollama_confidence": decision["llm_confidence"],
            "local_department": decision["local_name"],
            "ollama_department": decision["llm_name"],
            "disagreement": decision["disagreement"],
            "threshold": decision["threshold"],
        },
        "sentiment": {
            "label": sentiment,
            "confidence": sentiment_confidence,
            "reason": sentiment_reason,
        },
        "importance": {
            "name": importance.name if importance else None,
            "confidence": importance_confidence,
            "reason": importance_reason,
        },
        "expected_department": expected_department or None,
        "department_matches": department_matches,
    }


def department_accuracy(db: Session, client_id: int) -> dict:
    """Measure only human-reviewed labels; never present this as all-mail accuracy."""
    from datetime import timedelta

    from sqlalchemy import extract

    from app.models.mail import EmailLog, MailFeedback

    rows = db.execute(
        select(MailFeedback, EmailLog)
        .join(EmailLog, EmailLog.id == MailFeedback.email_log_id)
        .where(
            MailFeedback.client_id == client_id,
            MailFeedback.field == "department",
        )
        .order_by(MailFeedback.created_at.desc(), MailFeedback.id.desc())
    ).all()
    latest = {}
    for feedback, email_log in rows:
        latest.setdefault(email_log.id, (feedback, email_log))

    labels = []
    by_department = {}
    monthly_review = {}
    for feedback, email_log in latest.values():
        if not email_log.ai_dept_label:
            continue
        actual = (feedback.new_value or "General").strip()
        predicted = email_log.ai_dept_label.strip()
        correct = predicted.casefold() == actual.casefold()
        labels.append({
            "predicted": predicted,
            "actual": actual,
            "confidence": float(email_log.dept_confidence or 0),
            "correct": correct,
            "source": email_log.dept_source,
        })
        bucket = by_department.setdefault(actual, {"reviewed": 0, "correct": 0, "corrections": 0})
        bucket["reviewed"] += 1
        bucket["correct"] += int(correct)
        bucket["corrections"] += int(not correct)
        period = feedback.created_at.strftime("%Y-%m")
        month = monthly_review.setdefault(period, {"reviewed": 0, "correct": 0, "corrections": 0})
        month["reviewed"] += 1
        month["correct"] += int(correct)
        month["corrections"] += int(not correct)

    total = len(labels)
    correct_total = sum(row["correct"] for row in labels)
    recommendation = None
    target_precision = 0.90
    calibration_labels = [
        row for row in labels
        if row["source"] not in {"routing_rule", "rule_conflict"}
        and row["predicted"].casefold() != "general"
    ]
    if len(calibration_labels) >= 10:
        candidates = []
        for threshold in (0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95):
            selected = [row for row in calibration_labels if row["confidence"] >= threshold]
            if len(selected) < 10:
                continue
            precision = sum(row["correct"] for row in selected) / len(selected)
            if precision >= target_precision:
                candidates.append((len(selected), threshold, precision))
        if candidates:
            coverage_count, threshold, precision = max(candidates, key=lambda row: (row[0], row[1]))
            recommendation = {
                "threshold": threshold,
                "reviewed_at_or_above": coverage_count,
                "measured_precision": round(precision, 3),
                "target_precision": target_precision,
            }

    for name, item in by_department.items():
        item["accuracy"] = round(item["correct"] / item["reviewed"], 3) if item["reviewed"] else None
    for item in monthly_review.values():
        item["accuracy"] = round(item["correct"] / item["reviewed"], 3) if item["reviewed"] else None

    since = utcnow() - timedelta(days=365)
    routing_rows = db.execute(
        select(
            extract("year", EmailLog.received_at),
            extract("month", EmailLog.received_at),
            func.coalesce(EmailLog.dept_label, "General"),
            EmailLog.routing_status,
            func.count(EmailLog.id),
            func.avg(EmailLog.dept_confidence),
        )
        .where(EmailLog.client_id == client_id, EmailLog.received_at >= since)
        .group_by(
            extract("year", EmailLog.received_at),
            extract("month", EmailLog.received_at),
            func.coalesce(EmailLog.dept_label, "General"),
            EmailLog.routing_status,
        )
    ).all()
    routing_by_month = {}
    for year, month_number, name, status, count, avg_confidence in routing_rows:
        period = f"{int(year):04d}-{int(month_number):02d}"
        row = routing_by_month.setdefault(period, {"departments": {}})
        dept = row["departments"].setdefault(name, {
            "sent": 0,
            "general": 0,
            "failed": 0,
            "avg_confidence": None,
            "_confidence_total": 0.0,
            "_confidence_count": 0,
        })
        key = {"Sent": "sent", "General": "general", "Failed": "failed"}.get(status)
        if key:
            dept[key] += int(count)
        if avg_confidence is not None:
            dept["_confidence_total"] += float(avg_confidence) * int(count)
            dept["_confidence_count"] += int(count)

    for month_data in routing_by_month.values():
        for department_data in month_data["departments"].values():
            if department_data["_confidence_count"]:
                department_data["avg_confidence"] = round(
                    department_data["_confidence_total"] / department_data["_confidence_count"],
                    3,
                )
            del department_data["_confidence_total"]
            del department_data["_confidence_count"]

    monthly_trend = []
    for period in sorted(set(monthly_review) | set(routing_by_month)):
        monthly_trend.append({
            "month": period,
            "reviewed": monthly_review.get(period, {}).get("reviewed", 0),
            "correct": monthly_review.get(period, {}).get("correct", 0),
            "corrections": monthly_review.get(period, {}).get("corrections", 0),
            "reviewed_accuracy": monthly_review.get(period, {}).get("accuracy"),
            "departments": routing_by_month.get(period, {}).get("departments", {}),
        })

    current_client = db.get(Client, client_id)
    current_threshold = current_client.dept_confidence_limit
    if current_threshold is None:
        from app.services.settings_service import get_float
        current_threshold = get_float(db, "dept_confidence_limit")

    return {
        "reviewed_sample_count": total,
        "correct": correct_total,
        "corrections": total - correct_total,
        "reviewed_sample_accuracy": round(correct_total / total, 3) if total else None,
        "current_threshold": current_threshold,
        "by_department": by_department,
        "monthly_trend": monthly_trend,
        "recommendation": recommendation,
        "recommendation_status": "ready" if recommendation else ("need_more_reviewed_examples" if len(calibration_labels) < 10 else "no_threshold_meets_target"),
        "note": "Accuracy and threshold suggestions use only the human-reviewed sample, not all incoming mail.",
    }


def apply_department_calibration(db: Session, client_id: int, user_id: int) -> dict:
    from app.models.client import Client

    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(404, "Client not found")
    report = department_accuracy(db, client_id)
    recommendation = report["recommendation"]
    if recommendation is None:
        raise HTTPException(409, "At least 10 reviewed examples meeting the target precision are required before applying a threshold")
    client.dept_confidence_limit = recommendation["threshold"]
    db.commit()
    audit(
        db,
        user_id,
        "department.calibration.apply",
        client_id,
        "clients",
        client_id,
        new={"dept_confidence_limit": client.dept_confidence_limit},
    )
    return department_accuracy(db, client_id)

def queue_reanalysis(
    db: Session,
    client_id: int,
    user_id: int,
    data,
) -> dict:
    from datetime import date, datetime, time, timedelta, timezone
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    from sqlalchemy import func

    from app.models.client import Client
    from app.models.mail import AnalysisJob, EmailLog

    profile = get_active(db, client_id)
    if profile is None:
        raise HTTPException(
            409,
            "Save a classification profile before reanalyzing mail",
        )

    client = db.get(Client, client_id)
    if (
        client is None
        or client.status != "Active"
        or client.mail_provider != "gmail_oauth"
        or not client.mail_token_enc
    ):
        raise HTTPException(
            409,
            "Connect an active Gmail inbox before reanalyzing",
        )

    try:
        zone = ZoneInfo(client.timezone or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo("UTC")

    def parse_scope(value: str | None, end_of_day: bool):
        if not value:
            return None

        try:
            parsed_date = date.fromisoformat(value)
            # A plain date is a day in the company's time zone (like the
            # analytics range, chapter 8). Store the window in UTC, the way
            # received_at is stored: [local midnight, next local midnight).
            day = parsed_date + timedelta(days=1) if end_of_day else parsed_date
            local_midnight = datetime.combine(day, time.min, tzinfo=zone)
            utc_bound = local_midnight.astimezone(timezone.utc).replace(tzinfo=None)
            # The worker compares with <=, so stop just before the next day.
            return utc_bound - timedelta(microseconds=1) if end_of_day else utc_bound
        except ValueError:
            try:
                parsed_datetime = datetime.fromisoformat(value)
                if parsed_datetime.tzinfo is not None:
                    parsed_datetime = parsed_datetime.astimezone(
                        timezone.utc
                    ).replace(tzinfo=None)
                return parsed_datetime
            except ValueError as exc:
                raise HTTPException(
                    422,
                    "Dates must use ISO format, such as 2026-11-04",
                ) from exc

    scope_from = parse_scope(data.date_from, end_of_day=False)
    scope_to = parse_scope(data.date_to, end_of_day=True)

    if scope_from and scope_to and scope_from > scope_to:
        raise HTTPException(
            422,
            "date_from must be on or before date_to",
        )

    statement = select(func.count(EmailLog.id)).where(
        EmailLog.client_id == client_id,
        EmailLog.gmail_message_id.is_not(None),
    )
    if scope_from:
        statement = statement.where(EmailLog.received_at >= scope_from)
    if scope_to:
        statement = statement.where(EmailLog.received_at <= scope_to)

    total = db.scalar(statement) or 0
    now = utcnow()

    job = AnalysisJob(
        client_id=client_id,
        profile_id=profile.id,
        scope_from=scope_from,
        scope_to=scope_to,
        status="Done" if total == 0 else "Queued",
        total=total,
        done=0,
        failed=0,
        created_by=user_id,
        finished_at=now if total == 0 else None,
    )
    db.add(job)
    db.commit()
    db.refresh(job)

    audit(
        db,
        user_id,
        "mail.reanalyze",
        client_id,
        "analysis_jobs",
        job.id,
        new={"total": total, "status": job.status},
    )

    return {
        "job_id": job.id,
        "status": job.status,
        "total": job.total,
        "done": job.done,
        "failed": job.failed,
    }
