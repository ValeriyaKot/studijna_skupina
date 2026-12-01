from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, field_validator


StavUlohy = Literal["OPEN", "IN PROGRESS", "DONE"]
RolaPouzivatela = Literal["clen", "admin"]


def _validate_non_empty_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    if len(cleaned) < 2:
        raise ValueError("Hodnota musi mat aspon 2 znaky")
    return cleaned


class PouzivatelCreate(BaseModel):
    meno: str = Field(min_length=2, max_length=50)
    email: str = Field(min_length=5, max_length=120)
    heslo: str = Field(min_length=6)

    @field_validator("meno")
    @classmethod
    def validate_meno(cls, value: str) -> str:
        return _validate_non_empty_text(value)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if " " in cleaned or "@" not in cleaned:
            raise ValueError("Neplatny format emailu")
        local, _, domain = cleaned.partition("@")
        if not local or "." not in domain or domain.startswith(".") or domain.endswith("."):
            raise ValueError("Neplatny format emailu")
        return cleaned


class PouzivatelLogin(BaseModel):
    email: str
    heslo: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class PouzivatelRolaUpdate(BaseModel):
    rola: RolaPouzivatela


class SkupinaCreate(BaseModel):
    nazov: str = Field(min_length=2, max_length=100)
    popis: str | None = None

    @field_validator("nazov")
    @classmethod
    def validate_nazov(cls, value: str) -> str:
        return _validate_non_empty_text(value)


class SkupinaUpdate(BaseModel):
    nazov: str | None = Field(default=None, min_length=2, max_length=100)
    popis: str | None = None

    @field_validator("nazov")
    @classmethod
    def validate_nazov(cls, value: str | None) -> str | None:
        return _validate_non_empty_text(value)


class UlohaCreate(BaseModel):
    skupina_id: int = Field(ge=1)
    nazov: str = Field(min_length=2, max_length=100)
    popis: str | None = None
    stav: StavUlohy = "OPEN"
    termin: date | None = None
    priradeny_id: int | None = None

    @field_validator("nazov")
    @classmethod
    def validate_nazov(cls, value: str) -> str:
        return _validate_non_empty_text(value)


class UlohaUpdate(BaseModel):
    nazov: str | None = Field(default=None, min_length=2, max_length=100)
    popis: str | None = None
    stav: StavUlohy | None = None
    termin: date | None = None
    priradeny_id: int | None = None

    @field_validator("nazov")
    @classmethod
    def validate_nazov(cls, value: str | None) -> str | None:
        return _validate_non_empty_text(value)
