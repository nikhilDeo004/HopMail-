import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.db.session import SessionLocal
from app.models.system import Setting

DEFAULTS = {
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


if __name__ == "__main__":
    db = SessionLocal()
    for key, value in DEFAULTS.items():
        if not db.get(Setting, key):
            db.add(Setting(key=key, value=value))
    db.commit()
    print("settings ready:", db.query(Setting).count())