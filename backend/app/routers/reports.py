import csv
import io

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
from app.schemas.report import AbsenteeismType, AreaReportItem, EvolutionReportItem, SummaryReport
from app.services.absenteeism import calculate, monthly_evolution, resolve_period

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


@router.get("/summary", response_model=SummaryReport)
def get_summary(
    period: tuple[date, date] = Depends(_period),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Indicadores del periodo (por defecto el mes en curso, medido hasta hoy). Las validaciones pendientes y los
    empleados activos son del estado de hoy."""
    result = calculate(db, *period)
    return SummaryReport(
        period_start=result.period_start,
        period_end=result.period_end,
        effective_end=result.effective_end,
        absenteeism_rate=result.total.rate,
        absence_days=result.total.absence_days,
        available_days=result.total.available_days,
        total_absences=result.total.total_absences,
        pending_validations=db.query(func.count(Absence.id)).filter(Absence.status == AbsenceStatus.PENDING).scalar() or 0,
        active_employees=db.query(func.count(Employee.id)).filter(Employee.is_active.is_(True)).scalar() or 0,
        included_types=[AbsenteeismType(code=t.code, name=t.name) for t in result.included_types],
        excluded_types=[AbsenteeismType(code=t.code, name=t.name) for t in result.excluded_types],
    )


@router.get("/by-area", response_model=list[AreaReportItem])
def get_by_area(
    period: tuple[date, date] = Depends(_period),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    result = calculate(db, *period)
    return [
        AreaReportItem(
            area=name,
            total_absences=bucket.total_absences,
            absence_days=bucket.absence_days,
            available_days=bucket.available_days,
            absenteeism_rate=bucket.rate,
        )
        for name, bucket in sorted(result.by_area.items())
    ]


@router.get("/evolution", response_model=list[EvolutionReportItem])
def get_evolution(
    months: int = Query(default=12, ge=1, le=36, description="Cantidad de meses, hasta el mes en curso"),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """Indice de ausentismo mes a mes."""
    return [
        EvolutionReportItem(
            period=label,
            total_absences=bucket.total_absences,
            absence_days=bucket.absence_days,
            available_days=bucket.available_days,
            absenteeism_rate=bucket.rate,
        )
        for label, bucket in monthly_evolution(db, months)
    ]


@router.get("/export/csv")
def export_csv(
    period: tuple[date, date] | None = Depends(_optional_period),
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*BUSINESS_ROLES)),
):
    """CSV de ausencias. Con from y to, solo las que se superponen con ese periodo (el mismo del Dashboard); sin ellos,
    todas. Los estados salen en español."""
    query = db.query(Absence).join(Employee)
    if period:
        query = query.filter(Absence.start_date <= period[1], Absence.end_date >= period[0])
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
