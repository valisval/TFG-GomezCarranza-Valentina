from datetime import date

from sqlalchemy import Boolean, Date, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Holiday(Base):
    """Feriados y dias no laborables.

    jurisdiction: None = nacional; si no, codigo ISO 3166-2:AR de la provincia (AR-B, AR-C, AR-X, ...).
    excludes_business_days: si True, el dia no cuenta como habil al calcular dias de ausencia.
    """

    __tablename__ = "holidays"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="feriado")  # feriado | no_laborable
    jurisdiction: Mapped[str | None] = mapped_column(String(10), nullable=True)
    excludes_business_days: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


# Unica por fecha y jurisdiccion; COALESCE para que los nacionales (NULL) tampoco se dupliquen.
Index("uq_holiday_date_jurisdiction", Holiday.date, func.coalesce(Holiday.jurisdiction, ""), unique=True)
