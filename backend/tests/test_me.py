from datetime import date

import pytest

from app.models.absence import Absence, AbsenceStatus
from app.models.holiday import Holiday
from app.seed import LEAVE_RULES
from tests.helpers import _employee, _headers, _type, _user, create_absence

ROLES_WITH_ACCESS = ["HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT"]


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    from app.services import clock

    monkeypatch.setattr(clock, "today", lambda: date(2026, 11, 1))


def _linked_user(db, client, role="Empleado", hire_date=date(2015, 3, 1), legajo="E1"):
    employee = _employee(db, legajo, hire_date=hire_date)
    _user(db, role, f"{legajo.lower()}@test.com", employee=employee)
    return employee, _headers(client, f"{legajo.lower()}@test.com")


def _vacation(db):
    return _type(db, code="vacaciones", **LEAVE_RULES["vacaciones"])


# --- acceso ---


@pytest.mark.parametrize("path", ["/me/summary", "/me/balances", "/me/absences"])
def test_me_endpoints_reject_user_without_linked_employee(client, db_session, path):
    for index, role in enumerate(["HR Manager", "Administrador IT", "Empleado"]):
        _user(db_session, role, f"u{index}@test.com")
        response = client.get(f"/api/v1{path}", headers=_headers(client, f"u{index}@test.com"))
        assert response.status_code == 403 and "vinculado" in response.json()["detail"], role


@pytest.mark.parametrize("role", ROLES_WITH_ACCESS)
def test_me_endpoints_work_for_every_role_with_a_linked_employee(client, db_session, role):
    _employee_row, headers = _linked_user(db_session, client, role)
    _vacation(db_session)
    for path in ("/me/summary", "/me/balances", "/me/absences"):
        assert client.get(f"/api/v1{path}", headers=headers).status_code == 200, (role, path)


def test_me_endpoints_reject_sin_rol_even_if_linked(client, db_session):
    employee = _employee(db_session)
    _user(db_session, "Sin rol", "sr@test.com", employee=employee)
    headers = _headers(client, "sr@test.com")
    for path in ("/me/summary", "/me/balances", "/me/absences"):
        assert client.get(f"/api/v1{path}", headers=headers).status_code == 403


# --- /me/summary ---


def test_summary_pending_vacation_and_next_holiday(client, db_session):
    employee, headers = _linked_user(db_session, client)
    vac = _vacation(db_session)
    other = _type(db_session, code="otro")
    db_session.add_all([
        Holiday(date=date(2026, 10, 12), name="Pasado", kind="feriado", excludes_business_days=True),
        Holiday(date=date(2026, 11, 9), name="Visita del papa", kind="feriado", excludes_business_days=True),
        Holiday(date=date(2026, 11, 23), name="Soberania", kind="feriado", excludes_business_days=True),
    ])
    db_session.commit()
    create_absence(client, headers, employee, other, "2026-12-01", "2026-12-02")
    create_absence(client, headers, employee, vac, "2026-11-16", "2026-11-18")
    db_session.query(Absence).filter(Absence.absence_type_id == vac.id).update({"status": AbsenceStatus.APPROVED})
    db_session.commit()

    summary = client.get("/api/v1/me/summary", headers=headers).json()

    assert summary["employee"]["id"] == employee.id and "employee_id" not in summary
    assert summary["pending_absences"] == 1
    assert summary["next_holiday"] == {"date": "2026-11-09", "name": "Visita del papa", "kind": "feriado", "days_until": 8}
    assert summary["vacation"]["absence_type_code"] == "vacaciones"
    assert (summary["vacation"]["allocated_days"], summary["vacation"]["used_days"]) == (28, 3)
    assert summary["vacation"]["available_days"] == 25
    assert summary["warnings"] == []


def test_summary_without_holidays_or_vacation_type(client, db_session):
    _linked_user(db_session, client)
    summary = client.get("/api/v1/me/summary", headers=_headers(client, "e1@test.com")).json()
    assert summary["vacation"] is None and summary["next_holiday"] is None
    assert any("2026" in warning for warning in summary["warnings"])


def test_next_holiday_today_is_zero_days(client, db_session):
    _linked_user(db_session, client)
    db_session.add(Holiday(date=date(2026, 11, 1), name="Hoy", kind="feriado", excludes_business_days=True))
    db_session.commit()
    summary = client.get("/api/v1/me/summary", headers=_headers(client, "e1@test.com")).json()
    assert summary["next_holiday"]["days_until"] == 0


# --- /me/balances ---


def test_balances_list_every_type_with_quota_info(client, db_session):
    _linked_user(db_session, client)
    _vacation(db_session)
    _type(db_session, code="estudios", annual_days=10, days_per_event=2)
    _type(db_session, code="sin_cupo")

    rows = {row["absence_type_code"]: row for row in client.get("/api/v1/me/balances", headers=_headers(client, "e1@test.com")).json()}

    assert rows["vacaciones"]["allocated_days"] == 28 and rows["vacaciones"]["period"] == 2026
    assert rows["estudios"]["allocated_days"] == 10 and rows["estudios"]["days_per_event"] == 2
    assert rows["sin_cupo"]["has_quota"] is False and rows["sin_cupo"]["allocated_days"] is None


# --- /me/absences ---


def test_my_absences_only_mine_with_filters(client, db_session):
    mine, headers = _linked_user(db_session, client, legajo="E1")
    other, other_headers = _linked_user(db_session, client, role="Analista", legajo="E2")
    absence_type = _type(db_session)
    create_absence(client, headers, mine, absence_type, "2026-11-02", "2026-11-03")
    create_absence(client, headers, mine, absence_type, "2026-12-14", "2026-12-15")
    create_absence(client, other_headers, other, absence_type, "2026-11-02", "2026-11-03")
    db_session.query(Absence).filter(Absence.start_date == date(2026, 12, 14)).update({"status": AbsenceStatus.REJECTED})
    db_session.commit()

    everything = client.get("/api/v1/me/absences", headers=headers).json()
    assert {row["employee_id"] for row in everything} == {mine.id} and len(everything) == 2

    november = client.get("/api/v1/me/absences?from=2026-11-01&to=2026-11-30", headers=headers).json()
    assert len(november) == 1 and november[0]["start_date"] == "2026-11-02"
    rejected = client.get("/api/v1/me/absences?status_filter=rejected", headers=headers).json()
    assert len(rejected) == 1


def test_create_my_absence_uses_the_token_employee_and_validates(client, db_session):
    mine, headers = _linked_user(db_session, client, legajo="E1")
    other = _employee(db_session, "E2")
    absence_type = _type(db_session, annual_days=2, counts_business_days=True)

    # employee_id en el body se ignora: el empleado sale del token
    created = client.post(
        "/api/v1/me/absences",
        json={"absence_type_id": absence_type.id, "start_date": "2026-03-02", "end_date": "2026-03-03", "employee_id": other.id},
        headers=headers,
    )
    assert created.status_code == 201
    body = created.json()
    assert body["employee_id"] == mine.id and body["status"] == "pending"
    assert "warnings" in body

    over = client.post(
        "/api/v1/me/absences",
        json={"absence_type_id": absence_type.id, "start_date": "2026-03-04", "end_date": "2026-03-04"},
        headers=headers,
    )
    assert over.status_code == 400 and "Saldo insuficiente" in over.json()["detail"]
    missing = client.post(
        "/api/v1/me/absences", json={"absence_type_id": 9999, "start_date": "2026-03-04", "end_date": "2026-03-04"}, headers=headers
    )
    assert missing.status_code == 404


def test_it_user_with_linked_employee_can_register_own_absence(client, db_session):
    employee, headers = _linked_user(db_session, client, role="Administrador IT")
    absence_type = _type(db_session)
    created = client.post(
        "/api/v1/me/absences",
        json={"absence_type_id": absence_type.id, "start_date": "2026-03-02", "end_date": "2026-03-03"},
        headers=headers,
    )
    assert created.status_code == 201 and created.json()["employee_id"] == employee.id
    # ...pero no puede usar el registro general de ausencias ni validar
    assert client.get("/api/v1/absences", headers=headers).status_code == 403
