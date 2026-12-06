import pytest
from fastapi.routing import APIRoute

from app.dependencies import get_current_user
from app.main import app
from app.routers.users import ensure_not_last_it_admin
from fastapi import HTTPException
from app.models.role import Role
from tests.helpers import _employee, _headers, _type, _user, create_absence

PUBLIC = {
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/forgot-password"),
    ("POST", "/api/v1/auth/reset-password"),
    ("GET", "/"),
}
ANY_AUTHENTICATED = {
    ("GET", "/api/v1/users/me"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/request-password-change"),
}

ALL_ROLES = ["HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT", "Sin rol"]


def _calls(dependant):
    for dep in dependant.dependencies:
        yield dep.call
        yield from _calls(dep)


def test_every_endpoint_declares_its_roles_or_is_explicitly_public():
    """Lista blanca por defecto: ningun endpoint puede quedar sin roles declarados."""
    undeclared = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        for method in route.methods:
            key = (method, route.path)
            calls = list(_calls(route.dependant))
            has_whitelist = any(hasattr(call, "allowed_roles") for call in calls)
            if has_whitelist:
                assert "Sin rol" not in next(c.allowed_roles for c in calls if hasattr(c, "allowed_roles")), key
            elif key in PUBLIC:
                assert get_current_user not in calls, key
            elif key in ANY_AUTHENTICATED:
                assert get_current_user in calls, key
            else:
                undeclared.append(key)
    assert not undeclared, f"Endpoints sin lista de roles: {undeclared}"


@pytest.fixture()
def users(client, db_session):
    """Un usuario por rol, con Empleado vinculado a un empleado."""
    employee = _employee(db_session, "E1")
    headers = {}
    for index, role in enumerate(ALL_ROLES):
        email = f"u{index}@test.com"
        _user(db_session, role, email, employee=employee if role == "Empleado" else None)
        headers[role] = _headers(client, email)
    return headers, employee


# metodo, ruta (con {emp}/{typ}), cuerpo opcional, roles que NO reciben 403
MATRIX = [
    ("GET", "/users", None, {"Administrador IT"}),
    ("GET", "/roles", None, {"Administrador IT"}),
    ("GET", "/employees", None, {"HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT"}),
    ("GET", "/employees/{emp}", None, {"HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT"}),
    ("GET", "/employees/{emp}/balance?absence_type_id={typ}", None, {"HR Manager", "Coordinador", "Analista", "Empleado"}),
    ("GET", "/absence-types", None, {"HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT"}),
    ("GET", "/users/summary", None, {"Administrador IT"}),
    ("GET", "/areas", None, {"HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT"}),
    ("POST", "/areas", {"name": "Nueva area"}, {"Administrador IT"}),
    ("PUT", "/areas/999999", {"name": "X"}, {"Administrador IT"}),
    ("DELETE", "/areas/999999", None, {"Administrador IT"}),
    ("PUT", "/employees/999999/balance", {"absence_type_id": 1, "allocated_days": 5}, {"HR Manager"}),
    ("POST", "/users/999999/reset-password", None, {"Administrador IT"}),
    ("POST", "/users/999999/resend-invitation", None, {"Administrador IT"}),
    ("PUT", "/users/999999", {"full_name": "X"}, {"Administrador IT"}),
    ("PUT", "/users/999999/assignment", {"role": "Analista"}, {"Administrador IT"}),
    ("POST", "/users", {"first_name": "A", "last_name": "B", "email": "a@b.com", "role": "Analista"}, {"Administrador IT"}),
    ("GET", "/holidays?from=2026-01-01&to=2026-12-31", None, {"HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT"}),
    ("GET", "/holidays/manage", None, {"Administrador IT"}),
    ("GET", "/holidays/status", None, {"Administrador IT"}),
    ("POST", "/holidays", {"date": "2026-01-01", "name": "x"}, {"Administrador IT"}),
    ("PUT", "/holidays/999999", {"name": "x"}, {"Administrador IT"}),
    ("DELETE", "/holidays/999999", None, {"Administrador IT"}),
    ("GET", "/absences", None, {"HR Manager", "Coordinador", "Analista", "Empleado"}),
    ("GET", "/validations", None, {"HR Manager", "Coordinador"}),
    ("GET", "/reports/summary", None, {"HR Manager", "Coordinador", "Analista"}),
    ("GET", "/reports/by-area", None, {"HR Manager", "Coordinador", "Analista"}),
    ("GET", "/reports/by-type", None, {"HR Manager", "Coordinador", "Analista"}),
    ("GET", "/reports/by-weekday", None, {"HR Manager", "Coordinador", "Analista"}),
    ("GET", "/reports/evolution", None, {"HR Manager", "Coordinador", "Analista"}),
    ("GET", "/reports/validation-time", None, {"HR Manager", "Coordinador", "Analista"}),
    ("GET", "/reports/pending-vacations", None, {"HR Manager", "Coordinador", "Analista"}),
    ("GET", "/reports/export/csv", None, {"HR Manager", "Coordinador", "Analista"}),
]


@pytest.mark.parametrize("method, path, body, allowed", MATRIX, ids=[f"{m} {p.split('?')[0]}" for m, p, _, _ in MATRIX])
def test_role_matrix(client, db_session, users, method, path, body, allowed):
    headers, employee = users
    absence_type = _type(db_session)
    url = "/api/v1" + path.format(emp=employee.id, typ=absence_type.id)

    for role in ALL_ROLES:
        response = client.request(method, url, json=body, headers=headers[role])
        if role in allowed:
            assert response.status_code != 403, f"{role} deberia poder {method} {path}: {response.text}"
        else:
            assert response.status_code == 403, f"{role} no deberia poder {method} {path}"


def test_hr_and_it_can_write_employees(client, db_session, users):
    headers, employee = users
    new = {"legajo": "E9", "first_name": "A", "last_name": "B", "area_id": employee.area_id, "position": "Y", "hire_date": "2020-01-01"}
    allowed = {"HR Manager", "Administrador IT"}
    for role in ALL_ROLES:
        status = client.post("/api/v1/employees", json={**new, "legajo": f"L-{role}"}, headers=headers[role]).status_code
        assert (status == 201) == (role in allowed), role
        put = client.put(f"/api/v1/employees/{employee.id}", json={"position": "Z"}, headers=headers[role]).status_code
        assert (put == 200) == (role in allowed), role


def test_it_still_cannot_see_absences_balances_reports_or_validations(client, users):
    headers, employee = users
    it = headers["Administrador IT"]
    for path in ("/absences", "/reports/summary", "/reports/export/csv", "/validations", f"/employees/{employee.id}/balance?absence_type_id=1"):
        assert client.get(f"/api/v1{path}", headers=it).status_code == 403, path


def test_sin_rol_only_reaches_users_me(client, users):
    headers, _ = users
    assert client.get("/api/v1/users/me", headers=headers["Sin rol"]).status_code == 200
    for path in ("/absences", "/employees", "/absence-types", "/reports/summary", "/validations", "/roles", "/users"):
        assert client.get(f"/api/v1{path}", headers=headers["Sin rol"]).status_code == 403, path


# --- asignacion de roles ---


def _roles(db):
    """Crea todos los roles, como hace el seed."""
    for name in ALL_ROLES:
        if not db.query(Role).filter(Role.name == name).first():
            db.add(Role(name=name))
    db.commit()


def _assign(client, headers, user_id, role, employee_id=None):
    return client.put(
        f"/api/v1/users/{user_id}/assignment", json={"role": role, "employee_id": employee_id}, headers=headers
    )


def _user_id(client, headers):
    return client.get("/api/v1/users/me", headers=headers).json()["id"]


def test_it_activates_a_sin_rol_user(client, db_session):
    _roles(db_session)
    _user(db_session, "Administrador IT", "it@test.com")
    target = _user(db_session, "Sin rol", "new@test.com")
    employee = _employee(db_session)
    it = _headers(client, "it@test.com")

    response = _assign(client, it, target.id, "Empleado", employee.id)
    assert response.status_code == 200
    assert response.json()["role"]["name"] == "Empleado" and response.json()["employee_id"] == employee.id
    assert client.get("/api/v1/absence-types", headers=_headers(client, "new@test.com")).status_code == 200


def test_hr_manager_can_no_longer_manage_users(client, db_session):
    _roles(db_session)
    hr_user = _user(db_session, "HR Manager", "hr@test.com")
    target = _user(db_session, "Sin rol", "new@test.com")
    hr = _headers(client, "hr@test.com")

    assert _assign(client, hr, target.id, "Analista").status_code == 403
    for method, path, body in (
        ("GET", "/users", None),
        ("GET", "/roles", None),
        ("GET", "/users/summary", None),
        ("PUT", f"/users/{target.id}", {"full_name": "X"}),
        ("POST", f"/users/{target.id}/reset-password", None),
        ("POST", "/users", {"first_name": "A", "last_name": "B", "email": "a@b.com", "role": "Analista"}),
    ):
        assert client.request(method, f"/api/v1{path}", json=body, headers=hr).status_code == 403, path
    assert hr_user.role.name == "HR Manager"


def test_empleado_role_requires_employee_and_employee_must_be_unique(client, db_session):
    _roles(db_session)
    _user(db_session, "Administrador IT", "it@test.com")
    first = _user(db_session, "Sin rol", "a@test.com")
    second = _user(db_session, "Sin rol", "b@test.com")
    employee = _employee(db_session)
    it = _headers(client, "it@test.com")

    assert _assign(client, it, first.id, "Empleado").status_code == 400
    assert _assign(client, it, first.id, "Empleado", employee.id).status_code == 200
    assert _assign(client, it, second.id, "Empleado", employee.id).status_code == 409
    assert _assign(client, it, second.id, "Rol inexistente").status_code == 404
    assert _assign(client, it, 9999, "Analista").status_code == 404


def test_it_assigns_privileged_roles_and_nobody_changes_their_own(client, db_session):
    _roles(db_session)
    it_user = _user(db_session, "Administrador IT", "it@test.com")
    target = _user(db_session, "Sin rol", "new@test.com")
    it = _headers(client, "it@test.com")

    assert _assign(client, it, target.id, "HR Manager").status_code == 200
    assert _assign(client, it, target.id, "Administrador IT").status_code == 200
    assert _assign(client, it, target.id, "Analista").status_code == 200
    assert _assign(client, it, it_user.id, "Administrador IT").status_code == 409


def test_last_active_it_admin_cannot_lose_the_role(db_session):
    only_admin = _user(db_session, "Administrador IT", "it1@test.com")
    with pytest.raises(HTTPException) as error:
        ensure_not_last_it_admin(db_session, only_admin, "Analista")
    assert error.value.status_code == 409

    ensure_not_last_it_admin(db_session, only_admin, "Administrador IT")  # no cambia de rol: ok
    _user(db_session, "Administrador IT", "it2@test.com")
    ensure_not_last_it_admin(db_session, only_admin, "Analista")  # hay otro activo: ok


def test_inactive_it_admin_does_not_count_as_available(db_session):
    active = _user(db_session, "Administrador IT", "it1@test.com")
    inactive = _user(db_session, "Administrador IT", "it2@test.com")
    inactive.is_active = False
    db_session.commit()

    with pytest.raises(HTTPException):
        ensure_not_last_it_admin(db_session, active, "Analista")


# --- nadie valida su propia ausencia ---


@pytest.mark.parametrize("role", ["HR Manager", "Coordinador"])
def test_validator_cannot_validate_own_absence(client, db_session, role):
    me = _employee(db_session, "E1")
    other = _employee(db_session, "E2")
    absence_type = _type(db_session)
    _user(db_session, role, "val@test.com", employee=me)
    _user(db_session, "Analista", "anal@test.com")
    val, analyst = _headers(client, "val@test.com"), _headers(client, "anal@test.com")

    own = create_absence(client, analyst, me, absence_type, "2026-03-02", "2026-03-03")
    others = create_absence(client, analyst, other, absence_type, "2026-03-02", "2026-03-03")

    for action in ("approve", "reject"):
        response = client.put(f"/api/v1/validations/{own}/{action}", json={}, headers=val)
        assert response.status_code == 403 and "propia" in response.json()["detail"]
    assert client.put(f"/api/v1/validations/{others}/approve", json={}, headers=val).status_code == 200


def test_analyst_cannot_validate(client, db_session):
    employee = _employee(db_session)
    absence_type = _type(db_session)
    _user(db_session, "Analista", "anal@test.com")
    analyst = _headers(client, "anal@test.com")
    absence_id = create_absence(client, analyst, employee, absence_type, "2026-03-02", "2026-03-03")

    assert client.put(f"/api/v1/validations/{absence_id}/approve", json={}, headers=analyst).status_code == 403


@pytest.mark.parametrize("role", ["HR Manager", "Coordinador"])
def test_creator_cannot_validate_the_absence_they_registered(client, db_session, role):
    employee = _employee(db_session, "E1")
    absence_type = _type(db_session)
    _user(db_session, role, "creator@test.com")
    _user(db_session, role, "other@test.com")
    creator, other = _headers(client, "creator@test.com"), _headers(client, "other@test.com")

    absence_id = create_absence(client, creator, employee, absence_type, "2026-03-02", "2026-03-03")

    for action in ("approve", "reject"):
        response = client.put(f"/api/v1/validations/{absence_id}/{action}", json={}, headers=creator)
        assert response.status_code == 403 and "cargaste" in response.json()["detail"]
    # Otro validador si puede
    assert client.put(f"/api/v1/validations/{absence_id}/approve", json={}, headers=other).status_code == 200
