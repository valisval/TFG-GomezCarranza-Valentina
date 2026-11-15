from datetime import date
from typing import Literal

from pydantic import BaseModel, model_validator

from app.services.dates import add_years, count_days


class MonthDay(BaseModel):
    month: int
    day: int


class Tier(BaseModel):
    # Limite superior INCLUSIVO en anios ("no excede de N anios"); None = sin limite.
    up_to_years: int | None
    days: int


class Proration(BaseModel):
    cutoff: MonthDay  # ingreso desde esta fecha del anio del periodo => proporcional
    divisor: int  # 1 dia de vacaciones cada `divisor` dias trabajados


class SeniorityQuotaRule(BaseModel):
    """Regla de cupo por antiguedad (vacaciones). Todos los valores vienen de la configuracion del seed."""

    kind: Literal["seniority"]
    seniority_reference: MonthDay  # fecha del anio del periodo a la que se mide la antiguedad
    tiers: list[Tier]
    proration: Proration

    @model_validator(mode="after")
    def check_tiers(self):
        limits = [tier.up_to_years for tier in self.tiers]
        if not limits or limits[-1] is not None or None in limits[:-1] or limits[:-1] != sorted(limits[:-1]):
            raise ValueError("Los tramos deben estar ordenados y el ultimo no puede tener limite")
        return self


def exceeds(hire_date: date, reference: date, years: int) -> bool:
    """True si la antiguedad a `reference` es MAYOR que `years` anios (comparado por fechas)."""
    return reference > add_years(hire_date, years)


def vacation_days(
    hire_date: date, period: int, rule: SeniorityQuotaRule, holidays: frozenset[date] = frozenset()
) -> int:
    """Dias de vacaciones del periodo segun la antiguedad medida a la fecha de referencia del anio del periodo."""
    reference = date(period, rule.seniority_reference.month, rule.seniority_reference.day)
    if hire_date > reference:
        return 0  # todavia no habia ingresado

    cutoff = date(period, rule.proration.cutoff.month, rule.proration.cutoff.day)
    if hire_date >= cutoff:
        # Proporcional, aproximado con dias habiles (sin feriados) desde el ingreso; se redondea hacia abajo.
        return count_days(hire_date, reference, business_days=True, holidays=holidays) // rule.proration.divisor

    for tier in rule.tiers:
        if tier.up_to_years is None or not exceeds(hire_date, reference, tier.up_to_years):
            return tier.days
    raise AssertionError("unreachable: el ultimo tramo no tiene limite")
