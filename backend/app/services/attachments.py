import io
import re
import unicodedata
from dataclasses import dataclass

from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError

from app.config import settings

MAX_IMAGE_PIXELS = 40_000_000  # contra imagenes que ocupan poco comprimidas pero enormes al decodificar

PDF, JPEG, PNG = "application/pdf", "image/jpeg", "image/png"
EXTENSIONS = {PDF: "pdf", JPEG: "jpg", PNG: "png"}
ALLOWED_LABEL = "PDF, JPG o PNG"


@dataclass(frozen=True)
class CheckedFile:
    data: bytes
    content_type: str
    size_bytes: int


def max_bytes() -> int:
    return settings.ATTACHMENT_MAX_MB * 1024 * 1024


def read_limited(upload: UploadFile) -> bytes:
    """Lee el archivo cortando apenas supera el maximo (no se carga entero en memoria si es enorme)."""
    limit = max_bytes()
    data = upload.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"El archivo supera el maximo de {settings.ATTACHMENT_MAX_MB} MB",
        )
    return data


def detect_content_type(data: bytes) -> str:
    """Tipo REAL segun la firma del contenido; la extension y el Content-Type declarados se ignoran."""
    if data.startswith(b"%PDF-"):
        return PDF
    if data.startswith(b"\xff\xd8\xff"):
        return JPEG
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG
    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail=f"Tipo de archivo no permitido: solo {ALLOWED_LABEL} (se verifica el contenido, no la extension)",
    )


def _corrupt() -> HTTPException:
    return HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="El archivo esta danado o no es valido")


def verify_content(data: bytes, content_type: str) -> None:
    """Chequeo estructural: una cabecera correcta no alcanza."""
    if content_type == PDF:
        if b"%%EOF" not in data[-2048:] or b"obj" not in data or b"endobj" not in data:
            raise _corrupt()
        return
    expected = "JPEG" if content_type == JPEG else "PNG"
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format != expected:
                raise _corrupt()
            width, height = image.size
            if width * height > MAX_IMAGE_PIXELS:
                raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="La imagen es demasiado grande")
            image.verify()
        with Image.open(io.BytesIO(data)) as image:  # verify() invalida la imagen: se vuelve a abrir para decodificar
            image.load()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise _corrupt()


def check_upload(upload: UploadFile) -> CheckedFile:
    data = read_limited(upload)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="El archivo esta vacio")
    content_type = detect_content_type(data)
    verify_content(data, content_type)
    return CheckedFile(data=data, content_type=content_type, size_bytes=len(data))


def sanitize_filename(name: str | None, content_type: str) -> str:
    """Nombre para mostrar: sin rutas ni caracteres raros y con la extension del tipo REAL del archivo."""
    stem = (name or "").replace("\\", "/").split("/")[-1]
    stem = unicodedata.normalize("NFC", stem)
    stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", stem)  # la extension declarada no se respeta
    stem = re.sub(r"[^\w .()\-]", "", stem, flags=re.UNICODE).strip(" .-_")
    stem = re.sub(r"\s+", " ", stem)[:100] or "documento"
    return f"{stem}.{EXTENSIONS[content_type]}"
