from datetime import date

from sqlalchemy.orm import Session

from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.employee import Employee
from app.models.user import User
from app.schemas.absence import AbsenceCreated
from app.services.absence_view import build_read
from app.services.balances import validate_absence


def register_absence(
    db: Session,
    employee: Employee,
    absence_type: AbsenceType,
    start_date: date,
    end_date: date,
    reason: str | None,
    created_by: User,
) -> AbsenceCreated:
    """Valida y guarda una ausencia en estado pendiente. Lo usan POST /absences y POST /me/absences."""
    check = validate_absence(db, employee, absence_type, start_date, end_date)

    absence = Absence(
        employee_id=employee.id,
        absence_type_id=absence_type.id,
        start_date=start_date,
        end_date=end_date,
        reason=reason,
        status=AbsenceStatus.PENDING,
        created_by_id=created_by.id,
    )
    db.add(absence)
    db.commit()
    db.refresh(absence)
    read = build_read(db, created_by, absence)
    return AbsenceCreated(**read.model_dump(), warnings=check.warnings)
