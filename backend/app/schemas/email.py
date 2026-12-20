from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field


def _reject_repeated_domain_suffix(value: str) -> str:
    domain = value.rsplit("@", 1)[-1].casefold()
    labels = domain.split(".")
    if len(labels) > 1 and labels[-1] == labels[-2]:
        raise ValueError("Email domain cannot repeat its final label")
    return value


EmailAddress250 = Annotated[
    EmailStr,
    Field(max_length=250),
    AfterValidator(_reject_repeated_domain_suffix),
]