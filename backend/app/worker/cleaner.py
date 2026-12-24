import re
from html.parser import HTMLParser


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._hidden_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag.lower() in {"script", "style", "head"}:
            self._hidden_depth += 1
        elif tag.lower() in {"br", "p", "div", "li", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "head"} and self._hidden_depth:
            self._hidden_depth -= 1
        elif tag.lower() in {"p", "div", "li", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._hidden_depth:
            self.parts.append(data)


def clean_email_text(
    body: str | None,
    subject: str | None = None,
    max_chars: int = 1500,
) -> str:
    """Return bounded plain text suitable for downstream email analysis."""
    pieces = []

    if subject and subject.strip():
        pieces.append(f"Subject: {subject.strip()}")

    if body and body.strip():
        extractor = _TextExtractor()
        try:
            extractor.feed(body)
            extractor.close()
            body_text = "".join(extractor.parts)
        except Exception:
            body_text = body

        body_text = body_text.replace("\r\n", "\n").replace("\r", "\n")
        body_text = re.sub(r"[ \t]+", " ", body_text)
        body_text = re.sub(r"\n[ \t]*\n+", "\n", body_text)
        body_text = body_text.strip()

        if body_text:
            pieces.append(body_text)

    text = "\n".join(pieces)
    return text[: max(0, max_chars)].strip()