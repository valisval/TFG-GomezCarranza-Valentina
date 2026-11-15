import os
import re
import uuid
from pathlib import Path

from app.config import settings

BACKEND_ROOT = Path(__file__).resolve().parents[2]
_STORED_NAME = re.compile(r"^[0-9a-f]{32}$")


class LocalStorage:
    """Almacenamiento de adjuntos en una carpeta PRIVADA (fuera de cualquier ruta publica).

    Los archivos se guardan con un nombre aleatorio y sin extension: el nombre nunca depende de lo que envia el usuario,
    asi que no hay recorrido de rutas ni se puede servir un archivo como ejecutable. Es la unica clase que toca el disco:
    cambiar a otro backend (p. ej. un bucket) es reemplazarla.
    """

    def __init__(self, base: Path):
        self.base = base

    def _ensure_dir(self) -> None:
        self.base.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.base, 0o700)
        except OSError:  # p. ej. sistemas de archivos sin permisos POSIX
            pass

    def save(self, data: bytes) -> str:
        self._ensure_dir()
        stored_name = uuid.uuid4().hex
        descriptor = os.open(self.base / stored_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
        return stored_name

    def path(self, stored_name: str) -> Path:
        if not _STORED_NAME.match(stored_name):
            raise ValueError("Nombre de archivo almacenado invalido")
        return self.base / stored_name

    def exists(self, stored_name: str) -> bool:
        return self.path(stored_name).is_file()

    def delete(self, stored_name: str) -> None:
        try:
            self.path(stored_name).unlink()
        except FileNotFoundError:
            pass


def get_storage() -> LocalStorage:
    """Se resuelve en cada uso para respetar la configuracion (ATTACHMENTS_DIR, relativa a backend/)."""
    base = Path(settings.ATTACHMENTS_DIR)
    return LocalStorage(base if base.is_absolute() else BACKEND_ROOT / base)
