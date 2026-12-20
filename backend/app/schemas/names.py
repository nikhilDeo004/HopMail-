import unicodedata
from typing import Annotated

from pydantic import AfterValidator, Field


def _alphabetic_words(value: str, max_length: int) -> str:
    normalized = " ".join(unicodedata.normalize("NFC", value).split())
    if not 2 <= len(normalized) <= max_length:
        raise ValueError(f"Name must be 2 to {max_length} characters")
    if not all(character.isalpha() or character.isspace() for character in normalized):
        raise ValueError("Use letters and spaces only")
    return normalized


def _name32(value: str) -> str:
    return _alphabetic_words(value, 32)


def _name100(value: str) -> str:
    return _alphabetic_words(value, 100)


def _name120(value: str) -> str:
    return _alphabetic_words(value, 120)


Name32 = Annotated[str, Field(min_length=2, max_length=32), AfterValidator(_name32)]
Name100 = Annotated[str, Field(min_length=2, max_length=100), AfterValidator(_name100)]
Name120 = Annotated[str, Field(min_length=2, max_length=120), AfterValidator(_name120)]
