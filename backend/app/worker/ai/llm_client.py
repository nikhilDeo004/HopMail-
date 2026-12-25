import json
import math
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings
from app.worker.ai.prompt_builder import build_messages


class OllamaError(RuntimeError):
    pass


_SENTIMENTS = {"Positive", "Negative", "Neutral"}


def _confidence(result: dict, key: str) -> float:
    value = result.get(key)

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise OllamaError(f"Ollama returned invalid {key}")

    value = float(value)
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise OllamaError(f"Ollama returned invalid {key}")

    return round(value, 2)


def _reason(result: dict, key: str) -> str:
    value = result.get(key)

    if not isinstance(value, str) or not value.strip():
        raise OllamaError(f"Ollama returned invalid {key}")

    return value.strip()[:500]


def classify_with_ollama(
    *,
    text: str,
    model: str,
    timeout_seconds: int,
    general_context: str | None,
    positive_desc: str,
    negative_desc: str,
    neutral_desc: str,
    departments: list[dict],
    importance_levels: list[dict],
    subject: str | None = None,
    body: str | None = None,
    correction_examples: list[dict] | None = None,
    sentiment_examples: list[dict] | None = None,
    importance_examples: list[dict] | None = None,
) -> dict:
    """Ask a local Ollama model to classify an email and validate its JSON result."""
    allowed_department_names = {item["name"].strip().casefold(): item["name"] for item in departments}
    importance_names = {item["name"] for item in importance_levels}

    task_data = {
        "company_context": general_context or "",
        "sentiment_descriptions": {
            "Positive": positive_desc,
            "Negative": negative_desc,
            "Neutral": neutral_desc,
        },
        "allowed_departments": departments,
        "allowed_importance_levels": importance_levels,
        "email": {
            "subject": subject if subject is not None else "",
            "body": body if body is not None else text,
            "combined_text": text,
        },
        "reviewed_client_examples": correction_examples or [],
        "reviewed_sentiment_examples": sentiment_examples or [],
        "reviewed_importance_examples": importance_examples or [],
    }

    request_data = json.dumps(
        {
            "model": model,
            "stream": False,
            "format": "json",
            "messages": build_messages(
                task=task_data,
                correction_examples=correction_examples,
                sentiment_examples=sentiment_examples,
                importance_examples=importance_examples,
            ),
            "options": {"temperature": 0},
        }
    ).encode("utf-8")

    url = settings.OLLAMA_URL.rstrip("/") + "/api/chat"
    request = Request(
        url,
        data=request_data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=max(1, timeout_seconds)) as response:
            payload = json.loads(response.read().decode("utf-8"))

        content = payload["message"]["content"]
        if not isinstance(content, str):
            raise OllamaError("Ollama returned invalid response content")

        result = json.loads(content)

    except OllamaError:
        raise
    except (HTTPError, URLError, TimeoutError, KeyError, TypeError, ValueError) as exc:
        raise OllamaError("Local Ollama classification failed") from exc

    if not isinstance(result, dict):
        raise OllamaError("Ollama returned an invalid classification")

    required_fields = {
        "department",
        "department_confidence",
        "sentiment",
        "sentiment_confidence",
        "importance",
        "importance_confidence",
        "department_reason",
        "sentiment_reason",
        "importance_reason",
    }
    missing = required_fields.difference(result)
    if missing:
        raise OllamaError(
            "Ollama response is missing required fields: "
            + ", ".join(sorted(missing))
        )

    department = result["department"]
    if department is not None:
        department = allowed_department_names.get(str(department).strip().casefold())
        if department is None:
            raise OllamaError("Ollama returned an unknown department")

    sentiment = result["sentiment"]
    if sentiment not in _SENTIMENTS:
        raise OllamaError("Ollama returned an invalid sentiment")

    importance = result["importance"]
    if importance is not None and importance not in importance_names:
        raise OllamaError("Ollama returned an unknown importance level")

    return {
        "department": department,
        "department_confidence": _confidence(
            result, "department_confidence"
        ),
        "sentiment": sentiment,
        "sentiment_confidence": _confidence(
            result, "sentiment_confidence"
        ),
        "importance": importance,
        "importance_confidence": _confidence(
            result, "importance_confidence"
        ),
        "department_reason": _reason(result, "department_reason"),
        "sentiment_reason": _reason(result, "sentiment_reason"),
        "importance_reason": _reason(result, "importance_reason"),
    }
