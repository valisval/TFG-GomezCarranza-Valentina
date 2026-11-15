import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HolidayBase(BaseModel):
    date: dt.date
    name: str = Field(min_length=1, max_length=150)
    kind: Literal["feriado", "no_laborable"] = "feriado"
    # None = nacional; si no, codigo ISO 3166-2:AR de la provincia (AR-B, AR-C, AR-X, ...)
    jurisdiction: str | None = Field(default=None, pattern=r"^AR-[A-Z]$")
    excludes_business_days: bool = True


class HolidayCreate(HolidayBase):
    pass


class HolidayUpdate(BaseModel):
    date: dt.date | None = None
    name: str | None = Field(default=None, min_length=1, max_length=150)
    kind: Literal["feriado", "no_laborable"] | None = None
    jurisdiction: str | None = Field(default=None, pattern=r"^AR-[A-Z]$")
    excludes_business_days: bool | None = None


class HolidayRead(HolidayBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class HolidayStatus(BaseModel):
    year: int
    missing_years: list[int]
    company_province: str | None
