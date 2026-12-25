"""Regression tests for fixes made on 2026-11-12."""

import base64
from email import message_from_bytes
from types import SimpleNamespace

from sqlalchemy import select

from app.api.v1 import oauth
from app.core.config import settings
from app.models.client import AccessRequest
from app.models.profile import ClassificationProfile
from app.models.system import Setting
from app.services import settings_service as ss
from app.worker import forwarder
from app.worker.analysis import analyze_email
from app.worker.mail_reader import _extract_body
from tests.conftest import login
from tests.test_workflow_coverage import build_world, headers_for


# ---------- Gmail can be connected before approval ----------

def _google_configured(monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "test-client-secret")


def test_pending_client_can_start_gmail_connection(client, db, monkeypatch):
    _google_configured(monkeypatch)
    world = build_world(db)
    world["client_a"].status = "Pending"
    db.commit()

    response = client.get(
        "/api/v1/oauth/google/start",
        headers=headers_for(client, world["head_a"].email),
    )
    assert response.status_code == 200, response.text
    assert "authorization_url" in response.json()


def test_suspended_client_cannot_start_gmail_connection(client, db, monkeypatch):
    _google_configured(monkeypatch)
    world = build_world(db)
    world["client_a"].status = "Suspended"
    db.commit()

    response = client.get(
        "/api/v1/oauth/google/start",
        headers=headers_for(client, world["head_a"].email),
    )
    assert response.status_code == 403


def test_oauth_returns_each_client_to_the_right_page(db):
    world = build_world(db)
    acme = world["client_a"]

    assert "/client/settings?gmail=connected" in oauth._frontend_result(
        "connected", acme, db
    ).headers["location"]

    acme.status = "Pending"
    db.commit()
    assert "/client/setup?gmail=connected" in oauth._frontend_result(
        "connected", acme, db
    ).headers["location"]

    db.add(AccessRequest(client_id=acme.id, status="Pending"))
    db.commit()
    assert "/status?gmail=error" in oauth._frontend_result(
        "error", acme, db
    ).headers["location"]


# ---------- Reanalysis keeps routing ----------

def _turn_off_ollama(db):
    db.add(Setting(key="llm_provider", value=""))
    db.commit()


def test_reanalysis_keeps_department_of_forwarded_mail(db):
    world = build_world(db)
    _turn_off_ollama(db)
    world["hr"].routing_keywords = ["leave request"]
    mail = world["sales_mail"]  # already forwarded to Sales
    mail.ai_dept_label = "Sales"
    db.commit()

    analyze_email(
        db,
        world["client_a"],
        mail,
        "This is a leave request. Thanks, great work!",
        profile_override=world["profile"],
        keep_routing=True,
    )
    db.commit()

    assert mail.department_id == world["sales"].id
    assert mail.ai_dept_label == "Sales"
    assert mail.routing_status == "Sent"
    assert mail.analysis_status == "Done"
    assert mail.sentiment == "Positive"  # sentiment is refreshed
    assert mail.llm_model is None  # Ollama was not used


def test_normal_analysis_still_routes_by_rule(db):
    world = build_world(db)
    _turn_off_ollama(db)
    world["hr"].routing_keywords = ["leave request"]
    mail = world["general_mail"]
    db.commit()

    analyze_email(
        db,
        world["client_a"],
        mail,
        "<p>This is a <b>leave request</b> for next week.</p>",
    )
    db.commit()

    assert mail.department_id == world["hr"].id
    assert mail.dept_source == "routing_rule"


# ---------- Admin settings are validated ----------

def test_invalid_setting_is_rejected_and_nothing_is_saved(client, db, admin_user):
    token = login(client, "admin@test.com", "Admin1234").json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    response = client.put(
        "/api/v1/admin/settings",
        headers=headers,
        json={"llm_timeout_seconds": "30", "max_body_chars": "abc"},
    )
    assert response.status_code == 422
    assert db.get(Setting, "llm_timeout_seconds") is None

    response = client.put(
        "/api/v1/admin/settings",
        headers=headers,
        json={"llm_timeout_seconds": "30", "dept_confidence_limit": "0.75", "llm_model": ""},
    )
    assert response.status_code == 200, response.text
    assert response.json()["llm_timeout_seconds"] == "30"
    assert response.json()["dept_confidence_limit"] == "0.75"


def test_setting_ranges():
    assert ss.validate_setting("poll_interval_seconds", "15") == "15"
    assert ss.validate_setting("poll_interval_seconds", 15.0) == "15"
    assert ss.validate_setting("analysis_min_confidence", "0.60") == "0.60"
    for key, value in (
        ("dept_confidence_limit", "1.5"),
        ("poll_interval_seconds", "0"),
        ("max_importance_levels", "7"),
        ("llm_timeout_seconds", "2.5"),
        ("max_body_chars", "nan"),
        ("unknown_key", "1"),
    ):
        try:
            ss.validate_setting(key, value)
        except ValueError:
            continue
        raise AssertionError(f"{key}={value} should be rejected")


# ---------- HTML-only mail ----------

def test_html_only_body_is_marked_as_html():
    html_body = "<p>Hello <b>team</b></p>"
    data = base64.urlsafe_b64encode(html_body.encode()).decode()
    text, has_attachments, is_html = _extract_body(
        {"mimeType": "text/html", "body": {"data": data}}
    )
    assert text == html_body
    assert has_attachments is False
    assert is_html is True


def test_html_only_mail_is_forwarded_with_text_and_html(db, monkeypatch):
    world = build_world(db)
    mail = world["hr_mail"]
    sent = []

    class Execute:
        def __init__(self, result):
            self.result = result

        def execute(self):
            return self.result

    class Messages:
        def send(self, userId, body):
            sent.append(body)
            return Execute({"id": "forward-html"})

    gmail = SimpleNamespace(users=lambda: SimpleNamespace(messages=lambda: Messages()))
    monkeypatch.setattr(forwarder, "_build_gmail_service", lambda db, client: gmail)
    monkeypatch.setattr(forwarder, "_find_sent_forward", lambda service, message_id: None)
    monkeypatch.setattr(forwarder, "_load_attachments", lambda *args: [])
    message = SimpleNamespace(
        gmail_message_id=mail.gmail_message_id,
        body_text="<p>Hello <b>team</b></p>",
        body_is_html=True,
    )

    assert forwarder.forward_email(db, world["client_a"], mail, message) is True
    raw = base64.urlsafe_b64decode(sent[0]["raw"])
    parsed = message_from_bytes(raw)
    # Only the text parts: the HopMail logo travels as an inline image/png part.
    parts = {
        part.get_content_type(): part.get_payload(decode=True).decode()
        for part in parsed.walk()
        if not part.is_multipart() and part.get_content_maintype() == "text"
    }
    assert "Hello team" in parts["text/plain"]
    assert "<b>team</b>" not in parts["text/plain"]
    assert "<b>team</b>" in parts["text/html"]
    assert "Forwarded by HopMail" in parts["text/plain"]
    assert "cid:hopmail-logo" in parts["text/html"]
    assert any(part.get_content_type() == "image/png" for part in parsed.walk())


def test_forward_sent_before_rename_is_not_sent_again(db, monkeypatch):
    world = build_world(db)
    mail = world["hr_mail"]
    looked_up = []

    def find(service, message_id):
        looked_up.append(message_id)
        return "old-forward" if message_id.startswith("<routemail-") else None

    def never_send(*args, **kwargs):
        raise AssertionError("must not send a second copy")

    gmail = SimpleNamespace(users=never_send)
    monkeypatch.setattr(forwarder, "_build_gmail_service", lambda db, client: gmail)
    monkeypatch.setattr(forwarder, "_find_sent_forward", find)
    message = SimpleNamespace(gmail_message_id=mail.gmail_message_id, body_text="Hi", body_is_html=False)

    assert forwarder.forward_email(db, world["client_a"], mail, message) is False
    assert mail.routing_status == "Sent"
    assert mail.forwarded_message_id == "old-forward"
    assert looked_up[0].startswith("<hopmail-") and looked_up[1].startswith("<routemail-")


# ---------- Smaller fixes ----------

def test_verify_otp_for_unknown_email_is_an_error(client):
    response = client.post(
        "/api/v1/auth/verify-otp",
        json={"email": "nobody@example.com", "code": "123456"},
    )
    assert response.status_code == 400


def test_removing_an_admin_ends_their_sessions(client, db, admin_user):
    from app.core.security import hash_password
    from app.models.user import RefreshToken, User

    other = User(
        name="Second Admin",
        email="second@test.com",
        password_hash=hash_password("Admin1234"),
        role="Admin",
        is_verified=True,
    )
    db.add(other)
    db.commit()
    login(client, "second@test.com", "Admin1234")

    token = login(client, "admin@test.com", "Admin1234").json()["access_token"]
    response = client.delete(
        f"/api/v1/admin/users/{other.id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 204
    open_sessions = db.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == other.id,
            RefreshToken.revoked_at.is_(None),
        )
    ).all()
    assert open_sessions == []


# ---------- Client access changes respect the approval rules ----------

def _admin_headers(client):
    token = login(client, "admin@test.com", "Admin1234").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_pending_client_cannot_be_changed_outside_access_requests(client, db, admin_user):
    world = build_world(db)
    world["client_a"].status = "Pending"
    db.commit()

    response = client.patch(
        f"/api/v1/admin/clients/{world['client_a'].id}/access",
        json={"status": "Active"},
        headers=_admin_headers(client),
    )
    assert response.status_code == 409
    db.refresh(world["client_a"])
    assert world["client_a"].status == "Pending"


def test_client_without_mailbox_cannot_be_activated(client, db, admin_user):
    world = build_world(db)
    world["client_a"].status = "Suspended"
    world["client_a"].mail_token_enc = None
    db.commit()

    response = client.patch(
        f"/api/v1/admin/clients/{world['client_a'].id}/access",
        json={"status": "Active"},
        headers=_admin_headers(client),
    )
    assert response.status_code == 409
    db.refresh(world["client_a"])
    assert world["client_a"].status == "Suspended"


def test_suspend_and_reactivate_still_work(client, db, admin_user):
    world = build_world(db)
    headers = _admin_headers(client)
    url = f"/api/v1/admin/clients/{world['client_a'].id}/access"

    assert client.patch(url, json={"status": "Suspended"}, headers=headers).status_code == 200
    assert client.patch(url, json={"status": "Active"}, headers=headers).status_code == 200
    db.refresh(world["client_a"])
    assert world["client_a"].status == "Active"


# ---------- Polling errors keep HopMail's own message ----------

def test_reader_error_message_is_kept_for_the_client(db, monkeypatch):
    from app.models.client import Client
    from app.worker.ai import poller
    from app.worker.mail_reader import GmailReaderError

    world = build_world(db)
    message = "The connected Google account does not match the client's main mailbox"

    def failing_fetch(db, client):
        raise GmailReaderError(message)

    monkeypatch.setattr(poller, "fetch_new_messages", failing_fetch)
    result = poller.poll_active_gmail_clients(db)

    assert result["clients_failed"] >= 1
    client = db.get(Client, world["client_a"].id)
    assert client.last_error == message


def test_unexpected_errors_still_hide_their_details():
    from app.worker.ai.poller import _safe_error_details

    text, status, reason = _safe_error_details(ValueError("token=secret-value"))
    assert text == "Gmail polling failed (ValueError)"
    assert "secret" not in text


# ---------- Importance matching ignores common words ----------

def _default_levels():
    from app.core.constants import DEFAULT_LEVELS

    return [
        SimpleNamespace(
            id=index,
            name=level["name"],
            description=level["description"],
            is_default=level.get("is_default", False),
        )
        for index, level in enumerate(DEFAULT_LEVELS, start=1)
    ]


def test_negation_does_not_match_the_not_so_useful_level():
    from app.worker.analysis import _classify_importance

    text = "Subject: Invoice #4821 is overdue\nWe are not happy with the delay. Please pay today."
    level, confidence, reason = _classify_importance(text, _default_levels())
    assert level.name == "Important"
    assert "not" not in reason.split(": ", 1)[1].split(", ")


def test_mail_with_only_common_words_uses_the_default_level():
    from app.worker.analysis import _classify_importance

    level, confidence, reason = _classify_importance("Hello, this is not for you.", _default_levels())
    assert level.name == "Not So Useful"
    assert confidence == 0.0


# --- Automatic forwarding retry (retry_forward_times was never used) ---

def _patch_retry_gmail(monkeypatch, fetch=None):
    from app.worker import forward_retry

    sent = []

    class Execute:
        def __init__(self, result):
            self.result = result

        def execute(self):
            return self.result

    class Messages:
        def send(self, userId, body):
            sent.append(body)
            return Execute({"id": "retried-forward-id"})

    class Users:
        def messages(self):
            return Messages()

    class Gmail:
        def users(self):
            return Users()

    monkeypatch.setattr(
        forward_retry,
        "fetch_message_by_id",
        fetch or (lambda db, client, gmail_id: SimpleNamespace(gmail_message_id=gmail_id, body_text="original")),
    )
    monkeypatch.setattr(forwarder, "_build_gmail_service", lambda db, client: Gmail())
    monkeypatch.setattr(forwarder, "_find_sent_forward", lambda service, message_id: None)
    monkeypatch.setattr(forwarder, "_load_attachments", lambda *args: [])
    return sent


def test_worker_retries_a_failed_forward_automatically(db, monkeypatch):
    from app.worker.forward_retry import retry_failed_forwards

    world = build_world(db)
    mail = world["hr_mail"]
    sent = _patch_retry_gmail(monkeypatch)

    result = retry_failed_forwards(db)

    db.refresh(mail)
    assert result["sent"] == 1
    assert len(sent) == 1
    assert mail.routing_status == "Sent"
    assert mail.forwarded_message_id == "retried-forward-id"
    assert mail.forward_attempts == 1

    # A second cycle finds nothing left to retry.
    assert retry_failed_forwards(db)["checked"] == 0
    assert len(sent) == 1


def test_worker_stops_after_retry_forward_times_attempts(db, monkeypatch):
    from app.worker.forward_retry import retry_failed_forwards

    world = build_world(db)
    mail = world["hr_mail"]
    ss.set_setting(db, "retry_forward_times", "2")

    def gmail_down(*args, **kwargs):
        raise RuntimeError("temporary Gmail outage")

    _patch_retry_gmail(monkeypatch, fetch=gmail_down)

    assert retry_failed_forwards(db)["failed"] == 1
    assert retry_failed_forwards(db)["failed"] == 1
    assert retry_failed_forwards(db)["checked"] == 0

    db.refresh(mail)
    assert mail.forward_attempts == 2
    assert mail.routing_status == "Failed"
    assert mail.error_text == "Forwarding retry 2 of 2 failed (RuntimeError)"


def test_retry_forward_times_zero_turns_automatic_retry_off(db, monkeypatch):
    from app.worker.forward_retry import retry_failed_forwards

    world = build_world(db)
    ss.set_setting(db, "retry_forward_times", "0")
    sent = _patch_retry_gmail(monkeypatch)

    assert retry_failed_forwards(db)["checked"] == 0
    assert sent == []
    db.refresh(world["hr_mail"])
    assert world["hr_mail"].routing_status == "Failed"


# --- Confirming a department clears the review flag ---

def test_confirming_a_department_removes_the_mail_from_the_review_queue(client, db):
    world = build_world(db)
    mail = world["hr_mail"]
    mail.needs_review = True
    db.commit()
    headers = headers_for(client, world["head_a"].email)

    response = client.post(f"/api/v1/mails/{mail.id}/confirm-department", headers=headers)

    assert response.status_code == 200, response.text
    assert response.json()["needs_review"] is False
    db.refresh(mail)
    assert mail.needs_review is False
    assert mail.overridden_by == world["head_a"].id

    queue = client.get("/api/v1/mails?needs_review=true", headers=headers)
    assert mail.id not in [item["id"] for item in queue.json()["items"]]


# --- Analytics use the company's local days; reports never contain live formulas ---

def _logged_mail(world, gmail_id, subject, received_at):
    from app.models.mail import EmailLog

    return EmailLog(
        client_id=world["client_a"].id,
        message_id=f"<{gmail_id}@example.com>",
        gmail_message_id=gmail_id,
        subject=subject,
        sender="customer@example.com",
        received_at=received_at,
        routing_status="General",
        analysis_status="Done",
        sentiment="Neutral",
    )


def test_analytics_date_range_uses_the_company_time_zone(db):
    from datetime import date, datetime

    from app.core.scope import Scope
    from app.services import analytics_service as an

    world = build_world(db)
    assert world["client_a"].timezone == "Asia/Kolkata"
    # 10 Nov 01:00 IST is 9 Nov 19:30 UTC; 11 Nov 01:30 IST is 10 Nov 20:00 UTC.
    db.add(_logged_mail(world, "ist-early", "early on the 10th", datetime(2026, 11, 9, 19, 30)))
    db.add(_logged_mail(world, "ist-next", "early on the 11th", datetime(2026, 11, 10, 20, 0)))
    db.commit()

    scope = Scope(role="ClientHead", client_id=world["client_a"].id)
    data = an.build_analytics(db, scope, date(2026, 11, 10), date(2026, 11, 10))

    assert data["kpis"]["received"] == 1
    assert data["volume"]["by_day"] == [{"date": "2026-11-10", "count": 1}]


def test_mails_page_date_filter_uses_the_company_time_zone(db):
    from datetime import date, datetime

    from app.core.scope import Scope
    from app.schemas.mail import MailFilter
    from app.services import mail_service as ms

    world = build_world(db)
    # Same two mails as the analytics test: one early on 10 Nov IST, one early on 11 Nov IST.
    db.add(_logged_mail(world, "mails-early", "early on the 10th", datetime(2026, 11, 9, 19, 30)))
    db.add(_logged_mail(world, "mails-next", "early on the 11th", datetime(2026, 11, 10, 20, 0)))
    db.commit()

    scope = Scope(role="ClientHead", client_id=world["client_a"].id)
    f = MailFilter(date_from=date(2026, 11, 10), date_to=date(2026, 11, 10), q="early on")
    data = ms.list_mails(db, world["head_a"], scope, f)

    assert data["total"] == 1
    assert [item["subject"] for item in data["items"]] == ["early on the 10th"]


def test_reports_keep_formula_like_subjects_as_plain_text(db):
    import io
    from datetime import date, datetime

    import openpyxl

    from app.core.scope import Scope
    from app.services import analytics_service as an
    from app.services import report_service as rs

    world = build_world(db)
    subject = '=HYPERLINK("http://evil.example","click")'
    db.add(_logged_mail(world, "formula", subject, datetime(2026, 11, 10, 10, 0)))
    db.commit()
    scope = Scope(role="ClientHead", client_id=world["client_a"].id)
    df = an.load_frame(db, scope, date(2026, 11, 10), date(2026, 11, 10))

    csv_text = rs.to_csv(df).decode("utf-8-sig")
    assert ",\"'=HYPERLINK(" in csv_text

    sheet = openpyxl.load_workbook(io.BytesIO(rs.to_xlsx(df)))["Mails"]
    cell = sheet["C2"]
    assert cell.data_type == "s"
    assert cell.value == "'" + subject


# --- Every Admin setting is read: max_importance_levels is enforced, dept_model is gone ---

def _profile_body(level_names):
    return {
        "positive_desc": "Thanks, compliments and happy customers.",
        "negative_desc": "Complaints, delays and unhappy customers.",
        "neutral_desc": "Ordinary questions and information requests.",
        "levels": [
            {"name": name, "description": f"{name} level description for testing purposes."}
            for name in level_names
        ],
    }


def test_profile_cannot_have_more_levels_than_the_admin_allows(client, db):
    world = build_world(db)
    ss.set_setting(db, "max_importance_levels", "3")
    headers = headers_for(client, world["head_a"].email)

    limits = client.get("/api/v1/profile/limits", headers=headers)
    assert limits.json() == {"max_importance_levels": 3}

    too_many = client.put("/api/v1/profile", json=_profile_body(["Urgent", "High", "Normal", "Low"]), headers=headers)
    assert too_many.status_code == 422
    assert "At most 3 importance levels" in too_many.json()["detail"]

    allowed = client.put("/api/v1/profile", json=_profile_body(["Urgent", "Normal", "Low"]), headers=headers)
    assert allowed.status_code == 200, allowed.text
    assert len(allowed.json()["levels"]) == 3


def test_removed_dept_model_setting_is_hidden_and_refused(client, db, admin_user):
    db.add(Setting(key="dept_model", value="hf"))   # left over in an older database
    db.commit()
    headers = _admin_headers(client)

    settings_now = client.get("/api/v1/admin/settings", headers=headers).json()
    assert "dept_model" not in settings_now

    # The Settings page sends back everything it received: that must still save.
    saved = client.put("/api/v1/admin/settings", json=settings_now, headers=headers)
    assert saved.status_code == 200, saved.text

    refused = client.put("/api/v1/admin/settings", json={"dept_model": "hf"}, headers=headers)
    assert refused.status_code == 422


# --- A password reset or change cancels every other reset link ---

def test_older_reset_links_stop_working_after_a_reset(client, db):
    from app.services import auth_service
    from tests.conftest import signup_and_login

    signup_and_login(client)
    user = auth_service.get_user_by_email(db, "head@acme.com")
    older = auth_service.create_reset_token(db, user)
    newer = auth_service.create_reset_token(db, user)

    used = client.post("/api/v1/auth/reset-password", json={"token": newer, "new_password": "Fresh1234"})
    reused = client.post("/api/v1/auth/reset-password", json={"token": older, "new_password": "Other1234"})

    assert used.status_code == 200
    assert reused.status_code == 400
    assert login(client, "head@acme.com", "Fresh1234").status_code == 200


def test_changing_the_password_cancels_reset_links(client, db):
    from app.services import auth_service
    from tests.conftest import signup_and_login

    session = signup_and_login(client)
    user = auth_service.get_user_by_email(db, "head@acme.com")
    pending = auth_service.create_reset_token(db, user)

    changed = client.post(
        "/api/v1/auth/change-password",
        json={"old_password": "Test1234", "new_password": "Fresh1234"},
        headers={"Authorization": f"Bearer {session['access_token']}"},
    )
    reused = client.post("/api/v1/auth/reset-password", json={"token": pending, "new_password": "Other1234"})

    assert changed.status_code == 200
    assert reused.status_code == 400


# --- Only Gmail can connect a mailbox (the worker never polled IMAP companies) ---

def test_imap_mail_access_is_refused_and_keeps_the_gmail_connection(client, db):
    world = build_world(db)
    headers = headers_for(client, world["head_a"].email)

    response = client.put(
        "/api/v1/clients/me/mail-access",
        json={"provider": "imap", "imap_host": "imap.gmail.com", "app_password": "abcd efgh"},
        headers=headers,
    )

    assert response.status_code == 422
    db.refresh(world["client_a"])
    assert world["client_a"].mail_provider == "gmail_oauth"
    assert world["client_a"].mail_token_enc == "test-encrypted-token"


def test_setup_refuses_imap_as_the_mail_provider(client, db):
    from app.schemas.client import SetupIn

    body = {
        "general_mail": "general@acme.com",
        "departments": [{"name": "Sales", "dept_mail": "sales@acme.com"}],
        "agree": True,
    }
    assert SetupIn(**body).mail_provider == "gmail_oauth"

    world = build_world(db)
    world["client_a"].status = "Pending"
    db.commit()
    response = client.post(
        "/api/v1/clients/setup",
        json={**body, "mail_provider": "imap"},
        headers=headers_for(client, world["head_a"].email),
    )

    assert response.status_code == 422
    db.refresh(world["client_a"])
    assert world["client_a"].mail_provider == "gmail_oauth"


# --- A company that isn't Active can't send team invitations ---

def test_suspended_company_cannot_invite_department_heads(client, db, monkeypatch):
    from app.models.client import Department
    from app.services import mailer

    sent = []
    monkeypatch.setattr(mailer, "send_invite", lambda *args: sent.append(args) or True)
    world = build_world(db)
    headers = headers_for(client, world["head_a"].email)
    department = Department(client_id=world["client_a"].id, name="Finance", dept_mail="finance@acme.com")
    db.add(department)
    world["client_a"].status = "Suspended"
    db.commit()

    invite = client.post(
        "/api/v1/team/dept-heads",
        json={"email": "vik@acme.com", "department_id": department.id},
        headers=headers,
    )

    assert invite.status_code == 403
    assert sent == []
    assert client.get("/api/v1/team/dept-heads", headers=headers).status_code == 403


# --- Reanalysis: local days, its own worker job, and no job stuck "Running" ---

def test_reanalysis_dates_are_the_company_local_days(client, db):
    from datetime import datetime

    from app.models.mail import AnalysisJob
    from app.worker.reanalyzer import _job_emails

    world = build_world(db)
    world["client_a"].mail_provider = "gmail_oauth"
    db.add(_logged_mail(world, "ist-early-10th", "10 Nov 01:00 IST", datetime(2026, 11, 9, 19, 30)))
    db.add(_logged_mail(world, "ist-early-11th", "11 Nov 01:30 IST", datetime(2026, 11, 10, 20, 0)))
    db.commit()
    headers = headers_for(client, world["head_a"].email)

    response = client.post(
        "/api/v1/profile/reanalyze",
        json={"date_from": "2026-11-10", "date_to": "2026-11-10"},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    job = db.get(AnalysisJob, response.json()["job_id"])
    assert [mail.gmail_message_id for mail in _job_emails(db, job)] == ["ist-early-10th"]


def test_interrupted_reanalysis_jobs_are_queued_again(db):
    from app.models.mail import AnalysisJob
    from app.worker.reanalyzer import requeue_interrupted_jobs

    world = build_world(db)
    profile = db.scalar(select(ClassificationProfile).where(ClassificationProfile.client_id == world["client_a"].id))
    job = AnalysisJob(
        client_id=world["client_a"].id, profile_id=profile.id, status="Running",
        total=10, done=4, failed=1, created_by=world["head_a"].id,
    )
    db.add(job)
    db.commit()

    assert requeue_interrupted_jobs(db) == 1
    db.refresh(job)
    assert (job.status, job.done, job.failed) == ("Queued", 0, 0)


def test_polling_never_waits_for_reanalysis(monkeypatch):
    from app.worker import main

    calls = []

    class FakeSession:
        def rollback(self): pass
        def close(self): pass

    monkeypatch.setattr(main, "SessionLocal", FakeSession)
    monkeypatch.setattr(main, "poll_active_gmail_clients", lambda db: calls.append("poll") or {})
    monkeypatch.setattr(main, "process_one_reanalysis_job", lambda db: calls.append("reanalysis") or False)

    main.run_poll_cycle()
    assert calls == ["poll"]

    main.run_reanalysis_cycle()
    assert calls == ["poll", "reanalysis"]


# --- "In-app notifications: off" really hides the bell ---

def test_turning_off_in_app_notifications_empties_the_bell(client, db):
    from app.models.notify import Notification
    from app.services import notification_service as ns

    world = build_world(db)
    headers = headers_for(client, world["head_a"].email)
    client.put("/api/v1/notifications/preferences", json={"inapp_enabled": False}, headers=headers)

    ns.notify(db, [world["head_a"].id], "NegativeMail", "Negative mail: late invoice", link="/client/mails?open=1")
    bell = client.get("/api/v1/notifications", headers=headers).json()

    assert bell == {"items": [], "unread": 0, "inapp_enabled": False}
    # The row still exists: the daily digest needs it.
    assert db.scalar(select(Notification.id).where(Notification.user_id == world["head_a"].id)) is not None

    client.put("/api/v1/notifications/preferences", json={"inapp_enabled": True}, headers=headers)
    assert client.get("/api/v1/notifications", headers=headers).json()["unread"] == 1


# --- Outside dev, a missing SMTP setup never logs secrets or pretends to send ---

def test_mailer_never_logs_links_outside_dev(monkeypatch, caplog):
    import logging

    from app.services import mailer

    monkeypatch.setattr(settings, "SMTP_USER", "")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "")

    monkeypatch.setattr(settings, "ENV", "production")
    with caplog.at_level(logging.INFO, logger="mailer"):
        sent = mailer.send_reset("asha@acme.com", "https://app.example/reset-password?token=SECRET-TOKEN")
    assert sent is False
    assert "SECRET-TOKEN" not in caplog.text

    monkeypatch.setattr(settings, "ENV", "dev")
    with caplog.at_level(logging.INFO, logger="mailer"):
        assert mailer.send_reset("asha@acme.com", "https://localhost/reset-password?token=DEV-TOKEN") is True
    assert "DEV-TOKEN" in caplog.text   # dev mode: the link is in the log on purpose
