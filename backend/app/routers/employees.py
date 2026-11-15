from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.roles import ABSENCE_ROLES, ADMIN_IT, BUSINESS_ROLES, EMPLEADO, HR_MANAGER, MASTER_DATA_ROLES
from app.dependencies import require_roles
from app.models.absence_type import AbsenceType
from app.models.area import Area
from app.models.employee import Employee
from app.models.user import User
from app.schemas.balance import BalanceAdjustment, BalanceRead
from app.schemas.employee import EmployeeCreate, EmployeeRead, EmployeeUpdate
from app.services import clock
from app.services.balances import (
    adjust_balance,
    get_balance,
    is_employee_role,
    own_employee_id,
    recalculate_seniority_balances,
    resolve_employee_id,
)

router = APIRouter(prefix="/employees", tags=["Empleados"])


@router.get("", response_model=list[EmployeeRead])
def list_employees(
    area_id: int | None = None,
    unlinked: bool = False,
    is_active: bool | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*BUSINESS_ROLES, EMPLEADO, ADMIN_IT)),
):
    query = db.query(Employee)
    if is_employee_role(current_user):
        # Un Empleado solo ve su propio registro, sin importar los filtros.
        query = query.filter(Employee.id == own_employee_id(current_user))
    if area_id:
        query = query.filter(Employee.area_id == area_id)
    if unlinked:
        # Solo empleados sin cuenta de usuario vinculada
        query = query.filter(~Employee.id.in_(db.query(User.employee_id).filter(User.employee_id.isnot(None))))
    if is_active is not None:
        query = query.filter(Employee.is_active == is_active)
    if search:
        like = f"%{search}%"
        query = query.filter(
            (Employee.first_name.ilike(like))
            | (Employee.last_name.ilike(like))
            | (Employee.legajo.ilike(like))
        )
    return query.order_by(Employee.last_name).all()


@router.post("", response_model=EmployeeRead, status_code=status.HTTP_201_CREATED)
def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*MASTER_DATA_ROLES)),
):
    if db.query(Employee).filter(Employee.legajo == payload.legajo).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un empleado con ese legajo")
    if not db.get(Area, payload.area_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Area no encontrada")

    employee = Employee(**payload.model_dump())
    db.add(employee)
    db.commit()
    db.refresh(employee)
    return employee


@router.get("/{employee_id}/balance", response_model=BalanceRead)
def get_employee_balance(
    employee_id: int,
    absence_type_id: int,
    reference_date: date | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ABSENCE_ROLES)),
):
    """Saldo del periodo que contiene reference_date (por defecto hoy)."""
    resolve_employee_id(current_user, employee_id)

    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado no encontrado")
    absence_type = db.query(AbsenceType).filter(AbsenceType.id == absence_type_id).first()
    if not absence_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ausencia no encontrado")

    balance = get_balance(db, employee, absence_type, reference_date or clock.today())
    db.commit()  # persiste el saldo si se creo en este primer uso
    return balance


@router.get("/{employee_id}", response_model=EmployeeRead)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*BUSINESS_ROLES, EMPLEADO, ADMIN_IT)),
):
    resolve_employee_id(current_user, employee_id)
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado no encontrado")
    return employee


@router.put("/{employee_id}/balance", response_model=BalanceRead)
def adjust_employee_balance(
    employee_id: int,
    payload: BalanceAdjustment,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(HR_MANAGER)),
):
    """Ajuste manual de saldo (solo HR Manager). Queda marcado y ningun recalculo automatico lo pisa."""
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado no encontrado")
    absence_type = db.get(AbsenceType, payload.absence_type_id)
    if not absence_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ausencia no encontrado")

    balance = adjust_balance(db, employee, absence_type, payload.reference_date or clock.today(), payload.allocated_days)
    db.commit()
    return balance


@router.put("/{employee_id}", response_model=EmployeeRead)
def update_employee(
    employee_id: int,
    payload: EmployeeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*MASTER_DATA_ROLES)),
):
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if not employee:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado no encontrado")

    changes = payload.model_dump(exclude_unset=True)
    for field in ("first_name", "last_name", "area_id", "position", "hire_date", "is_active"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{field} no puede ser nulo")
    if "area_id" in changes and not db.get(Area, changes["area_id"]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Area no encontrada")

    # Administrador IT puede cargar hire_date al crear, pero editarla despues es solo de HR Manager.
    hire_date_changed = "hire_date" in changes and changes["hire_date"] != employee.hire_date
    if hire_date_changed and current_user.role.name != HR_MANAGER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo HR Manager puede modificar la fecha de ingreso",
        )

    for field, value in changes.items():
        setattr(employee, field, value)

    if hire_date_changed:
        # Recalcula las vacaciones de los periodos no cerrados; los saldos ajustados a mano se respetan.
        recalculate_seniority_balances(db, employee, clock.today())

    db.commit()
    db.refresh(employee)
    return employee
