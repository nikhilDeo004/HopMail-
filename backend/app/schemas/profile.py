from pydantic import BaseModel, Field, field_validator


class LevelIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    description: str = Field(min_length=20, max_length=600)
    color: str = Field(default="#9CA3AF", pattern=r"^#[0-9A-Fa-f]{6}$")
    notify: bool = False
    is_default: bool = False


class ProfileIn(BaseModel):
    general_context: str | None = Field(default=None, max_length=1000)
    positive_desc: str = Field(min_length=20, max_length=600)
    negative_desc: str = Field(min_length=20, max_length=600)
    neutral_desc: str = Field(min_length=20, max_length=600)
    levels: list[LevelIn] = Field(min_length=2, max_length=6)
    change_note: str | None = Field(default=None, max_length=255)

    @field_validator("levels")
    @classmethod
    def unique_names(cls, v):
        names = [level.name.strip().lower() for level in v]
        if len(set(names)) != len(names):
            raise ValueError("Importance level names must be different")
        return v


class TestIn(BaseModel):
    subject: str = Field(max_length=255)
    body: str = Field(max_length=3000)
    department: str | None = None
    profile: ProfileIn | None = None


class ReanalyzeIn(BaseModel):
    date_from: str | None = None
    date_to: str | None = None