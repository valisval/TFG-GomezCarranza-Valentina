from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.roles import USER_ADMIN_ROLES
from app.database import get_db
from app.dependencies import require_roles
from app.models.role import Role
from app.schemas.role import RoleRead

router = APIRouter(prefix="/roles", tags=["Roles"])


@router.get("", response_model=list[RoleRead])
def list_roles(db: Session = Depends(get_db), _current_user=Depends(require_roles(*USER_ADMIN_ROLES))):
    """Para que HR Manager e Administrador IT puedan asignar roles."""
    return db.query(Role).order_by(Role.id).all()
