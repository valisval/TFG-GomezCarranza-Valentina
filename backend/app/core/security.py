from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt
from passlib.context import CryptContext
from passlib.exc import UnknownHashError

from app.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


# Valor de hashed_password de las cuentas que todavia no se activaron: no es un hash valido, asi que
# ninguna contrasena lo verifica y nadie conoce una contrasena para esa cuenta.
UNUSABLE_PASSWORD = "!"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except (ValueError, UnknownHashError):
        return False


@dataclass(frozen=True)
class TokenClaims:
    user_id: int
    version: int


def create_access_token(user_id: int, token_version: int, expires_delta: timedelta | None = None) -> str:
    """El token identifica al usuario por id (no por email) y lleva la version de token vigente:
    cambiar o resetear la contrasena la incrementa e invalida los tokens anteriores."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode = {"sub": str(user_id), "ver": token_version, "exp": expire}
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> TokenClaims | None:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return TokenClaims(user_id=int(payload["sub"]), version=int(payload["ver"]))
    except (JWTError, KeyError, ValueError, TypeError):
        return None  # incluye tokens viejos (sub = email, sin "ver")
