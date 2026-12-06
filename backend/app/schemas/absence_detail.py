from datetime import datetime

from pydantic import BaseModel

from app.schemas.absence import AbsenceRead
from app.schemas.attachment import AttachmentRead


class AbsenceEvent(BaseModel):
    """Hecho del historial. Solo hay lo que el sistema registra: el alta y la resolucion."""

    kind: str  # "registered" | "registered_late" | "approved" | "rejected"
    at: datetime
    by_name: str
    comment: str | None = None


class AbsenceDetail(AbsenceRead):
    events: list[AbsenceEvent] = []
    # Los archivos solo se listan (con nombre) a quien puede descargarlos; el resto ve solo `has_attachments`
    attachments: list[AttachmentRead] = []
    attachments_count: int = 0
    can_validate: bool = False
    cannot_validate_message: str | None = None
    can_upload: bool = False
    can_download: bool = False
