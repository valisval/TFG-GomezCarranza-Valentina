from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.core.roles import ABSENCE_ROLES, ADMIN_IT, HOLIDAY_ADMIN_ROLES
from app.database import get_db
from app.dependencies import require_roles
from app.models.holiday import Holiday
from app.models.user import User
from app.schemas.holiday import HolidayCreate, HolidayRead, HolidayStatus, HolidayUpdate
from app.services import clock
from app.services.holidays import applicable_holidays, has_holidays_loaded

router = APIRouter(prefix="/holidays", tags=["Feriados"])

ALL_ROLES_WITH_ACCESS = (*ABSENCE_ROLES, ADMIN_IT)


@router.get("", response_model=list[HolidayRead])
def list_holidays(
    from_date: date = Query(alias="from"),
    to_date: date = Query(alias="to"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*ALL_ROLES_WITH_ACCESS)),
):
    """Feriados que rigen para la empresa (nacionales mas los de su provincia) en el rango, para el calendario."""
    return applicable_holidays(db, from_date, to_date)


@router.get("/manage", response_model=list[HolidayRead])
def list_holidays_for_management(
    year: int | None = None,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*HOLIDAY_ADMIN_ROLES)),
):
    """Todos los feriados del anio, de cualquier jurisdiccion."""
    year = year or clock.today().year
    return (
        db.query(Holiday)
        .filter(Holiday.date >= date(year, 1, 1), Holiday.date <= date(year, 12, 31))
        .order_by(Holiday.date, Holiday.jurisdiction)
        .all()
    )


@router.get("/status", response_model=HolidayStatus)
def holidays_status(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*HOLIDAY_ADMIN_ROLES)),
):
    """Anios sin feriados cargados (para el banner de Administrador IT)."""
    today = clock.today()
    years = [today.year]
    # A partir del mes configurado (1/10 por defecto) tambien se avisa por el anio siguiente.
    if today.month >= settings.HOLIDAY_NEXT_YEAR_WARNING_MONTH:
        years.append(today.year + 1)
    return HolidayStatus(
        year=today.year,
        missing_years=[year for year in years if not has_holidays_loaded(db, year)],
        company_province=settings.COMPANY_PROVINCE,
    )


CLOSED_MONTH_MESSAGE = "Los feriados de meses ya cerrados no se pueden modificar"


def _ensure_month_is_open(*days: date) -> None:
    """Los meses anteriores al actual ya se liquidaron: crear, mover o borrar un feriado ahi cambiaria saldos
    retroactivamente. Se pueden tocar los del mes en curso y los futuros."""
    first_open_day = clock.today().replace(day=1)
    if any(day < first_open_day for day in days):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=CLOSED_MONTH_MESSAGE)


def _ensure_unique(db: Session, day: date, jurisdiction: str | None, exclude_id: int | None = None) -> None:
    query = db.query(Holiday).filter(
        Holiday.date == day, func.coalesce(Holiday.jurisdiction, "") == (jurisdiction or "")
    )
    if exclude_id is not None:
        query = query.filter(Holiday.id != exclude_id)
    if query.first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un feriado en esa fecha para esa jurisdiccion",
        )


@router.post("", response_model=HolidayRead, status_code=status.HTTP_201_CREATED)
def create_holiday(
    payload: HolidayCreate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*HOLIDAY_ADMIN_ROLES)),
):
    _ensure_month_is_open(payload.date)
    _ensure_unique(db, payload.date, payload.jurisdiction)
    holiday = Holiday(**payload.model_dump())
    db.add(holiday)
    db.commit()
    db.refresh(holiday)
    return holiday


@router.put("/{holiday_id}", response_model=HolidayRead)
def update_holiday(
    holiday_id: int,
    payload: HolidayUpdate,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*HOLIDAY_ADMIN_ROLES)),
):
    holiday = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if not holiday:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feriado no encontrado")

    changes = payload.model_dump(exclude_unset=True)
    for field in ("date", "name", "kind", "excludes_business_days"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{field} no puede ser nulo")

    _ensure_month_is_open(holiday.date, changes.get("date", holiday.date))
    _ensure_unique(
        db,
        changes.get("date", holiday.date),
        changes["jurisdiction"] if "jurisdiction" in changes else holiday.jurisdiction,
        exclude_id=holiday.id,
    )
    for field, value in changes.items():
        setattr(holiday, field, value)
    db.commit()
    db.refresh(holiday)
    return holiday


@router.delete("/{holiday_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_holiday(
    holiday_id: int,
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*HOLIDAY_ADMIN_ROLES)),
):
    holiday = db.query(Holiday).filter(Holiday.id == holiday_id).first()
    if not holiday:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feriado no encontrado")
    _ensure_month_is_open(holiday.date)
    db.delete(holiday)
    db.commit()
