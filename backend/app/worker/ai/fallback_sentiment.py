import re


_POSITIVE = {
    "appreciate",
    "awesome",
    "excellent",
    "glad",
    "good",
    "great",
    "happy",
    "helpful",
    "love",
    "pleased",
    "perfect",
    "positive",
    "satisfied",
    "success",
    "thank",
    "thanks",
    "wonderful",
}

_NEGATIVE = {
    "angry",
    "awful",
    "bad",
    "broken",
    "cancel",
    "complaint",
    "damage",
    "disappointed",
    "delay",
    "failed",
    "frustrated",
    "issue",
    "late",
    "missing",
    "problem",
    "refund",
    "terrible",
    "unacceptable",
    "unhappy",
    "unprofessional",
    "unsatisfied",
    "worse",
    "worst",
}

_NEGATIONS = {
    "can't",
    "cannot",
    "don't",
    "hardly",
    "isn't",
    "neither",
    "never",
    "no",
    "not",
    "rarely",
    "wasn't",
    "without",
    "won't",
}

_INTENSIFIERS = {
    "absolutely",
    "completely",
    "extremely",
    "highly",
    "really",
    "so",
    "truly",
    "very",
}

_DIMINISHERS = {
    "barely",
    "mildly",
    "slightly",
    "somewhat",
}


def classify_sentiment(text: str | None) -> tuple[str, float, str]:
    """Return a heuristic sentiment label, confidence, and explanation."""
    source = (text or "").strip().lower()
    if not source:
        return "Neutral", 0.5, "No readable message text"

    # Start a new context at sentence and contrast boundaries so negation
    # from one sentence or clause does not affect another.
    segments = re.split(
        r"[.!?;:\n]+|\b(?:but|however|although|though|yet)\b",
        source,
    )

    positive_score = 0.0
    negative_score = 0.0
    positive_hits: list[str] = []
    negative_hits: list[str] = []

    for segment in segments:
        words = re.findall(r"[a-z]+(?:'[a-z]+)?", segment)

        for index, word in enumerate(words):
            if word not in _POSITIVE and word not in _NEGATIVE:
                continue

            previous = words[max(0, index - 3):index]

            # "Not only good" is not a negative construction.
            not_only = len(previous) >= 2 and previous[-2:] == ["not", "only"]
            negated = not not_only and any(
                token in _NEGATIONS for token in previous
            )

            modifier_window = words[max(0, index - 2):index]
            if any(token in _INTENSIFIERS for token in modifier_window):
                weight = 1.5
            elif any(token in _DIMINISHERS for token in modifier_window):
                weight = 0.5
            else:
                weight = 1.0

            is_positive = word in _POSITIVE
            if negated:
                is_positive = not is_positive

            if is_positive:
                positive_score += weight
                positive_hits.append(word)
            else:
                negative_score += weight
                negative_hits.append(word)

    evidence = positive_score + negative_score
    difference = positive_score - negative_score

    if evidence == 0:
        return "Neutral", 0.5, "No clear positive or negative wording"

    if difference == 0:
        return "Neutral", 0.5, "Balanced positive and negative wording"

    strength = abs(difference) / evidence
    evidence_factor = min(evidence / 4.0, 1.0)
    confidence = min(0.95, 0.5 + 0.45 * strength * evidence_factor)

    if difference > 0:
        matched = ", ".join(dict.fromkeys(positive_hits[:5]))
        return (
            "Positive",
            round(confidence, 2),
            f"Positive wording detected: {matched}",
        )

    matched = ", ".join(dict.fromkeys(negative_hits[:5]))
    return (
        "Negative",
        round(confidence, 2),
        f"Negative wording detected: {matched}",
    )