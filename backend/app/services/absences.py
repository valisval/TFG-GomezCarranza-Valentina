from datetime import date

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.employee import Employee
from app.models.user import User
from app.schemas.absence import AbsenceCreated
from app.services import clock
from app.services.absence_view import build_read
from app.services.balances import validate_absence

# RRHH cierra cada mes para la liquidacion de sueldos y un mes cerrado no puede modificarse: no se registran
# ausencias con fecha de inicio anterior a hoy (zona horaria de Argentina, ver clock.today).
PAST_DATE_MESSAGE = "No se pueden registrar ausencias con fecha anterior a hoy"


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def check_registration_date(
    start: date, *, allow_late: bool = False, late_note: str | None = None, today: date | None = None
) -> str | None:
    """Valida la fecha de inicio de una ausencia nueva. Devuelve la nota de carga fuera de termino que hay que
    guardar (None si la ausencia no es retroactiva).

    allow_late: solo HR Manager desde Gestion. Puede registrar fechas pasadas dentro del mes en curso, con nota.
    today: el dia en que se carga (por defecto, hoy). seed_demo pasa el dia simulado de cada carga.
    """
    today = today or clock.today()
    if start >= today:
        return None
    if not allow_late:
        raise _bad_request(PAST_DATE_MESSAGE)
    if start < today.replace(day=1):
        raise _bad_request("Solo se pueden registrar fechas pasadas dentro del mes en curso")
    note = (late_note or "").strip()
    if not note:
        raise _bad_request("Indicá la nota de carga fuera de término para registrar una fecha pasada")
    return note


def check_not_moved_to_past(absence: Absence, changes: dict, today: date | None = None) -> None:
    """PUT: una ausencia no se puede mover al pasado ni cambiar de tipo si ya empezo (cambiaria el consumo de saldo
    de un periodo que RRHH puede haber cerrado). Editar otros campos, como el motivo o la fecha de fin, si se puede."""
    today = today or clock.today()
    new_start = changes.get("start_date", absence.start_date)
    if new_start != absence.start_date and new_start < today:
        raise _bad_request(PAST_DATE_MESSAGE)
    if changes.get("absence_type_id", absence.absence_type_id) != absence.absence_type_id and new_start < today:
        raise _bad_request("No se puede cambiar el tipo de una ausencia que ya empezó")


def register_absence(
    db: Session,
    employee: Employee,
    absence_type: AbsenceType,
    start_date: date,
    end_date: date,
    reason: str | None,
    created_by: User,
    *,
    allow_late: bool = False,
    late_registration_note: str | None = None,
) -> AbsenceCreated:
    """Valida y guarda una ausencia en estado pendiente. Lo usan POST /absences y POST /me/absences."""
    late_note = check_registration_date(start_date, allow_late=allow_late, late_note=late_registration_note)
    check = validate_absence(db, employee, absence_type, start_date, end_date)

    absence = Absence(
        employee_id=employee.id,
        absence_type_id=absence_type.id,
        start_date=start_date,
        end_date=end_date,
        reason=reason,
        late_registration_note=late_note,
        status=AbsenceStatus.PENDING,
        created_by_id=created_by.id,
    )
    db.add(absence)
    db.commit()
    db.refresh(absence)
    read = build_read(db, created_by, absence)
    return AbsenceCreated(**read.model_dump(), warnings=check.warnings)
