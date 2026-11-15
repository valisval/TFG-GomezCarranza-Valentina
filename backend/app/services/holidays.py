from datetime import date

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import settings
from app.models.holiday import Holiday


def applicable_filter():
    """Feriados que rigen para la empresa: los nacionales mas los de su provincia."""
    conditions = [Holiday.jurisdiction.is_(None)]
    if settings.COMPANY_PROVINCE:
        conditions.append(Holiday.jurisdiction == settings.COMPANY_PROVINCE)
    return or_(*conditions)


def applicable_holidays(db: Session, start: date, end: date) -> list[Holiday]:
    return (
        db.query(Holiday)
        .filter(Holiday.date >= start, Holiday.date <= end, applicable_filter())
        .order_by(Holiday.date, Holiday.id)
        .all()
    )


def non_business_dates(db: Session, start: date, end: date) -> frozenset[date]:
    """Fechas del rango que no cuentan como dias habiles por ser feriado."""
    return frozenset(h.date for h in applicable_holidays(db, start, end) if h.excludes_business_days)


def has_holidays_loaded(db: Session, year: int) -> bool:
    """Hay al menos un feriado nacional cargado para el anio."""
    return (
        db.query(Holiday.id)
        .filter(Holiday.jurisdiction.is_(None), Holiday.date >= date(year, 1, 1), Holiday.date <= date(year, 12, 31))
        .first()
        is not None
    )


def missing_holiday_warnings(db: Session, start: date, end: date) -> list[str]:
    """Avisos para los anios del rango sin feriados cargados (el calculo sigue, pero sin feriados)."""
    return [
        f"No hay feriados cargados para {year}; los dias habiles se calculan sin feriados"
        for year in range(start.year, end.year + 1)
        if not has_holidays_loaded(db, year)
    ]
