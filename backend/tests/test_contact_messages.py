from app.models.notify import Notification
from app.models.system import ContactMessage
from tests.conftest import login, signup_and_login


def _headers(token):
    return {"Authorization": f"Bearer {token}"}


def _admin_headers(client):
    return _headers(login(client, "admin@test.com", "Admin1234").json()["access_token"])


def test_contact_form_is_saved_and_admins_are_notified(client, db, admin_user):
    res = client.post(
        "/api/v1/public/contact",
        json={"name": "Priya Shah", "email": "priya@example.org", "message": "Can we get a demo next week?"},
    )
    assert res.status_code == 200

    saved = db.query(ContactMessage).one()
    assert (saved.kind, saved.name, saved.status) == ("contact", "Priya Shah", "New")

    note = db.query(Notification).filter_by(user_id=admin_user.id).one()
    assert note.type == "ContactMessage"
    assert note.link == f"/admin/messages?open={saved.id}"
    assert note.email_delivery_status == "Pending"


def test_newsletter_signup_is_saved_with_its_kind(client, db, admin_user):
    res = client.post(
        "/api/v1/public/contact",
        json={
            "name": "Newsletter sign-up",
            "email": "reader@example.org",
            "message": "Please add me to the HopMail newsletter.",
            "kind": "newsletter",
        },
    )
    assert res.status_code == 200
    assert db.query(ContactMessage).one().kind == "newsletter"


def test_admin_can_list_read_and_archive_messages(client, db, admin_user):
    for n in range(3):
        client.post(
            "/api/v1/public/contact",
            json={"name": f"Person {n}", "email": f"p{n}@example.org", "message": "Hello there team"},
        )
    headers = _admin_headers(client)

    listing = client.get("/api/v1/admin/messages", headers=headers).json()
    assert listing["total"] == 3
    assert listing["counts"] == {"new": 3, "inbox": 3, "archived": 0}
    assert client.get("/api/v1/admin/messages/unread-count", headers=headers).json() == {"count": 3}

    first = listing["items"][0]["id"]
    read = client.patch(f"/api/v1/admin/messages/{first}", json={"status": "Read"}, headers=headers)
    assert read.status_code == 200 and read.json()["read_at"] is not None

    second = listing["items"][1]["id"]
    client.patch(f"/api/v1/admin/messages/{second}", json={"status": "Archived"}, headers=headers)

    inbox = client.get("/api/v1/admin/messages", headers=headers).json()
    assert inbox["total"] == 2
    assert inbox["counts"] == {"new": 1, "inbox": 2, "archived": 1}
    archived = client.get("/api/v1/admin/messages?box=archived", headers=headers).json()
    assert [m["id"] for m in archived["items"]] == [second]

    unread = client.patch(f"/api/v1/admin/messages/{first}", json={"status": "New"}, headers=headers)
    assert unread.json()["read_at"] is None

    bad = client.patch(f"/api/v1/admin/messages/{first}", json={"status": "Deleted"}, headers=headers)
    assert bad.status_code == 422
    assert client.patch("/api/v1/admin/messages/999", json={"status": "Read"}, headers=headers).status_code == 404


def test_only_admins_can_see_messages(client, admin_user):
    client.post(
        "/api/v1/public/contact",
        json={"name": "Priya Shah", "email": "priya@example.org", "message": "Private enquiry"},
    )
    head = signup_and_login(client)
    assert client.get("/api/v1/admin/messages", headers=_headers(head["access_token"])).status_code == 403
    assert client.get("/api/v1/admin/messages").status_code == 401
