import re
from dataclasses import dataclass

from app.models.client import Department


_STOP_WORDS = {
    "about", "after", "also", "and", "are", "but", "for", "from", "have",
    "into", "its", "our", "please", "that", "the", "their", "there", "this",
    "with", "would", "you", "your", "email", "mail", "team", "department",
    "it", "is", "to", "of", "in", "on", "as", "be", "by", "or", "we",
}


@dataclass(frozen=True)
class DepartmentPrediction:
    department_id: int | None
    department_name: str | None
    confidence: float
    reason: str
    candidate_department_id: int | None = None
    candidate_department_name: str | None = None


def _tokens(value: str | None) -> set[str]:
    raw = value or ""
    words = re.findall(r"[a-z0-9]+", raw.lower())
    tokens = {word for word in words if len(word) > 2 and word not in _STOP_WORDS}

    # Keep short uppercase department abbreviations such as HR and IT. Lowercase
    # common words like "it" are filtered above and cannot create false matches.
    tokens.update(
        word.lower()
        for word in re.findall(r"\b[A-Z]{2,5}\b", raw)
        if word.lower() not in _STOP_WORDS
    )
    return tokens


def _term_in_message(term: str, subject: str, body: str) -> bool:
    escaped = re.escape(term.casefold())
    left = r"(?<!\w)" if term[:1].isalnum() else ""
    right = r"(?!\w)" if term[-1:].isalnum() else ""
    pattern = left + escaped + right
    return bool(
        re.search(pattern, subject, flags=re.IGNORECASE)
        or re.search(pattern, body, flags=re.IGNORECASE)
    )


def classify_department(
    text: str,
    departments: list[Department],
    confidence_limit: float = 0.70,
    *,
    subject: str | None = None,
    body: str | None = None,
) -> DepartmentPrediction:
    active_departments = [department for department in departments if department.is_active]
    subject_text = subject if subject is not None else text
    body_text = body if body is not None else text
    subject_words = _tokens(subject_text)
    body_words = _tokens(body_text)
    email_words = subject_words | body_words

    if not active_departments or not email_words:
        return DepartmentPrediction(
            department_id=None,
            department_name=None,
            confidence=0.0,
            reason="No active departments or readable message text",
        )

    ranked: list[tuple[float, Department, set[str]]] = []

    for department in active_departments:
        name_words = _tokens(department.name)
        description_words = _tokens(department.description)

        # Department names are labels, so preserve short uppercase acronyms
        # even when they are stored in lowercase in the database.
        if department.name.strip().isalpha() and len(department.name.strip()) <= 5:
            name_words.add(department.name.strip().lower())

        # Department names count more than general description terms.
        explicit_terms = {
            str(term).strip()
            for term in (getattr(department, "routing_keywords", None) or [])
            if str(term).strip()
        }
        matched_name = email_words & name_words
        matched_description = email_words & description_words
        matched_rules = {
            term.casefold()
            for term in explicit_terms
            if term and _term_in_message(term, subject_text, body_text)
        }
        # Subject evidence has double weight. Explicit configured terms and
        # department names outweigh general descriptive vocabulary.
        subject_name = subject_words & name_words
        body_name = body_words & name_words
        subject_desc = subject_words & description_words
        body_desc = body_words & description_words
        score = (
            6 * len(subject_name)
            + 3 * len(body_name)
            + 2 * len(subject_desc)
            + len(body_desc)
            + 8 * len(matched_rules)
        )
        possible = (
            9 * len(name_words)
            + 3 * min(4, len(description_words))
            + 8 * max(1, len(explicit_terms))
        )

        coverage = score / possible if possible else 0.0
        ranked.append((coverage, department, matched_name | matched_description, matched_rules))

    ranked.sort(key=lambda item: item[0], reverse=True)
    best_score, best_department, matched_words, matched_rules = ranked[0]
    second_score = ranked[1][0] if len(ranked) > 1 else 0.0
    margin = max(0.0, best_score - second_score)

    confidence = min(0.95, 0.50 + (0.40 * best_score) + (0.25 * margin))
    confidence = round(confidence, 2)

    if not matched_words and not matched_rules:
        return DepartmentPrediction(
            department_id=None,
            department_name=None,
            confidence=confidence,
            reason="Department match confidence is below the configured limit",
        )

    matched = ", ".join(sorted(matched_words | matched_rules)[:6])
    accepted = confidence >= confidence_limit
    return DepartmentPrediction(
        department_id=best_department.id if accepted else None,
        department_name=best_department.name if accepted else None,
        confidence=confidence,
        reason=(
            f"Matched subject/body terms (subject weighted 2x): {matched}"
            if accepted
            else "Best local match is below the configured confidence threshold"
        ),
        candidate_department_id=best_department.id,
        candidate_department_name=best_department.name,
    )
