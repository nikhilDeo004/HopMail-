import base64
import hashlib
import html
import logging
import mimetypes
from email.message import EmailMessage
from pathlib import PurePath

from sqlalchemy.orm import Session

from app.models.client import Client, Department
from app.models.mail import EmailLog
from app.models.user import User
from app.services import brand
from app.services.department_gmail import move_message_to_inbox
from app.worker.cleaner import clean_email_text
from app.worker.mail_reader import GmailMessage, _build_gmail_service
from app.worker.notify import create_mail_notifications


MAX_ATTACHMENT_BYTES = 18 * 1024 * 1024
logger = logging.getLogger(__name__)


def _decode_gmail_data(data: str) -> bytes:
    padded = data + ("=" * (-len(data) % 4))
    return base64.urlsafe_b64decode(padded.encode("ascii"))


def _load_attachments(service, message_id: str) -> list[tuple[bytes, str, str]]:
    raw = (
        service.users()
        .messages()
        .get(userId="me", id=message_id, format="full")
        .execute()
    )
    attachments: list[tuple[bytes, str, str]] = []
    total_bytes = 0
    attachment_number = 0

    def visit(part: dict) -> None:
        nonlocal total_bytes, attachment_number

        body = part.get("body") or {}
        filename = (part.get("filename") or "").strip()
        attachment_id = body.get("attachmentId")
        inline_data = body.get("data")

        if filename and (attachment_id or inline_data):
            attachment_number += 1
            safe_name = PurePath(filename.replace("\\", "/")).name
            safe_name = safe_name or f"attachment-{attachment_number}"

            if attachment_id:
                result = (
                    service.users()
                    .messages()
                    .attachments()
                    .get(
                        userId="me",
                        messageId=message_id,
                        id=attachment_id,
                    )
                    .execute()
                )
                content = _decode_gmail_data(result.get("data", ""))
            else:
                content = _decode_gmail_data(inline_data)

            total_bytes += len(content)
            if total_bytes > MAX_ATTACHMENT_BYTES:
                raise ValueError(
                    "Attachments exceed HopMail's 18 MB forwarding limit"
                )

            mime_type = part.get("mimeType") or mimetypes.guess_type(safe_name)[0]
            if not mime_type or "/" not in mime_type:
                mime_type = "application/octet-stream"

            maintype, subtype = mime_type.split("/", 1)
            attachments.append((content, maintype, f"{subtype}|{safe_name}"))

        for child in part.get("parts") or []:
            visit(child)

    visit(raw.get("payload") or {})
    return attachments


def _forward_digest(client: Client, email_log: EmailLog) -> str:
    source_id = email_log.gmail_message_id or email_log.message_id
    route_version = getattr(email_log, "forward_route_version", 0) or 0
    digest_input = f"{client.id}:{source_id}"
    if route_version:
        digest_input += f":route:{route_version}"
    return hashlib.sha256(digest_input.encode("utf-8")).hexdigest()


def _forward_message_id(client: Client, email_log: EmailLog) -> str:
    return f"<hopmail-{_forward_digest(client, email_log)}@hopmail.local>"


def _legacy_forward_message_id(client: Client, email_log: EmailLog) -> str:
    # Forwards sent before the product was renamed used this Message-ID.
    # Still checked so a retry never sends one of those mails twice.
    return f"<routemail-{_forward_digest(client, email_log)}@routemail.local>"


def _find_sent_forward(service, message_id_header: str) -> str | None:
    result = (
        service.users()
        .messages()
        .list(
            userId="me",
            q=f"in:sent rfc822msgid:{message_id_header}",
            maxResults=1,
        )
        .execute()
    )
    messages = result.get("messages") or []
    return messages[0].get("id") if messages else None


def forward_email(
    db: Session,
    client: Client,
    email_log: EmailLog,
    message: GmailMessage,
) -> bool:
    """Forward a classified message to its department, if safe to do so."""
    if email_log.routing_status == "Sent" or email_log.forwarded_message_id:
        return False

    # Unmatched messages are already in the monitored General inbox.
    if email_log.department_id is None:
        email_log.routing_status = "General"
        email_log.error_text = None
        return False

    department = db.get(Department, email_log.department_id)
    if (
        department is None
        or department.client_id != client.id
        or not department.is_active
    ):
        email_log.routing_status = "Failed"
        email_log.error_text = "The classified department is missing or inactive"
        return False

    recipient = department.dept_mail.strip()

    # Prevent a department forward from looping back into the monitored inbox.
    if recipient.casefold() == (client.general_mail or "").strip().casefold():
        email_log.routing_status = "Failed"
        email_log.error_text = "Department address matches the connected inbox"
        return False

    service = _build_gmail_service(db, client)
    stable_message_id = _forward_message_id(client, email_log)

    # Recover the Gmail send result if Gmail accepted a previous attempt but
    # the worker stopped before saving the result to MySQL.
    existing_gmail_id = _find_sent_forward(service, stable_message_id) or _find_sent_forward(
        service, _legacy_forward_message_id(client, email_log)
    )
    if existing_gmail_id:
        email_log.forwarded_message_id = existing_gmail_id
        email_log.routing_status = "Sent"
        email_log.error_text = None
        create_mail_notifications(db, email_log)
        return False

    outgoing = EmailMessage()
    outgoing["To"] = recipient
    outgoing["Subject"] = f"Fwd: {email_log.subject or '(no subject)'}"
    outgoing["Message-ID"] = stable_message_id
    intro = (
        f"HopMail forwarded this message to the {department.name} department.\r\n\r\n"
        f"From: {email_log.sender or 'Unknown sender'}\r\n"
        f"Subject: {email_log.subject or '(no subject)'}\r\n\r\n"
        "--- Original message ---\r\n"
    )
    body_text = message.body_text or ""
    footer_text = (
        f"\r\n\r\n--\r\nForwarded by HopMail to the {department.name} department.\r\n"
    )
    footer_html = brand.forward_footer_html(department.name)
    intro_html = html.escape(intro).replace("\r\n", "<br>\r\n")

    if getattr(message, "body_is_html", False) and body_text.strip():
        # HTML-only mail: send readable text plus the original HTML, so the
        # department does not receive raw HTML tags as plain text.
        readable = clean_email_text(body_text, max_chars=1_000_000)
        outgoing.set_content(
            intro + (readable or "(No readable message body)") + footer_text
        )
        outgoing.add_alternative(
            f"<div>{intro_html}</div>\r\n{body_text}\r\n{footer_html}",
            subtype="html",
        )
    else:
        plain_body = body_text or "(No readable message body)"
        outgoing.set_content(intro + plain_body + footer_text)
        # An HTML copy of the same text, so the footer can show the HopMail logo.
        outgoing.add_alternative(
            f"<div>{intro_html}</div>\r\n"
            '<div style="white-space:pre-wrap;font-family:inherit">'
            f"{html.escape(plain_body)}</div>\r\n{footer_html}",
            subtype="html",
        )
    brand.attach_logo(outgoing)

    for content, maintype, subtype_and_name in _load_attachments(
        service,
        message.gmail_message_id,
    ):
        subtype, filename = subtype_and_name.split("|", 1)
        outgoing.add_attachment(
            content,
            maintype=maintype,
            subtype=subtype,
            filename=filename,
        )

    raw_message = base64.urlsafe_b64encode(outgoing.as_bytes()).decode("ascii")
    response = (
        service.users()
        .messages()
        .send(userId="me", body={"raw": raw_message})
        .execute()
    )

    forwarded_id = response.get("id")
    if not forwarded_id:
        raise RuntimeError("Gmail did not return an ID for the forwarded message")

    email_log.forwarded_message_id = forwarded_id
    email_log.routing_status = "Sent"
    email_log.error_text = None
    create_mail_notifications(db, email_log)
    department_head = (
        db.get(User, department.head_user_id) if department.head_user_id else None
    )
    if department_head and department_head.gmail_token_enc:
        try:
            sent_copy = (
                service.users()
                .messages()
                .get(
                    userId="me",
                    id=forwarded_id,
                    format="metadata",
                    metadataHeaders=["Message-ID"],
                )
                .execute()
            )
            headers = sent_copy.get("payload", {}).get("headers", [])
            rfc_message_id = next(
                (
                    header.get("value", "")
                    for header in headers
                    if header.get("name", "").casefold() == "message-id"
                ),
                "",
            ).strip().strip("<>")
            if rfc_message_id:
                move_message_to_inbox(db, department_head, rfc_message_id)
        except Exception as exc:
            logger.warning(
                "Could not move forwarded mail to the department inbox "
                "(email_log_id=%s, error=%s)",
                email_log.id,
                type(exc).__name__,
            )
    return True
