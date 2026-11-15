from sqlalchemy import JSON, Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AbsenceType(Base):
    """Tipos de ausencia: enfermedad, vacaciones, ART, licencia, etc."""

    __tablename__ = "absence_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    requires_certificate: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Cupo anual de dias por empleado (None = sin cupo anual).
    annual_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Maximo de dias por evento, para licencias como fallecimiento (None = sin tope por evento).
    days_per_event: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # True = dias habiles (excluye sabados y domingos); False = dias corridos.
    counts_business_days: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")

    # Inicio del periodo del saldo: 1/1 = anio calendario; vacaciones arranca el 1/10.
    period_start_month: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    period_start_day: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    # Tipo sensible (p. ej. salud): el motivo y los nombres de archivo se ocultan a quien no sea el propio empleado,
    # HR Manager o Coordinador.
    is_sensitive: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    # Si cuenta en el indice de ausentismo (las ausencias planificadas, como vacaciones, no).
    counts_for_absenteeism: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    # Regla de cupo calculado (p. ej. vacaciones por antiguedad). None = cupo fijo (annual_days).
    # Ver app.services.vacations.SeniorityQuotaRule.
    quota_rule: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    absences: Mapped[list["Absence"]] = relationship(back_populates="absence_type")
