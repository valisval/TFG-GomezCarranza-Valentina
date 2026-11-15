import logging
import smtplib
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger(__name__)

# Bandeja en memoria del backend "memory" (la usan los tests).
outbox: list[EmailMessage] = []


def send_mail(to: str, subject: str, body: str) -> bool:
    """Envia un correo de texto segun MAIL_BACKEND. Devuelve si se envio; nunca levanta excepciones
    (un fallo de SMTP se registra en el log sin incluir el cuerpo, que contiene enlaces con token)."""
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)

    backend = settings.MAIL_BACKEND
    try:
        if backend == "memory":
            outbox.append(message)
            return True
        if backend == "console":
            if settings.ENVIRONMENT.lower() == "production":
                logger.error("MAIL_BACKEND=console no esta permitido en produccion")
                return False
            # Solo para desarrollo: el cuerpo incluye el enlace con el token
            logger.warning("MAIL (console) para %s | %s\n%s", to, subject, body)
            return True
        if not settings.SMTP_HOST:
            logger.error("No se pudo enviar el correo: SMTP_HOST no esta configurado")
            return False
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            if settings.SMTP_STARTTLS:
                smtp.starttls()
            if settings.SMTP_USER:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)
        return True
    except Exception:  # noqa: BLE001 - cualquier fallo de red/SMTP se informa solo en el log
        logger.exception("No se pudo enviar el correo a %s", to)
        return False
