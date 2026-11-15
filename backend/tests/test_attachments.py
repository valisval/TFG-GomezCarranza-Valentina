import os
import stat

import pytest
from fastapi.routing import Mount

from app.config import settings
from app.main import app
from app.models.absence_attachment import AbsenceAttachment
from tests.helpers import _employee, _headers, _type, _user, image_bytes, pdf_bytes, upload

MB = 1024 * 1024


@pytest.fixture()
def absence_id(client, db_session, cast):
    absence_type = _type(db_session, code="enfermedad", requires_certificate=True)
    body = {"employee_id": cast["employee"].id, "absence_type_id": absence_type.id, "start_date": "2026-03-02", "end_date": "2026-03-03"}
    response = client.post("/api/v1/absences", json=body, headers=cast["anal"])
    assert response.status_code == 201
    return response.json()["id"]


# --- contenido real, tamano y cantidad ---


@pytest.mark.parametrize(
    "name, data, content_type, extension",
    [
        ("certificado.pdf", pdf_bytes(), "application/pdf", "pdf"),
        ("foto.png", image_bytes("PNG"), "image/png", "png"),
        ("foto.jpg", image_bytes("JPEG"), "image/jpeg", "jpg"),
        ("foto.jpeg", image_bytes("JPEG"), "image/jpeg", "jpg"),
    ],
)
def test_accepts_pdf_jpg_and_png(client, cast, absence_id, name, data, content_type, extension):
    response = upload(client, cast["owner"], absence_id, name=name, data=data, content_type="application/octet-stream")
    assert response.status_code == 201
    body = response.json()
    assert body["content_type"] == content_type and body["size_bytes"] == len(data)
    assert body["filename"].endswith(f".{extension}")


def test_the_type_is_decided_by_the_content_not_by_the_extension(client, cast, absence_id):
    response = upload(client, cast["owner"], absence_id, name="foto.pdf", data=image_bytes("PNG"), content_type="application/pdf")
    assert response.status_code == 201
    assert response.json()["content_type"] == "image/png" and response.json()["filename"] == "foto.png"


@pytest.mark.parametrize(
    "name, data, content_type, status_code",
    [
        ("falso.pdf", b"esto es solo texto", "application/pdf", 415),
        ("programa.pdf", b"MZ\x90\x00" + b"\x00" * 200, "application/pdf", 415),  # ejecutable con extension .pdf
        ("script.png", b"<script>alert(1)</script>", "image/png", 415),
        ("roto.png", b"\x89PNG\r\n\x1a\n" + b"basura" * 20, "image/png", 415),  # cabecera correcta, contenido no
        ("roto.jpg", b"\xff\xd8\xff" + b"basura" * 20, "image/jpeg", 415),
        ("cortado.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n", "application/pdf", 415),  # sin %%EOF
        ("vacio.pdf", b"", "application/pdf", 400),
    ],
)
def test_rejects_files_that_are_not_really_pdf_jpg_or_png(client, cast, absence_id, db_session, name, data, content_type, status_code):
    response = upload(client, cast["owner"], absence_id, name=name, data=data, content_type=content_type)
    assert response.status_code == status_code, response.text
    assert db_session.query(AbsenceAttachment).count() == 0
    assert not list(os.scandir(settings.ATTACHMENTS_DIR)) if os.path.isdir(settings.ATTACHMENTS_DIR) else True


def test_size_limit_is_3_mb_inclusive(client, cast, absence_id):
    at_limit = pdf_bytes(padding=3 * MB - len(pdf_bytes()))
    assert len(at_limit) == 3 * MB
    assert upload(client, cast["owner"], absence_id, data=at_limit).status_code == 201

    over = pdf_bytes(padding=3 * MB + 1 - len(pdf_bytes()))
    assert len(over) == 3 * MB + 1
    response = upload(client, cast["owner"], absence_id, data=over)
    assert response.status_code == 413 and "3 MB" in response.json()["detail"]


def test_limits_are_configurable(client, cast, absence_id, monkeypatch):
    monkeypatch.setattr(settings, "ATTACHMENT_MAX_MB", 1)
    assert upload(client, cast["owner"], absence_id, data=pdf_bytes(padding=2 * MB)).status_code == 413
    monkeypatch.setattr(settings, "ATTACHMENTS_MAX_PER_ABSENCE", 1)
    assert upload(client, cast["owner"], absence_id).status_code == 201
    assert upload(client, cast["owner"], absence_id).status_code == 400


def test_at_most_three_files_per_absence(client, cast, absence_id):
    for _ in range(3):
        assert upload(client, cast["owner"], absence_id).status_code == 201
    fourth = upload(client, cast["owner"], absence_id)
    assert fourth.status_code == 400 and "3 archivos" in fourth.json()["detail"]


# --- almacenamiento ---


def test_files_are_stored_privately_under_random_names(client, cast, absence_id, db_session):
    data = pdf_bytes()
    upload(client, cast["owner"], absence_id, name="../../etc/passwd.pdf", data=data)
    upload(client, cast["owner"], absence_id, name="<script>alert(1)</script>.pdf", data=data)

    rows = db_session.query(AbsenceAttachment).order_by(AbsenceAttachment.id).all()
    assert [r.original_filename for r in rows] == ["passwd.pdf", "script.pdf"]  # sin rutas ni etiquetas
    directory = settings.ATTACHMENTS_DIR
    stored = sorted(os.listdir(directory))
    assert len(stored) == 2 and stored == sorted(r.stored_name for r in rows)
    for name in stored:
        assert len(name) == 32 and name.isalnum() and "." not in name  # aleatorio y sin extension
        assert open(os.path.join(directory, name), "rb").read() == data
    if os.name == "posix":
        assert stat.S_IMODE(os.stat(directory).st_mode) == 0o700
        assert stat.S_IMODE(os.stat(os.path.join(directory, stored[0])).st_mode) == 0o600


def test_storage_directory_is_configurable_and_relative_paths_resolve_from_backend(monkeypatch):
    from app.services.storage import BACKEND_ROOT, get_storage

    monkeypatch.setattr(settings, "ATTACHMENTS_DIR", "storage/attachments")
    assert get_storage().base == BACKEND_ROOT / "storage" / "attachments"
    monkeypatch.setattr(settings, "ATTACHMENTS_DIR", "/tmp/otra-carpeta")
    assert str(get_storage().base) == "/tmp/otra-carpeta"


def test_a_stored_name_cannot_escape_the_directory():
    from app.services.storage import get_storage

    for bad in ("../secreto", "a/b", "..", "abc", "g" * 32):
        with pytest.raises(ValueError):
            get_storage().path(bad)


def test_no_public_route_serves_the_files(client, cast, absence_id):
    upload(client, cast["owner"], absence_id)
    stored = os.listdir(settings.ATTACHMENTS_DIR)[0]
    for path in (f"/storage/attachments/{stored}", f"/static/{stored}", f"/attachments/{stored}", f"/files/{stored}"):
        assert client.get(path).status_code == 404
    assert not any(isinstance(route, Mount) for route in app.routes)  # no hay carpetas montadas


def test_a_failed_save_leaves_no_orphan_file(client, cast, absence_id, db_session, monkeypatch):
    original_commit = db_session.commit

    def boom():
        raise RuntimeError("falla de base")

    monkeypatch.setattr(db_session, "commit", boom)
    with pytest.raises(RuntimeError):
        upload(client, cast["owner"], absence_id)
    monkeypatch.setattr(db_session, "commit", original_commit)
    assert not os.path.isdir(settings.ATTACHMENTS_DIR) or os.listdir(settings.ATTACHMENTS_DIR) == []


# --- permisos ---


@pytest.mark.parametrize(
    "role, expected",
    [("owner", 201), ("hr", 201), ("coord", 201), ("anal", 201), ("other", 403), ("it", 403)],
)
def test_upload_permissions(client, cast, absence_id, role, expected):
    assert upload(client, cast[role], absence_id).status_code == expected


def test_an_it_user_can_attach_to_their_own_absence(client, db_session, cast):
    it_employee = _employee(db_session, "E9")
    _user(db_session, "Administrador IT", "it2@test.com", employee=it_employee)
    it_headers = _headers(client, "it2@test.com")
    body = {"absence_type_id": _type(db_session, code="otro").id, "start_date": "2026-04-06", "end_date": "2026-04-07"}
    own_id = client.post("/api/v1/me/absences", json=body, headers=it_headers).json()["id"]
    assert upload(client, it_headers, own_id).status_code == 201


def test_upload_is_only_for_pending_absences_and_existing_ones(client, cast, absence_id):
    client.put(f"/api/v1/validations/{absence_id}/approve", json={"confirm_missing_certificate": True}, headers=cast["coord"])
    late = upload(client, cast["owner"], absence_id)
    assert late.status_code == 400 and "pendientes" in late.json()["detail"]
    assert upload(client, cast["owner"], 9999).status_code == 404
    assert client.post(f"/api/v1/absences/{absence_id}/attachments").status_code == 401


@pytest.mark.parametrize(
    "role, expected",
    [("owner", 200), ("hr", 200), ("coord", 200), ("anal", 403), ("it", 403), ("other", 403)],
)
def test_download_permissions(client, cast, absence_id, role, expected):
    data = pdf_bytes()
    file_id = upload(client, cast["owner"], absence_id, name="certificado.pdf", data=data).json()["id"]

    response = client.get(f"/api/v1/absences/{absence_id}/attachments/{file_id}", headers=cast[role])

    assert response.status_code == expected
    if expected == 200:
        assert response.content == data
    else:
        assert data not in response.content


def test_download_headers_force_a_download_and_forbid_caching(client, cast, absence_id):
    file_id = upload(client, cast["owner"], absence_id, name="mi certificado.pdf").json()["id"]
    response = client.get(f"/api/v1/absences/{absence_id}/attachments/{file_id}", headers=cast["hr"])
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("attachment")
    assert "mi%20certificado.pdf" in response.headers["content-disposition"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "private, no-store"


def test_download_requires_login_and_matching_absence(client, db_session, cast, absence_id):
    file_id = upload(client, cast["owner"], absence_id).json()["id"]
    assert client.get(f"/api/v1/absences/{absence_id}/attachments/{file_id}").status_code == 401
    # el archivo no se puede pedir bajo otra ausencia
    other_type = _type(db_session, code="mudanza")
    body = {"employee_id": cast["employee"].id, "absence_type_id": other_type.id, "start_date": "2026-05-04", "end_date": "2026-05-05"}
    other_absence = client.post("/api/v1/absences", json=body, headers=cast["anal"]).json()["id"]
    assert client.get(f"/api/v1/absences/{other_absence}/attachments/{file_id}", headers=cast["owner"]).status_code == 404
    assert client.get(f"/api/v1/absences/{absence_id}/attachments/9999", headers=cast["owner"]).status_code == 404


def test_download_reports_a_file_missing_on_disk(client, cast, absence_id):
    file_id = upload(client, cast["owner"], absence_id).json()["id"]
    for name in os.listdir(settings.ATTACHMENTS_DIR):
        os.remove(os.path.join(settings.ATTACHMENTS_DIR, name))
    assert client.get(f"/api/v1/absences/{absence_id}/attachments/{file_id}", headers=cast["owner"]).status_code == 404


# --- quitar archivos y estado del certificado ---


def test_delete_removes_the_row_and_the_file_only_while_pending(client, cast, absence_id, db_session):
    mine = upload(client, cast["anal"], absence_id).json()["id"]
    theirs = upload(client, cast["owner"], absence_id).json()["id"]

    assert client.delete(f"/api/v1/absences/{absence_id}/attachments/{mine}", headers=cast["other"]).status_code == 403
    assert client.delete(f"/api/v1/absences/{absence_id}/attachments/{mine}", headers=cast["coord"]).status_code == 403
    assert client.delete(f"/api/v1/absences/{absence_id}/attachments/{mine}", headers=cast["anal"]).status_code == 204  # quien lo subio
    assert client.delete(f"/api/v1/absences/{absence_id}/attachments/{theirs}", headers=cast["owner"]).status_code == 204  # el empleado
    assert db_session.query(AbsenceAttachment).count() == 0 and os.listdir(settings.ATTACHMENTS_DIR) == []
    assert client.delete(f"/api/v1/absences/{absence_id}/attachments/{theirs}", headers=cast["owner"]).status_code == 404

    kept = upload(client, cast["owner"], absence_id).json()["id"]
    client.put(f"/api/v1/validations/{absence_id}/approve", json={}, headers=cast["coord"])
    late = client.delete(f"/api/v1/absences/{absence_id}/attachments/{kept}", headers=cast["owner"])
    assert late.status_code == 400 and len(os.listdir(settings.ATTACHMENTS_DIR)) == 1


def test_certificate_status_follows_the_attachments(client, cast, absence_id):
    detail = lambda: client.get(f"/api/v1/absences/{absence_id}", headers=cast["hr"]).json()  # noqa: E731
    assert detail()["certificate_missing"] is True and detail()["can_upload"] is True

    file_id = upload(client, cast["owner"], absence_id).json()["id"]
    assert detail()["certificate_missing"] is False and detail()["attachments_count"] == 1

    client.delete(f"/api/v1/absences/{absence_id}/attachments/{file_id}", headers=cast["owner"])
    assert detail()["certificate_missing"] is True


def test_attachment_list_tells_who_can_delete_each_file(client, cast, absence_id):
    uploaded_by_analyst = upload(client, cast["anal"], absence_id).json()
    assert uploaded_by_analyst["can_delete"] is True
    upload(client, cast["owner"], absence_id)

    seen_by_owner = client.get(f"/api/v1/absences/{absence_id}", headers=cast["owner"]).json()["attachments"]
    assert [a["can_delete"] for a in seen_by_owner] == [True, True]  # el empleado puede quitar ambos
    seen_by_coordinator = client.get(f"/api/v1/absences/{absence_id}", headers=cast["coord"]).json()["attachments"]
    assert [a["can_delete"] for a in seen_by_coordinator] == [False, False]
