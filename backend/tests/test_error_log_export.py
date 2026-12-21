import csv
import io
from datetime import datetime, timedelta

import openpyxl

from app.db.types import utcnow
from app.models.system import ErrorLog
from app.services import error_log_service as es
from tests.conftest import login, signup_and_login


def _admin(client):
    token = login(client, "admin@test.com", "Admin1234").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _log(db, created_at, message="Gmail token expired", source="worker"):
    db.add(ErrorLog(source=source, level="error", message=message, created_at=created_at))
    db.commit()


def test_window_is_today_and_yesterday_in_platform_time():
    # 09:30 in India on 6 Dec = 04:00 UTC.
    now = datetime(2026, 12, 6, 4, 0)
    assert es.kept_days(now) == (datetime(2026, 12, 5).date(), datetime(2026, 12, 6).date())
    # Midnight starting 5 Dec in India is 18:30 UTC on 4 Dec.
    assert es.window_start(now) == datetime(2026, 12, 4, 18, 30)


def test_purge_removes_only_logs_before_yesterday(db):
    now = datetime(2026, 12, 6, 4, 0)
    _log(db, datetime(2026, 12, 6, 3, 0))    # today
    _log(db, datetime(2026, 12, 4, 19, 0))   # 00:30 on 5 Dec in India: yesterday
    _log(db, datetime(2026, 12, 4, 18, 0))   # 23:30 on 4 Dec in India: too old
    _log(db, datetime(2026, 12, 1, 10, 0))   # too old

    assert es.purge_old(db, now) == 2
    assert db.query(ErrorLog).count() == 2


def test_list_and_downloads_show_only_today_and_yesterday(client, db, admin_user):
    start = es.window_start()
    _log(db, utcnow() - timedelta(minutes=1), "=HYPERLINK(\"http://x\")", source="mailer")
    _log(db, start + timedelta(minutes=1), "Ollama timed out", source="llm")
    _log(db, start - timedelta(minutes=1), "Old error")  # older than yesterday
    headers = _admin(client)

    listed = client.get("/api/v1/admin/error-logs", headers=headers).json()
    assert [item["message"] for item in listed] == ["=HYPERLINK(\"http://x\")", "Ollama timed out"]

    res = client.get("/api/v1/admin/error-logs/export?format=csv", headers=headers)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    first, today = es.kept_days()
    assert f'filename="error-logs_{first}_{today}.csv"' in res.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(res.content.decode("utf-8-sig"))))
    assert [row["Message"] for row in rows] == ["'=HYPERLINK(\"http://x\")", "Ollama timed out"]
    assert "Old error" not in res.content.decode("utf-8-sig")

    res = client.get("/api/v1/admin/error-logs/export?format=xlsx&source=llm", headers=headers)
    assert res.status_code == 200
    book = openpyxl.load_workbook(io.BytesIO(res.content))
    assert book.sheetnames == ["Summary", "Error logs"]
    assert book["Summary"]["B1"].value == "HopMail error logs"
    logs = [[cell.value for cell in row] for row in book["Error logs"].iter_rows(min_row=2)]
    assert [row[4] for row in logs] == ["Ollama timed out"]


def test_export_rejects_other_formats_and_non_admins(client, admin_user):
    assert client.get("/api/v1/admin/error-logs/export?format=pdf", headers=_admin(client)).status_code == 422
    head = signup_and_login(client)
    headers = {"Authorization": f"Bearer {head['access_token']}"}
    assert client.get("/api/v1/admin/error-logs/export?format=csv", headers=headers).status_code == 403
