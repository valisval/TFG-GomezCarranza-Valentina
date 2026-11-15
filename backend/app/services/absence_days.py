from sqlalchemy.orm import Session

from app.models.absence import Absence
from app.services.dates import count_days
from app.services.holidays import non_business_dates


def computed_days(db: Session, absences: list[Absence]) -> dict[int, int]:
    """Dias que consume cada ausencia, con la misma regla del saldo: habiles (sin fines de semana ni feriados) o
    corridos segun el tipo. Se cargan los feriados una sola vez para todo el conjunto."""
    if not absences:
        return {}
    first = min(a.start_date for a in absences)
    last = max(a.end_date for a in absences)
    holidays = non_business_dates(db, first, last)
    return {
        a.id: count_days(
            a.start_date,
            a.end_date,
            a.absence_type.counts_business_days,
            holidays if a.absence_type.counts_business_days else frozenset(),
        )
        for a in absences
    }


def days_basis(counts_business_days: bool) -> str:
    return "habiles" if counts_business_days else "corridos"
