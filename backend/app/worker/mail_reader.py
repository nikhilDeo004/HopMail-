import base64
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.header import decode_header, make_header
from email.utils import parseaddr

from cryptography.fernet import Fernet, InvalidToken
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.client import Client


logger = logging.getLogger(__name__)

GOOGLE_TOKEN_URI = "https://oauth2.googleapis.com/token"
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
]


class GmailReaderError(RuntimeError):
    """Raised when HopMail cannot read the connected Gmail account."""


class GmailHistoryExpired(GmailReaderError):
    """Raised when Gmail no longer accepts the saved history cursor."""


@dataclass(frozen=True)
class GmailMessage:
    gmail_message_id: str
    gmail_thread_id: str | None
    message_id: str
    subject: str | None
    sender: str | None
    sender_name: str | None
    received_at: datetime | None
    has_attachments: bool
    body_text: str
    # True when no text/plain part exists and body_text is the HTML part.
    body_is_html: bool = False


@dataclass(frozen=True)
class GmailBatch:
    messages: list[GmailMessage]
    history_id: str
    initialized: bool


def _fernet() -> Fernet:
    if not settings.FERNET_KEY:
        raise GmailReaderError("FERNET_KEY is not configured")

    try:
        return Fernet(settings.FERNET_KEY.encode())
    except (TypeError, ValueError) as exc:
        raise GmailReaderError("FERNET_KEY is invalid") from exc


def _load_credentials_payload(client: Client) -> dict:
    if not client.mail_token_enc:
        raise GmailReaderError("This client has no stored Gmail credentials")

    try:
        decrypted = _fernet().decrypt(client.mail_token_enc.encode()).decode()
        payload = json.loads(decrypted)
    except (InvalidToken, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise GmailReaderError("Stored Gmail credentials cannot be read") from exc

    if not isinstance(payload, dict) or not payload.get("refresh_token"):
        raise GmailReaderError("Stored Gmail credentials have no refresh token")

    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise GmailReaderError("Google OAuth credentials are not configured")

    return payload


def _build_gmail_service(db: Session, client: Client):
    payload = _load_credentials_payload(client)

    expires_at = payload.get("expires_at")
    try:
        if expires_at is not None:
            expiry = datetime.fromtimestamp(
                float(expires_at),
                tz=timezone.utc,
            ).replace(tzinfo=None)
        else:
            expiry = (
                datetime.now(timezone.utc).replace(tzinfo=None)
                - timedelta(seconds=1)
            )
    except (TypeError, ValueError, OverflowError):
        expiry = (
            datetime.now(timezone.utc).replace(tzinfo=None)
            - timedelta(seconds=1)
        )

    credentials = Credentials(
        token=payload.get("access_token"),
        refresh_token=payload["refresh_token"],
        token_uri=GOOGLE_TOKEN_URI,
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=GMAIL_SCOPES,
        expiry=expiry,
    )

    if credentials.expired:
        try:
            credentials.refresh(Request())
        except Exception as exc:
            raise GmailReaderError("Could not refresh Gmail authorization") from exc

        payload["access_token"] = credentials.token
        payload["refresh_token"] = (
            credentials.refresh_token or payload["refresh_token"]
        )

        if credentials.expiry:
            expiry_to_save = credentials.expiry
            if expiry_to_save.tzinfo is None:
                expiry_to_save = expiry_to_save.replace(tzinfo=timezone.utc)
            payload["expires_at"] = expiry_to_save.timestamp()

        client.mail_token_enc = (
            _fernet().encrypt(json.dumps(payload).encode()).decode()
        )
        try:
            db.commit()
        except Exception as exc:
            db.rollback()
            raise GmailReaderError(
                "Could not save refreshed Gmail credentials"
            ) from exc

    return build(
        "gmail",
        "v1",
        credentials=credentials,
        cache_discovery=False,
    )


def _decode_header_value(value: str | None) -> str | None:
    if not value:
        return None

    try:
        return str(make_header(decode_header(value)))
    except (LookupError, UnicodeDecodeError, ValueError):
        return value


def _decode_body(data: str) -> str:
    padded = data + ("=" * (-len(data) % 4))
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        return raw.decode("utf-8", errors="replace")
    except (ValueError, UnicodeEncodeError):
        return ""


def _extract_body(payload: dict) -> tuple[str, bool, bool]:
    plain_parts: list[str] = []
    html_parts: list[str] = []
    has_attachments = False

    def visit(part: dict) -> None:
        nonlocal has_attachments

        body = part.get("body") or {}
        if part.get("filename") or body.get("attachmentId"):
            has_attachments = True

        data = body.get("data")
        mime_type = (part.get("mimeType") or "").lower()

        if data and mime_type == "text/plain":
            plain_parts.append(_decode_body(data))
        elif data and mime_type == "text/html":
            html_parts.append(_decode_body(data))

        for child in part.get("parts") or []:
            visit(child)

    visit(payload)

    text = "\n".join(value for value in plain_parts if value.strip())
    is_html = False
    if not text:
        text = "\n".join(value for value in html_parts if value.strip())
        is_html = bool(text)

    return text, has_attachments, is_html


def _parse_message(raw: dict) -> GmailMessage:
    gmail_id = raw["id"]
    payload = raw.get("payload") or {}

    headers = {
        (header.get("name") or "").lower(): header.get("value", "")
        for header in payload.get("headers") or []
    }

    subject = _decode_header_value(headers.get("subject"))
    from_name, from_address = parseaddr(headers.get("from", ""))

    received_at = None
    internal_date = raw.get("internalDate")
    if internal_date is not None:
        try:
            received_at = datetime.fromtimestamp(
                int(internal_date) / 1000,
                tz=timezone.utc,
            ).replace(tzinfo=None)
        except (TypeError, ValueError, OverflowError):
            received_at = None

    body_text, has_attachments, body_is_html = _extract_body(payload)
    message_id = headers.get("message-id") or gmail_id

    return GmailMessage(
        gmail_message_id=gmail_id[:40],
        gmail_thread_id=(raw.get("threadId") or "")[:40] or None,
        message_id=message_id[:255],
        subject=(subject or "")[:255] or None,
        sender=(from_address or "")[:150] or None,
        sender_name=(_decode_header_value(from_name) or "")[:150] or None,
        received_at=received_at,
        has_attachments=has_attachments,
        body_text=body_text,
        body_is_html=body_is_html,
    )


def _list_new_message_ids(
    service,
    start_history_id: str,
) -> tuple[list[str], str]:
    message_ids: dict[str, None] = {}
    page_token = None
    latest_history_id = start_history_id

    while True:
        params = {
            "userId": "me",
            "startHistoryId": start_history_id,
            "historyTypes": ["messageAdded", "labelAdded"],
        }
        if page_token:
            params["pageToken"] = page_token

        try:
            response = service.users().history().list(**params).execute()
        except HttpError as exc:
            if exc.resp.status == 404:
                raise GmailHistoryExpired(
                    "The saved Gmail history cursor expired; it must be reset."
                ) from exc
            raise

        latest_history_id = str(response.get("historyId") or latest_history_id)

        for history_item in response.get("history") or []:
            for added in history_item.get("messagesAdded") or []:
                message = added.get("message") or {}
                message_id = message.get("id")
                if message_id:
                    message_ids[message_id] = None

            # A message that Gmail initially placed in Spam can later be
            # marked "Not spam". Gmail reports that as an INBOX label change,
            # not a new-message event. Fetch it; _fetch_inbox_messages checks
            # the message's current labels before accepting it.
            for label_change in history_item.get("labelsAdded") or []:
                if "INBOX" not in (label_change.get("labelIds") or []):
                    continue
                message = label_change.get("message") or {}
                message_id = message.get("id")
                if message_id:
                    message_ids[message_id] = None

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return list(message_ids), latest_history_id


def _profile_history_id(service, client: Client) -> str:
    profile = service.users().getProfile(userId="me").execute()
    account_email = (profile.get("emailAddress") or "").strip().lower()
    expected_email = (client.general_mail or "").strip().lower()
    if expected_email and account_email != expected_email:
        raise GmailReaderError(
            "The connected Google account does not match "
            "the client's main mailbox"
        )

    history_id = str(profile.get("historyId") or "")
    if not history_id:
        raise GmailReaderError("Gmail did not return a history cursor")
    return history_id


def _list_inbox_message_ids_since(
    service,
    last_polled_at: datetime | None,
) -> list[str]:
    """List inbox messages since the last successful poll, with a small overlap."""
    if last_polled_at is None:
        return []

    if last_polled_at.tzinfo is not None:
        last_polled_at = last_polled_at.astimezone(timezone.utc).replace(tzinfo=None)

    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    last_polled_at = min(last_polled_at, now_utc)
    scan_from = last_polled_at - timedelta(minutes=2)
    after_seconds = int(scan_from.replace(tzinfo=timezone.utc).timestamp())

    message_ids: dict[str, None] = {}
    page_token = None
    while True:
        params = {
            "userId": "me",
            "q": f"in:inbox after:{after_seconds}",
            "maxResults": 500,
        }
        if page_token:
            params["pageToken"] = page_token

        response = service.users().messages().list(**params).execute()
        for message in response.get("messages") or []:
            message_id = message.get("id")
            if message_id:
                message_ids[message_id] = None

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return list(message_ids)


def _fetch_inbox_messages(service, message_ids: list[str]) -> list[GmailMessage]:
    messages = []
    for message_id in message_ids:
        try:
            raw = (
                service.users()
                .messages()
                .get(userId="me", id=message_id, format="full")
                .execute()
            )
        except HttpError as exc:
            # Gmail history can mention a message that was deleted before its
            # full contents were fetched. Skip that stale ID so polling can
            # finish and persist the newer history cursor. Other API failures
            # must still fail the batch and leave the cursor unchanged.
            if exc.resp.status == 404:
                logger.warning(
                    "Skipping vanished Gmail message during inbox scan: message_id=%s",
                    message_id,
                )
                continue
            raise

        # Ignore sent messages so HopMail cannot ingest its own forwards.
        if "INBOX" not in raw.get("labelIds", []):
            continue

        messages.append(_parse_message(raw))

    return messages

def fetch_new_messages(db: Session, client: Client) -> GmailBatch:
    """Fetch new inbox messages; caller saves the cursor after processing."""
    if client.status != "Active":
        raise GmailReaderError("Only Active clients can poll Gmail")
    if client.mail_provider != "gmail_oauth":
        raise GmailReaderError("This client is not connected with Gmail OAuth")

    service = _build_gmail_service(db, client)
    start_history_id = client.gmail_history_id

    if not start_history_id:
        history_id = _profile_history_id(service, client)

        # A first connection starts at now. A previously polled connection
        # catches up from its last successful poll after reconnect.
        if client.last_polled_at is None:
            return GmailBatch(
                messages=[],
                history_id=history_id,
                initialized=True,
            )

        message_ids = _list_inbox_message_ids_since(
            service,
            client.last_polled_at,
        )
        logger.info(
            "Gmail reconnect catch-up for client_id=%s using last successful poll",
            client.id,
        )
        return GmailBatch(
            messages=_fetch_inbox_messages(service, message_ids),
            history_id=history_id,
            initialized=False,
        )

    try:
        message_ids, next_history_id = _list_new_message_ids(
            service,
            str(start_history_id),
        )
    except GmailHistoryExpired:
        # Capture the new cursor before the rescan. Any messages that arrive
        # during the scan are then included by the next history poll.
        next_history_id = _profile_history_id(service, client)
        message_ids = _list_inbox_message_ids_since(
            service,
            client.last_polled_at,
        )
        logger.warning(
            "Expired Gmail history cursor recovered for client_id=%s; "
            "rescanning messages since the last successful poll",
            client.id,
        )

    return GmailBatch(
        messages=_fetch_inbox_messages(service, message_ids),
        history_id=next_history_id,
        initialized=False,
    )

def fetch_message_by_id(
    db: Session,
    client: Client,
    gmail_message_id: str,
) -> GmailMessage:
    """Fetch one previously recorded message from Gmail for reanalysis."""
    if client.status != "Active":
        raise GmailReaderError("Only Active clients can access Gmail")
    if client.mail_provider != "gmail_oauth":
        raise GmailReaderError("This client is not connected with Gmail OAuth")

    service = _build_gmail_service(db, client)
    try:
        raw = (
            service.users()
            .messages()
            .get(userId="me", id=gmail_message_id, format="full")
            .execute()
        )
    except HttpError as exc:
        if exc.resp.status == 404:
            raise GmailReaderError(
                "This message is no longer available in the connected Gmail account"
            ) from exc
        raise

    return _parse_message(raw)
