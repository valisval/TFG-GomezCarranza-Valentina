from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.absence import LATE_NOTE_MAX_LENGTH, AbsenceStatus
from app.schemas.employee import EmployeeRead


class AbsenceTypeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    requires_certificate: bool
    annual_days: int | None = None
    days_per_event: int | None = None
    counts_business_days: bool = True
    period_start_month: int = 1
    period_start_day: int = 1
    is_sensitive: bool = False
    counts_for_absenteeism: bool = True


class AbsenceBase(BaseModel):
    employee_id: int
    absence_type_id: int
    start_date: date
    end_date: date
    reason: str | None = None
    # Solo la usa HR Manager al registrar con fecha pasada (obligatoria en ese caso); se ignora en el resto.
    late_registration_note: str | None = Field(default=None, max_length=LATE_NOTE_MAX_LENGTH)


class AbsenceCreate(AbsenceBase):
    pass


class AbsenceUpdate(BaseModel):
    """El estado no se edita aca: solo cambia mediante el flujo de validaciones."""

    model_config = ConfigDict(extra="forbid")

    absence_type_id: int | None = None
    start_date: date | None = None
    end_date: date | None = None
    reason: str | None = None


class DecisionInfo(BaseModel):
    """Resolucion de una ausencia (aprobada o rechazada)."""

    status: AbsenceStatus
    validator_name: str
    validated_at: datetime
    comment: str | None = None


class AbsenceRead(AbsenceBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: AbsenceStatus
    created_at: datetime
    employee: EmployeeRead
    absence_type: AbsenceTypeRead

    # Calculados (no se guardan)
    days: int | None = None  # dias que consume, segun la regla del tipo (habiles o corridos)
    days_basis: str | None = None  # "habiles" | "corridos"
    reason_hidden: bool = False  # el motivo de un tipo sensible se oculta a quien no corresponde
    has_attachments: bool = False
    certificate_missing: bool = False  # el tipo exige certificado y no hay ninguno adjunto
    decision: DecisionInfo | None = None


class AbsenceCreated(AbsenceRead):
    """Respuesta al registrar: la ausencia mas avisos (p. ej. anios sin feriados cargados)."""

    warnings: list[str] = []


class MeAbsenceCreate(BaseModel):
    """Alta de una ausencia propia: el empleado sale del token."""

    absence_type_id: int
    start_date: date
    end_date: date
    reason: str | None = None
