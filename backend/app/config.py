from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuracion de la aplicacion, cargada desde variables de entorno (.env)."""

    # Base de datos
    DATABASE_URL: str = "postgresql://absenceflow_user:absenceflow_pass@localhost:5432/absenceflow_db"

    # Seguridad JWT
    SECRET_KEY: str = "change-this-secret-key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # General
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    ALLOWED_ORIGINS: str = "http://localhost:5173"

    # Calendario laboral. COMPANY_PROVINCE: codigo ISO 3166-2:AR de la provincia de la empresa
    # (AR-B Buenos Aires, AR-C CABA, AR-X Cordoba, ...). Los dias habiles excluyen los feriados
    # nacionales mas los de esa jurisdiccion. Vacio = solo nacionales.
    # TODO (pendiente): la provincia deberia poder definirse por empleado.
    COMPANY_PROVINCE: str | None = None
    # Desde este mes se avisa tambien si faltan los feriados del anio siguiente.
    HOLIDAY_NEXT_YEAR_WARNING_MONTH: int = 10
    TIMEZONE: str = "America/Argentina/Buenos_Aires"

    # Correo saliente (sin credenciales en el codigo). MAIL_BACKEND: "smtp" (real), "console" (solo desarrollo:
    # imprime el mail en el log) o "memory" (tests). En desarrollo se puede apuntar a Mailpit:
    # SMTP_HOST=localhost, SMTP_PORT=1025, SMTP_STARTTLS=false, sin usuario ni contrasena.
    MAIL_BACKEND: str = "smtp"
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "AbsenceFlow <no-reply@localhost>"
    SMTP_STARTTLS: bool = True
    # URL base del front, para armar los enlaces de los correos
    FRONTEND_URL: str = "http://localhost:5173"

    # Tokens de activacion de cuenta y de cambio de contrasena (un solo uso, se guarda solo el hash)
    ACTIVATION_TOKEN_HOURS: int = 72
    PASSWORD_RESET_TOKEN_MINUTES: int = 30
    # Maximo de enlaces que se pueden pedir por usuario (y por tipo) dentro de la ventana
    TOKEN_REQUESTS_MAX: int = 3
    TOKEN_REQUESTS_WINDOW_MINUTES: int = 60

    # Documentacion adjunta (certificados). Se guarda FUERA de cualquier carpeta publica y solo se descarga por un
    # endpoint con permisos. Ruta relativa = respecto de backend/. Hay que incluirla en los backups junto con la base.
    ATTACHMENTS_DIR: str = "storage/attachments"
    ATTACHMENT_MAX_MB: int = 3
    ATTACHMENTS_MAX_PER_ABSENCE: int = 3

    # Contrasena de las cuentas de demostracion (solo para `python -m app.seed_demo`; nunca en el codigo)
    DEMO_PASSWORD: str | None = None

    APP_NAME: str = "AbsenceFlow"
    API_V1_PREFIX: str = "/api/v1"

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=True)

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.ALLOWED_ORIGINS.split(",") if origin.strip()]


settings = Settings()
