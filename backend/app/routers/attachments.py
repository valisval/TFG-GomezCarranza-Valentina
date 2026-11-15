import logging
from datetime import datetime, timezone
import hashlib

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.core.roles import ABSENCE_ROLES, ADMIN_IT
from app.database import get_db
from app.dependencies import require_roles
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_attachment import AbsenceAttachment
from app.models.user import User
from app.schemas.attachment import AttachmentRead
from app.services.absence_view import UPLOAD_ROLES, can_download, is_owner
from app.services.attachments import check_upload, sanitize_filename
from app.services.storage import get_storage

logger = logging.getLogger("app.attachments")

# Por rol entran todos los que tienen cuenta con rol; los permisos reales son por ausencia (ver absence_view).
router = APIRouter(prefix="/absences/{absence_id}/attachments", tags=["Documentacion adjunta"])
ATTACHMENT_ROLES = (*ABSENCE_ROLES, ADMIN_IT)


def _absence(db: Session, absence_id: int) -> Absence:
    absence = db.get(Absence, absence_id)
    if not absence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ausencia no encontrada")
    return absence


def _read(attachment: AbsenceAttachment) -> AttachmentRead:
    return AttachmentRead(
        id=attachment.id,
        filename=attachment.original_filename,
        content_type=attachment.content_type,
        size_bytes=attachment.size_bytes,
        uploaded_at=attachment.uploaded_at,
        uploaded_by_name=attachment.uploaded_by.full_name,
        can_delete=True,  # lo acaba de subir quien consulta
    )


@router.post("", response_model=AttachmentRead, status_code=status.HTTP_201_CREATED)
def upload_attachment(
    absence_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ATTACHMENT_ROLES)),
):
    """Adjunta un PDF, JPG o PNG (hasta ATTACHMENT_MAX_MB). El tipo se verifica por el contenido real del archivo."""
    absence = _absence(db, absence_id)
    if not (is_owner(current_user, absence) or current_user.role.name in UPLOAD_ROLES):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tenes permisos para adjuntar documentacion a esta ausencia")
    if absence.status != AbsenceStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Solo se puede adjuntar documentacion a ausencias pendientes")
    if len(absence.attachments) >= settings.ATTACHMENTS_MAX_PER_ABSENCE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Una ausencia admite hasta {settings.ATTACHMENTS_MAX_PER_ABSENCE} archivos",
        )

    checked = check_upload(file)
    storage = get_storage()
    stored_name = storage.save(checked.data)
    attachment = AbsenceAttachment(
        absence_id=absence.id,
        original_filename=sanitize_filename(file.filename, checked.content_type),
        stored_name=stored_name,
        content_type=checked.content_type,
        size_bytes=checked.size_bytes,
        sha256=hashlib.sha256(checked.data).hexdigest(),
        uploaded_by_id=current_user.id,
        uploaded_at=datetime.now(timezone.utc),
    )
    try:
        db.add(attachment)
        db.commit()
    except Exception:
        db.rollback()
        storage.delete(stored_name)  # no queda un archivo huerfano
        raise
    db.refresh(attachment)
    return _read(attachment)


@router.get("/{attachment_id}")
def download_attachment(
    absence_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ATTACHMENT_ROLES)),
):
    """Descarga controlada: solo el propio empleado, HR Manager y Coordinador. Siempre como adjunto (nunca se
    muestra dentro de la pagina) y sin cache."""
    absence = _absence(db, absence_id)
    if not can_download(current_user, absence):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tenes permisos para ver la documentacion de esta ausencia")
    attachment = (
        db.query(AbsenceAttachment)
        .filter(AbsenceAttachment.id == attachment_id, AbsenceAttachment.absence_id == absence.id)
        .first()
    )
    if not attachment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo no encontrado")
    storage = get_storage()
    if not storage.exists(attachment.stored_name):
        logger.error("Falta en disco el adjunto %s de la ausencia %s", attachment.id, absence.id)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="El archivo ya no esta disponible")

    logger.info("Descarga de adjunto %s (ausencia %s) por el usuario %s", attachment.id, absence.id, current_user.id)
    return FileResponse(
        storage.path(attachment.stored_name),
        media_type=attachment.content_type,
        filename=attachment.original_filename,
        content_disposition_type="attachment",
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
    )


@router.delete("/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_attachment(
    absence_id: int,
    attachment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ATTACHMENT_ROLES)),
):
    absence = _absence(db, absence_id)
    attachment = (
        db.query(AbsenceAttachment)
        .filter(AbsenceAttachment.id == attachment_id, AbsenceAttachment.absence_id == absence.id)
        .first()
    )
    if not attachment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Archivo no encontrado")
    if not (attachment.uploaded_by_id == current_user.id or is_owner(current_user, absence)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo quien lo subio o el empleado pueden eliminarlo")
    if absence.status != AbsenceStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Solo se puede quitar documentacion de ausencias pendientes")

    stored_name = attachment.stored_name
    db.delete(attachment)
    db.commit()
    get_storage().delete(stored_name)
