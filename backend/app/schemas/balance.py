from datetime import date

from pydantic import BaseModel, Field


class BalanceRead(BaseModel):
    employee_id: int
    absence_type_id: int
    absence_type_code: str
    absence_type_name: str
    period: int
    period_start: date
    period_end: date
    has_quota: bool
    allocated_days: int | None
    used_days: int
    available_days: int | None
    days_per_event: int | None
    counts_business_days: bool
    warnings: list[str] = []


class BalanceAdjustment(BaseModel):
    """Ajuste manual de RRHH de los dias asignados del periodo que contiene reference_date."""

    absence_type_id: int
    allocated_days: int = Field(ge=0)
    reference_date: date | None = None
