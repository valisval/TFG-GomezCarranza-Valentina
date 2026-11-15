from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import case, func
from sqlalchemy.orm import Session, joinedload

from app.core.roles import (
    ADMIN_IT,
    EMPLEADO,
    PRIVILEGED_ROLES,
    SIN_ROL,
    USER_ADMIN_ROLES,
)
from app.core.security import UNUSABLE_PASSWORD
from app.database import get_db
from app.dependencies import get_current_user, require_roles
from app.models.area import Area
from app.models.employee import Employee
from app.models.role import Role
from app.models.user import User
from app.services.account_tokens import (
    ACTIVATION,
    RESET,
    TooManyRequests,
    issue_token,
    send_activation_mail,
    send_reset_mail,
)
from app.schemas.user import (
    MailSent,
    NewEmployeeData,
    RoleCount,
    UserAssignment,
    UserCreate,
    UserCreated,
    UserEdit,
    UserListItem,
    UserMe,
    UsersSummary,
)

router = APIRouter(prefix="/users", tags=["Usuarios"])


@router.get("/me", response_model=UserMe)
def get_me(current_user: User = Depends(get_current_user)):
    """Perfil propio, de solo lectura. Disponible para cualquier usuario autenticado, incluido "Sin rol"."""
    return current_user


@router.get("", response_model=list[UserListItem])
def list_users(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    """Usuarios con su rol y empleado vinculado: primero los "Sin rol" (esperan que les asignen un rol) y luego
    los de activacion pendiente (todavia no eligieron su contrasena)."""
    waiting_first = case((Role.name == SIN_ROL, 0), (User.activated_at.is_(None), 1), else_=2)
    return (
        db.query(User)
        .join(Role)
        .options(joinedload(User.employee), joinedload(User.role))
        .order_by(waiting_first, User.created_at.desc(), User.id)
        .all()
    )


@router.get("/summary", response_model=UsersSummary)
def users_summary(
    db: Session = Depends(get_db),
    _current_user: User = Depends(require_roles(ADMIN_IT)),
):
    counts = dict(db.query(Role.name, func.count(User.id)).outerjoin(User, User.role_id == Role.id).group_by(Role.name).all())
    return UsersSummary(
        total=sum(counts.values()),
        pending_activation=counts.get(SIN_ROL, 0),
        by_role=[RoleCount(role=name, count=count) for name, count in sorted(counts.items())],
    )


def ensure_not_last_it_admin(db: Session, target: User, new_role_name: str) -> None:
    """No se puede quitar el rol Administrador IT al ultimo administrador IT activo."""
    if target.role.name != ADMIN_IT or new_role_name == ADMIN_IT:
        return
    other_active_admins = (
        db.query(User)
        .join(Role)
        .filter(Role.name == ADMIN_IT, User.is_active.is_(True), User.id != target.id)
        .count()
    )
    if target.is_active and other_active_admins == 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede quitar el rol al ultimo Administrador IT activo",
        )


def _ensure_can_manage(current_user: User, *role_names: str) -> None:
    """Solo Administrador IT asigna, edita o resetea cuentas con los roles privilegiados."""
    if any(name in PRIVILEGED_ROLES for name in role_names) and current_user.role.name != ADMIN_IT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo un Administrador IT puede asignar o quitar los roles Administrador IT y HR Manager",
        )


def _ensure_email_free(db: Session, email: str, exclude_id: int | None = None) -> None:
    query = db.query(User).filter(func.lower(User.email) == email.lower())
    if exclude_id is not None:
        query = query.filter(User.id != exclude_id)
    if query.first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="El email ya esta registrado")


def _too_many_requests() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail="Ya se enviaron demasiados correos a este usuario. Intenta de nuevo mas tarde.",
    )


@router.post("", response_model=UserCreated, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    """Alta de usuario. Nadie define ni conoce su contrasena: la cuenta queda "Activacion pendiente" y se envia
    un mail con un enlace (de un solo uso) para que la persona elija la suya. El empleado vinculado se elige
    entre los existentes o se crea en el mismo paso."""
    role = db.query(Role).filter(Role.name == payload.role).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rol no encontrado")
    if role.name == SIN_ROL:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Elegi un rol para el nuevo usuario")
    _ensure_can_manage(current_user, role.name)
    _ensure_email_free(db, payload.email)

    link = payload.employee
    if role.name == EMPLEADO and link is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El rol Empleado requiere un empleado vinculado",
        )

    employee = None
    if link is not None and link.mode == "existing":
        employee = db.get(Employee, link.employee_id)
        if not employee:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado no encontrado")
        if not employee.is_active:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El empleado esta inactivo")
        if db.query(User).filter(User.employee_id == employee.id).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT, detail="Ese empleado ya esta vinculado a otro usuario"
            )
    elif isinstance(link, NewEmployeeData):
        if db.query(Employee).filter(Employee.legajo == link.legajo).first():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un empleado con ese legajo")
        if not db.get(Area, link.area_id):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Area no encontrada")
        employee = Employee(
            legajo=link.legajo,
            first_name=payload.first_name,
            last_name=payload.last_name,
            email=payload.email,
            area_id=link.area_id,
            position=link.position,
            hire_date=link.hire_date,
        )
        db.add(employee)
        db.flush()

    user = User(
        email=payload.email,
        hashed_password=UNUSABLE_PASSWORD,  # ninguna contrasena la verifica hasta que se active
        full_name=f"{payload.first_name} {payload.last_name}",
        role_id=role.id,
        employee_id=employee.id if employee else None,
        activated_at=None,
    )
    db.add(user)
    db.flush()
    raw_token = issue_token(db, user, ACTIVATION)
    db.commit()  # usuario, empleado nuevo y token se guardan juntos
    db.refresh(user)

    sent = send_activation_mail(user.email, user.full_name, raw_token)
    return UserCreated(user=UserListItem.model_validate(user), invitation_sent=sent)


@router.put("/{user_id}", response_model=UserListItem)
def edit_user(
    user_id: int,
    payload: UserEdit,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    """Edita nombre y email de otro usuario (el email solo se cambia desde aca)."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No podes modificar tu propia cuenta desde la gestion de usuarios",
        )
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    _ensure_can_manage(current_user, target.role.name)

    changes = payload.model_dump(exclude_unset=True)
    for field in ("full_name", "email"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"{field} no puede ser nulo")
    if "email" in changes:
        _ensure_email_free(db, changes["email"], exclude_id=target.id)

    for field, value in changes.items():
        setattr(target, field, value)
    db.commit()
    db.refresh(target)
    return target


@router.post("/{user_id}/resend-invitation", response_model=MailSent)
def resend_invitation(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    """Reenvia el mail de activacion a una cuenta pendiente; el enlace anterior deja de valer."""
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    if not target.activation_pending:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Esta cuenta ya esta activada")
    _ensure_can_manage(current_user, target.role.name)

    try:
        raw_token = issue_token(db, target, ACTIVATION)
    except TooManyRequests:
        raise _too_many_requests()
    db.commit()
    sent = send_activation_mail(target.email, target.full_name, raw_token)
    return MailSent(
        message="Invitacion reenviada" if sent else "No se pudo enviar el correo. Intenta de nuevo mas tarde.",
        email_sent=sent,
    )


@router.post("/{user_id}/reset-password", response_model=MailSent)
def reset_user_password(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    """Envia al usuario el mail de cambio de contrasena. El administrador nunca conoce ni elige una
    contrasena; la actual y las sesiones abiertas siguen valiendo hasta que la persona use el enlace."""
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No podes resetear tu propia contrasena; pedi el cambio desde Mi perfil",
        )
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")
    if target.activation_pending:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Esta cuenta todavia no esta activada: reenvia la invitacion",
        )
    _ensure_can_manage(current_user, target.role.name)

    try:
        raw_token = issue_token(db, target, RESET)
    except TooManyRequests:
        raise _too_many_requests()
    db.commit()
    sent = send_reset_mail(target.email, target.full_name, raw_token)
    return MailSent(
        message="Correo de cambio de contrasena enviado" if sent else "No se pudo enviar el correo. Intenta de nuevo mas tarde.",
        email_sent=sent,
    )


@router.put("/{user_id}/assignment", response_model=UserListItem)
def assign_role_and_employee(
    user_id: int,
    payload: UserAssignment,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*USER_ADMIN_ROLES)),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No podes modificar tu propio rol")

    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado")

    new_role = db.query(Role).filter(Role.name == payload.role).first()
    if not new_role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rol no encontrado")

    # Solo Administrador IT asigna o quita los roles privilegiados.
    _ensure_can_manage(current_user, new_role.name, target.role.name)

    ensure_not_last_it_admin(db, target, new_role.name)

    if new_role.name == EMPLEADO and payload.employee_id is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El rol Empleado requiere un empleado vinculado",
        )
    if payload.employee_id is not None:
        if not db.query(Employee).filter(Employee.id == payload.employee_id).first():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Empleado no encontrado")
        linked = (
            db.query(User).filter(User.employee_id == payload.employee_id, User.id != target.id).first()
        )
        if linked:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ese empleado ya esta vinculado a otro usuario",
            )

    target.role_id = new_role.id
    target.employee_id = payload.employee_id
    db.commit()
    db.refresh(target)
    return target
