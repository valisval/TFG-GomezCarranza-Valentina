from datetime import date

from pydantic import BaseModel


class AbsenteeismType(BaseModel):
    code: str
    name: str


class SummaryReport(BaseModel):
    # Periodo al que se refieren el indice y la cantidad de ausencias
    period_start: date
    period_end: date
    effective_end: date  # hasta donde se mide (hoy, si el periodo todavia no termino)
    absenteeism_rate: float  # dias de ausencia aprobados / dias habiles disponibles x 100
    absence_days: int  # "dias perdidos"
    available_days: int
    # Ausencias computables: las mismas que alimentan el indice (aprobadas, de tipos que cuentan, de empleados activos)
    computable_absences: int
    average_duration_days: float  # dias habiles por ausencia computable (dias perdidos / cantidad)
    # Estado de hoy (no dependen del periodo)
    pending_validations: int
    active_employees: int
    # Tipos que suman en el indice y tipos que no (ausencias planificadas)
    included_types: list[AbsenteeismType]
    excluded_types: list[AbsenteeismType]


class AreaReportItem(BaseModel):
    area: str
    computable_absences: int
    absence_days: int = 0
    available_days: int = 0
    absenteeism_rate: float
    top_type: str | None = None  # tipo mas frecuente del area en el periodo


class EvolutionReportItem(BaseModel):
    period: str  # YYYY-MM
    computable_absences: int
    absence_days: int = 0
    available_days: int = 0
    absenteeism_rate: float


class TypeReportItem(BaseModel):
    code: str
    name: str
    absences: int
    absence_days: int
    share_pct: float  # % de las ausencias computables


class WeekdayReportItem(BaseModel):
    weekday: int  # 0 = lunes ... 6 = domingo
    absences: int  # ausencias computables que EMPIEZAN ese dia de la semana dentro del periodo


class ValidatorTimeItem(BaseModel):
    validator_name: str
    validations: int
    average_business_days: float


class ValidationTimeReport(BaseModel):
    validations: int
    average_business_days: float | None  # dias habiles desde el registro hasta la resolucion
    by_validator: list[ValidatorTimeItem]


class VacationAreaItem(BaseModel):
    area: str
    employees: int
    allocated_days: int
    used_days: int
    pending_days: int


class PendingVacationsReport(BaseModel):
    period_start: date | None
    period_end: date | None
    areas: list[VacationAreaItem]
    total_pending_days: int
