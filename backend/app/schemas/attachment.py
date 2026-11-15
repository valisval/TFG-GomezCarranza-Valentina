from datetime import datetime

from pydantic import BaseModel


class AttachmentRead(BaseModel):
    id: int
    filename: str
    content_type: str
    size_bytes: int
    uploaded_at: datetime
    uploaded_by_name: str
    can_delete: bool = False  # solo quien lo subio o el empleado, y mientras la ausencia siga pendiente
