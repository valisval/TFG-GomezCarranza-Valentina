from sqlalchemy import Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Area(Base):
    """Area de la empresa a la que pertenecen los empleados."""

    __tablename__ = "areas"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)

    employees: Mapped[list["Employee"]] = relationship(back_populates="area_ref")


# El nombre es unico sin distinguir mayusculas ("Logistica" y "logistica" son la misma area).
Index("uq_area_name_lower", func.lower(Area.name), unique=True)
