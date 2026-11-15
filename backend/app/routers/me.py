from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.codes import VACACIONES
from app.core.roles import ABSENCE_ROLES, ADMIN_IT
from app.database import get_db
from app.dependencies import require_roles
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.employee import Employee
from app.models.user import User
from app.schemas.absence import AbsenceCreated, AbsenceRead, MeAbsenceCreate
from app.schemas.absence_detail import AbsenceDetail
from app.schemas.balance import BalanceRead
from app.schemas.me import MeEmployee, MeSummary, NextHoliday
from app.services import clock
from app.services.absence_view import build_detail, build_reads
from app.services.absences import register_absence
from app.services.balances import get_balance, own_employee_id
from app.services.holidays import applicable_holidays, has_holidays_loaded

# "Mi cuenta": el empleado sale del token, nunca del cliente. Sin employee_id vinculado devuelven 403.
router = APIRouter(prefix="/me", tags=["Mi cuenta"])

ME_ROLES = (*ABSENCE_ROLES, ADMIN_IT)  # todos los roles menos "Sin rol"


def _my_employee(db: Session, user: User) -> Employee:
    employee = db.query(Employee).filter(Employee.id == own_employee_id(user)).first()
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado vinculado no encontrado")
    return employee


@router.get("/summary", response_model=MeSummary)
def my_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ME_ROLES)),
):
    employee = _my_employee(db, current_user)
    today = clock.today()

    pending = (
        db.query(Absence)
        .filter(Absence.employee_id == employee.id, Absence.status == AbsenceStatus.PENDING)
        .count()
    )

    vacation_type = db.query(AbsenceType).filter(AbsenceType.code == VACACIONES).first()
    vacation = get_balance(db, employee, vacation_type, today) if vacation_type else None
    db.commit()  # persiste el saldo si se creo en este primer uso

    upcoming = applicable_holidays(db, today, date(today.year + 1, 12, 31))
    next_holiday = (
        NextHoliday(date=upcoming[0].date, name=upcoming[0].name, kind=upcoming[0].kind,
                    days_until=(upcoming[0].date - today).days)
        if upcoming
        else None
    )

    warnings = [] if has_holidays_loaded(db, today.year) else [
        f"No hay feriados cargados para {today.year}"
    ]
    return MeSummary(
        employee=MeEmployee.model_validate(employee),
        pending_absences=pending,
        vacation=vacation,
        next_holiday=next_holiday,
        warnings=warnings,
    )


@router.get("/balances", response_model=list[BalanceRead])
def my_balances(
    reference_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ME_ROLES)),
):
    """Saldo de cada tipo de ausencia para el periodo que contiene reference_date (por defecto hoy)."""
    employee = _my_employee(db, current_user)
    reference = reference_date or clock.today()
    balances = [
        get_balance(db, employee, absence_type, reference)
        for absence_type in db.query(AbsenceType).order_by(AbsenceType.name).all()
    ]
    db.commit()
    return balances


@router.get("/absences", response_model=list[AbsenceRead])
def my_absences(
    status_filter: AbsenceStatus | None = None,
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ME_ROLES)),
):
    """Mis ausencias; con from/to, las que se superponen con ese rango."""
    employee = _my_employee(db, current_user)
    query = db.query(Absence).filter(Absence.employee_id == employee.id)
    if status_filter:
        query = query.filter(Absence.status == status_filter)
    if from_date:
        query = query.filter(Absence.end_date >= from_date)
    if to_date:
        query = query.filter(Absence.start_date <= to_date)
    return build_reads(db, current_user, query.order_by(Absence.start_date.desc()).all())


@router.get("/absences/{absence_id}", response_model=AbsenceDetail)
def my_absence_detail(
    absence_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ME_ROLES)),
):
    """Detalle de una ausencia propia (tambien para Administrador IT, que no usa /absences)."""
    employee = _my_employee(db, current_user)
    absence = db.query(Absence).filter(Absence.id == absence_id, Absence.employee_id == employee.id).first()
    if not absence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ausencia no encontrada")
    return build_detail(db, current_user, absence)


@router.post("/absences", response_model=AbsenceCreated, status_code=status.HTTP_201_CREATED)
def create_my_absence(
    payload: MeAbsenceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ME_ROLES)),
):
    employee = _my_employee(db, current_user)
    absence_type = db.query(AbsenceType).filter(AbsenceType.id == payload.absence_type_id).first()
    if not absence_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ausencia no encontrado")
    return register_absence(
        db, employee, absence_type, payload.start_date, payload.end_date, payload.reason, current_user
    )
