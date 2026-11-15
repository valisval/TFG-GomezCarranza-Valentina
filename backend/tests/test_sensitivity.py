import pytest

from app.seed import LEAVE_RULES
from tests.helpers import _type, upload


def _create(client, cast, absence_type, reason, creator="hr", start="2026-03-02", end="2026-03-03"):
    body = {"employee_id": cast["employee"].id, "absence_type_id": absence_type.id, "start_date": start, "end_date": end, "reason": reason}
    response = client.post("/api/v1/absences", json=body, headers=cast[creator])
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture()
def sensitive(db_session):
    return _type(db_session, code="enfermedad", is_sensitive=True)


def test_seed_marks_health_types_as_sensitive_and_nothing_else():
    assert {code for code, rule in LEAVE_RULES.items() if rule["is_sensitive"]} == {"enfermedad", "art"}


def test_analyst_does_not_see_the_reason_of_sensitive_types_but_sees_the_rest(client, db_session, cast, sensitive):
    normal = _type(db_session, code="mudanza")
    sick = _create(client, cast, sensitive, "Diagnostico reservado")
    moving = _create(client, cast, normal, "Mudanza familiar", start="2026-04-06", end="2026-04-07")

    detail = client.get(f"/api/v1/absences/{sick}", headers=cast["anal"]).json()
    assert detail["reason"] is None and detail["reason_hidden"] is True
    listed = {row["id"]: row for row in client.get("/api/v1/absences", headers=cast["anal"]).json()}
    assert listed[sick]["reason"] is None and listed[sick]["reason_hidden"] is True
    assert listed[moving]["reason"] == "Mudanza familiar" and listed[moving]["reason_hidden"] is False
    assert client.get(f"/api/v1/absences/{moving}", headers=cast["anal"]).json()["reason"] == "Mudanza familiar"


@pytest.mark.parametrize("role", ["owner", "hr", "coord"])
def test_owner_hr_and_coordinator_see_the_reason(client, db_session, cast, sensitive, role):
    absence_id = _create(client, cast, sensitive, "Diagnostico reservado")
    detail = client.get(f"/api/v1/absences/{absence_id}", headers=cast[role]).json()
    assert detail["reason"] == "Diagnostico reservado" and detail["reason_hidden"] is False


def test_the_owner_sees_the_reason_in_my_absences(client, db_session, cast, sensitive):
    _create(client, cast, sensitive, "Diagnostico reservado")
    rows = client.get("/api/v1/me/absences", headers=cast["owner"]).json()
    assert rows[0]["reason"] == "Diagnostico reservado"


def test_validators_see_the_reason_in_the_validation_list(client, db_session, cast, sensitive):
    _create(client, cast, sensitive, "Diagnostico reservado", creator="anal")
    for role in ("hr", "coord"):
        assert client.get("/api/v1/validations", headers=cast[role]).json()[0]["reason"] == "Diagnostico reservado"


def test_the_reserve_follows_the_flag_not_the_type_code(client, db_session, cast):
    """Un tipo con otro codigo pero is_sensitive=True se reserva igual; 'enfermedad' sin la marca no."""
    custom = _type(db_session, code="tratamiento", is_sensitive=True)
    unflagged_sick = _type(db_session, code="enfermedad", is_sensitive=False)
    reserved = _create(client, cast, custom, "Dato de salud")
    visible = _create(client, cast, unflagged_sick, "Gripe", start="2026-04-06", end="2026-04-07")
    assert client.get(f"/api/v1/absences/{reserved}", headers=cast["anal"]).json()["reason_hidden"] is True
    assert client.get(f"/api/v1/absences/{visible}", headers=cast["anal"]).json()["reason"] == "Gripe"


def test_analyst_sees_that_a_document_exists_but_not_its_name(client, db_session, cast, sensitive):
    absence_id = _create(client, cast, sensitive, "x")
    assert upload(client, cast["owner"], absence_id, name="certificado_diabetes.pdf").status_code == 201

    analyst = client.get(f"/api/v1/absences/{absence_id}", headers=cast["anal"]).json()
    assert analyst["has_attachments"] is True and analyst["attachments"] == [] and analyst["can_download"] is False
    assert "diabetes" not in str(analyst)
    for role in ("owner", "hr", "coord"):
        detail = client.get(f"/api/v1/absences/{absence_id}", headers=cast[role]).json()
        assert detail["attachments"][0]["filename"] == "certificado_diabetes.pdf" and detail["can_download"] is True
