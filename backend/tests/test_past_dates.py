"""No se registran ausencias con fecha de inicio anterior a hoy (RRHH cierra cada mes para liquidar sueldos).
Unica excepcion: HR Manager desde Gestion, dentro del mes en curso y con una nota de carga fuera de termino."""

from datetime import date

import pytest

from app.models.absence import Absence, AbsenceStatus
from tests.helpers import _employee, _payload, _type

TODAY = date(2026, 3, 18)  # miercoles; el mes en curso empieza el 2026-03-01
PAST_MESSAGE = "No se pueden registrar ausencias con fecha anterior a hoy"
NOTE = "La persona avisó por teléfono después de la jornada"


@pytest.fixture(autouse=True)
def today(monkeypatch):
    from app.services import clock

    monkeypatch.setattr(clock, "today", lambda: TODAY)


@pytest.fixture()
def vac(db_session):
    return _type(db_session, code="vac", counts_business_days=False)


def post(client, headers, employee, absence_type, start, end, **extra):
    body = {**_payload(employee, absence_type, start, end), **extra}
    return client.post("/api/v1/absences", json=body, headers=headers)


# --- regla general ---


def test_today_is_allowed(client, cast, vac):
    assert post(client, cast["coord"], cast["employee"], vac, "2026-03-18", "2026-03-18").status_code == 201


def test_yesterday_is_rejected_for_every_role_but_hr(client, cast, vac):
    for role in ("coord", "anal"):
        response = post(client, cast[role], cast["employee"], vac, "2026-03-17", "2026-03-17")
        assert response.status_code == 400
        assert response.json()["detail"] == PAST_MESSAGE


def test_employee_cannot_register_the_past_for_themselves(client, cast, vac):
    body = {"absence_type_id": vac.id, "start_date": "2026-03-17", "end_date": "2026-03-17"}
    response = client.post("/api/v1/me/absences", json=body, headers=cast["owner"])
    assert response.status_code == 400
    assert response.json()["detail"] == PAST_MESSAGE
    assert client.post("/api/v1/me/absences", json={**body, "start_date": "2026-03-18", "end_date": "2026-03-18"}, headers=cast["owner"]).status_code == 201


def test_employee_cannot_use_the_late_note_to_skip_the_rule(client, cast, vac):
    body = {"absence_type_id": vac.id, "start_date": "2026-03-17", "end_date": "2026-03-17", "late_registration_note": NOTE}
    assert client.post("/api/v1/me/absences", json=body, headers=cast["owner"]).status_code == 400


def test_hr_is_strict_on_their_own_endpoint_me(client, db_session, cast, vac):
    from tests.helpers import _headers, _user

    _user(db_session, "HR Manager", "hr2@test.com", employee=_employee(db_session, "E9"))
    hr2 = _headers(client, "hr2@test.com")
    body = {"absence_type_id": vac.id, "start_date": "2026-03-17", "end_date": "2026-03-17", "late_registration_note": NOTE}
    assert client.post("/api/v1/me/absences", json=body, headers=hr2).status_code == 400


# --- excepcion de HR Manager ---


def test_hr_can_register_a_past_date_within_the_current_month_with_note(client, cast, vac):
    response = post(client, cast["hr"], cast["employee"], vac, "2026-03-16", "2026-03-17", late_registration_note=f"  {NOTE}  ")
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["late_registration_note"] == NOTE  # sin espacios sobrantes
    assert body["status"] == "pending"


def test_hr_can_register_the_first_day_of_the_month(client, cast, vac):
    response = post(client, cast["hr"], cast["employee"], vac, "2026-03-01", "2026-03-02", late_registration_note=NOTE)
    assert response.status_code == 201, response.text


def test_hr_past_date_needs_a_note(client, cast, vac):
    for extra in ({}, {"late_registration_note": ""}, {"late_registration_note": "   "}):
        response = post(client, cast["hr"], cast["employee"], vac, "2026-03-16", "2026-03-16", **extra)
        assert response.status_code == 400
        assert "nota" in response.json()["detail"]


def test_hr_cannot_go_back_before_the_current_month(client, cast, vac):
    response = post(client, cast["hr"], cast["employee"], vac, "2026-02-27", "2026-03-02", late_registration_note=NOTE)
    assert response.status_code == 400
    assert response.json()["detail"] == "Solo se pueden registrar fechas pasadas dentro del mes en curso"


def test_note_is_limited_to_500_characters(client, cast, vac):
    response = post(client, cast["hr"], cast["employee"], vac, "2026-03-16", "2026-03-16", late_registration_note="x" * 501)
    assert response.status_code == 422
    assert post(client, cast["hr"], cast["employee"], vac, "2026-03-16", "2026-03-16", late_registration_note="x" * 500).status_code == 201


def test_note_is_not_stored_when_the_absence_is_not_late(client, cast, vac):
    response = post(client, cast["hr"], cast["employee"], vac, "2026-03-20", "2026-03-20", late_registration_note=NOTE)
    assert response.status_code == 201
    assert response.json()["late_registration_note"] is None


# --- la nota en el historial ---


def test_late_note_shows_in_the_history_for_everyone_who_sees_the_absence(client, db_session, cast):
    sensitive = _type(db_session, code="sens", is_sensitive=True, counts_business_days=False)
    created = post(client, cast["hr"], cast["employee"], sensitive, "2026-03-16", "2026-03-16", late_registration_note=NOTE)
    assert created.status_code == 201, created.text
    absence_id = created.json()["id"]

    for role, route in (("owner", "/api/v1/me/absences"), ("hr", "/api/v1/absences"), ("coord", "/api/v1/absences"), ("anal", "/api/v1/absences")):
        detail = client.get(f"{route}/{absence_id}", headers=cast[role]).json()
        first = detail["events"][0]
        assert first["kind"] == "registered_late", role
        assert first["comment"] == NOTE, role  # no es sensible, aunque el tipo si lo sea
        assert first["by_name"] == "Usuario"
        assert detail["late_registration_note"] == NOTE, role


def test_on_time_absence_has_a_plain_registered_event(client, cast, vac):
    absence_id = post(client, cast["hr"], cast["employee"], vac, "2026-03-20", "2026-03-20").json()["id"]
    first = client.get(f"/api/v1/absences/{absence_id}", headers=cast["hr"]).json()["events"][0]
    assert first["kind"] == "registered"
    assert first["comment"] is None


# --- PUT: no se mueve al pasado ---


def started_absence(db_session, cast, absence_type, start=date(2026, 3, 16), end=date(2026, 3, 20)):
    absence = Absence(
        employee_id=cast["employee"].id, absence_type_id=absence_type.id, start_date=start, end_date=end,
        status=AbsenceStatus.PENDING, created_by_id=1,
    )
    db_session.add(absence)
    db_session.commit()
    return absence


def test_put_cannot_move_the_start_to_the_past(client, db_session, cast, vac):
    future = post(client, cast["coord"], cast["employee"], vac, "2026-03-25", "2026-03-26").json()["id"]
    for role in ("coord", "hr"):  # ni siquiera HR: la excepcion es solo para altas
        response = client.put(f"/api/v1/absences/{future}", json={"start_date": "2026-03-17"}, headers=cast[role])
        assert response.status_code == 400, role
        assert response.json()["detail"] == PAST_MESSAGE
    assert client.put(f"/api/v1/absences/{future}", json={"start_date": "2026-03-18"}, headers=cast["coord"]).status_code == 200
    assert client.put(f"/api/v1/absences/{future}", json={"start_date": "2026-03-30", "end_date": "2026-03-31"}, headers=cast["coord"]).status_code == 200


def test_put_can_still_edit_the_reason_or_end_of_an_absence_that_already_started(client, db_session, cast, vac):
    absence = started_absence(db_session, cast, vac)
    response = client.put(f"/api/v1/absences/{absence.id}", json={"reason": "Aclaración"}, headers=cast["coord"])
    assert response.status_code == 200, response.text
    assert client.put(f"/api/v1/absences/{absence.id}", json={"end_date": "2026-03-21"}, headers=cast["coord"]).status_code == 200
    # mandar la misma fecha de inicio no es moverla
    response = client.put(f"/api/v1/absences/{absence.id}", json={"start_date": "2026-03-16"}, headers=cast["coord"])
    assert response.status_code == 200


def test_put_cannot_change_the_type_of_an_absence_that_already_started(client, db_session, cast, vac):
    other = _type(db_session, code="otro", counts_business_days=False)
    started = started_absence(db_session, cast, vac)
    response = client.put(f"/api/v1/absences/{started.id}", json={"absence_type_id": other.id}, headers=cast["coord"])
    assert response.status_code == 400
    assert "tipo" in response.json()["detail"]

    # si todavia no empezo, cambiar el tipo sigue permitido
    future = started_absence(db_session, cast, vac, date(2026, 4, 6), date(2026, 4, 7))
    assert client.put(f"/api/v1/absences/{future.id}", json={"absence_type_id": other.id}, headers=cast["coord"]).status_code == 200
