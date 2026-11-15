from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AbsenceAttachment(Base):
    """Documentacion adjunta a una ausencia (certificados). El archivo vive en el almacenamiento privado
    (ATTACHMENTS_DIR) con un nombre aleatorio; aca solo hay sus metadatos."""

    __tablename__ = "absence_attachments"

    id: Mapped[int] = mapped_column(primary_key=True)

    absence_id: Mapped[int] = mapped_column(ForeignKey("absences.id", ondelete="CASCADE"), nullable=False, index=True)
    absence: Mapped["Absence"] = relationship(back_populates="attachments")

    original_filename: Mapped[str] = mapped_column(String(150), nullable=False)  # saneado, solo para mostrar
    stored_name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)  # aleatorio, nunca del usuario
    content_type: Mapped[str] = mapped_column(String(50), nullable=False)  # el detectado por contenido
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    uploaded_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    uploaded_by: Mapped["User"] = relationship()
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
