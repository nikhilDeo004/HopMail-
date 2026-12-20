import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.limiter import limiter
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User
from app import models as _models  # noqa: F401
from app.services import otp_service

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


@pytest.fixture()
def db():
    Base.metadata.create_all(engine)
    session = TestingSession()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client(db, monkeypatch):
    monkeypatch.setattr(otp_service, "generate_code", lambda: "123456")
    app.dependency_overrides[get_db] = lambda: db
    limiter.enabled = False
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def admin_user(db):
    user = User(
        name="Admin",
        email="admin@test.com",
        password_hash=hash_password("Admin1234"),
        role="Admin",
        is_verified=True,
    )
    db.add(user)
    db.commit()
    return user


def login(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def signup_and_login(client, email="head@acme.com", password="Test1234"):
    client.post(
        "/api/v1/auth/signup",
        json={
            "name": "Head",
            "company_name": "Acme",
            "email": email,
            "password": password,
        },
    )
    client.post(
        "/api/v1/auth/verify-otp",
        json={"email": email, "code": "123456"},
    )
    return login(client, email, password).json()