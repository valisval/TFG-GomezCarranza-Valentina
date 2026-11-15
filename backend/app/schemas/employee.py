from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints

Text100 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Legajo = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]


class EmployeeCreate(BaseModel):
    legajo: Legajo
    first_name: Text100
    last_name: Text100
    email: EmailStr | None = None
    area_id: int
    position: Text100
    hire_date: date


class EmployeeUpdate(BaseModel):
    """El legajo no se edita. hire_date solo lo puede cambiar HR Manager."""

    model_config = ConfigDict(extra="forbid")

    first_name: Text100 | None = None
    last_name: Text100 | None = None
    email: EmailStr | None = None
    area_id: int | None = None
    position: Text100 | None = None
    hire_date: date | None = None
    is_active: bool | None = None


class EmployeeRead(BaseModel):
    """Lectura sin restricciones de formato, para no fallar con datos historicos."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    legajo: str
    first_name: str
    last_name: str
    email: str | None = None
    area_id: int
    area: str  # nombre del area
    position: str
    hire_date: date
    is_active: bool
