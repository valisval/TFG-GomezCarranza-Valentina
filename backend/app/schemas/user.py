from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.schemas.employee import Legajo, Text100
from app.schemas.role import RoleRead


class UserBase(BaseModel):
    email: EmailStr
    full_name: str


class UserRead(UserBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    employee_id: int | None = None
    role: RoleRead


class UserAssignment(BaseModel):
    """Asignacion de rol (por nombre) y empleado a un usuario."""

    role: str
    employee_id: int | None = None


class EmployeeBrief(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    legajo: str
    first_name: str
    last_name: str
    area: str


class EmployeeProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    legajo: str
    first_name: str
    last_name: str
    area: str
    position: str
    hire_date: date


class UserMe(UserRead):
    """Perfil propio (GET /users/me): solo lectura."""

    created_at: datetime
    employee: EmployeeProfile | None = None


class UserListItem(UserRead):
    employee: EmployeeBrief | None = None
    created_at: datetime
    activation_pending: bool = False


class RoleCount(BaseModel):
    role: str
    count: int


class UsersSummary(BaseModel):
    total: int
    pending_activation: int
    by_role: list[RoleCount]


class ExistingEmployeeRef(BaseModel):
    mode: Literal["existing"]
    employee_id: int


class NewEmployeeData(BaseModel):
    """Empleado que se crea en el mismo paso; nombre, apellido y email salen del formulario del usuario."""

    mode: Literal["new"]
    legajo: Legajo
    area_id: int
    position: Text100
    hire_date: date


EmployeeLink = Annotated[ExistingEmployeeRef | NewEmployeeData, Field(discriminator="mode")]


class UserCreate(BaseModel):
    first_name: Text100
    last_name: Text100
    email: EmailStr
    role: str
    employee: EmployeeLink | None = None


class UserCreated(BaseModel):
    user: UserListItem
    # La cuenta queda "Activacion pendiente" y se envia un mail con el enlace para elegir la contrasena.
    # False si el mail no se pudo enviar: se reintenta con "Reenviar invitacion".
    invitation_sent: bool


class UserEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: Text100 | None = None
    email: EmailStr | None = None


class MailSent(BaseModel):
    message: str
    email_sent: bool
