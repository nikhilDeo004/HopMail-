from datetime import timedelta

from app.core.security import hash_password
from app.db.types import utcnow
from app.models.client import Client, Department
from app.models.mail import EmailLog
from app.models.user import User
from tests.conftest import login


def make_world(db):
    """Create two companies with departments and sample mail."""
    def company(name, email):
        client = Client(
            company_name=name,
            main_mail=email,
            status="Active",
        )
        db.add(client)
        db.flush()

        head = User(
            name="H",
            email=email,
            password_hash=hash_password("Test1234"),
            role="ClientHead",
            client_id=client.id,
            is_verified=True,
        )
        db.add(head)
        db.flush()
        client.head_user_id = head.id
        return client

    def dept(client, name):
        department = Department(
            client_id=client.id,
            name=name,
            dept_mail=f"{name}@x.com",
        )
        db.add(department)
        db.flush()

        user = User(
            name=name,
            email=f"{name.lower()}.{client.id}@x.com",
            password_hash=hash_password("Test1234"),
            role="DeptHead",
            client_id=client.id,
            department_id=department.id,
            is_verified=True,
        )
        db.add(user)
        db.flush()
        department.head_user_id = user.id
        return department

    def mail(client, department, number):
        item = EmailLog(
            client_id=client.id,
            department_id=department.id,
            message_id=f"<{client.id}-{department.id}-{number}>",
            subject=f"{department.name} {number}",
            routing_status="Sent",
            received_at=utcnow() - timedelta(hours=number),
        )
        db.add(item)
        db.flush()
        return item

    company_a = company("A", "a@a.com")
    company_b = company("B", "b@b.com")

    a_sales = dept(company_a, "Sales")
    a_hr = dept(company_a, "HR")
    b_sales = dept(company_b, "Sales")

    mails = {
        "a_sales": mail(company_a, a_sales, 1),
        "a_hr": mail(company_a, a_hr, 2),
        "b_sales": mail(company_b, b_sales, 3),
    }

    db.commit()
    return mails


def token(client, email):
    access_token = login(client, email, "Test1234").json()["access_token"]
    return {"Authorization": f"Bearer {access_token}"}


def test_dept_head_sees_only_own_department(client, db):
    mails = make_world(db)
    headers = token(
        client,
        f"sales.{mails['a_sales'].client_id}@x.com",
    )

    items = client.get("/api/v1/mails", headers=headers).json()["items"]

    assert [item["subject"] for item in items] == ["Sales 1"]


def test_dept_head_cannot_open_other_department_mail(client, db):
    mails = make_world(db)
    headers = token(
        client,
        f"sales.{mails['a_sales'].client_id}@x.com",
    )

    assert client.get(
        f"/api/v1/mails/{mails['a_hr'].id}",
        headers=headers,
    ).status_code == 404

    assert client.get(
        f"/api/v1/mails/{mails['b_sales'].id}",
        headers=headers,
    ).status_code == 404


def test_client_head_sees_own_company_only(client, db):
    mails = make_world(db)
    headers = token(client, "a@a.com")

    subjects = {
        item["subject"]
        for item in client.get(
            "/api/v1/mails",
            headers=headers,
        ).json()["items"]
    }

    assert subjects == {"Sales 1", "HR 2"}
    assert client.get(
        f"/api/v1/mails/{mails['b_sales'].id}",
        headers=headers,
    ).status_code == 404


def test_dept_head_cannot_escape_scope_with_department_filter(client, db):
    mails = make_world(db)
    headers = token(
        client,
        f"sales.{mails['a_sales'].client_id}@x.com",
    )

    response = client.get(
        "/api/v1/mails",
        params={"department_id": mails["a_hr"].department_id},
        headers=headers,
    )

    assert [item["subject"] for item in response.json()["items"]] == [
        "Sales 1"
    ]


def test_dept_head_cannot_call_team_or_admin_dashboard(client, db):
    mails = make_world(db)
    headers = token(
        client,
        f"sales.{mails['a_sales'].client_id}@x.com",
    )

    assert client.get(
        "/api/v1/team/dept-heads",
        headers=headers,
    ).status_code == 403

    assert client.get(
        "/api/v1/admin/dashboard",
        headers=headers,
    ).status_code == 403