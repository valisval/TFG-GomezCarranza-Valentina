import csv
import io
from dataclasses import dataclass
from datetime import date

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.roles import BUSINESS_ROLES
from app.dependencies import require_roles
from app.models.absence import Absence, AbsenceStatus
from app.models.employee import Employee
from app.models.user import User
from app.core.labels import STATUS_LABELS
from app.schemas.report import (
    AbsenteeismType,
    AreaReportItem,
    EvolutionReportItem,
    PendingVacationsReport,
    SummaryReport,
    TypeReportItem,
    ValidationTimeReport,
    ValidatorTimeItem,
    VacationAreaItem,
    WeekdayReportItem,
)
from app.services.absenteeism import calculate, monthly_evolution, resolve_period, validate_filters
from app.services.report_stats import pending_vacations, validation_time

router = APIRouter(prefix="/reports", tags=["Reportes"])


def _period(
    from_date: date | None = Query(default=None, alias="from", description="Inicio del periodo (por defecto, el mes en curso)"),
    to_date: date | None = Query(default=None, alias="to", description="Fin del periodo"),
) -> tuple[date, date]:
    return resolve_period(from_date, to_date)


def _optional_period(
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
) -> tuple[date, date] | None:
    """Para el CSV: sin from/to se exporta todo; con ellos, el periodo (se valida igual que en el Dashboard)."""
    return resolve_period(from_date, to_date) if (from_date or to_date) else None


@dataclass
class Filters:
    area_id: int | None = None
    absence_type_id: int | None = None


def _filters(
    area_id: int | None = Query(default=None, description="Solo esta area"),
    absence_type_id: int | None = Query(default=None, description="Solo este tipo (uno de los que cuentan para el indice)"),
    db: Session = Depends(get_db),
) -> Filters:
    validate_filters(db, area_id, absence_type_id)
    return Filters(area_id, absence_type_id)


@router.get("/summary", response_model=SummaryReport)
def get_summary(
    period: tuple[date, date] = Depends(_period),
    filters: Filters = Depends(_filters),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Indicadores del periodo (por defecto el mes en curso, medido hasta hoy). Las validaciones pendientes y los
    empleados activos son del estado de hoy."""
    result = calculate(db, *period, area_id=filters.area_id, absence_type_id=filters.absence_type_id)
    return SummaryReport(
        period_start=result.period_start,
        period_end=result.period_end,
        effective_end=result.effective_end,
        absenteeism_rate=result.total.rate,
        absence_days=result.total.absence_days,
        available_days=result.total.available_days,
        computable_absences=result.total.computable_absences,
        average_duration_days=result.total.average_duration,
        pending_validations=db.query(func.count(Absence.id)).filter(Absence.status == AbsenceStatus.PENDING).scalar() or 0,
        active_employees=db.query(func.count(Employee.id)).filter(Employee.is_active.is_(True)).scalar() or 0,
        included_types=[AbsenteeismType(code=t.code, name=t.name) for t in result.included_types],
        excluded_types=[AbsenteeismType(code=t.code, name=t.name) for t in result.excluded_types],
    )


@router.get("/by-area", response_model=list[AreaReportItem])
def get_by_area(
    period: tuple[date, date] = Depends(_period),
    filters: Filters = Depends(_filters),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Indice (%) por area, mas total, dias y tipo mas frecuente: sirve al grafico y a la tabla de resultados."""
    result = calculate(db, *period, area_id=filters.area_id, absence_type_id=filters.absence_type_id)
    return [
        AreaReportItem(
            area=name,
            computable_absences=bucket.computable_absences,
            absence_days=bucket.absence_days,
            available_days=bucket.available_days,
            absenteeism_rate=bucket.rate,
            top_type=result.top_type(name),
        )
        for name, bucket in sorted(result.by_area.items())
    ]


@router.get("/by-type", response_model=list[TypeReportItem])
def get_by_type(
    period: tuple[date, date] = Depends(_period),
    filters: Filters = Depends(_filters),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Distribucion de las ausencias computables por tipo (de mas a menos frecuente)."""
    result = calculate(db, *period, area_id=filters.area_id, absence_type_id=filters.absence_type_id)
    total = result.total.computable_absences
    items = sorted(result.by_type.values(), key=lambda t: (-t.absences, -t.absence_days, t.name))
    return [
        TypeReportItem(
            code=t.code,
            name=t.name,
            absences=t.absences,
            absence_days=t.absence_days,
            share_pct=round(t.absences / total * 100, 1) if total else 0.0,
        )
        for t in items
    ]


@router.get("/by-weekday", response_model=list[WeekdayReportItem])
def get_by_weekday(
    period: tuple[date, date] = Depends(_period),
    filters: Filters = Depends(_filters),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Ausencias computables por dia de la semana de inicio (lunes a domingo, siempre los 7)."""
    result = calculate(db, *period, area_id=filters.area_id, absence_type_id=filters.absence_type_id)
    return [WeekdayReportItem(weekday=day, absences=count) for day, count in enumerate(result.start_weekdays)]


@router.get("/evolution", response_model=list[EvolutionReportItem])
def get_evolution(
    months: int = Query(default=12, ge=1, le=36, description="Cantidad de meses"),
    to_date: date | None = Query(default=None, alias="to", description="Ultimo mes (por defecto y como maximo, el mes en curso)"),
    filters: Filters = Depends(_filters),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Indice de ausentismo (%) mes a mes, con los filtros de area y tipo."""
    return [
        EvolutionReportItem(
            period=label,
            computable_absences=bucket.computable_absences,
            absence_days=bucket.absence_days,
            available_days=bucket.available_days,
            absenteeism_rate=bucket.rate,
        )
        for label, bucket in monthly_evolution(
            db, months, until=to_date, area_id=filters.area_id, absence_type_id=filters.absence_type_id
        )
    ]


@router.get("/validation-time", response_model=ValidationTimeReport)
def get_validation_time(
    period: tuple[date, date] = Depends(_period),
    filters: Filters = Depends(_filters),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Dias habiles promedio entre el registro y la resolucion, de lo resuelto en el periodo; general y por validador."""
    result = validation_time(db, *period, area_id=filters.area_id, absence_type_id=filters.absence_type_id)
    return ValidationTimeReport(
        validations=result.validations,
        average_business_days=result.average_business_days,
        by_validator=[ValidatorTimeItem(**vars(item)) for item in result.by_validator],
    )


@router.get("/pending-vacations", response_model=PendingVacationsReport)
def get_pending_vacations(
    area_id: int | None = Query(default=None, description="Solo esta area"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Vacaciones pendientes de gozar por area en el periodo vigente a hoy (ignora el periodo y el tipo de los filtros)."""
    validate_filters(db, area_id, None)
    result = pending_vacations(db, area_id=area_id)
    return PendingVacationsReport(
        period_start=result.period_start,
        period_end=result.period_end,
        areas=[VacationAreaItem(**vars(area)) for area in result.areas],
        total_pending_days=sum(area.pending_days for area in result.areas),
    )


@router.get("/export/csv")
def export_csv(
    period: tuple[date, date] | None = Depends(_optional_period),
    filters: Filters = Depends(_filters),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """CSV de ausencias. Con from y to, solo las que se superponen con ese periodo (el mismo del Dashboard); sin ellos,
    todas. Respeta los filtros de area y tipo. Es un listado de todas las ausencias (con su estado, en español), no solo
    de las computables para el indice."""
    query = db.query(Absence).join(Employee)
    if period:
        query = query.filter(Absence.start_date <= period[1], Absence.end_date >= period[0])
    if filters.area_id is not None:
        query = query.filter(Employee.area_id == filters.area_id)
    if filters.absence_type_id is not None:
        query = query.filter(Absence.absence_type_id == filters.absence_type_id)
    absences = query.order_by(Absence.start_date).all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["legajo", "empleado", "area", "tipo", "inicio", "fin", "estado"])
    for absence in absences:
        writer.writerow(
            [
                absence.employee.legajo,
                f"{absence.employee.first_name} {absence.employee.last_name}",
                absence.employee.area,
                absence.absence_type.name,
                absence.start_date,
                absence.end_date,
                STATUS_LABELS[absence.status.value],
            ]
        )
    buffer.seek(0)

    filename = "reporte_ausencias.csv" if not period else f"reporte_ausencias_{period[0]}_{period[1]}.csv"
    return StreamingResponse(
        buffer,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
