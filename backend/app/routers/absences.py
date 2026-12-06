from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.roles import ABSENCE_ROLES, HR_MANAGER
from app.dependencies import require_roles
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.employee import Employee
from app.models.user import User
from app.schemas.absence import AbsenceCreate, AbsenceCreated, AbsenceRead, AbsenceUpdate
from app.schemas.absence_detail import AbsenceDetail
from app.services.absence_view import build_detail, build_read, build_reads
from app.services.absences import check_not_moved_to_past, register_absence
from app.services.balances import is_employee_role, own_employee_id, resolve_employee_id, validate_absence

router = APIRouter(prefix="/absences", tags=["Ausencias"])


@router.get("", response_model=list[AbsenceRead])
def list_absences(
    area_id: int | None = None,
    status_filter: AbsenceStatus | None = None,
    absence_type_id: int | None = None,
    employee_id: int | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    from_date: date | None = Query(default=None, alias="from", description="Con from/to: las que se superponen con el periodo"),
    to_date: date | None = Query(default=None, alias="to"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ABSENCE_ROLES)),
):
    if is_employee_role(current_user):
        # Un Empleado solo ve sus propias ausencias; pedir las de otro es un error, no un filtro vacio.
        employee_id = resolve_employee_id(current_user, employee_id or own_employee_id(current_user))

    query = db.query(Absence).join(Employee)
    if area_id:
        query = query.filter(Employee.area_id == area_id)
    if status_filter:
        query = query.filter(Absence.status == status_filter)
    if absence_type_id:
        query = query.filter(Absence.absence_type_id == absence_type_id)
    if employee_id:
        query = query.filter(Absence.employee_id == employee_id)
    if start_date:
        query = query.filter(Absence.start_date >= start_date)
    if end_date:
        query = query.filter(Absence.end_date <= end_date)
    if from_date:
        query = query.filter(Absence.end_date >= from_date)
    if to_date:
        query = query.filter(Absence.start_date <= to_date)

    return build_reads(db, current_user, query.order_by(Absence.start_date.desc()).all())


@router.post("", response_model=AbsenceCreated, status_code=status.HTTP_201_CREATED)
def create_absence(
    payload: AbsenceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ABSENCE_ROLES)),
):
    employee_id = resolve_employee_id(current_user, payload.employee_id)

    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado no encontrado")

    absence_type = db.query(AbsenceType).filter(AbsenceType.id == payload.absence_type_id).first()
    if not absence_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ausencia no encontrado")

    # Solo HR Manager, desde Gestion, puede registrar con fecha pasada (dentro del mes en curso y con nota)
    return register_absence(
        db, employee, absence_type, payload.start_date, payload.end_date, payload.reason, current_user,
        allow_late=current_user.role.name == HR_MANAGER,
        late_registration_note=payload.late_registration_note,
    )


@router.get("/{absence_id}", response_model=AbsenceDetail)
def get_absence(
    absence_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ABSENCE_ROLES)),
):
    absence = db.query(Absence).filter(Absence.id == absence_id).first()
    if not absence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ausencia no encontrada")
    resolve_employee_id(current_user, absence.employee_id)
    return build_detail(db, current_user, absence)


@router.put("/{absence_id}", response_model=AbsenceRead)
def update_absence(
    absence_id: int,
    payload: AbsenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ABSENCE_ROLES)),
):
    absence = db.query(Absence).filter(Absence.id == absence_id).first()
    if not absence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ausencia no encontrada")
    resolve_employee_id(current_user, absence.employee_id)

    if absence.status != AbsenceStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Solo se pueden editar ausencias pendientes",
        )

    changes = payload.model_dump(exclude_unset=True)
    # Los campos obligatorios no pueden quedar en null.
    for field in ("absence_type_id", "start_date", "end_date"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{field} no puede ser nulo")

    check_not_moved_to_past(absence, changes)

    absence_type_id = changes.get("absence_type_id", absence.absence_type_id)
    absence_type = db.query(AbsenceType).filter(AbsenceType.id == absence_type_id).first()
    if not absence_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ausencia no encontrado")

    validate_absence(
        db,
        absence.employee,
        absence_type,
        changes.get("start_date", absence.start_date),
        changes.get("end_date", absence.end_date),
        exclude_absence_id=absence.id,
    )

    for field, value in changes.items():
        setattr(absence, field, value)

    db.commit()
    db.refresh(absence)
    return build_read(db, current_user, absence)
