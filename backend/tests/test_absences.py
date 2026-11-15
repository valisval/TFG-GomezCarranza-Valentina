from datetime import date

import pytest

from app.models.absence import Absence, AbsenceStatus
from app.models.leave_balance import LeaveBalance
from tests.helpers import _allocate, _employee, _headers, _payload, _type, _user
from tests.helpers import create_absence as _create_helper

@pytest.fixture()
def hr(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    return _headers(client, "hr@test.com")


def test_create_is_pending_and_counts_business_days(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=10, counts_business_days=True)
    _allocate(db_session, employee, vac, 10)

    # 2026-03-06 es viernes, 2026-03-10 es martes: 3 dias habiles (vie, lun, mar)
    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-06", "2026-03-10"), headers=hr)
    assert response.status_code == 201
    assert response.json()["status"] == "pending"

    balance = client.get(
        f"/api/v1/employees/{employee.id}/balance?absence_type_id={vac.id}&reference_date=2026-03-15", headers=hr
    ).json()
    assert balance["allocated_days"] == 10
    assert balance["used_days"] == 3
    assert balance["available_days"] == 7


def test_calendar_days_when_not_business(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=10, counts_business_days=False)
    _allocate(db_session, employee, vac, 10)

    client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-06", "2026-03-10"), headers=hr)
    balance = client.get(
        f"/api/v1/employees/{employee.id}/balance?absence_type_id={vac.id}&reference_date=2026-03-15", headers=hr
    ).json()
    assert balance["used_days"] == 5


def test_rejects_end_before_start(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session)
    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-10", "2026-03-09"), headers=hr)
    assert response.status_code == 400


def test_rejects_two_periods(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session)
    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-12-30", "2027-01-02"), headers=hr)
    assert response.status_code == 400
    assert "dos periodos" in response.json()["detail"]


def test_rejects_weekend_only_range_for_business_days(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, counts_business_days=True)
    # 2026-03-07 sabado, 2026-03-08 domingo
    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-07", "2026-03-08"), headers=hr)
    assert response.status_code == 400


def test_rejects_exceeding_balance_and_pending_counts(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=3, counts_business_days=True)
    _allocate(db_session, employee, vac, 3)

    assert client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-02", "2026-03-03"), headers=hr).status_code == 201
    # queda 1 dia: pedir 2 falla (la primera sigue pendiente y descuenta)
    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-04", "2026-03-05"), headers=hr)
    assert response.status_code == 400
    assert "Saldo insuficiente" in response.json()["detail"]


def test_rejected_absence_does_not_consume_balance_or_block(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=2, counts_business_days=True)
    _allocate(db_session, employee, vac, 2)
    db_session.add(Absence(
        employee_id=employee.id, absence_type_id=vac.id, start_date=date(2026, 3, 2),
        end_date=date(2026, 3, 3), status=AbsenceStatus.REJECTED, created_by_id=1,
    ))
    db_session.commit()

    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-02", "2026-03-03"), headers=hr)
    assert response.status_code == 201


def test_rejects_overlap_with_pending(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session)
    other = _type(db_session, code="otro")
    assert client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-02", "2026-03-04"), headers=hr).status_code == 201
    response = client.post("/api/v1/absences", json=_payload(employee, other, "2026-03-04", "2026-03-06"), headers=hr)
    assert response.status_code == 400
    assert "superponen" in response.json()["detail"]


def test_days_per_event_limit(client, db_session, hr):
    employee = _employee(db_session)
    duelo = _type(db_session, code="duelo", days_per_event=2, counts_business_days=False)
    response = client.post("/api/v1/absences", json=_payload(employee, duelo, "2026-03-02", "2026-03-04"), headers=hr)
    assert response.status_code == 400
    assert "por evento" in response.json()["detail"]


def test_quota_balance_is_created_on_first_use_from_annual_days(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=3)

    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-02", "2026-03-03"), headers=hr)
    assert response.status_code == 201
    row = db_session.query(LeaveBalance).filter_by(employee_id=employee.id, absence_type_id=vac.id).one()
    assert (row.year, row.allocated_days) == (2026, 3)


def test_manual_balance_adjustment_is_not_overwritten(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=3)
    _allocate(db_session, employee, vac, 8)  # ajuste manual de RRHH

    balance = client.get(
        f"/api/v1/employees/{employee.id}/balance?absence_type_id={vac.id}&reference_date=2026-03-15", headers=hr
    ).json()
    assert balance["allocated_days"] == 8


def test_employee_role_without_link_is_rejected(client, db_session):
    employee = _employee(db_session)
    vac = _type(db_session)
    _user(db_session, "Empleado", "emp@test.com")
    headers = _headers(client, "emp@test.com")

    post = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-03-02", "2026-03-03"), headers=headers)
    assert post.status_code == 403
    assert "vinculado" in post.json()["detail"]
    balance = client.get(f"/api/v1/employees/{employee.id}/balance?absence_type_id={vac.id}", headers=headers)
    assert balance.status_code == 403


def test_employee_role_only_own_employee(client, db_session):
    mine, other = _employee(db_session, "E1"), _employee(db_session, "E2")
    vac = _type(db_session)
    _user(db_session, "Empleado", "emp@test.com", employee=mine)
    headers = _headers(client, "emp@test.com")

    assert client.post("/api/v1/absences", json=_payload(other, vac, "2026-03-02", "2026-03-03"), headers=headers).status_code == 403
    assert client.post("/api/v1/absences", json=_payload(mine, vac, "2026-03-02", "2026-03-03"), headers=headers).status_code == 201
    assert client.get(f"/api/v1/employees/{mine.id}/balance?absence_type_id={vac.id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/employees/{other.id}/balance?absence_type_id={vac.id}", headers=headers).status_code == 403


# --- PUT /absences/{id} ---


_create = _create_helper


def test_put_cannot_change_status(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session)
    absence_id = _create(client, hr, employee, vac, "2026-03-02", "2026-03-03")

    response = client.put(f"/api/v1/absences/{absence_id}", json={"status": "approved"}, headers=hr)
    assert response.status_code == 422
    assert client.get(f"/api/v1/absences/{absence_id}", headers=hr).json()["status"] == "pending"


def test_put_only_when_pending(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session)
    absence_id = _create(client, hr, employee, vac, "2026-03-02", "2026-03-03")
    db_session.query(Absence).filter(Absence.id == absence_id).update({"status": AbsenceStatus.APPROVED})
    db_session.commit()

    response = client.put(f"/api/v1/absences/{absence_id}", json={"reason": "x"}, headers=hr)
    assert response.status_code == 400
    assert "pendientes" in response.json()["detail"]


def test_put_updates_pending_without_clashing_with_itself(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=3, counts_business_days=True)
    _allocate(db_session, employee, vac, 3)
    absence_id = _create(client, hr, employee, vac, "2026-03-02", "2026-03-04")  # usa los 3 dias

    # Se achica a 2 dias sobre el mismo rango: no debe chocar ni descontar contra si misma.
    response = client.put(f"/api/v1/absences/{absence_id}", json={"end_date": "2026-03-03"}, headers=hr)
    assert response.status_code == 200
    assert response.json()["end_date"] == "2026-03-03"


def test_put_applies_post_validations(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=3, counts_business_days=True)
    _allocate(db_session, employee, vac, 3)
    first = _create(client, hr, employee, vac, "2026-03-02", "2026-03-03")
    _create(client, hr, employee, vac, "2026-03-09", "2026-03-09")

    def put(body):
        return client.put(f"/api/v1/absences/{first}", json=body, headers=hr)

    assert put({"end_date": "2026-03-01"}).status_code == 400  # fin antes de inicio
    assert put({"end_date": "2027-01-02"}).status_code == 400  # dos periodos
    assert put({"end_date": "2026-03-09"}).status_code == 400  # se superpone con la otra
    over = put({"end_date": "2026-03-06"})  # 5 dias, quedan 2 (3 - 1 de la otra)
    assert over.status_code == 400 and "Saldo insuficiente" in over.json()["detail"]
    assert put({"start_date": None}).status_code == 400


def test_put_employee_role_only_own(client, db_session):
    mine, other = _employee(db_session, "E1"), _employee(db_session, "E2")
    vac = _type(db_session)
    _user(db_session, "HR Manager", "hr@test.com")
    hr_headers = _headers(client, "hr@test.com")
    other_absence = _create(client, hr_headers, other, vac, "2026-03-02", "2026-03-03")
    my_absence = _create(client, hr_headers, mine, vac, "2026-04-06", "2026-04-07")

    _user(db_session, "Empleado", "emp@test.com", employee=mine)
    headers = _headers(client, "emp@test.com")

    assert client.put(f"/api/v1/absences/{other_absence}", json={"reason": "x"}, headers=headers).status_code == 403
    assert client.put(f"/api/v1/absences/{my_absence}", json={"reason": "x"}, headers=headers).status_code == 200


def test_put_employee_role_without_link_is_rejected(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session)
    absence_id = _create(client, hr, employee, vac, "2026-03-02", "2026-03-03")
    _user(db_session, "Empleado", "emp@test.com")

    response = client.put(
        f"/api/v1/absences/{absence_id}", json={"reason": "x"}, headers=_headers(client, "emp@test.com")
    )
    assert response.status_code == 403 and "vinculado" in response.json()["detail"]


# --- GET /employees y otros endpoints para el rol Empleado ---


def test_list_employees_for_employee_role_returns_only_self(client, db_session, hr):
    mine, _other = _employee(db_session, "E1"), _employee(db_session, "E2")
    _user(db_session, "Empleado", "emp@test.com", employee=mine)
    headers = _headers(client, "emp@test.com")

    rows = client.get("/api/v1/employees", headers=headers).json()
    assert [row["id"] for row in rows] == [mine.id]
    # Los filtros no amplian el resultado
    assert [r["id"] for r in client.get("/api/v1/employees?search=Perez", headers=headers).json()] == [mine.id]
    assert len(client.get("/api/v1/employees", headers=hr).json()) == 2


def test_list_employees_for_employee_role_without_link_is_rejected(client, db_session):
    _employee(db_session)
    _user(db_session, "Empleado", "emp@test.com")
    response = client.get("/api/v1/employees", headers=_headers(client, "emp@test.com"))
    assert response.status_code == 403 and "vinculado" in response.json()["detail"]


def test_employee_role_cannot_read_or_write_other_employees(client, db_session):
    mine, other = _employee(db_session, "E1"), _employee(db_session, "E2")
    _user(db_session, "Empleado", "emp@test.com", employee=mine)
    headers = _headers(client, "emp@test.com")

    assert client.get(f"/api/v1/employees/{mine.id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/employees/{other.id}", headers=headers).status_code == 403
    assert client.put(f"/api/v1/employees/{mine.id}", json={"position": "X"}, headers=headers).status_code == 403
    new = {"legajo": "E9", "first_name": "A", "last_name": "B", "area_id": mine.area_id, "position": "Y", "hire_date": "2020-01-01"}
    assert client.post("/api/v1/employees", json=new, headers=headers).status_code == 403


def test_employee_role_sees_only_own_absences(client, db_session):
    mine, other = _employee(db_session, "E1"), _employee(db_session, "E2")
    vac = _type(db_session)
    _user(db_session, "HR Manager", "hr@test.com")
    hr_headers = _headers(client, "hr@test.com")
    other_absence = _create(client, hr_headers, other, vac, "2026-03-02", "2026-03-03")
    _create(client, hr_headers, mine, vac, "2026-04-06", "2026-04-07")

    _user(db_session, "Empleado", "emp@test.com", employee=mine)
    headers = _headers(client, "emp@test.com")

    rows = client.get("/api/v1/absences", headers=headers).json()
    assert [row["employee_id"] for row in rows] == [mine.id]
    assert client.get(f"/api/v1/absences?employee_id={other.id}", headers=headers).status_code == 403
    assert client.get(f"/api/v1/absences/{other_absence}", headers=headers).status_code == 403


def test_employee_role_cannot_access_reports_or_validations(client, db_session):
    mine = _employee(db_session)
    _user(db_session, "Empleado", "emp@test.com", employee=mine)
    headers = _headers(client, "emp@test.com")

    for path in ("/reports/summary", "/reports/by-area", "/reports/export/csv", "/validations"):
        assert client.get(f"/api/v1{path}", headers=headers).status_code == 403, path
