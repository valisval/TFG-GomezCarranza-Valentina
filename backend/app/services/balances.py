from dataclasses import dataclass, field
from datetime import date

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.roles import EMPLEADO
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.employee import Employee
from app.models.leave_balance import LeaveBalance
from app.models.user import User
from app.services.dates import count_days, period_bounds, period_of
from app.services.holidays import missing_holiday_warnings, non_business_dates
from app.services.vacations import SeniorityQuotaRule, vacation_days

# Estados que descuentan saldo y bloquean superposiciones; las rechazadas no cuentan.
ACTIVE_STATUSES = (AbsenceStatus.PENDING, AbsenceStatus.APPROVED)

EMPLOYEE_ROLE = EMPLEADO


def type_period(absence_type: AbsenceType, day: date) -> int:
    return period_of(day, absence_type.period_start_month, absence_type.period_start_day)


def has_quota(absence_type: AbsenceType) -> bool:
    return absence_type.annual_days is not None or absence_type.quota_rule is not None


def used_days(
    db: Session,
    employee_id: int,
    absence_type: AbsenceType,
    period_start: date,
    period_end: date,
    exclude_absence_id: int | None = None,
) -> int:
    """Dias consumidos en el periodo. Una ausencia no abarca dos periodos, asi que alcanza con su fecha de inicio."""
    query = db.query(Absence).filter(
        Absence.employee_id == employee_id,
        Absence.absence_type_id == absence_type.id,
        Absence.status.in_(ACTIVE_STATUSES),
        Absence.start_date >= period_start,
        Absence.start_date <= period_end,
    )
    if exclude_absence_id is not None:
        query = query.filter(Absence.id != exclude_absence_id)
    holidays = non_business_dates(db, period_start, period_end) if absence_type.counts_business_days else frozenset()
    return sum(
        count_days(a.start_date, a.end_date, absence_type.counts_business_days, holidays) for a in query.all()
    )


def _initial_allocation(db: Session, employee: Employee, absence_type: AbsenceType, period: int) -> int:
    if absence_type.quota_rule is not None:
        rule = SeniorityQuotaRule.model_validate(absence_type.quota_rule)
        # El proporcional cuenta dias habiles desde el ingreso hasta la fecha de referencia del periodo.
        reference = date(period, rule.seniority_reference.month, rule.seniority_reference.day)
        holidays = non_business_dates(db, employee.hire_date, reference) if employee.hire_date <= reference else frozenset()
        return vacation_days(employee.hire_date, period, rule, holidays)
    return absence_type.annual_days


def _balance_row(db: Session, employee: Employee, absence_type: AbsenceType, period: int) -> LeaveBalance:
    """Fila de saldo del periodo. Se crea al primer uso y nunca se pisa una fila existente
    (puede haber sido ajustada a mano por RRHH)."""
    row = (
        db.query(LeaveBalance)
        .filter(
            LeaveBalance.employee_id == employee.id,
            LeaveBalance.absence_type_id == absence_type.id,
            LeaveBalance.year == period,
        )
        .first()
    )
    if row is None:
        row = LeaveBalance(
            employee_id=employee.id,
            absence_type_id=absence_type.id,
            year=period,
            allocated_days=_initial_allocation(db, employee, absence_type, period),
        )
        db.add(row)
        db.flush()
    return row


def _allocated_days(db: Session, employee: Employee, absence_type: AbsenceType, period: int) -> int:
    return _balance_row(db, employee, absence_type, period).allocated_days


def adjust_balance(
    db: Session, employee: Employee, absence_type: AbsenceType, reference_date: date, allocated_days: int
) -> dict:
    """Ajuste manual de RRHH: fija los dias asignados del periodo y marca la fila como ajustada,
    para que ningun recalculo automatico la pise."""
    if not has_quota(absence_type):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Este tipo de ausencia no tiene cupo")
    row = _balance_row(db, employee, absence_type, type_period(absence_type, reference_date))
    row.allocated_days = allocated_days
    row.manually_adjusted = True
    db.flush()
    return get_balance(db, employee, absence_type, reference_date)


def recalculate_seniority_balances(db: Session, employee: Employee, today: date) -> None:
    """Recalcula los saldos por antiguedad (vacaciones) de los periodos NO cerrados -es decir, que no
    terminaron antes de `today`- salvo los ajustados manualmente. Se usa al editar hire_date."""
    rows = (
        db.query(LeaveBalance)
        .filter(LeaveBalance.employee_id == employee.id, LeaveBalance.manually_adjusted.is_(False))
        .all()
    )
    for row in rows:
        absence_type = row.absence_type
        if absence_type.quota_rule is None:
            continue
        _, period_end = period_bounds(row.year, absence_type.period_start_month, absence_type.period_start_day)
        if period_end >= today:
            row.allocated_days = _initial_allocation(db, employee, absence_type, row.year)
    db.flush()


def get_balance(
    db: Session,
    employee: Employee,
    absence_type: AbsenceType,
    reference_date: date,
    exclude_absence_id: int | None = None,
) -> dict:
    """Saldo del empleado para el periodo que contiene `reference_date`.
    Los dias usados se calculan desde las ausencias, no se guardan."""
    period = type_period(absence_type, reference_date)
    start, end = period_bounds(period, absence_type.period_start_month, absence_type.period_start_day)

    quota = has_quota(absence_type)
    allocated = _allocated_days(db, employee, absence_type, period) if quota else None
    used = used_days(db, employee.id, absence_type, start, end, exclude_absence_id)
    warnings = (
        missing_holiday_warnings(db, start, end) if absence_type.counts_business_days else []
    )
    return {
        "employee_id": employee.id,
        "absence_type_id": absence_type.id,
        "absence_type_code": absence_type.code,
        "absence_type_name": absence_type.name,
        "period": period,
        "period_start": start,
        "period_end": end,
        "has_quota": quota,
        "allocated_days": allocated,
        "used_days": used,
        "available_days": allocated - used if allocated is not None else None,
        "days_per_event": absence_type.days_per_event,
        "counts_business_days": absence_type.counts_business_days,
        "warnings": warnings,
    }


def is_employee_role(user: User) -> bool:
    return user.role.name == EMPLOYEE_ROLE


def own_employee_id(user: User) -> int:
    """Empleado vinculado al usuario; error claro si el vinculo no fue cargado."""
    if user.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tu usuario no esta vinculado a un empleado. Pedile a RRHH que complete el vinculo.",
        )
    return user.employee_id


def resolve_employee_id(user: User, requested_employee_id: int) -> int:
    """Un usuario con rol Empleado solo puede operar sobre su propio empleado."""
    if not is_employee_role(user):
        return requested_employee_id
    if requested_employee_id != own_employee_id(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo podes operar sobre tus propias ausencias",
        )
    return requested_employee_id


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


@dataclass
class AbsenceCheck:
    days: int
    warnings: list[str] = field(default_factory=list)


def validate_absence(
    db: Session,
    employee: Employee,
    absence_type: AbsenceType,
    start: date,
    end: date,
    exclude_absence_id: int | None = None,
) -> AbsenceCheck:
    """Valida coherencia de fechas, superposicion y saldo. Devuelve los dias que consume la ausencia
    y los avisos (p. ej. anios sin feriados cargados).

    exclude_absence_id: ausencia que se esta editando, para que no choque ni descuente contra si misma.
    """
    if end < start:
        raise _bad_request("La fecha de fin no puede ser anterior a la fecha de inicio")
    if type_period(absence_type, start) != type_period(absence_type, end):
        raise _bad_request("La ausencia no puede abarcar dos periodos; registrala en dos tramos")

    holidays = non_business_dates(db, start, end) if absence_type.counts_business_days else frozenset()
    days = count_days(start, end, absence_type.counts_business_days, holidays)
    if days == 0:
        raise _bad_request("El rango elegido no incluye ningun dia habil (fines de semana o feriados)")

    overlap_query = db.query(Absence).filter(
        Absence.employee_id == employee.id,
        Absence.status.in_(ACTIVE_STATUSES),
        Absence.start_date <= end,
        Absence.end_date >= start,
    )
    if exclude_absence_id is not None:
        overlap_query = overlap_query.filter(Absence.id != exclude_absence_id)
    overlap = overlap_query.first()
    if overlap:
        raise _bad_request(
            f"Las fechas se superponen con otra ausencia del empleado "
            f"({overlap.start_date.isoformat()} al {overlap.end_date.isoformat()})"
        )

    if absence_type.days_per_event is not None and days > absence_type.days_per_event:
        raise _bad_request(
            f"Este tipo de ausencia permite hasta {absence_type.days_per_event} dias por evento "
            f"y se solicitaron {days}"
        )

    balance = get_balance(db, employee, absence_type, start, exclude_absence_id)
    if balance["has_quota"] and days > balance["available_days"]:
        available = balance["available_days"]
        if available < 0:
            # Puede pasar tras un cambio retroactivo (p. ej. se quito un feriado): el saldo quedo excedido.
            raise _bad_request(f"Saldo insuficiente: el saldo esta excedido por {-available} dias")
        raise _bad_request(f"Saldo insuficiente: se solicitaron {days} dias y quedan {available}")

    warnings = missing_holiday_warnings(db, start, end) if absence_type.counts_business_days else []
    return AbsenceCheck(days=days, warnings=warnings)
