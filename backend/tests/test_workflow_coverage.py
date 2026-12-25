from datetime import timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.core.security import hash_password
from app.db.types import utcnow
from app.models.client import AccessRequest, Client, Department
from app.models.mail import EmailLog, MailFeedback
from app.models.notify import Notification, NotificationPrefs
from app.models.profile import ClassificationProfile, ImportanceLevel
from app.models.system import ReportExport
from app.models.user import User
from app.services import notification_service
from app.worker import email_alerts, forwarder
from tests.conftest import login


def _user(db, *, name, email, role, client_id=None, department_id=None):
    user = User(
        name=name,
        email=email,
        password_hash=hash_password("Test1234"),
        role=role,
        client_id=client_id,
        department_id=department_id,
        is_verified=True,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def build_world(db):
    client_a = Client(
        company_name="Acme",
        main_mail="head@acme.com",
        general_mail="general@acme.com",
        status="Active",
        mail_provider="gmail_oauth",
        mail_token_enc="test-encrypted-token",
    )
    client_b = Client(
        company_name="Other Co",
        main_mail="head@other.com",
        general_mail="general@other.com",
        status="Active",
    )
    db.add_all([client_a, client_b])
    db.flush()

    head_a = _user(
        db,
        name="Acme Head",
        email="head@acme.com",
        role="ClientHead",
        client_id=client_a.id,
    )
    head_b = _user(
        db,
        name="Other Head",
        email="head@other.com",
        role="ClientHead",
        client_id=client_b.id,
    )
    client_a.head_user_id = head_a.id
    client_b.head_user_id = head_b.id

    sales = Department(
        client_id=client_a.id,
        name="Sales",
        dept_mail="sales@acme.com",
        is_active=True,
    )
    hr = Department(
        client_id=client_a.id,
        name="HR",
        dept_mail="hr@acme.com",
        is_active=True,
    )
    other_sales = Department(
        client_id=client_b.id,
        name="Sales",
        dept_mail="sales@other.com",
        is_active=True,
    )
    db.add_all([sales, hr, other_sales])
    db.flush()

    sales_head = _user(
        db,
        name="Sales Head",
        email="sales.head@acme.com",
        role="DeptHead",
        client_id=client_a.id,
        department_id=sales.id,
    )
    sales.head_user_id = sales_head.id

    profile = ClassificationProfile(
        client_id=client_a.id,
        version=1,
        positive_desc="Positive messages show clear appreciation and satisfaction.",
        negative_desc="Negative messages show a complaint, concern, or dissatisfaction.",
        neutral_desc="Neutral messages share information without strong positive or negative wording.",
        is_active=True,
        created_by=head_a.id,
    )
    db.add(profile)
    db.flush()
    important = ImportanceLevel(
        profile_id=profile.id,
        name="Important",
        description="Needs prompt business action and a timely response.",
        rank_order=1,
        color="#EF4444",
        notify=True,
    )
    db.add(important)
    db.flush()

    now = utcnow()
    sales_mail = EmailLog(
        client_id=client_a.id,
        department_id=sales.id,
        message_id="<sales-1@acme.com>",
        gmail_message_id="gmail-sales-1",
        gmail_thread_id="thread-sales-1",
        subject="Urgent sales inquiry",
        sender="buyer@example.com",
        sender_name="Buyer",
        received_at=now - timedelta(hours=1),
        routing_status="Sent",
        analysis_status="Done",
        sentiment="Negative",
        sentiment_confidence=0.9,
        importance_level_id=important.id,
        importance_confidence=0.9,
    )
    hr_mail = EmailLog(
        client_id=client_a.id,
        department_id=hr.id,
        message_id="<hr-1@acme.com>",
        gmail_message_id="gmail-hr-1",
        gmail_thread_id="thread-hr-1",
        subject="HR information",
        sender="staff@example.com",
        received_at=now - timedelta(minutes=45),
        routing_status="Failed",
        analysis_status="Done",
        sentiment="Neutral",
    )
    general_mail = EmailLog(
        client_id=client_a.id,
        department_id=None,
        message_id="<general-1@acme.com>",
        gmail_message_id="gmail-general-1",
        gmail_thread_id="thread-general-1",
        subject="General feedback",
        sender="visitor@example.com",
        received_at=now - timedelta(minutes=20),
        routing_status="General",
        analysis_status="Done",
        sentiment="Positive",
    )
    other_mail = EmailLog(
        client_id=client_b.id,
        department_id=other_sales.id,
        message_id="<other-1@other.com>",
        gmail_message_id="gmail-other-1",
        gmail_thread_id="thread-other-1",
        subject="Other company message",
        sender="outside@example.com",
        received_at=now - timedelta(minutes=10),
        routing_status="Sent",
        analysis_status="Done",
        sentiment="Negative",
    )
    db.add_all([sales_mail, hr_mail, general_mail, other_mail])
    db.commit()
    return {
        "client_a": client_a,
        "client_b": client_b,
        "head_a": head_a,
        "head_b": head_b,
        "sales_head": sales_head,
        "sales": sales,
        "hr": hr,
        "other_sales": other_sales,
        "profile": profile,
        "important": important,
        "sales_mail": sales_mail,
        "hr_mail": hr_mail,
        "general_mail": general_mail,
        "other_mail": other_mail,
    }


def headers_for(api_client, email, password="Test1234"):
    response = login(api_client, email, password)
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_login_requires_valid_user_and_protected_access(client, db):
    world = build_world(db)
    assert login(client, world["head_a"].email, "Wrong1234").status_code == 401
    assert client.get("/api/v1/clients/me").status_code == 401

    headers = headers_for(client, world["head_a"].email)
    assert client.get("/api/v1/clients/me", headers=headers).status_code == 200


def test_access_decision_is_admin_only_and_queues_email(client, db, admin_user):
    world = build_world(db)
    request = AccessRequest(client_id=world["client_a"].id, status="Pending")
    db.add(request)
    db.commit()

    head_headers = headers_for(client, world["head_a"].email)
    forbidden = client.post(
        f"/api/v1/admin/requests/{request.id}/approve",
        json={"note": "approved"},
        headers=head_headers,
    )
    assert forbidden.status_code == 403

    admin_headers = headers_for(client, admin_user.email, "Admin1234")
    response = client.post(
        f"/api/v1/admin/requests/{request.id}/approve",
        json={"note": "approved"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "Active"
    notification = db.scalar(
        select(Notification).where(
            Notification.user_id == world["head_a"].id,
            Notification.type == "AccessDecision",
        )
    )
    assert notification is not None
    assert notification.email_delivery_status == "Pending"


def test_department_correction_records_feedback_and_routes(client, db, monkeypatch):
    world = build_world(db)
    mail = world["general_mail"]
    mail.ai_dept_label = "General"
    mail.dept_confidence = 0.88
    db.commit()

    monkeypatch.setattr(
        "app.services.mail_service.fetch_message_by_id",
        lambda db, client_record, gmail_id: SimpleNamespace(body_text="original"),
    )

    def forward(db, client_record, email_log, message):
        email_log.forwarded_message_id = "forwarded-gmail-id"
        email_log.routing_status = "Sent"
        email_log.error_text = None
        return True

    monkeypatch.setattr("app.services.mail_service.forward_email", forward)
    headers = headers_for(client, world["head_a"].email)
    response = client.patch(
        f"/api/v1/mails/{mail.id}/feedback",
        json={"department_id": world["sales"].id},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["department"]["name"] == "Sales"
    assert response.json()["routing_status"] == "Sent"
    assert response.json()["forwarded"] is True
    from app.services.profile_service import department_accuracy

    accuracy = department_accuracy(db, world["client_a"].id)
    assert accuracy["reviewed_sample_count"] == 1
    assert accuracy["corrections"] == 1
    assert accuracy["reviewed_sample_accuracy"] == 0.0


def test_human_department_confirmation_is_saved_for_calibration(client, db):
    world = build_world(db)
    mail = world["hr_mail"]
    mail.ai_dept_label = "HR"
    mail.dept_confidence = 0.91
    mail.dept_source = "consensus"
    db.commit()

    headers = headers_for(client, world["head_a"].email)
    response = client.post(
        f"/api/v1/mails/{mail.id}/confirm-department",
        headers=headers,
    )

    assert response.status_code == 200, response.text
    feedback = db.scalar(
        select(MailFeedback).where(
            MailFeedback.email_log_id == mail.id,
            MailFeedback.field == "department",
        )
    )
    assert feedback is not None
    assert feedback.old_value == feedback.new_value == "HR"

    from app.services.profile_service import department_accuracy

    accuracy = department_accuracy(db, world["client_a"].id)
    assert accuracy["reviewed_sample_count"] == 1
    assert accuracy["correct"] == 1
    assert accuracy["reviewed_sample_accuracy"] == 1.0

    # Confirming twice must not add a duplicate calibration example.
    response = client.post(
        f"/api/v1/mails/{mail.id}/confirm-department",
        headers=headers,
    )
    assert response.status_code == 200, response.text
    feedback_rows = db.scalars(
        select(MailFeedback).where(
            MailFeedback.email_log_id == mail.id,
            MailFeedback.field == "department",
        )
    ).all()
    assert len(feedback_rows) == 1


def test_department_correction_rejects_cross_client_and_forwarded_mail(client, db):
    world = build_world(db)
    headers = headers_for(client, world["head_a"].email)
    mail = world["general_mail"]

    cross_client = client.patch(
        f"/api/v1/mails/{mail.id}/feedback",
        json={"department_id": world["other_sales"].id},
        headers=headers,
    )
    assert cross_client.status_code == 404

    mail.department_id = world["sales"].id
    mail.routing_status = "Sent"
    mail.forwarded_message_id = "already-forwarded"
    db.commit()
    already_sent = client.patch(
        f"/api/v1/mails/{mail.id}/feedback",
        json={"department_id": world["hr"].id},
        headers=headers,
    )
    assert already_sent.status_code == 409


def test_department_head_cannot_correct_department(client, db):
    world = build_world(db)
    headers = headers_for(client, world["sales_head"].email)
    response = client.patch(
        f"/api/v1/mails/{world['sales_mail'].id}/feedback",
        json={"department_id": 0},
        headers=headers,
    )
    assert response.status_code == 403


def test_failed_forward_can_be_retried_and_failure_is_persisted(
    client,
    db,
    monkeypatch,
):
    world = build_world(db)
    mail = world["hr_mail"]
    headers = headers_for(client, world["head_a"].email)

    monkeypatch.setattr(
        "app.services.mail_service.fetch_message_by_id",
        lambda db, client_record, gmail_id: SimpleNamespace(body_text="original"),
    )

    def forward(db, client_record, email_log, message):
        email_log.forwarded_message_id = "recovered-forward-id"
        email_log.routing_status = "Sent"
        email_log.error_text = None
        return True

    monkeypatch.setattr("app.services.mail_service.forward_email", forward)
    success = client.post(
        f"/api/v1/mails/{mail.id}/retry-forward",
        headers=headers,
    )
    assert success.status_code == 200
    assert success.json()["routing_status"] == "Sent"

    mail.forwarded_message_id = None
    mail.routing_status = "Failed"
    db.commit()

    def fail_fetch(*args, **kwargs):
        raise RuntimeError("temporary Gmail outage")

    monkeypatch.setattr("app.services.mail_service.fetch_message_by_id", fail_fetch)
    failed = client.post(
        f"/api/v1/mails/{mail.id}/retry-forward",
        headers=headers,
    )
    assert failed.status_code == 502
    db.refresh(mail)
    assert mail.routing_status == "Failed"
    assert "RuntimeError" in mail.error_text


def test_department_forwarder_sends_once_and_is_idempotent(db, monkeypatch):
    world = build_world(db)
    mail = world["hr_mail"]
    mail.routing_status = "Failed"
    db.commit()

    class Execute:
        def __init__(self, result):
            self.result = result

        def execute(self):
            return self.result

    class Messages:
        def __init__(self):
            self.sent = []

        def send(self, userId, body):
            self.sent.append((userId, body))
            return Execute({"id": "forward-id"})

    class Users:
        def __init__(self, messages):
            self._messages = messages

        def messages(self):
            return self._messages

    class Gmail:
        def __init__(self):
            self._messages = Messages()

        def users(self):
            return Users(self._messages)

    gmail = Gmail()
    monkeypatch.setattr(forwarder, "_build_gmail_service", lambda db, client: gmail)
    monkeypatch.setattr(forwarder, "_find_sent_forward", lambda service, message_id: None)
    monkeypatch.setattr(forwarder, "_load_attachments", lambda *args: [])
    message = SimpleNamespace(gmail_message_id=mail.gmail_message_id, body_text="hello")

    assert forwarder.forward_email(db, world["client_a"], mail, message) is True
    assert mail.routing_status == "Sent"
    assert mail.forwarded_message_id == "forward-id"
    assert len(gmail._messages.sent) == 1

    assert forwarder.forward_email(db, world["client_a"], mail, message) is False
    assert len(gmail._messages.sent) == 1


def test_notifications_queue_waits_for_smtp_then_retries_failures(db, monkeypatch):
    world = build_world(db)
    user = world["head_a"]
    db.add(
        NotificationPrefs(
            user_id=user.id,
            email_important=True,
            email_negative=True,
            inapp_enabled=False,
            digest="Off",
        )
    )
    db.commit()

    notification_service.notify(
        db,
        [user.id],
        "ImportantMail",
        "Important message",
        body="From customer@example.com",
        link="/client/mails?open=1",
        client_id=world["client_a"].id,
        email_log_id=world["sales_mail"].id,
        email_text="An important message needs attention.",
    )
    queued = db.scalar(select(Notification).where(Notification.title == "Important message"))
    assert queued is not None
    assert queued.email_delivery_status == "Pending"

    monkeypatch.setattr(email_alerts.settings, "SMTP_USER", "")
    monkeypatch.setattr(email_alerts.settings, "SMTP_PASSWORD", "")
    skipped = email_alerts.deliver_pending_alert_emails(db)
    assert skipped == {"checked": 0, "sent": 0, "failed": 0, "skipped": 0}
    db.refresh(queued)
    assert queued.email_delivery_status == "Pending"

    monkeypatch.setattr(email_alerts.settings, "SMTP_USER", "smtp-user")
    monkeypatch.setattr(email_alerts.settings, "SMTP_PASSWORD", "smtp-password")
    outcomes = iter([False, True])
    monkeypatch.setattr(
        email_alerts,
        "send_alert",
        lambda recipient, subject, text: next(outcomes),
    )

    first = email_alerts.deliver_pending_alert_emails(db)
    assert first["failed"] == 1
    db.refresh(queued)
    assert queued.email_delivery_status == "Failed"
    assert queued.email_attempts == 1

    second = email_alerts.deliver_pending_alert_emails(db)
    assert second["sent"] == 1
    db.refresh(queued)
    assert queued.email_delivery_status == "Sent"
    assert queued.email_attempts == 2
    assert queued.email_sent_at is not None


def test_admin_can_retry_failed_notification_but_client_cannot(
    client,
    db,
    admin_user,
):
    world = build_world(db)
    notification = Notification(
        user_id=world["head_a"].id,
        client_id=world["client_a"].id,
        type="ImportantMail",
        title="Delivery failed",
        email_delivery_status="Failed",
        email_attempts=5,
        email_last_error="SMTP failed",
    )
    db.add(notification)
    db.commit()

    client_response = client.post(
        f"/api/v1/admin/notification-emails/{notification.id}/retry",
        headers=headers_for(client, world["head_a"].email),
    )
    assert client_response.status_code == 403

    admin_response = client.post(
        f"/api/v1/admin/notification-emails/{notification.id}/retry",
        headers=headers_for(client, admin_user.email, "Admin1234"),
    )
    assert admin_response.status_code == 200
    assert admin_response.json()["email_delivery_status"] == "Pending"
    db.refresh(notification)
    assert notification.email_attempts == 0
    assert notification.email_last_error is None


def test_notification_inbox_read_all_and_preference_authorization(client, db):
    world = build_world(db)
    user = world["head_a"]
    db.add_all(
        [
            Notification(
                user_id=user.id,
                client_id=world["client_a"].id,
                type="ImportantMail",
                title="First alert",
            ),
            Notification(
                user_id=user.id,
                client_id=world["client_a"].id,
                type="NegativeMail",
                title="Second alert",
            ),
        ]
    )
    db.commit()
    headers = headers_for(client, user.email)

    inbox = client.get("/api/v1/notifications", headers=headers)
    assert inbox.status_code == 200
    assert inbox.json()["unread"] == 2
    first_id = inbox.json()["items"][0]["id"]
    assert client.post(
        f"/api/v1/notifications/{first_id}/read",
        headers=headers,
    ).status_code == 200
    unread = client.get(
        "/api/v1/notifications",
        params={"unread_only": True},
        headers=headers,
    )
    assert unread.json()["unread"] == 1
    assert len(unread.json()["items"]) == 1

    assert client.post(
        "/api/v1/notifications/read-all",
        headers=headers,
    ).status_code == 200
    assert client.get("/api/v1/notifications", headers=headers).json()["unread"] == 0
    assert client.get("/api/v1/notifications/preferences").status_code == 401


def test_analytics_are_scoped_and_reports_export(client, db):
    world = build_world(db)
    current_day = utcnow().date().isoformat()
    headers = headers_for(client, world["head_a"].email)

    response = client.get(
        "/api/v1/analytics",
        params={"date_from": current_day, "date_to": current_day},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["kpis"]["received"] == 3
    assert payload["kpis"]["routed"] == 1
    assert payload["kpis"]["failed"] == 1
    assert payload["kpis"]["general"] == 1
    assert payload["sentiment"] == {"Positive": 1, "Negative": 1, "Neutral": 1}
    assert {row["name"] for row in payload["by_department"]} == {
        "Sales",
        "HR",
        "General",
    }

    dept_headers = headers_for(client, world["sales_head"].email)
    dept_analytics = client.get(
        "/api/v1/analytics",
        params={"date_from": current_day, "date_to": current_day},
        headers=dept_headers,
    )
    assert dept_analytics.status_code == 200
    assert dept_analytics.json()["kpis"]["received"] == 1
    assert dept_analytics.json()["by_department"][0]["name"] == "Sales"

    report = client.get(
        "/api/v1/analytics/report",
        params={
            "format": "csv",
            "date_from": current_day,
            "date_to": current_day,
        },
        headers=headers,
    )
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("text/csv")
    assert "Urgent sales inquiry" in report.content.decode("utf-8-sig")
    assert db.scalar(select(ReportExport.id)) is not None

    invalid_report = client.get(
        "/api/v1/analytics/report",
        params={"format": "unknown"},
        headers=headers,
    )
    assert invalid_report.status_code == 422


def test_analytics_rejects_unauthenticated_access(client):
    assert client.get("/api/v1/analytics").status_code == 401
