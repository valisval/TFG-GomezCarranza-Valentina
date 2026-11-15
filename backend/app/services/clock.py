from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from app.config import settings


def today() -> date:
    """Fecha de hoy en la zona horaria configurada (no la del servidor)."""
    return datetime.now(ZoneInfo(settings.TIMEZONE)).date()


def now() -> datetime:
    """Instante actual en UTC (con zona horaria). Los tests lo reemplazan para simular el paso del tiempo."""
    return datetime.now(timezone.utc)
