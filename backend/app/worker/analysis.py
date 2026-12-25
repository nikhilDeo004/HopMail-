import math
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.client import Client
from app.models.mail import EmailLog
from app.models.profile import ClassificationProfile, ImportanceLevel
from app.models.system import LlmUsageLog
from app.services.settings_service import get_float, get_int, get_setting
from app.worker.ai.fallback_sentiment import classify_sentiment
from app.worker.ai.hf_classifier import _STOP_WORDS
from app.worker.department_decision import classify_department_decision
from app.worker.cleaner import clean_email_text


_SENTIMENTS = {"Positive", "Negative", "Neutral"}

# Common words and negations carry no importance signal. Without this list,
# "not" in "not happy" matched the level name "Not So Useful".
_IMPORTANCE_IGNORED_WORDS = _STOP_WORDS | {"not", "never", "without"}


def _words(value: str | None) -> set[str]:
    return {
        word
        for word in re.findall(r"[a-z0-9]+", (value or "").lower())
        if len(word) > 2 and word not in _IMPORTANCE_IGNORED_WORDS
    }


def _confidence(value, field_name: str) -> float:
    """Validate an LLM confidence value and return it as a float."""
    if isinstance(value, bool):
        raise ValueError(f"Invalid {field_name}: expected a number")

    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {field_name}: expected a number") from exc

    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"Invalid {field_name}: expected a value from 0 to 1")

    return result


def _validate_llm_result(result: dict) -> dict:
    """Validate the complete Ollama response before using any of its fields."""
    if not isinstance(result, dict):
        raise ValueError("Ollama response must be a JSON object")

    required = {
        "department",
        "department_confidence",
        "department_reason",
        "sentiment",
        "sentiment_confidence",
        "sentiment_reason",
        "importance",
        "importance_confidence",
        "importance_reason",
    }
    missing = required.difference(result)
    if missing:
        raise ValueError(
            f"Ollama response is missing fields: {', '.join(sorted(missing))}"
        )

    department = result["department"]
    if department is not None and not isinstance(department, str):
        raise ValueError("Invalid department: expected text or null")

    sentiment = result["sentiment"]
    if sentiment not in _SENTIMENTS:
        raise ValueError("Invalid sentiment label")

    importance = result["importance"]
    if importance is not None and not isinstance(importance, str):
        raise ValueError("Invalid importance: expected text or null")

    for field_name in (
        "department_reason",
        "sentiment_reason",
        "importance_reason",
    ):
        if not isinstance(result[field_name], str):
            raise ValueError(f"Invalid {field_name}: expected text")

    return {
        "department": department,
        "department_confidence": _confidence(
            result["department_confidence"],
            "department_confidence",
        ),
        "department_reason": result["department_reason"],
        "sentiment": sentiment,
        "sentiment_confidence": _confidence(
            result["sentiment_confidence"],
            "sentiment_confidence",
        ),
        "sentiment_reason": result["sentiment_reason"],
        "importance": importance,
        "importance_confidence": _confidence(
            result["importance_confidence"],
            "importance_confidence",
        ),
        "importance_reason": result["importance_reason"],
    }


def _classify_importance(
    text: str,
    levels: list[ImportanceLevel],
) -> tuple[ImportanceLevel | None, float, str]:
    message_words = _words(text)
    if not message_words or not levels:
        return None, 0.0, "No text or importance levels available"

    ranked = []
    for level in levels:
        level_words = _words(f"{level.name} {level.description}")
        matches = message_words & level_words
        score = len(matches) / len(level_words) if level_words else 0.0
        ranked.append((score, level, matches))

    ranked.sort(key=lambda item: item[0], reverse=True)
    score, level, matches = ranked[0]

    if not matches:
        default_level = next(
            (item for item in levels if item.is_default),
            None,
        )
        if default_level is not None:
            return default_level, 0.0, "Used the profile's default importance level"
        return None, 0.0, "No importance terms matched and no default level is set"

    reason = f"Matched importance terms: {', '.join(sorted(matches)[:6])}"
    return level, round(min(score, 1.0), 2), reason


def analyze_email(
    db: Session,
    client: Client,
    email_log: EmailLog,
    body_text: str,
    profile_override: ClassificationProfile | None = None,
    keep_routing: bool = False,
) -> None:
    """Analyze one email. The caller commits the transaction.

    keep_routing=True is used by reanalysis: sentiment and importance are
    refreshed, but the saved department, routing result and AI department
    label are left unchanged. Those may already reflect a completed forward
    or a human correction, and reanalysis never forwards mail again.
    """
    # Assign the email log's database ID before recording optional LLM usage.
    db.flush()

    max_chars = max(100, get_int(db, "max_body_chars"))
    analysis_text = clean_email_text(
        body_text,
        subject=email_log.subject,
        max_chars=max_chars,
    )
    # Plain, bounded body text (HTML removed) for routing rules and Ollama.
    clean_body = clean_email_text(body_text, max_chars=max_chars)

    profile = profile_override or db.scalar(
        select(ClassificationProfile).where(
            ClassificationProfile.client_id == client.id,
            ClassificationProfile.is_active.is_(True),
        )
    )
    if profile is None:
        email_log.analysis_status = "Skipped"
        email_log.needs_review = True
        email_log.error_text = "No active classification profile"
        return

    departments = [
        department
        for department in client.departments
        if department.is_active
    ]
    levels = list(profile.levels)

    decision = classify_department_decision(
        db,
        client,
        profile,
        departments,
        subject=email_log.subject,
        body=clean_body,
        combined_text=analysis_text,
    )
    department_id = decision["department_id"]
    department_name = decision["department_name"]
    department_confidence = decision["confidence"]
    department_reason = decision["reason"]

    # These local results remain available if Ollama fails or returns bad data.
    sentiment, sentiment_confidence, sentiment_reason = classify_sentiment(
        analysis_text
    )
    importance, importance_confidence, importance_reason = _classify_importance(
        analysis_text,
        levels,
    )

    model = get_setting(db, "llm_model").strip()
    result = decision["llm"]
    if decision["llm_status"] != "skipped":
        db.add(
            LlmUsageLog(
                client_id=client.id,
                email_log_id=email_log.id,
                provider="ollama",
                model=model[:60],
                latency_ms=decision["latency_ms"],
                status=decision["llm_status"],
            )
        )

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

    min_confidence = get_float(db, "analysis_min_confidence")

    email_log.profile_id = profile.id
    if not keep_routing:
        email_log.department_id = department_id
        email_log.dept_label = department_name
        email_log.ai_dept_label = department_name or "General"
        email_log.dept_confidence = department_confidence
        email_log.dept_reason = department_reason
        email_log.dept_source = decision["source"]
        email_log.local_dept_confidence = decision["local_confidence"]
        email_log.llm_dept_confidence = decision["llm_confidence"]
        email_log.department_disagreement = decision["disagreement"]
    email_log.sentiment = sentiment
    email_log.sentiment_confidence = sentiment_confidence
    email_log.sentiment_reason = sentiment_reason
    email_log.importance_level_id = importance.id if importance else None
    email_log.importance_confidence = importance_confidence
    email_log.importance_reason = importance_reason
    email_log.llm_model = model[:60] if result else None

    low_confidence = (
        sentiment_confidence < min_confidence
        or importance_confidence < min_confidence
    )
    if not keep_routing:
        email_log.needs_review = (
            department_id is None
            or decision["disagreement"]
            or low_confidence
        )
        email_log.error_text = None
    else:
        # A person already reviewed this mail; keep it out of the review queue.
        if email_log.overridden_by is None:
            email_log.needs_review = bool(
                email_log.department_id is None
                or email_log.department_disagreement
                or low_confidence
            )
        # Keep routing errors (for example a failed forward); clear only
        # errors left by an earlier analysis attempt.
        if (email_log.error_text or "").startswith(
            ("Analysis failed", "Reanalysis failed", "No active classification profile")
        ):
            email_log.error_text = None
    email_log.analysis_status = "Done"
