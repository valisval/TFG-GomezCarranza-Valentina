import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.services import clock
from app.services.mail import send_mail

ACTIVATION = "activation"
RESET = "reset"

ACTIVATION_PATH = "/activar-cuenta"
RESET_PATH = "/reset-password"


class TooManyRequests(Exception):
    """Se superaron los enlaces que se pueden pedir por usuario en la ventana de tiempo."""


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def _aware(moment: datetime) -> datetime:
    # SQLite devuelve fechas sin zona horaria; en la base se guardan siempre en UTC.
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _lifetime(purpose: str) -> timedelta:
    if purpose == ACTIVATION:
        return timedelta(hours=settings.ACTIVATION_TOKEN_HOURS)
    return timedelta(minutes=settings.PASSWORD_RESET_TOKEN_MINUTES)


def invalidate_pending(db: Session, user_id: int, purpose: str | None = None) -> None:
    """Marca como usados los tokens pendientes del usuario (todos, o solo los de un tipo)."""
    query = db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None)
    )
    if purpose:
        query = query.filter(PasswordResetToken.purpose == purpose)
    for token in query.all():
        token.used_at = clock.now()


def recent_requests(db: Session, user_id: int, purpose: str) -> int:
    since = clock.now() - timedelta(minutes=settings.TOKEN_REQUESTS_WINDOW_MINUTES)
    return (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user_id,
            PasswordResetToken.purpose == purpose,
            PasswordResetToken.created_at >= since,
        )
        .count()
    )


def issue_token(db: Session, user: User, purpose: str) -> str:
    """Crea un token de un solo uso (aleatorio, solo se guarda su hash) y devuelve el valor para el enlace.

    Pedir uno nuevo invalida los anteriores del mismo tipo. Levanta TooManyRequests si el usuario ya pidio
    el maximo de enlaces en la ventana configurada.
    """
    if recent_requests(db, user.id, purpose) >= settings.TOKEN_REQUESTS_MAX:
        raise TooManyRequests()

    invalidate_pending(db, user.id, purpose)
    raw_token = secrets.token_urlsafe(32)
    now = clock.now()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            purpose=purpose,
            token_hash=hash_token(raw_token),
            created_at=now,
            expires_at=now + _lifetime(purpose),
        )
    )
    db.flush()
    return raw_token


def find_valid_token(db: Session, raw_token: str) -> PasswordResetToken | None:
    """Token vigente (existente, sin usar, sin vencer) de una cuenta activa o pendiente de activacion."""
    token = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == hash_token(raw_token)).first()
    if token is None or token.used_at is not None or _aware(token.expires_at) <= clock.now():
        return None
    user = db.get(User, token.user_id)
    if user is None or not user.is_active:
        return None
    return token


def mask_email(email: str) -> str:
    """s***@dominio.com"""
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def _link(path: str, raw_token: str) -> str:
    # El token va en el fragmento (#): no se envia al servidor ni queda en logs o en el Referer.
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}#token={raw_token}"


def send_activation_mail(email: str, full_name: str, raw_token: str) -> bool:
    hours = settings.ACTIVATION_TOKEN_HOURS
    body = (
        f"Hola {full_name},\n\n"
        "Un administrador creó tu cuenta en AbsenceFlow. Para activarla y elegir tu contraseña, ingresá al "
        f"siguiente enlace (sirve una sola vez y vence en {hours} horas):\n\n"
        f"{_link(ACTIVATION_PATH, raw_token)}\n\n"
        "Si no esperabas este mensaje, podés ignorarlo.\n"
    )
    return send_mail(email, "Activá tu cuenta en AbsenceFlow", body)


def send_reset_mail(email: str, full_name: str, raw_token: str) -> bool:
    minutes = settings.PASSWORD_RESET_TOKEN_MINUTES
    body = (
        f"Hola {full_name},\n\n"
        "Recibimos un pedido para cambiar tu contraseña de AbsenceFlow. Para elegir una nueva, ingresá al "
        f"siguiente enlace (sirve una sola vez y vence en {minutes} minutos):\n\n"
        f"{_link(RESET_PATH, raw_token)}\n\n"
        "Si no lo pediste vos, ignorá este mensaje: tu contraseña no cambia.\n"
    )
    return send_mail(email, "Cambio de contraseña en AbsenceFlow", body)
