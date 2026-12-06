"""Como se presenta una ausencia a cada usuario: dias calculados, estado de la documentacion, resolucion y las
reservas de privacidad (motivo y nombres de archivo de los tipos sensibles)."""

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.roles import ANALISTA, COORDINADOR, HR_MANAGER, VALIDATOR_ROLES
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_attachment import AbsenceAttachment
from app.models.user import User
from app.models.validation import Validation
from app.schemas.absence import AbsenceRead, DecisionInfo
from app.schemas.absence_detail import AbsenceDetail, AbsenceEvent
from app.schemas.attachment import AttachmentRead
from app.services.absence_days import computed_days, days_basis

# Roles que, ademas del propio empleado, ven el motivo de los tipos sensibles y descargan la documentacion
SENSITIVE_ROLES = (HR_MANAGER, COORDINADOR)
UPLOAD_ROLES = (HR_MANAGER, COORDINADOR, ANALISTA)  # registran ausencias para otras personas


def is_owner(user: User, absence: Absence) -> bool:
    return user.employee_id is not None and user.employee_id == absence.employee_id


def can_reveal(user: User, absence: Absence) -> bool:
    """Motivo de un tipo sensible y nombres de archivo: el propio empleado, HR Manager y Coordinador."""
    return is_owner(user, absence) or user.role.name in SENSITIVE_ROLES


def can_download(user: User, absence: Absence) -> bool:
    return is_owner(user, absence) or user.role.name in SENSITIVE_ROLES


def can_upload(user: User, absence: Absence) -> bool:
    return absence.status == AbsenceStatus.PENDING and (is_owner(user, absence) or user.role.name in UPLOAD_ROLES)


def validation_block(user: User, absence: Absence) -> tuple[int, str] | None:
    """Por que `user` no puede validar `absence` (codigo HTTP y mensaje), o None si puede. Una sola fuente de verdad
    para los endpoints de validacion y para el `can_validate` del detalle."""
    if user.role.name not in VALIDATOR_ROLES:
        return 403, "No tenes permisos suficientes para realizar esta accion"
    if absence.status != AbsenceStatus.PENDING:
        return 400, "La ausencia ya fue validada"
    if is_owner(user, absence):
        return 403, "No podes validar tu propia ausencia"
    if absence.created_by_id == user.id:
        return 403, "No podes validar una ausencia que cargaste vos"
    return None


def build_reads(db: Session, viewer: User, absences: list[Absence]) -> list[AbsenceRead]:
    if not absences:
        return []
    ids = [a.id for a in absences]
    days = computed_days(db, absences)
    attachment_counts = dict(
        db.query(AbsenceAttachment.absence_id, func.count(AbsenceAttachment.id))
        .filter(AbsenceAttachment.absence_id.in_(ids))
        .group_by(AbsenceAttachment.absence_id)
        .all()
    )
    decisions = {}
    for validation in (
        db.query(Validation)
        .options(joinedload(Validation.validator))
        .filter(Validation.absence_id.in_(ids))
        .order_by(Validation.validated_at)
        .all()
    ):
        decisions[validation.absence_id] = validation  # la ultima resolucion

    reads = []
    for absence in absences:
        count = attachment_counts.get(absence.id, 0)
        update = {
            "days": days[absence.id],
            "days_basis": days_basis(absence.absence_type.counts_business_days),
            "has_attachments": count > 0,
            "certificate_missing": absence.absence_type.requires_certificate and count == 0,
        }
        validation = decisions.get(absence.id)
        if validation is not None:
            update["decision"] = DecisionInfo(
                status=AbsenceStatus(validation.status.value),
                validator_name=validation.validator.full_name,
                validated_at=validation.validated_at,
                comment=validation.comment,
            )
        if absence.absence_type.is_sensitive and not can_reveal(viewer, absence):
            update.update(reason=None, reason_hidden=True)
        reads.append(AbsenceRead.model_validate(absence).model_copy(update=update))
    return reads


def build_read(db: Session, viewer: User, absence: Absence) -> AbsenceRead:
    return build_reads(db, viewer, [absence])[0]


def build_detail(db: Session, viewer: User, absence: Absence) -> AbsenceDetail:
    read = build_read(db, viewer, absence)

    # La nota de carga fuera de termino no es sensible: la ve cualquiera que pueda ver la ausencia
    events = [
        AbsenceEvent(
            kind="registered_late" if absence.late_registration_note else "registered",
            at=absence.created_at,
            by_name=absence.created_by.full_name,
            comment=absence.late_registration_note or None,
        )
    ]
    if read.decision is not None:
        events.append(
            AbsenceEvent(
                kind=read.decision.status.value,
                at=read.decision.validated_at,
                by_name=read.decision.validator_name,
                comment=read.decision.comment,
            )
        )

    download = can_download(viewer, absence)
    attachments = (
        [
            AttachmentRead(
                id=a.id,
                filename=a.original_filename,
                content_type=a.content_type,
                size_bytes=a.size_bytes,
                uploaded_at=a.uploaded_at,
                uploaded_by_name=a.uploaded_by.full_name,
                can_delete=absence.status == AbsenceStatus.PENDING and (a.uploaded_by_id == viewer.id or is_owner(viewer, absence)),
            )
            for a in sorted(absence.attachments, key=lambda item: item.uploaded_at)
        ]
        if download
        else []
    )
    block = validation_block(viewer, absence)
    return AbsenceDetail(
        **read.model_dump(),
        events=events,
        attachments=attachments,
        attachments_count=len(absence.attachments),
        can_validate=block is None,
        # Solo se explica el motivo a quien tiene rol de validador (el resto no ve el panel de decision)
        cannot_validate_message=block[1] if block and viewer.role.name in VALIDATOR_ROLES else None,
        can_upload=can_upload(viewer, absence),
        can_download=download,
    )
