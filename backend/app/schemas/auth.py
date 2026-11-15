from pydantic import BaseModel, EmailStr, Field

# bcrypt solo usa los primeros 72 bytes: se rechaza mas largo en vez de truncar en silencio.
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 72


class LoginRequest(BaseModel):
    email: EmailStr
    password: str  # el login no valida longitud para no dejar afuera cuentas existentes


class ResetPasswordRequest(BaseModel):
    """Elegir la contrasena con el token recibido por correo (activacion de cuenta o cambio de contrasena)."""

    token: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class MessageResponse(BaseModel):
    message: str


class PasswordChangeRequested(BaseModel):
    message: str
    email_masked: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
