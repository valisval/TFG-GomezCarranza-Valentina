"""Metricas de Reportes que no salen del indice de ausentismo: tiempo de validacion y vacaciones pendientes de gozar."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.core.codes import VACACIONES
from app.models.absence import Absence
from app.models.absence_type import AbsenceType
from app.models.employee import Employee
from app.models.validation import Validation
from app.services import clock
from app.services.balances import get_balance
from app.services.holidays import non_business_dates


def local_date(moment: datetime) -> date:
    """Dia en la zona horaria configurada (la base puede devolver instantes sin zona: son UTC)."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(ZoneInfo(settings.TIMEZONE)).date()


def business_days_between(start: date, end: date, skipped: frozenset[date]) -> int:
    """Dias habiles transcurridos desde `start` (no incluido) hasta `end` (incluido): sin fines de semana ni feriados
    que excluyen dias habiles, con la misma regla del saldo de ausencias."""
    count = 0
    current = start + timedelta(days=1)
    while current <= end:
        if current.weekday() < 5 and current not in skipped:
            count += 1
        current += timedelta(days=1)
    return count


@dataclass
class ValidatorTime:
    validator_name: str
    validations: int
    average_business_days: float


@dataclass
class ValidationTimeResult:
    validations: int = 0
    average_business_days: float | None = None  # None si no hubo validaciones en el periodo
    by_validator: list[ValidatorTime] = field(default_factory=list)


def validation_time(
    db: Session,
    period_start: date,
    period_end: date,
    today: date | None = None,
    area_id: int | None = None,
    absence_type_id: int | None = None,
) -> ValidationTimeResult:
    """Dias habiles entre el registro de la ausencia y su resolucion, de las validaciones resueltas dentro del periodo
    (hasta hoy). Cuenta todos los tipos: mide el proceso, no el ausentismo. Respeta los filtros de area y tipo."""
    cutoff = min(period_end, today or clock.today())
    query = (
        db.query(Validation)
        .join(Absence, Validation.absence_id == Absence.id)
        .join(Employee, Absence.employee_id == Employee.id)
        .options(joinedload(Validation.absence), joinedload(Validation.validator))
    )
    if area_id is not None:
        query = query.filter(Employee.area_id == area_id)
    if absence_type_id is not None:
        query = query.filter(Absence.absence_type_id == absence_type_id)

    rows = []
    for validation in query.all():
        resolved = local_date(validation.validated_at)
        if period_start <= resolved <= cutoff:
            rows.append((validation.validator.full_name, local_date(validation.absence.created_at), resolved))
    result = ValidationTimeResult(validations=len(rows))
    if not rows:
        return result

    skipped = non_business_dates(db, min(r[1] for r in rows), max(r[2] for r in rows))
    durations: dict[str, list[int]] = {}
    for name, registered, resolved in rows:
        durations.setdefault(name, []).append(business_days_between(registered, resolved, skipped))
    everything = [d for values in durations.values() for d in values]
    result.average_business_days = round(sum(everything) / len(everything), 1)
    # Orden alfabetico (no por rapidez): es una referencia de proceso, no un ranking
    result.by_validator = [
        ValidatorTime(name, len(values), round(sum(values) / len(values), 1)) for name, values in sorted(durations.items())
    ]
    return result


@dataclass
class VacationArea:
    area: str
    employees: int = 0
    allocated_days: int = 0
    used_days: int = 0
    pending_days: int = 0  # vacaciones que todavia no se gozaron (el saldo excedido de alguien no resta a los demas)


@dataclass
class VacationResult:
    period_start: date | None = None
    period_end: date | None = None
    areas: list[VacationArea] = field(default_factory=list)


def pending_vacations(db: Session, today: date | None = None, area_id: int | None = None) -> VacationResult:
    """Dias de vacaciones pendientes de gozar por area, en el periodo vigente a hoy (no depende del periodo ni del
    tipo elegidos en los filtros). Solo empleados activos."""
    today = today or clock.today()
    result = VacationResult()
    vacation = db.query(AbsenceType).filter(AbsenceType.code == VACACIONES).first()
    if vacation is None:
        return result
    query = db.query(Employee).options(joinedload(Employee.area_ref)).filter(Employee.is_active.is_(True))
    if area_id is not None:
        query = query.filter(Employee.area_id == area_id)

    areas: dict[str, VacationArea] = {}
    for employee in query.all():
        bucket = areas.setdefault(employee.area_ref.name, VacationArea(employee.area_ref.name))
        bucket.employees += 1
        balance = get_balance(db, employee, vacation, today)
        result.period_start, result.period_end = balance["period_start"], balance["period_end"]
        if balance["allocated_days"] is None:
            continue
        bucket.allocated_days += balance["allocated_days"]
        bucket.used_days += balance["used_days"]
        bucket.pending_days += max(0, balance["available_days"])
    result.areas = [areas[name] for name in sorted(areas)]
    return result
