import pytest

from tests.helpers import _employee, _headers, _type, _user, create_absence, pdf_bytes, upload


def _absence(client, cast, absence_type, start="2026-03-02", end="2026-03-03", creator="anal"):
    body = {"employee_id": cast["employee"].id, "absence_type_id": absence_type.id, "start_date": start, "end_date": end}
    response = client.post("/api/v1/absences", json=body, headers=cast[creator])
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _decide(client, headers, absence_id, action, **body):
    return client.put(f"/api/v1/validations/{absence_id}/{action}", json=body, headers=headers)


# --- comentario del validador ---


def test_rejecting_requires_a_comment(client, db_session, cast):
    absence_id = _absence(client, cast, _type(db_session))
    for body in ({}, {"comment": ""}, {"comment": "   "}, {"comment": None}):
        response = _decide(client, cast["coord"], absence_id, "reject", **body)
        assert response.status_code == 400 and "motivo del rechazo" in response.json()["detail"]
    # la ausencia sigue pendiente despues de los intentos fallidos
    assert client.get(f"/api/v1/absences/{absence_id}", headers=cast["hr"]).json()["status"] == "pending"

    ok = _decide(client, cast["coord"], absence_id, "reject", comment="  Sin constancia  ")
    assert ok.status_code == 200 and ok.json()["comment"] == "Sin constancia"
    assert ok.json()["absence"]["status"] == "rejected"


def test_approving_does_not_require_a_comment_but_keeps_it_if_given(client, db_session, cast):
    absence_type = _type(db_session)
    without = _absence(client, cast, absence_type)
    with_comment = _absence(client, cast, absence_type, start="2026-04-06", end="2026-04-07")

    first = _decide(client, cast["coord"], without, "approve")
    second = _decide(client, cast["coord"], with_comment, "approve", comment="Conforme")

    assert first.status_code == 200 and first.json()["comment"] is None
    assert second.status_code == 200 and second.json()["comment"] == "Conforme"
    detail = client.get(f"/api/v1/absences/{with_comment}", headers=cast["owner"]).json()
    assert detail["decision"]["comment"] == "Conforme" and detail["decision"]["status"] == "approved"


def test_comment_is_limited_to_500_characters(client, db_session, cast):
    absence_id = _absence(client, cast, _type(db_session))
    assert _decide(client, cast["coord"], absence_id, "reject", comment="x" * 501).status_code == 422
    assert _decide(client, cast["coord"], absence_id, "reject", comment="x" * 500).status_code == 200


def test_decision_rules_still_apply(client, db_session, cast):
    absence_type = _type(db_session)
    absence_id = _absence(client, cast, absence_type)
    own = _absence(client, cast, absence_type, start="2026-04-06", end="2026-04-07", creator="coord")

    assert _decide(client, cast["anal"], absence_id, "approve").status_code == 403  # el Analista no valida
    assert _decide(client, cast["coord"], own, "approve").status_code == 403  # no valida lo que cargo
    assert _decide(client, cast["coord"], absence_id, "approve").status_code == 200
    again = _decide(client, cast["hr"], absence_id, "reject", comment="x")
    assert again.status_code == 400 and "ya fue validada" in again.json()["detail"]
    assert _decide(client, cast["coord"], 9999, "approve").status_code == 404


# --- certificado faltante ---


@pytest.fixture()
def certificate_type(db_session):
    return _type(db_session, code="enfermedad", requires_certificate=True)


def test_approving_without_certificate_needs_explicit_confirmation(client, db_session, cast, certificate_type):
    absence_id = _absence(client, cast, certificate_type)

    blocked = _decide(client, cast["coord"], absence_id, "approve")
    assert blocked.status_code == 409 and blocked.headers["X-Error-Code"] == "certificate_missing"
    assert "certificado" in blocked.json()["detail"]
    assert client.get(f"/api/v1/absences/{absence_id}", headers=cast["hr"]).json()["status"] == "pending"

    confirmed = _decide(client, cast["coord"], absence_id, "approve", confirm_missing_certificate=True)
    assert confirmed.status_code == 200 and confirmed.json()["absence"]["status"] == "approved"


def test_no_confirmation_is_needed_with_a_document_or_for_other_types_or_when_rejecting(client, db_session, cast, certificate_type):
    with_document = _absence(client, cast, certificate_type)
    assert upload(client, cast["owner"], with_document).status_code == 201
    assert _decide(client, cast["coord"], with_document, "approve").status_code == 200

    no_certificate_needed = _absence(client, cast, _type(db_session, code="mudanza"), start="2026-05-04", end="2026-05-05")
    assert _decide(client, cast["coord"], no_certificate_needed, "approve").status_code == 200

    missing = _absence(client, cast, certificate_type, start="2026-06-01", end="2026-06-02")
    assert _decide(client, cast["coord"], missing, "reject", comment="Falta certificado").status_code == 200


def test_the_missing_certificate_is_flagged_for_the_validator(client, db_session, cast, certificate_type):
    flagged = _absence(client, cast, certificate_type)
    covered = _absence(client, cast, certificate_type, start="2026-04-06", end="2026-04-07")
    upload(client, cast["owner"], covered)
    fine = _absence(client, cast, _type(db_session, code="mudanza"), start="2026-05-04", end="2026-05-05")

    rows = {row["id"]: row for row in client.get("/api/v1/validations", headers=cast["coord"]).json()}
    assert rows[flagged]["certificate_missing"] is True and rows[flagged]["has_attachments"] is False
    assert rows[covered]["certificate_missing"] is False and rows[covered]["has_attachments"] is True
    assert rows[fine]["certificate_missing"] is False
    detail = client.get(f"/api/v1/absences/{flagged}", headers=cast["coord"]).json()
    assert detail["certificate_missing"] is True


# --- listas por estado ---


def test_validation_lists_by_status(client, db_session, cast):
    absence_type = _type(db_session)
    pending = _absence(client, cast, absence_type)
    approved = _absence(client, cast, absence_type, start="2026-04-06", end="2026-04-07")
    rejected = _absence(client, cast, absence_type, start="2026-05-04", end="2026-05-05")
    _decide(client, cast["coord"], approved, "approve", comment="Ok")
    _decide(client, cast["coord"], rejected, "reject", comment="No")

    def ids(path):
        return [row["id"] for row in client.get(f"/api/v1/validations{path}", headers=cast["hr"]).json()]

    assert ids("") == [pending] and ids("?status=pending") == [pending]
    assert ids("?status=approved") == [approved] and ids("?status=rejected") == [rejected]
    row = client.get("/api/v1/validations?status=rejected", headers=cast["hr"]).json()[0]
    assert row["decision"]["comment"] == "No" and row["decision"]["validator_name"] == "Usuario"
    assert client.get("/api/v1/validations?status=otra", headers=cast["hr"]).status_code == 422
    assert client.get("/api/v1/validations?status=approved", headers=cast["anal"]).status_code == 403
