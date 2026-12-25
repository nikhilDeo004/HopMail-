import logging
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.client import Client, Department
from app.models.mail import MailFeedback
from app.models.profile import ClassificationProfile
from app.services.settings_service import get_float, get_int, get_setting
from app.worker.ai.hf_classifier import classify_department as classify_local
from app.worker.ai.llm_client import classify_with_ollama
from app.worker.ai.routing_rules import match_routing_rules


logger = logging.getLogger(__name__)


def _reviewed_examples(db: Session, client_id: int, departments: list[Department]) -> list[dict]:
    """Use only department labels reviewed by a human; retain subject only."""
    names = {item.name.casefold(): item.name for item in departments}
    rows = db.scalars(
        select(MailFeedback)
        .where(
            MailFeedback.client_id == client_id,
            MailFeedback.field == "department",
            MailFeedback.new_value.is_not(None),
        )
        .order_by(MailFeedback.created_at.desc(), MailFeedback.id.desc())
        .limit(100)
    )
    examples = []
    seen = set()
    for row in rows:
        if row.email_log_id in seen:
            continue
        seen.add(row.email_log_id)
        raw_label = (row.new_value or "").strip()
        label = names.get(raw_label.casefold())
        subject = (row.subject_snapshot or "").strip()
        if (label or raw_label.casefold() == "general") and subject:
            examples.append({"subject": subject[:255], "department": label})
        if len(examples) >= 8:
            break
    return examples


def _reviewed_sentiment_examples(db: Session, client_id: int) -> list[dict]:
    """Use recent human sentiment corrections as subject-only examples."""
    allowed = {"positive", "negative", "neutral"}
    rows = db.scalars(
        select(MailFeedback)
        .where(
            MailFeedback.client_id == client_id,
            MailFeedback.field == "sentiment",
            MailFeedback.new_value.is_not(None),
        )
        .order_by(MailFeedback.created_at.desc(), MailFeedback.id.desc())
        .limit(100)
    )
    examples = []
    seen = set()
    for row in rows:
        if row.email_log_id in seen:
            continue
        seen.add(row.email_log_id)
        subject = (row.subject_snapshot or "").strip()
        sentiment = (row.new_value or "").strip().casefold()
        if subject and sentiment in allowed:
            examples.append({"subject": subject[:255], "sentiment": sentiment.title()})
        if len(examples) >= 8:
            break
    return examples


def _reviewed_importance_examples(db: Session, client_id: int, levels) -> list[dict]:
    """Use recent human importance corrections that still match this profile."""
    names = {item.name.casefold(): item.name for item in levels}
    rows = db.scalars(
        select(MailFeedback)
        .where(
            MailFeedback.client_id == client_id,
            MailFeedback.field == "importance",
            MailFeedback.new_value.is_not(None),
        )
        .order_by(MailFeedback.created_at.desc(), MailFeedback.id.desc())
        .limit(100)
    )
    examples = []
    seen = set()
    for row in rows:
        if row.email_log_id in seen:
            continue
        seen.add(row.email_log_id)
        subject = (row.subject_snapshot or "").strip()
        raw_name = (row.new_value or "").strip()
        name = names.get(raw_name.casefold())
        if subject and name:
            examples.append({"subject": subject[:255], "importance": name})
        if len(examples) >= 8:
            break
    return examples


def classify_department_decision(
    db: Session,
    client: Client,
    profile: ClassificationProfile,
    departments: list[Department],
    *,
    subject: str | None,
    body: str,
    combined_text: str,
) -> dict:
    """Apply explicit rules, then conservative local/Ollama fusion."""
    threshold = client.dept_confidence_limit
    if threshold is None:
        threshold = get_float(db, "dept_confidence_limit")
    threshold = max(0.0, min(1.0, float(threshold)))

    rules = match_routing_rules(subject, body, departments)
    local = classify_local(
        combined_text,
        departments,
        confidence_limit=threshold,
        subject=subject,
        body=body,
    )
    local_name = local.candidate_department_name
    local_id = local.candidate_department_id
    local_conf = local.confidence
    local_accepts = local_id is not None and local_conf >= threshold

    provider = get_setting(db, "llm_provider").strip().lower()
    model = get_setting(db, "llm_model").strip()
    llm = None
    llm_status = "skipped"
    latency_ms = 0
    if provider == "ollama" and model:
        started = time.perf_counter()
        llm_status = "ok"
        try:
            llm = classify_with_ollama(
                text=combined_text,
                subject=subject or "",
                body=body,
                model=model,
                timeout_seconds=max(1, get_int(db, "llm_timeout_seconds")),
                general_context=profile.general_context,
                positive_desc=profile.positive_desc,
                negative_desc=profile.negative_desc,
                neutral_desc=profile.neutral_desc,
                departments=[{
                    "name": item.name,
                    "description": item.description or "",
                    "routing_keywords": item.routing_keywords or [],
                } for item in departments],
                importance_levels=[{
                    "name": item.name,
                    "description": item.description,
                } for item in profile.levels],
                correction_examples=_reviewed_examples(db, client.id, departments),
                sentiment_examples=_reviewed_sentiment_examples(db, client.id),
                importance_examples=_reviewed_importance_examples(
                    db,
                    client.id,
                    profile.levels,
                ),
            )
        except Exception:
            llm_status = "error"
            logger.exception("Ollama department classification failed for client_id=%s", client.id)
        latency_ms = int((time.perf_counter() - started) * 1000)

    llm_name = llm.get("department") if llm else None
    llm_department = next(
        (item for item in departments if llm_name and item.name.casefold() == llm_name.casefold()),
        None,
    )
    llm_conf = llm.get("department_confidence", 0.0) if llm else None
    llm_accepts = llm_department is not None and llm_conf is not None and llm_conf >= threshold

    result = {
        "department_id": None,
        "department_name": None,
        "confidence": max(local_conf, llm_conf or 0.0),
        "reason": "No department clearly matched; sent to General for review.",
        "source": "uncertain",
        "local_confidence": local_conf,
        "llm_confidence": llm_conf,
        "local_name": local_name,
        "llm_name": llm_name,
        "disagreement": False,
        "llm": llm,
        "llm_status": llm_status,
        "latency_ms": latency_ms,
        "threshold": threshold,
    }

    if rules.conflict:
        conflicting = "; ".join(
            f"{entry['department'].name}: " + ", ".join(hit["term"] for hit in entry["terms"])
            for entry in rules.matches
        )
        result.update(
            reason=f"Configured routing rules matched multiple departments ({conflicting}); manual review required.",
            source="rule_conflict",
            disagreement=True,
        )
        return result

    if rules.matched_department is not None:
        dept = rules.matched_department
        matched = next(entry for entry in rules.matches if entry["department"].id == dept.id)
        details = ", ".join(f"{hit['term']} in {hit['field']}" for hit in matched["terms"])
        result.update(
            department_id=dept.id,
            department_name=dept.name,
            confidence=1.0,
            reason=f"Configured routing rule matched: {details}.",
            source="routing_rule",
            disagreement=False,
        )
        return result

    if local_accepts and llm_accepts:
        if local_id == llm_department.id:
            result.update(
                department_id=local_id,
                department_name=local_name,
                confidence=max(local_conf, llm_conf),
                reason=f"Local classifier and Ollama agree on {local_name}. Local: {local.reason} Ollama: {llm.get('department_reason', '')}",
                source="consensus",
            )
        else:
            result.update(
                confidence=min(local_conf, llm_conf),
                reason=f"Classifier disagreement: local selected {local_name} ({local_conf:.0%}); Ollama selected {llm_department.name} ({llm_conf:.0%}). Manual review required.",
                source="disagreement",
                disagreement=True,
            )
    elif local_accepts:
        result.update(
            department_id=local_id,
            department_name=local_name,
            confidence=local_conf,
            reason=f"Local classifier found a clear match ({local.reason}); Ollama was uncertain or unavailable.",
            source="local",
        )
    elif llm_accepts:
        result.update(
            department_id=llm_department.id,
            department_name=llm_department.name,
            confidence=llm_conf,
            reason=f"Ollama found a clear match: {llm.get('department_reason', '')}",
            source="ollama",
        )
    elif llm:
        result["reason"] = f"Neither classifier met the {threshold:.0%} threshold. Local: {local.reason} Ollama: {llm.get('department_reason', '')}"
    else:
        result["reason"] = f"No confident classifier result. Local: {local.reason}"

    result["reason"] = result["reason"][:500]
    return result
