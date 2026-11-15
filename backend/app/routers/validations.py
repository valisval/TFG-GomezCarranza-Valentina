from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.roles import VALIDATOR_ROLES
from app.database import get_db
from app.dependencies import require_roles
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_attachment import AbsenceAttachment
from app.models.user import User
from app.models.validation import Validation, ValidationStatus
from app.schemas.absence import AbsenceRead
from app.schemas.validation import ValidationDecision, ValidationRead
from app.services.absence_view import build_read, build_reads, validation_block

router = APIRouter(prefix="/validations", tags=["Validaciones"])

# TODO (pendiente): el Coordinador deberia validar solo las ausencias de su area (ver app/core/roles.py).


@router.get("", response_model=list[AbsenceRead])
def list_validations(
    status_filter: AbsenceStatus = Query(default=AbsenceStatus.PENDING, alias="status"),
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VALIDATOR_ROLES)),
):
    """Ausencias por estado: pendientes (por defecto, las mas proximas primero), aprobadas o rechazadas."""
    query = db.query(Absence).filter(Absence.status == status_filter)
    order = Absence.start_date.asc() if status_filter == AbsenceStatus.PENDING else Absence.start_date.desc()
    return build_reads(db, current_user, query.order_by(order).limit(limit).all())


def _resolve_validation(
    absence_id: int,
    decision: ValidationStatus,
    payload: ValidationDecision,
    db: Session,
    current_user: User,
) -> ValidationRead:
    absence = db.query(Absence).filter(Absence.id == absence_id).first()
    if not absence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ausencia no encontrada")

    # Estado pendiente, ausencia propia y ausencia que cargo el propio validador: una sola regla (absence_view)
    block = validation_block(current_user, absence)
    if block:
        raise HTTPException(status_code=block[0], detail=block[1])

    comment = (payload.comment or "").strip() or None
    if decision == ValidationStatus.REJECTED and comment is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Indica el motivo del rechazo")
    if decision == ValidationStatus.APPROVED and absence.absence_type.requires_certificate and not payload.confirm_missing_certificate:
        has_attachment = db.query(AbsenceAttachment.id).filter(AbsenceAttachment.absence_id == absence.id).first()
        if not has_attachment:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Falta el certificado de esta ausencia. Confirma para aprobarla sin certificado.",
                headers={"X-Error-Code": "certificate_missing"},
            )

    absence.status = AbsenceStatus.APPROVED if decision == ValidationStatus.APPROVED else AbsenceStatus.REJECTED
    validation = Validation(
        absence_id=absence.id,
        validator_id=current_user.id,
        status=decision,
        comment=comment,
    )
    db.add(validation)
    db.commit()
    db.refresh(validation)
    return ValidationRead(
        id=validation.id,
        status=validation.status,
        comment=validation.comment,
        validated_at=validation.validated_at,
        absence=build_read(db, current_user, absence),
    )


@router.put("/{absence_id}/approve", response_model=ValidationRead)
def approve_validation(
    absence_id: int,
    payload: ValidationDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VALIDATOR_ROLES)),
):
    return _resolve_validation(absence_id, ValidationStatus.APPROVED, payload, db, current_user)


@router.put("/{absence_id}/reject", response_model=ValidationRead)
def reject_validation(
    absence_id: int,
    payload: ValidationDecision,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*VALIDATOR_ROLES)),
):
    return _resolve_validation(absence_id, ValidationStatus.REJECTED, payload, db, current_user)
