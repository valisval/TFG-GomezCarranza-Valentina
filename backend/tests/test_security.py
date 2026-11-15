from datetime import timedelta

from jose import jwt

from app.config import settings
from app.core.security import UNUSABLE_PASSWORD, create_access_token, hash_password, verify_password
from app.models.role import Role
from app.models.user import User
from tests.helpers import PASSWORD, PASSWORD_HASH, _area, _employee, _headers, _user

ALL_ROLES = ["HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT", "Sin rol"]


def _roles(db):
    for name in ALL_ROLES:
        if not db.query(Role).filter(Role.name == name).first():
            db.add(Role(name=name))
    db.commit()


def _me(client, headers):
    return client.get("/api/v1/users/me", headers=headers)


# --- el token identifica por id y lleva token_version ---


def test_token_carries_user_id_and_version(client, db_session):
    user = _user(db_session, "Analista", "a@test.com")
    token = _headers(client, "a@test.com")["Authorization"].split()[1]
    claims = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    assert claims["sub"] == str(user.id) and claims["ver"] == user.token_version


def test_old_token_does_not_identify_a_new_account_that_reuses_the_email(client, db_session):
    _roles(db_session)
    _user(db_session, "Administrador IT", "it@test.com")
    old_owner = _user(db_session, "Analista", "old@test.com")
    old_headers = _headers(client, "old@test.com")
    it = _headers(client, "it@test.com")

    # Cambia el email del primero y despues se crea otra cuenta con el email viejo
    assert client.put(f"/api/v1/users/{old_owner.id}", json={"email": "renamed@test.com"}, headers=it).status_code == 200
    new_account = _user(db_session, "Analista", "old@test.com")
    assert new_account.id != old_owner.id

    # El token anterior (aun vigente) sigue siendo de la cuenta original, no de la nueva
    me = _me(client, old_headers)
    assert me.status_code == 200
    assert me.json()["id"] == old_owner.id and me.json()["email"] == "renamed@test.com"


def test_legacy_email_subject_token_is_rejected(client, db_session):
    _user(db_session, "Analista", "a@test.com")
    legacy = jwt.encode({"sub": "a@test.com", "exp": 9999999999}, settings.SECRET_KEY, algorithm=settings.ALGORITHM)
    assert _me(client, {"Authorization": f"Bearer {legacy}"}).status_code == 401


def test_token_with_stale_version_is_rejected(client, db_session):
    user = _user(db_session, "Analista", "a@test.com")
    fresh = create_access_token(user.id, user.token_version)
    stale = create_access_token(user.id, user.token_version + 1)
    assert _me(client, {"Authorization": f"Bearer {fresh}"}).status_code == 200
    assert _me(client, {"Authorization": f"Bearer {stale}"}).status_code == 401
    expired = create_access_token(user.id, user.token_version, expires_delta=timedelta(seconds=-1))
    assert _me(client, {"Authorization": f"Bearer {expired}"}).status_code == 401


# --- cuentas pendientes de activacion ---


def test_pending_account_cannot_sign_in(client, db_session):
    user = _user(db_session, "Analista", "p@test.com")
    user.activated_at = None
    user.hashed_password = UNUSABLE_PASSWORD  # como queda una cuenta creada por un administrador
    db_session.commit()

    # Nadie conoce una contrasena para esa cuenta
    for attempt in (PASSWORD, "", UNUSABLE_PASSWORD, "!"):
        response = client.post("/api/v1/auth/login", json={"email": "p@test.com", "password": attempt})
        assert response.status_code == 401, attempt


def test_pending_account_with_a_known_password_is_still_blocked(client, db_session):
    # Cuentas anteriores a la activacion por correo, creadas con una contrasena temporal conocida
    user = _user(db_session, "Analista", "legacy@test.com")
    user.activated_at = None
    db_session.commit()
    response = client.post("/api/v1/auth/login", json={"email": "legacy@test.com", "password": PASSWORD})
    assert response.status_code == 403 and "activada" in response.json()["detail"]
    # ni siquiera un token valido de esa cuenta sirve
    token = create_access_token(user.id, user.token_version)
    assert _me(client, {"Authorization": f"Bearer {token}"}).status_code == 401


def test_verify_password_never_raises_on_non_hash_values():
    assert verify_password("cualquiera", UNUSABLE_PASSWORD) is False
    assert verify_password("cualquiera", "") is False
    assert verify_password("cualquiera", "no-es-un-hash") is False
    assert verify_password("clave12345", hash_password("clave12345")) is True


# --- perfil de solo lectura ---


def test_me_returns_a_read_only_profile_with_employee_details(client, db_session):
    employee = _employee(db_session, "L-7", area="Logistica")
    user = _user(db_session, "Empleado", "emp@test.com", employee=employee)
    headers = _headers(client, "emp@test.com")

    body = _me(client, headers).json()
    assert body["email"] == "emp@test.com" and body["role"]["name"] == "Empleado" and body["created_at"]
    assert body["employee"] == {
        "id": employee.id, "legajo": "L-7", "first_name": "Ana", "last_name": "Perez L-7",
        "area": "Logistica", "position": "Operaria", "hire_date": "2020-01-01",
    }
    assert "must_change_password" not in body and "hashed_password" not in body
    assert user.id == body["id"]

    # Ya no hay edicion del perfil propio ni cambio de contrasena con la contrasena actual
    assert client.put("/api/v1/users/me", json={"full_name": "X"}, headers=headers).status_code in (403, 405, 422)
    assert client.post("/api/v1/auth/change-password", json={}, headers=headers).status_code == 404


def test_me_without_employee_has_no_employee_block(client, db_session):
    _user(db_session, "Analista", "a@test.com")
    assert _me(client, _headers(client, "a@test.com")).json()["employee"] is None
