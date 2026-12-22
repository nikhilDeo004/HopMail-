"""HopMail branding for outgoing email and reports.

The logo is a small PNG shipped with the backend (app/assets/hopmail-mark.png).
Emails reference it as an inline image (Content-ID), which Gmail and Outlook
show without loading anything from the internet.
"""

import html
import re
from email.message import EmailMessage
from functools import lru_cache
from pathlib import Path

LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "hopmail-mark.png"
LOGO_CID = "hopmail-logo"
INK = "#0a0a0a"
MUTED = "#6b7280"
EAR_ACCENT = "#FF7A9A"

_URL = re.compile(r"(https?://[^\s<>\"']+)")


@lru_cache(maxsize=1)
def logo_png() -> bytes | None:
    """The logo PNG, or None if the file is missing (mail still goes out)."""
    try:
        return LOGO_PATH.read_bytes()
    except OSError:
        return None


def _text_to_html(text: str) -> str:
    """Escape plain text for HTML, keep line breaks and make links clickable."""
    escaped = html.escape(text or "")
    linked = _URL.sub(
        lambda match: f'<a href="{match.group(1)}" style="color:{INK}">{match.group(1)}</a>',
        escaped,
    )
    return linked.replace("\n", "<br>\n")


def _wordmark() -> str:
    # "HopMail" in text; email clients cannot draw the rabbit-ear M reliably.
    return (
        f'<span style="font-size:18px;font-weight:600;color:{INK};'
        'letter-spacing:-0.2px">HopMail</span>'
    )


def logo_img(size: int) -> str:
    return (
        f'<img src="cid:{LOGO_CID}" width="{size}" height="{size}" alt="HopMail" '
        f'style="display:inline-block;border:0;border-radius:{max(4, size // 5)}px;'
        'vertical-align:middle">'
    )


def email_html(text: str) -> str:
    """Branded HTML version of a plain-text HopMail notice: logo header,
    the message, and a short footer."""
    body = _text_to_html(text)
    return f"""<!doctype html>
<html><body style="margin:0;padding:0;background:#f5f5f5">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f5f5f5">
<tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="560" cellpadding="0" cellspacing="0" style="max-width:560px;width:100%;background:#ffffff;border:1px solid #e5e5e5;border-radius:12px">
<tr><td style="padding:20px 24px 12px;border-bottom:1px solid #eeeeee;font-family:Arial,Helvetica,sans-serif">
{logo_img(36)}&nbsp;&nbsp;{_wordmark()}
</td></tr>
<tr><td style="padding:20px 24px;font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.55;color:{INK}">
{body}
</td></tr>
<tr><td style="padding:12px 24px 20px;font-family:Arial,Helvetica,sans-serif;font-size:12px;color:{MUTED}">
Sent by HopMail &middot; company email, organized for the people who handle it.
</td></tr>
</table>
</td></tr>
</table>
</body></html>"""


def forward_footer_html(department: str) -> str:
    """Small footer for forwarded mail: tiny logo + who forwarded it."""
    return (
        '<div style="margin-top:24px;padding-top:10px;border-top:1px solid #e5e5e5;'
        f'font-family:Arial,Helvetica,sans-serif;font-size:12px;color:{MUTED}">'
        f"{logo_img(16)}&nbsp; Forwarded by HopMail to the "
        f"{html.escape(department)} department."
        "</div>"
    )


def attach_logo(message: EmailMessage) -> None:
    """Attach the logo inline to the message's HTML part, if it has one."""
    png = logo_png()
    if not png:
        return
    html_part = message.get_body(preferencelist=("html",))
    if html_part is None or html_part.get_content_type() != "text/html":
        return
    html_part.add_related(
        png,
        maintype="image",
        subtype="png",
        cid=f"<{LOGO_CID}>",
        filename="hopmail.png",
        disposition="inline",
    )
