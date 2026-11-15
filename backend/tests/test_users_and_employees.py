from app.models.role import Role
from tests.helpers import _employee, _headers, _user

ALL_ROLES = ["HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT", "Sin rol"]


def _roles(db):
    for name in ALL_ROLES:
        if not db.query(Role).filter(Role.name == name).first():
            db.add(Role(name=name))
    db.commit()


def test_users_list_puts_sin_rol_first_with_linked_employee(client, db_session):
    _roles(db_session)
    employee = _employee(db_session, "E1")
    _user(db_session, "Empleado", "emp@test.com", employee=employee)
    _user(db_session, "Sin rol", "waiting1@test.com")
    _user(db_session, "Administrador IT", "it@test.com")
    _user(db_session, "Sin rol", "waiting2@test.com")

    rows = client.get("/api/v1/users", headers=_headers(client, "it@test.com")).json()

    assert [row["role"]["name"] for row in rows][:2] == ["Sin rol", "Sin rol"]
    assert all(row["role"]["name"] != "Sin rol" for row in rows[2:])
    linked = next(row for row in rows if row["email"] == "emp@test.com")
    assert linked["employee_id"] == employee.id
    assert linked["employee"]["legajo"] == "E1" and linked["employee"]["first_name"] == "Ana"
    assert next(row for row in rows if row["email"] == "it@test.com")["employee"] is None


def test_users_summary_counts_by_role_for_it_only(client, db_session):
    _roles(db_session)
    _user(db_session, "Administrador IT", "it@test.com")
    _user(db_session, "HR Manager", "hr@test.com")
    _user(db_session, "Sin rol", "w1@test.com")
    _user(db_session, "Sin rol", "w2@test.com")

    summary = client.get("/api/v1/users/summary", headers=_headers(client, "it@test.com")).json()

    assert summary["total"] == 4 and summary["pending_activation"] == 2
    by_role = {row["role"]: row["count"] for row in summary["by_role"]}
    assert by_role["Sin rol"] == 2 and by_role["HR Manager"] == 1 and by_role["Administrador IT"] == 1
    assert by_role["Empleado"] == 0  # los roles sin usuarios tambien figuran
    assert client.get("/api/v1/users/summary", headers=_headers(client, "hr@test.com")).status_code == 403


def test_hr_can_edit_and_deactivate_but_not_null_required_fields(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    employee = _employee(db_session, "E1")
    hr = _headers(client, "hr@test.com")

    edited = client.put(
        f"/api/v1/employees/{employee.id}", json={"hire_date": "2019-05-06", "position": "Lider"}, headers=hr
    )
    assert edited.status_code == 200 and edited.json()["hire_date"] == "2019-05-06"

    deactivated = client.put(f"/api/v1/employees/{employee.id}", json={"is_active": False}, headers=hr)
    assert deactivated.status_code == 200 and deactivated.json()["is_active"] is False
    # Sigue existiendo (historial intacto) y aparece al filtrar por inactivos
    inactive = client.get("/api/v1/employees?is_active=false", headers=hr).json()
    assert [row["id"] for row in inactive] == [employee.id]

    for field in ("hire_date", "first_name", "is_active"):
        assert client.put(f"/api/v1/employees/{employee.id}", json={field: None}, headers=hr).status_code == 400


def test_employees_cannot_be_deleted(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    employee = _employee(db_session, "E1")
    response = client.delete(f"/api/v1/employees/{employee.id}", headers=_headers(client, "hr@test.com"))
    assert response.status_code == 405
