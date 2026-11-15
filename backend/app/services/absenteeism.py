"""Indice de ausentismo = dias de ausencia aprobados / dias habiles disponibles de los empleados activos x 100.

- Dias habiles: lunes a viernes sin los feriados que excluyen dias habiles (nacionales y los de la provincia de la
  empresa), los mismos que usa el saldo de ausencias.
- Disponibles: por cada empleado ACTIVO, los dias habiles del periodo desde su fecha de ingreso (si ingreso a mitad).
- Dias de ausencia: de las ausencias APROBADAS de tipos que cuentan para el ausentismo (counts_for_absenteeism), solo los
  dias habiles que caen dentro del periodo. Una semana de vacaciones en dias corridos aportaria 5, igual que en el
  denominador (aunque las vacaciones no cuentan por defecto: son planificadas).
- Periodo en curso: se mide hasta hoy (no se diluye el indice con dias que todavia no pasaron).
"""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.employee import Employee
from app.services import clock
from app.services.holidays import non_business_dates

MAX_PERIOD_DAYS = 1830  # ~5 anios


def month_bounds(day: date) -> tuple[date, date]:
    first = day.replace(day=1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return first, last


def resolve_period(from_date: date | None, to_date: date | None, today: date | None = None) -> tuple[date, date]:
    """Periodo pedido, o el mes en curso si no se indica ninguno."""
    if from_date is None and to_date is None:
        return month_bounds(today or clock.today())
    if from_date is None or to_date is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Indica el periodo completo: from y to")
    if to_date < from_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El fin del periodo no puede ser anterior al inicio")
    if (to_date - from_date).days > MAX_PERIOD_DAYS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El periodo no puede superar los 5 anios")
    return from_date, to_date


@dataclass
class Bucket:
    available_days: int = 0
    absence_days: int = 0
    total_absences: int = 0

    @property
    def rate(self) -> float:
        return round(self.absence_days / self.available_days * 100, 2) if self.available_days else 0.0


@dataclass
class AbsenteeismResult:
    period_start: date
    period_end: date
    effective_end: date  # hasta donde se mide: min(fin del periodo, hoy)
    total: Bucket = field(default_factory=Bucket)
    by_area: dict[str, Bucket] = field(default_factory=dict)
    included_types: list[AbsenceType] = field(default_factory=list)
    excluded_types: list[AbsenceType] = field(default_factory=list)


class _BusinessDays:
    """Cuenta de dias habiles en un rango, en O(log n) sobre la lista ordenada de dias habiles del periodo."""

    def __init__(self, db: Session, start: date, end: date):
        self.days: list[date] = []
        if end >= start:
            skipped = non_business_dates(db, start, end)
            current = start
            while current <= end:
                if current.weekday() < 5 and current not in skipped:
                    self.days.append(current)
                current += timedelta(days=1)

    def count(self, low: date, high: date) -> int:
        if high < low:
            return 0
        return bisect_right(self.days, high) - bisect_left(self.days, low)


def calculate(db: Session, period_start: date, period_end: date, today: date | None = None) -> AbsenteeismResult:
    today = today or clock.today()
    cutoff = min(period_end, today)
    result = AbsenteeismResult(period_start=period_start, period_end=period_end, effective_end=cutoff)

    types = db.query(AbsenceType).order_by(AbsenceType.name).all()
    result.included_types = [t for t in types if t.counts_for_absenteeism]
    result.excluded_types = [t for t in types if not t.counts_for_absenteeism]

    business = _BusinessDays(db, period_start, cutoff)
    active = db.query(Employee).options(joinedload(Employee.area_ref)).filter(Employee.is_active.is_(True)).all()
    active_ids = {e.id for e in active}
    for employee in active:
        bucket = result.by_area.setdefault(employee.area_ref.name, Bucket())
        available = business.count(max(period_start, employee.hire_date), cutoff)
        bucket.available_days += available
        result.total.available_days += available

    # Dias de ausencia: aprobadas, de tipos que cuentan, de empleados activos, recortadas al periodo medido
    counted = (
        db.query(Absence)
        .options(joinedload(Absence.employee).joinedload(Employee.area_ref), joinedload(Absence.absence_type))
        .join(AbsenceType)
        .filter(
            Absence.status == AbsenceStatus.APPROVED,
            AbsenceType.counts_for_absenteeism.is_(True),
            Absence.start_date <= cutoff,
            Absence.end_date >= period_start,
        )
        .all()
    )
    for absence in counted:
        if absence.employee_id not in active_ids:
            continue
        days = business.count(max(absence.start_date, period_start), min(absence.end_date, cutoff))
        result.by_area[absence.employee.area_ref.name].absence_days += days
        result.total.absence_days += days

    # Total de ausencias del periodo (pendientes y aprobadas, de cualquier tipo, activos o no)
    registered = (
        db.query(Absence)
        .options(joinedload(Absence.employee).joinedload(Employee.area_ref))
        .filter(
            Absence.status != AbsenceStatus.REJECTED,
            Absence.start_date <= period_end,
            Absence.end_date >= period_start,
        )
        .all()
    )
    for absence in registered:
        result.by_area.setdefault(absence.employee.area_ref.name, Bucket()).total_absences += 1
        result.total.total_absences += 1
    return result


def monthly_evolution(db: Session, months: int, today: date | None = None) -> list[tuple[str, Bucket]]:
    """Indice por mes de los ultimos `months` meses (el ultimo, el mes en curso hasta hoy)."""
    today = today or clock.today()
    first_of_month = today.replace(day=1)
    series = []
    for offset in range(months - 1, -1, -1):
        year, month = divmod(first_of_month.year * 12 + first_of_month.month - 1 - offset, 12)
        start, end = month_bounds(date(year, month + 1, 1))
        series.append((f"{year}-{month + 1:02d}", calculate(db, start, end, today).total))
    return series
