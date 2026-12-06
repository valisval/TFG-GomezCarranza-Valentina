"""Indice de ausentismo = dias de ausencia aprobados / dias habiles disponibles de los empleados activos x 100.

- Dias habiles: lunes a viernes sin los feriados que excluyen dias habiles (nacionales y los de la provincia de la
  empresa), los mismos que usa el saldo de ausencias.
- Disponibles: por cada empleado ACTIVO, los dias habiles del periodo desde su fecha de ingreso (si ingreso a mitad).
- Dias de ausencia: de las ausencias APROBADAS de tipos que cuentan para el ausentismo (counts_for_absenteeism), solo los
  dias habiles que caen dentro del periodo. Una semana de vacaciones en dias corridos aportaria 5, igual que en el
  denominador (aunque las vacaciones no cuentan por defecto: son planificadas).
- Periodo en curso: se mide hasta hoy (no se diluye el indice con dias que todavia no pasaron).
- "Ausencias computables": las MISMAS ausencias que alimentan el indice (aprobadas, de tipos que cuentan, de empleados
  activos, con al menos un dia habil en el periodo). Todo lo que muestran el Dashboard y Reportes (cantidad, duracion
  promedio, distribucion por tipo, dia de inicio, resultados por area) sale de este mismo calculo, asi los numeros
  coinciden entre pantallas. Los filtros de area y tipo se aplican a todo.
"""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.area import Area
from app.models.employee import Employee
from app.services import clock
from app.services.holidays import non_business_dates

MAX_PERIOD_DAYS = 1830  # ~5 anios


def month_bounds(day: date) -> tuple[date, date]:
    first = day.replace(day=1)
    last = (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return first, last


def resolve_period(from_date: date | None, to_date: date | None, today: date | None = None) -> tuple[date, date]:
    """Periodo pedido, o el mes en curso si no se indica ninguno."""
    if from_date is None and to_date is None:
        return month_bounds(today or clock.today())
    if from_date is None or to_date is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Indica el periodo completo: from y to")
    if to_date < from_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El fin del periodo no puede ser anterior al inicio")
    if (to_date - from_date).days > MAX_PERIOD_DAYS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El periodo no puede superar los 5 anios")
    return from_date, to_date


def validate_filters(db: Session, area_id: int | None, absence_type_id: int | None) -> None:
    """Area y tipo opcionales. El tipo tiene que ser uno de los que cuentan para el indice (los planificados, como las
    vacaciones, quedan fuera de este analisis)."""
    if area_id is not None and db.get(Area, area_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Area no encontrada")
    if absence_type_id is not None:
        absence_type = db.get(AbsenceType, absence_type_id)
        if absence_type is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tipo de ausencia no encontrado")
        if not absence_type.counts_for_absenteeism:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ese tipo de ausencia no cuenta para el indice de ausentismo",
            )


@dataclass
class Bucket:
    available_days: int = 0
    absence_days: int = 0
    computable_absences: int = 0

    @property
    def rate(self) -> float:
        return round(self.absence_days / self.available_days * 100, 2) if self.available_days else 0.0

    @property
    def average_duration(self) -> float:
        """Dias habiles promedio por ausencia computable (dias perdidos / cantidad)."""
        return round(self.absence_days / self.computable_absences, 1) if self.computable_absences else 0.0


@dataclass
class TypeBucket:
    code: str
    name: str
    absences: int = 0
    absence_days: int = 0


@dataclass
class AbsenteeismResult:
    period_start: date
    period_end: date
    effective_end: date  # hasta donde se mide: min(fin del periodo, hoy)
    total: Bucket = field(default_factory=Bucket)
    by_area: dict[str, Bucket] = field(default_factory=dict)
    by_type: dict[str, TypeBucket] = field(default_factory=dict)  # por codigo de tipo
    start_weekdays: list[int] = field(default_factory=lambda: [0] * 7)  # 0 = lunes; solo las que empiezan en el periodo
    area_types: dict[str, dict[str, list[int]]] = field(default_factory=dict)  # area -> tipo -> [cantidad, dias]
    included_types: list[AbsenceType] = field(default_factory=list)
    excluded_types: list[AbsenceType] = field(default_factory=list)

    def top_type(self, area: str) -> str | None:
        """Tipo mas frecuente del area (empate: el de mas dias y, si sigue el empate, por nombre)."""
        stats = self.area_types.get(area)
        if not stats:
            return None
        return sorted(stats, key=lambda name: (-stats[name][0], -stats[name][1], name))[0]


class _BusinessDays:
    """Cuenta de dias habiles en un rango, en O(log n) sobre la lista ordenada de dias habiles del periodo."""

    def __init__(self, db: Session, start: date, end: date):
        self.days: list[date] = []
        if end >= start:
            skipped = non_business_dates(db, start, end)
            current = start
            while current <= end:
                if current.weekday() < 5 and current not in skipped:
                    self.days.append(current)
                current += timedelta(days=1)

    def count(self, low: date, high: date) -> int:
        if high < low:
            return 0
        return bisect_right(self.days, high) - bisect_left(self.days, low)


def calculate(
    db: Session,
    period_start: date,
    period_end: date,
    today: date | None = None,
    area_id: int | None = None,
    absence_type_id: int | None = None,
) -> AbsenteeismResult:
    today = today or clock.today()
    cutoff = min(period_end, today)
    result = AbsenteeismResult(period_start=period_start, period_end=period_end, effective_end=cutoff)

    types = db.query(AbsenceType).order_by(AbsenceType.name).all()
    result.included_types = [t for t in types if t.counts_for_absenteeism]
    result.excluded_types = [t for t in types if not t.counts_for_absenteeism]

    business = _BusinessDays(db, period_start, cutoff)
    active_query = db.query(Employee).options(joinedload(Employee.area_ref)).filter(Employee.is_active.is_(True))
    if area_id is not None:
        active_query = active_query.filter(Employee.area_id == area_id)
    active = active_query.all()
    active_ids = {e.id for e in active}
    for employee in active:
        bucket = result.by_area.setdefault(employee.area_ref.name, Bucket())
        available = business.count(max(period_start, employee.hire_date), cutoff)
        bucket.available_days += available
        result.total.available_days += available

    # Ausencias computables: aprobadas, de tipos que cuentan, de empleados activos (del area filtrada), recortadas al
    # periodo medido. Con tipo filtrado, solo ese tipo.
    counted_query = (
        db.query(Absence)
        .options(joinedload(Absence.employee).joinedload(Employee.area_ref), joinedload(Absence.absence_type))
        .join(AbsenceType)
        .filter(
            Absence.status == AbsenceStatus.APPROVED,
            AbsenceType.counts_for_absenteeism.is_(True),
            Absence.start_date <= cutoff,
            Absence.end_date >= period_start,
        )
    )
    if absence_type_id is not None:
        counted_query = counted_query.filter(Absence.absence_type_id == absence_type_id)
    for absence in counted_query.all():
        if absence.employee_id not in active_ids:
            continue
        days = business.count(max(absence.start_date, period_start), min(absence.end_date, cutoff))
        if days == 0:  # sin dias habiles dentro del periodo: no suma ni cuenta como ausencia
            continue
        area_name = absence.employee.area_ref.name
        bucket = result.by_area[area_name]
        for target in (bucket, result.total):
            target.absence_days += days
            target.computable_absences += 1
        type_bucket = result.by_type.setdefault(
            absence.absence_type.code, TypeBucket(absence.absence_type.code, absence.absence_type.name)
        )
        type_bucket.absences += 1
        type_bucket.absence_days += days
        stats = result.area_types.setdefault(area_name, {}).setdefault(absence.absence_type.name, [0, 0])
        stats[0] += 1
        stats[1] += days
        if period_start <= absence.start_date <= cutoff:
            result.start_weekdays[absence.start_date.weekday()] += 1
    return result


def monthly_evolution(
    db: Session,
    months: int,
    today: date | None = None,
    until: date | None = None,
    area_id: int | None = None,
    absence_type_id: int | None = None,
) -> list[tuple[str, Bucket]]:
    """Indice por mes de los ultimos `months` meses que terminan en el mes de `until` (por defecto, y como maximo,
    el mes en curso, medido hasta hoy)."""
    today = today or clock.today()
    first_of_month = min(until or today, today).replace(day=1)
    series = []
    for offset in range(months - 1, -1, -1):
        year, month = divmod(first_of_month.year * 12 + first_of_month.month - 1 - offset, 12)
        start, end = month_bounds(date(year, month + 1, 1))
        series.append((f"{year}-{month + 1:02d}", calculate(db, start, end, today, area_id, absence_type_id).total))
    return series
