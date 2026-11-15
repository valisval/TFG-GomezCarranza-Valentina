from datetime import date

import pytest

from app.models.employee import Employee
from tests.helpers import _area, _employee, _headers, _type, _user, create_absence


@pytest.fixture()
def hr(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    return _headers(client, "hr@test.com")


@pytest.fixture()
def it(client, db_session):
    _user(db_session, "Administrador IT", "it@test.com")
    return _headers(client, "it@test.com")


def _new(area_id, **overrides):
    body = {"legajo": "N-1", "first_name": "Ana", "last_name": "Lopez", "area_id": area_id, "position": "Operaria", "hire_date": "2024-01-15"}
    body.update(overrides)
    return body


# --- areas ---


def test_areas_crud_and_unique_name_ignoring_case(client, db_session, it):
    created = client.post("/api/v1/areas", json={"name": "  Logistica "}, headers=it)
    assert created.status_code == 201 and created.json()["name"] == "Logistica" and created.json()["employee_count"] == 0
    area_id = created.json()["id"]

    assert client.post("/api/v1/areas", json={"name": "logistica"}, headers=it).status_code == 409
    other = client.post("/api/v1/areas", json={"name": "RRHH"}, headers=it).json()
    assert client.put(f"/api/v1/areas/{other['id']}", json={"name": "LOGISTICA"}, headers=it).status_code == 409
    assert client.put(f"/api/v1/areas/{area_id}", json={"name": "LOGISTICA"}, headers=it).status_code == 200  # misma area, otra grafia
    assert client.post("/api/v1/areas", json={"name": "   "}, headers=it).status_code == 422
    assert [a["name"] for a in client.get("/api/v1/areas", headers=it).json()] == ["LOGISTICA", "RRHH"]

    assert client.delete(f"/api/v1/areas/{other['id']}", headers=it).status_code == 204
    assert client.delete(f"/api/v1/areas/{other['id']}", headers=it).status_code == 404
    assert client.put("/api/v1/areas/9999", json={"name": "X"}, headers=it).status_code == 404


def test_area_with_employees_cannot_be_deleted_and_counts_them(client, db_session, it):
    employee = _employee(db_session)
    areas = client.get("/api/v1/areas", headers=it).json()
    assert areas[0]["employee_count"] == 1

    response = client.delete(f"/api/v1/areas/{employee.area_id}", headers=it)
    assert response.status_code == 409 and "empleados" in response.json()["detail"]


def test_only_it_manages_areas_and_everyone_can_read_them(client, db_session, hr, it):
    _user(db_session, "Analista", "anal@test.com")
    analyst = _headers(client, "anal@test.com")

    created = client.post("/api/v1/areas", json={"name": "Calidad"}, headers=it)
    assert created.status_code == 201
    area_id = created.json()["id"]
    for role_headers in (hr, analyst):
        assert client.get("/api/v1/areas", headers=role_headers).status_code == 200
        assert client.post("/api/v1/areas", json={"name": "Otra"}, headers=role_headers).status_code == 403
        assert client.put(f"/api/v1/areas/{area_id}", json={"name": "Otra"}, headers=role_headers).status_code == 403
        assert client.delete(f"/api/v1/areas/{area_id}", headers=role_headers).status_code == 403


def test_employee_api_keeps_area_as_text_and_adds_area_id(client, db_session, hr, it):
    employee = _employee(db_session, area="Logistica")
    body = client.get(f"/api/v1/employees/{employee.id}", headers=hr).json()
    assert body["area"] == "Logistica" and body["area_id"] == employee.area_id

    client.put(f"/api/v1/areas/{employee.area_id}", json={"name": "Operaciones"}, headers=it)
    assert client.get(f"/api/v1/employees/{employee.id}", headers=hr).json()["area"] == "Operaciones"


def test_area_filters_and_reports_use_area_names(client, db_session, hr):
    logistica, rrhh = _employee(db_session, "E1", area="Logistica"), _employee(db_session, "E2", area="RRHH")
    absence_type = _type(db_session)
    create_absence(client, hr, logistica, absence_type, "2026-03-02", "2026-03-03")
    create_absence(client, hr, rrhh, absence_type, "2026-03-02", "2026-03-03")

    assert [e["legajo"] for e in client.get(f"/api/v1/employees?area_id={logistica.area_id}", headers=hr).json()] == ["E1"]
    assert [a["employee"]["legajo"] for a in client.get(f"/api/v1/absences?area_id={rrhh.area_id}", headers=hr).json()] == ["E2"]
    by_area = {
        row["area"]: row["total_absences"]
        for row in client.get("/api/v1/reports/by-area?from=2026-03-01&to=2026-03-31", headers=hr).json()
    }
    assert by_area == {"Logistica": 1, "RRHH": 1}
    assert "Logistica" in client.get("/api/v1/reports/export/csv", headers=hr).text


# --- empleados: validaciones ---


def test_create_employee_duplicate_legajo_is_409_with_clear_message(client, db_session, hr):
    area = _area(db_session)
    assert client.post("/api/v1/employees", json=_new(area.id), headers=hr).status_code == 201
    duplicate = client.post("/api/v1/employees", json=_new(area.id, first_name="Otra"), headers=hr)
    assert duplicate.status_code == 409 and duplicate.json()["detail"] == "Ya existe un empleado con ese legajo"
    # espacios sobrantes no evitan la comparacion
    assert client.post("/api/v1/employees", json=_new(area.id, legajo=" N-1 "), headers=hr).status_code == 409


def test_create_employee_field_validations(client, db_session, hr):
    area = _area(db_session)
    for field in ("legajo", "first_name", "last_name", "position"):
        response = client.post("/api/v1/employees", json=_new(area.id, **{field: "   "}), headers=hr)
        assert response.status_code == 422, field
        assert response.json()["detail"][0]["loc"][-1] == field
    assert client.post("/api/v1/employees", json=_new(area.id, email="no-es-un-email"), headers=hr).status_code == 422
    assert client.post("/api/v1/employees", json=_new(area.id, hire_date="ayer"), headers=hr).status_code == 422
    assert client.post("/api/v1/employees", json=_new(9999), headers=hr).status_code == 404
    body = _new(area.id)
    del body["area_id"]
    assert client.post("/api/v1/employees", json=body, headers=hr).status_code == 422


def test_legajo_cannot_be_edited(client, db_session, hr):
    employee = _employee(db_session)
    assert client.put(f"/api/v1/employees/{employee.id}", json={"legajo": "OTRO"}, headers=hr).status_code == 422


# --- hire_date: IT carga al crear, solo HR edita ---


def test_it_can_set_hire_date_on_create_but_only_hr_can_edit_it(client, db_session, hr):
    _user(db_session, "Administrador IT", "it@test.com")
    it = _headers(client, "it@test.com")
    area = _area(db_session)

    created = client.post("/api/v1/employees", json=_new(area.id, hire_date="2023-06-01"), headers=it)
    assert created.status_code == 201 and created.json()["hire_date"] == "2023-06-01"
    employee_id = created.json()["id"]

    forbidden = client.put(f"/api/v1/employees/{employee_id}", json={"hire_date": "2022-01-01"}, headers=it)
    assert forbidden.status_code == 403 and "HR Manager" in forbidden.json()["detail"]
    # Mandar la misma fecha (el formulario envia todos los campos) no es un cambio
    assert client.put(f"/api/v1/employees/{employee_id}", json={"hire_date": "2023-06-01", "position": "Jefa"}, headers=it).status_code == 200
    assert client.put(f"/api/v1/employees/{employee_id}", json={"hire_date": "2022-01-01"}, headers=hr).status_code == 200
    assert db_session.get(Employee, employee_id).hire_date == date(2022, 1, 1)


# --- filtro "sin cuenta vinculada" ---


def test_unlinked_filter_lists_only_employees_without_an_account(client, db_session, hr):
    linked, free = _employee(db_session, "E1"), _employee(db_session, "E2")
    inactive = _employee(db_session, "E3")
    inactive.is_active = False
    db_session.commit()
    _user(db_session, "Empleado", "emp@test.com", employee=linked)

    everyone = {e["legajo"] for e in client.get("/api/v1/employees", headers=hr).json()}
    assert everyone == {"E1", "E2", "E3"}
    unlinked = {e["legajo"] for e in client.get("/api/v1/employees?unlinked=true&is_active=true", headers=hr).json()}
    assert unlinked == {"E2"}
    assert {e["legajo"] for e in client.get("/api/v1/employees?unlinked=true", headers=hr).json()} == {"E2", "E3"}
