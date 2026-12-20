from pydantic import BaseModel, Field, field_validator

from app.schemas.email import EmailAddress250
from app.schemas.names import Name32
from app.schemas.profile import ProfileIn

# The worker reads mail only through the Gmail API (worker/ai/poller.py), so
# Gmail sign-in is the only way to connect a mailbox. "imap" used to be
# accepted here, but a company that chose it was never polled.
GMAIL_ONLY = "Only Gmail is supported: connect the mailbox with Sign in with Google"


def _gmail_only(value: str) -> str:
    if value != "gmail_oauth":
        raise ValueError(GMAIL_ONLY)
    return value


class DeptIn(BaseModel):
    id: int | None = None
    name: Name32
    description: str | None = Field(default=None, max_length=500)
    dept_mail: EmailAddress250
    routing_keywords: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("routing_keywords")
    @classmethod
    def normalize_routing_keywords(cls, values: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(value.strip() for value in values if value.strip()))
        if any(len(value) > 80 for value in cleaned):
            raise ValueError("Routing keywords must be 80 characters or fewer")
        return cleaned


class SetupIn(BaseModel):
    general_mail: EmailAddress250
    departments: list[DeptIn] = Field(min_length=1, max_length=20)
    mail_provider: str = "gmail_oauth"
    profile: ProfileIn | None = None
    agree: bool

    @field_validator("mail_provider")
    @classmethod
    def gmail_only(cls, v):
        return _gmail_only(v)

    @field_validator("agree")
    @classmethod
    def must_agree(cls, v):
        if not v:
            raise ValueError("You must accept the terms")
        return v

    @field_validator("departments")
    @classmethod
    def unique(cls, v):
        names = [department.name.strip().lower() for department in v]
        if len(set(names)) != len(names):
            raise ValueError("Department names must be different")
        return v


class ClientUpdateIn(BaseModel):
    company_name: Name32 | None = None
    general_mail: EmailAddress250 | None = None
    timezone: str | None = Field(default=None, max_length=50)


class MailAccessIn(BaseModel):
    provider: str

    @field_validator("provider")
    @classmethod
    def gmail_only(cls, v):
        return _gmail_only(v)
