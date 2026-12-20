import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings
from app.services import brand


log = logging.getLogger("mailer")


def send_mail(to: str, subject: str, text: str, html: str | None = None) -> bool:
    smtp_user = settings.SMTP_USER.strip()
    smtp_password = settings.SMTP_PASSWORD.strip()

    if not smtp_user and not smtp_password:
        # Local development only: log the message instead of sending it.
        if settings.ENV == "dev":
            log.info("[DEV MAIL] to=%s | subject=%s\n%s", to, subject, text)
            return True
        # Anywhere else this would write sign-up codes and reset links into the
        # logs and pretend they were delivered.
        log.error("SMTP is not configured; mail to %s was not sent", to)
        return False

    # Do not pretend a partially configured SMTP account sent the message.
    if not smtp_user or not smtp_password:
        log.error("SMTP credentials are incomplete; mail was not sent")
        return False

    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)

    # Every HopMail email gets a branded HTML version with the HopMail logo;
    # the plain text stays as the fallback for clients that do not show HTML.
    msg.add_alternative(html or brand.email_html(text), subtype="html")
    brand.attach_logo(msg)

    try:
        with smtplib.SMTP(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=20,
        ) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)
        return True
    except Exception as exc:
        # Log the exception type without exposing server details or credentials.
        log.error("Mail to %s failed (%s)", to, type(exc).__name__)
        return False


def verify_smtp_connection() -> bool:
    """Check SMTP connectivity and authentication without sending an email."""
    smtp_user = settings.SMTP_USER.strip()
    smtp_password = settings.SMTP_PASSWORD.strip()

    if not smtp_user or not smtp_password:
        return False

    try:
        with smtplib.SMTP(
            settings.SMTP_HOST,
            settings.SMTP_PORT,
            timeout=20,
        ) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(smtp_user, smtp_password)
        return True
    except Exception as exc:
        # Do not log credentials or raw SMTP server responses.
        log.error("SMTP connection check failed (%s)", type(exc).__name__)
        return False


def send_otp(to: str, code: str) -> bool:
    return send_mail(
        to,
        "Your HopMail verification code",
        f"Your verification code is {code}.\nIt is valid for 10 minutes.",
    )


def send_reset(to: str, link: str) -> bool:
    return send_mail(
        to,
        "Reset your HopMail password",
        f"Open this link to choose a new password (valid 30 minutes):\n{link}",
    )


def send_invite(to: str, company: str, department: str, link: str) -> bool:
    return send_mail(
        to,
        f"You are invited to HopMail ({company})",
        f"You were invited as head of the {department} department of {company}.\n"
        f"Create your password here (valid 7 days):\n{link}",
    )


def send_decision(to: str, company: str, approved: bool, note: str | None) -> bool:
    if approved:
        return send_mail(
            to,
            "Your HopMail account is approved",
            f"Good news. {company} is now Active. Sign in: "
            f"{settings.FRONTEND_URL}/signin",
        )

    return send_mail(
        to,
        "Your HopMail request was not approved",
        f"Your request for {company} was denied.\nReason: {note or 'Not given'}",
    )


def send_alert(to: str, subject: str, text: str) -> bool:
    return send_mail(to, subject, text)