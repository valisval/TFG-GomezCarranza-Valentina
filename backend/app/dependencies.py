from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.database import get_db
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

credentials_exception = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="No se pudo validar las credenciales",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    claims = decode_access_token(token)
    if claims is None:
        raise credentials_exception

    user = db.get(User, claims.user_id)
    # token_version distinta = token anterior a un cambio de contrasena; sin activar = no puede operar
    if user is None or not user.is_active or user.activation_pending or user.token_version != claims.version:
        raise credentials_exception

    return user


def require_roles(*allowed_roles: str):
    """Lista blanca de roles por endpoint (por nombre de rol, nunca por id).

    Cualquier otro rol, incluido "Sin rol", recibe 403.
    """

    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role.name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tenes permisos suficientes para realizar esta accion",
            )
        return current_user

    # Marca para el test que verifica que ningun endpoint quede sin lista de roles.
    dependency.allowed_roles = frozenset(allowed_roles)
    return dependency
