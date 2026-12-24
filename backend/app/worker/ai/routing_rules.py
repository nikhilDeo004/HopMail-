from dataclasses import dataclass
import re

from app.models.client import Department


@dataclass(frozen=True)
class RuleResult:
    matched_department: Department | None
    matches: list[dict]
    conflict: bool


def _contains_phrase(text: str, phrase: str) -> bool:
    escaped = re.escape(phrase.casefold())
    left = r"(?<!\w)" if phrase[:1].isalnum() else ""
    right = r"(?!\w)" if phrase[-1:].isalnum() else ""
    return re.search(left + escaped + right, text, flags=re.IGNORECASE) is not None


def match_routing_rules(subject: str | None, body: str | None, departments: list[Department]) -> RuleResult:
    """Match client-configured literal phrases; callers review ambiguous matches."""
    subject_text = (subject or "").casefold()
    body_text = (body or "").casefold()
    matches: list[dict] = []

    for department in departments:
        terms = list(getattr(department, "routing_keywords", None) or [])
        found = []
        for term in terms:
            phrase = str(term).strip()
            if not phrase:
                continue
            if _contains_phrase(subject_text, phrase):
                found.append({"term": phrase, "field": "subject"})
            if _contains_phrase(body_text, phrase):
                found.append({"term": phrase, "field": "body"})
        if found:
            matches.append({"department": department, "terms": found})

    return RuleResult(
        matched_department=matches[0]["department"] if len(matches) == 1 else None,
        matches=matches,
        conflict=len(matches) > 1,
    )
