from sqlalchemy import Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class LeaveBalance(Base):
    """Dias asignados a un empleado para un tipo de ausencia en un anio.

    Los dias usados no se guardan: se calculan desde las ausencias.
    """

    __tablename__ = "leave_balances"
    __table_args__ = (UniqueConstraint("employee_id", "absence_type_id", "year", name="uq_leave_balance"),)

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), nullable=False)
    employee: Mapped["Employee"] = relationship()

    absence_type_id: Mapped[int] = mapped_column(ForeignKey("absence_types.id"), nullable=False)
    absence_type: Mapped["AbsenceType"] = relationship()

    # Periodo del saldo: anio calendario, salvo en tipos con inicio de periodo distinto (vacaciones: 1/10).
    year: Mapped[int] = mapped_column(nullable=False)
    allocated_days: Mapped[int] = mapped_column(nullable=False)
    # True cuando RRHH ajusto el saldo a mano: nunca se recalcula automaticamente (p. ej. al cambiar hire_date).
    manually_adjusted: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
