from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.roles import ABSENCE_ROLES, ADMIN_IT, AREA_ADMIN_ROLES
from app.database import get_db
from app.dependencies import require_roles
from app.models.area import Area
from app.models.employee import Employee
from app.models.user import User
from app.schemas.area import AreaRead, AreaWrite

router = APIRouter(prefix="/areas", tags=["Areas"])


def _with_count(db: Session, area: Area) -> AreaRead:
    count = db.query(func.count(Employee.id)).filter(Employee.area_id == area.id).scalar() or 0
    return AreaRead(id=area.id, name=area.name, employee_count=count)


def _ensure_unique_name(db: Session, name: str, exclude_id: int | None = None) -> None:
    query = db.query(Area).filter(func.lower(Area.name) == name.lower())
    if exclude_id is not None:
        query = query.filter(Area.id != exclude_id)
    if query.first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un area con ese nombre")


@router.get("", response_model=list[AreaRead])
def list_areas(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*ABSENCE_ROLES, ADMIN_IT)),
):
    counts = dict(
        db.query(Employee.area_id, func.count(Employee.id)).group_by(Employee.area_id).all()
    )
    areas = db.query(Area).order_by(func.lower(Area.name)).all()
    return [AreaRead(id=a.id, name=a.name, employee_count=counts.get(a.id, 0)) for a in areas]


@router.post("", response_model=AreaRead, status_code=status.HTTP_201_CREATED)
def create_area(
    payload: AreaWrite,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*AREA_ADMIN_ROLES)),
):
    _ensure_unique_name(db, payload.name)
    area = Area(name=payload.name)
    db.add(area)
    db.commit()
    db.refresh(area)
    return _with_count(db, area)


@router.put("/{area_id}", response_model=AreaRead)
def update_area(
    area_id: int,
    payload: AreaWrite,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*AREA_ADMIN_ROLES)),
):
    area = db.get(Area, area_id)
    if not area:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Area no encontrada")
    _ensure_unique_name(db, payload.name, exclude_id=area.id)
    area.name = payload.name
    db.commit()
    db.refresh(area)
    return _with_count(db, area)


@router.delete("/{area_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_area(
    area_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*AREA_ADMIN_ROLES)),
):
    area = db.get(Area, area_id)
    if not area:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Area no encontrada")
    if _with_count(db, area).employee_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar un area que tiene empleados asignados",
        )
    db.delete(area)
    db.commit()
