import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.schemas.email import EmailAddress250
from app.schemas.names import Name32


def _check_password(v: str) -> str:
    if len(v) < 8 or not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
        raise ValueError("Password must have at least 8 characters, a letter and a number")
    return v


class SignupIn(BaseModel):
    name: Name32
    company_name: Name32
    email: EmailAddress250
    password: str = Field(max_length=32)

    @field_validator("password")
    @classmethod
    def check_pw(cls, v):
        return _check_password(v)


class VerifyOtpIn(BaseModel):
    email: EmailAddress250
    code: str = Field(min_length=6, max_length=6)


class EmailIn(BaseModel):
    email: EmailAddress250


class LoginIn(BaseModel):
    email: EmailAddress250
    password: str = Field(max_length=32)


class RefreshIn(BaseModel):
    refresh_token: str


class LogoutIn(BaseModel):
    refresh_token: str | None = None


class ForgotIn(BaseModel):
    email: EmailAddress250


class ResetIn(BaseModel):
    token: str
    new_password: str = Field(max_length=32)

    @field_validator("new_password")
    @classmethod
    def check_pw(cls, v):
        return _check_password(v)


class ChangePasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(max_length=32)

    @field_validator("new_password")
    @classmethod
    def check_pw(cls, v):
        return _check_password(v)


class AcceptInviteIn(BaseModel):
    token: str
    name: Name32
    password: str = Field(max_length=32)

    @field_validator("password")
    @classmethod
    def check_pw(cls, v):
        return _check_password(v)


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str
    client_id: int | None = None
    department_id: int | None = None
    company_name: str | None = None
    department_name: str | None = None
    client_status: str | None = None
    tutorial_seen: bool = False
    theme_preference: str = "company"
    company_theme_default: str = "auto"


class ThemePreferenceIn(BaseModel):
    preference: Literal["company", "auto", "light", "dark"]


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut | None = None
