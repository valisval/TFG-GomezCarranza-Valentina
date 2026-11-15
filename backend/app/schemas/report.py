from datetime import date

from pydantic import BaseModel


class AbsenteeismType(BaseModel):
    code: str
    name: str


class SummaryReport(BaseModel):
    # Periodo al que se refieren el indice y el total de ausencias
    period_start: date
    period_end: date
    effective_end: date  # hasta donde se mide (hoy, si el periodo todavia no termino)
    absenteeism_rate: float  # dias de ausencia aprobados / dias habiles disponibles x 100
    absence_days: int
    available_days: int
    total_absences: int  # pendientes y aprobadas que se superponen con el periodo
    # Estado de hoy (no dependen del periodo)
    pending_validations: int
    active_employees: int
    # Tipos que suman en el indice y tipos que no (ausencias planificadas)
    included_types: list[AbsenteeismType]
    excluded_types: list[AbsenteeismType]


class AreaReportItem(BaseModel):
    area: str
    total_absences: int
    absence_days: int = 0
    available_days: int = 0
    absenteeism_rate: float


class EvolutionReportItem(BaseModel):
    period: str  # YYYY-MM
    total_absences: int
    absence_days: int = 0
    available_days: int = 0
    absenteeism_rate: float
