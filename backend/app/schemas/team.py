from pydantic import BaseModel, Field, field_validator

from app.schemas.email import EmailAddress250
from app.schemas.names import Name32, Name120


class InviteIn(BaseModel):
    email: EmailAddress250
    name: Name120 | None = None
    department_id: int = Field(ge=1)


class HeadUpdateIn(BaseModel):
    is_active: bool | None = None
    department_id: int | None = Field(default=None, ge=1)


class CreateDepartmentInviteIn(BaseModel):
    name: Name32
    description: str | None = Field(default=None, max_length=500)
    dept_mail: EmailAddress250
    head_email: EmailAddress250
    head_name: Name120 | None = None
    routing_keywords: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("routing_keywords")
    @classmethod
    def normalize_routing_keywords(cls, values: list[str]) -> list[str]:
        cleaned = list(dict.fromkeys(value.strip() for value in values if value.strip()))
        if any(len(value) > 80 for value in cleaned):
            raise ValueError("Routing keywords must be 80 characters or fewer")
        return cleaned

