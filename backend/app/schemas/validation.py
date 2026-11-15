from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.validation import ValidationStatus
from app.schemas.absence import AbsenceRead


class ValidationDecision(BaseModel):
    """Comentario del validador (hasta 500 caracteres): obligatorio al rechazar, opcional al aprobar."""

    comment: str | None = Field(default=None, max_length=500)
    # Para aprobar una ausencia cuyo tipo exige certificado y no lo tiene: confirmacion explicita
    confirm_missing_certificate: bool = False


class ValidationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: ValidationStatus
    comment: str | None = None
    validated_at: datetime
    absence: AbsenceRead
