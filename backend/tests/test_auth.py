from fastapi import Depends

from app.core.deps import require_role
from app.main import app
from tests.conftest import login, signup_and_login


def test_signup_verify_login(client):
    data = signup_and_login(client)
    assert data["user"]["role"] == "ClientHead"
    assert data["user"]["client_status"] == "SetupRequired"


def test_login_before_verify_is_refused(client):
    client.post(
        "/api/v1/auth/signup",
        json={
            "name": "A B",
            "company_name": "Acme",
            "email": "a@acme.com",
            "password": "Test1234",
        },
    )
    assert login(client, "a@acme.com", "Test1234").status_code == 403


def test_wrong_password_401(client):
    signup_and_login(client)
    assert login(client, "head@acme.com", "Wrong1234").status_code == 401


def test_duplicate_email_409(client):
    signup_and_login(client)
    response = client.post(
        "/api/v1/auth/signup",
        json={
            "name": "A B",
            "company_name": "X Co",
            "email": "head@acme.com",
            "password": "Test1234",
        },
    )
    assert response.status_code == 409


def test_refresh_token_is_one_time(client):
    data = signup_and_login(client)
    refresh_token = data["refresh_token"]
    assert client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    ).status_code == 200
    assert client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    ).status_code == 401


@app.get("/_test/admin-only")
def _admin_only(user=Depends(require_role("Admin"))):
    return {"ok": True}


def test_customer_cannot_call_admin_route(client):
    data = signup_and_login(client)
    response = client.get(
        "/_test/admin-only",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert response.status_code == 403


def test_admin_can_call_admin_route(client, admin_user):
    token = login(client, "admin@test.com", "Admin1234").json()["access_token"]
    response = client.get(
        "/_test/admin-only",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200