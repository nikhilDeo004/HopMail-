import math

from sqlalchemy.orm import Session

from app.models.system import Setting

DEFAULTS = {
    "company_theme_default": "auto",
    "dept_confidence_limit": "0.70",
    "llm_provider": "ollama",
    "llm_model": "llama3.1:8b",
    "llm_timeout_seconds": "60",
    "analysis_min_confidence": "0.60",
    "poll_interval_seconds": "15",
    "max_body_chars": "1500",
    "max_importance_levels": "6",
    "retry_forward_times": "3",
}


def get_setting(db: Session, key: str) -> str:
    row = db.get(Setting, key)
    return row.value if row else DEFAULTS[key]


def get_float(db: Session, key: str) -> float:
    return float(get_setting(db, key))


def get_int(db: Session, key: str) -> int:
    return int(get_setting(db, key))


def all_settings(db: Session) -> dict:
    out = dict(DEFAULTS)
    for row in db.query(Setting).all():
        # Skip rows for settings that no longer exist (e.g. the old dept_model),
        # so the Settings page never sends back a key that validation refuses.
        if row.key in DEFAULTS:
            out[row.key] = row.value
    return out


# Allowed range for each numeric setting: (type, minimum, maximum).
# The worker and analysis code read these with int()/float(), so a value
# that is not a number would make every later poll or analysis fail.
NUMERIC_RULES = {
    "dept_confidence_limit": (float, 0.0, 1.0),
    "analysis_min_confidence": (float, 0.0, 1.0),
    "llm_timeout_seconds": (int, 1, 600),
    "poll_interval_seconds": (int, 1, 86400),
    "max_body_chars": (int, 1, 100000),
    "max_importance_levels": (int, 2, 6),
    "retry_forward_times": (int, 0, 20),
}


def validate_setting(key: str, value) -> str:
    """Return the value as it will be stored, or raise ValueError."""
    if key not in DEFAULTS:
        raise ValueError(f"Unknown setting {key}")

    text = str(value).strip()

    if key == "company_theme_default":
        if text not in {"auto", "light", "dark"}:
            raise ValueError("Company theme default must be auto, light or dark")
        return text

    if key in NUMERIC_RULES:
        kind, minimum, maximum = NUMERIC_RULES[key]
        try:
            number = float(text)
        except ValueError as exc:
            raise ValueError(f"{key} must be a number") from exc
        if not math.isfinite(number):
            raise ValueError(f"{key} must be a number")
        if kind is int:
            if not number.is_integer():
                raise ValueError(f"{key} must be a whole number")
            number = int(number)
        if not minimum <= number <= maximum:
            raise ValueError(f"{key} must be between {minimum} and {maximum}")
        # Keep the familiar text form, such as "15" or "0.70".
        return str(number) if kind is int else text

    # Text settings may be empty: an empty llm_provider or llm_model turns
    # Ollama off.
    if len(text) > 500:
        raise ValueError(f"{key} must be 500 characters or fewer")
    return text


def set_setting(
    db: Session,
    key: str,
    value: str,
    user_id: int | None = None,
) -> None:
    value = validate_setting(key, value)
    row = db.get(Setting, key)
    if row:
        row.value, row.updated_by = str(value), user_id
    else:
        db.add(Setting(key=key, value=str(value), updated_by=user_id))
    db.commit()
