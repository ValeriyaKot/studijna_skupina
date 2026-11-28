
from pydantic import BaseModel, Field
from datetime import date
from typing import Literal


class PouzivatelCreate(BaseModel):
    meno: str = Field(min_length=2, max_length=50)
    email: str
    heslo: str = Field(min_length=6)


class PouzivatelLogin(BaseModel):
    email: str
    heslo: str


class SkupinaCreate(BaseModel):
    nazov: str = Field(min_length=2, max_length=100)
    popis: str | None = None


class SkupinaUpdate(BaseModel):
    nazov: str | None = Field(default=None, min_length=2, max_length=100)
    popis: str | None = None


StavUlohy = Literal["OPEN", "IN PROGRESS", "DONE"]

class UlohaCreate(BaseModel):
    skupina_id: int
    nazov: str = Field(min_length=2, max_length=100)
    popis: str | None = None
    stav: StavUlohy = "OPEN"
    termin: date | None = None


class UlohaUpdate(BaseModel):
    nazov: str | None = Field(default=None, min_length=2, max_length=100)
    popis: str | None = None
    stav: StavUlohy | None = None
    termin: date | None = None
