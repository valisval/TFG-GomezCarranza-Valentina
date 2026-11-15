from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    PasswordChangeRequested,
    ResetPasswordRequest,
    Token,
)
from app.services import clock
from app.services.account_tokens import (
    RESET,
    TooManyRequests,
    find_valid_token,
    invalidate_pending,
    issue_token,
    mask_email,
    send_reset_mail,
)

router = APIRouter(prefix="/auth", tags=["Auth"])

# Respuesta unica de "olvide mi contrasena": igual exista o no la cuenta, para no revelar que emails estan registrados.
FORGOT_PASSWORD_MESSAGE = (
    "Si el email existe en el sistema, vas a recibir un correo con las instrucciones para elegir una nueva contrasena."
)
INVALID_LINK_MESSAGE = "El enlace no es valido o ya vencio. Pedi uno nuevo."


@router.post("/login", response_model=Token)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contrasena incorrectos",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuario inactivo")
    if user.activation_pending:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tu cuenta todavia no esta activada. Usa el enlace del correo de invitacion.",
        )

    access_token = create_access_token(user.id, user.token_version)
    return Token(access_token=access_token)


@router.post("/refresh", response_model=Token)
def refresh(current_user: User = Depends(get_current_user)):
    access_token = create_access_token(current_user.id, current_user.token_version)
    return Token(access_token=access_token)


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(payload: ForgotPasswordRequest, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    """Pide el enlace para elegir una contrasena nueva. La respuesta es siempre la misma (exista o no la cuenta,
    este inactiva o se haya superado el limite) y el correo se envia en segundo plano, para no revelar nada
    ni por el contenido ni por el tiempo de respuesta."""
    user = db.query(User).filter(func.lower(User.email) == payload.email.lower()).first()
    if user is not None and user.is_active:
        try:
            raw_token = issue_token(db, user, RESET)
            db.commit()
            background_tasks.add_task(send_reset_mail, user.email, user.full_name, raw_token)
        except TooManyRequests:
            db.rollback()  # sin correo, pero con la misma respuesta
    return MessageResponse(message=FORGOT_PASSWORD_MESSAGE)


@router.post("/request-password-change", response_model=PasswordChangeRequested)
def request_password_change(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Cambio de contrasena de quien ya inicio sesion: envia el enlace al correo de la propia cuenta."""
    try:
        raw_token = issue_token(db, current_user, RESET)
    except TooManyRequests:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Pediste demasiados cambios de contrasena. Intenta de nuevo mas tarde.",
            headers={"Retry-After": str(settings.TOKEN_REQUESTS_WINDOW_MINUTES * 60)},
        )
    db.commit()
    if not send_reset_mail(current_user.email, current_user.full_name, raw_token):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="No se pudo enviar el correo. Intenta de nuevo mas tarde.",
        )
    masked = mask_email(current_user.email)
    return PasswordChangeRequested(
        message=f"Te enviamos un correo a {masked} con las instrucciones", email_masked=masked
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Elige la contrasena con el token del correo (activacion de cuenta o cambio de contrasena).

    El token es de un solo uso; al usarlo se incrementa token_version (cierra las demas sesiones) y se
    invalidan los otros enlaces pendientes. No inicia sesion: hay que entrar con la contrasena nueva."""
    token = find_valid_token(db, payload.token)
    if token is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=INVALID_LINK_MESSAGE)

    user = db.get(User, token.user_id)
    user.hashed_password = hash_password(payload.new_password)
    user.token_version += 1
    if user.activated_at is None:
        user.activated_at = clock.now()
    invalidate_pending(db, user.id)
    db.commit()
    return MessageResponse(message="Tu contrasena quedo actualizada. Ya podes iniciar sesion.")
