import pytest

from app.models.employee import Employee
from app.models.password_reset_token import PasswordResetToken
from app.models.role import Role
from app.models.user import User
from app.services import mail
from app.services.account_tokens import hash_token
from tests.helpers import PASSWORD, _area, _employee, _headers, _user, token_from_mail

ALL_ROLES = ["HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT", "Sin rol"]


@pytest.fixture()
def it(client, db_session):
    for name in ALL_ROLES:
        db_session.add(Role(name=name))
    db_session.commit()
    _user(db_session, "Administrador IT", "it@test.com")
    return _headers(client, "it@test.com")


def _payload(**overrides):
    body = {"first_name": "Nora", "last_name": "Suarez", "email": "nora@test.com", "role": "Analista"}
    body.update(overrides)
    return body


def _new_employee(area_id, **overrides):
    data = {"mode": "new", "legajo": "L-100", "area_id": area_id, "position": "Operaria", "hire_date": "2024-02-01"}
    data.update(overrides)
    return data


# --- alta: invitacion por correo, sin contrasenas ---


def test_create_user_sends_an_activation_mail_and_no_one_knows_a_password(client, db_session, it, mail_outbox):
    employee = _employee(db_session)

    response = client.post(
        "/api/v1/users", json=_payload(role="Empleado", employee={"mode": "existing", "employee_id": employee.id}), headers=it
    )

    assert response.status_code == 201
    body = response.json()
    assert body["invitation_sent"] is True and "temporary_password" not in body
    assert body["user"]["full_name"] == "Nora Suarez" and body["user"]["role"]["name"] == "Empleado"
    assert body["user"]["employee_id"] == employee.id and body["user"]["activation_pending"] is True

    # El mail lleva el enlace de activacion (en el fragmento, nunca en la query)
    assert len(mail_outbox) == 1
    message = mail_outbox[0]
    assert message["To"] == "nora@test.com" and "Activá tu cuenta" in message["Subject"]
    raw = token_from_mail(message)
    assert f"http://front.test/activar-cuenta#token={raw}" in message.get_content()
    assert "72 horas" in message.get_content()

    # En la base: sin contrasena utilizable y solo el hash del token
    user = db_session.query(User).filter_by(email="nora@test.com").one()
    assert user.activation_pending and user.hashed_password == "!"
    stored = db_session.query(PasswordResetToken).filter_by(user_id=user.id).one()
    assert stored.purpose == "activation" and stored.token_hash == hash_token(raw) and raw not in stored.token_hash
    assert client.post("/api/v1/auth/login", json={"email": "nora@test.com", "password": PASSWORD}).status_code == 401


def test_create_user_with_new_employee_in_one_step(client, db_session, it):
    area = _area(db_session)

    response = client.post("/api/v1/users", json=_payload(role="Empleado", employee=_new_employee(area.id)), headers=it)

    assert response.status_code == 201
    employee = db_session.query(Employee).filter_by(legajo="L-100").one()
    assert (employee.first_name, employee.last_name, employee.email) == ("Nora", "Suarez", "nora@test.com")
    assert employee.area_id == area.id and employee.position == "Operaria" and str(employee.hire_date) == "2024-02-01"
    assert response.json()["user"]["employee_id"] == employee.id and response.json()["user"]["employee"]["legajo"] == "L-100"


def test_failed_creation_leaves_nothing_behind(client, db_session, it, mail_outbox):
    area = _area(db_session)
    _employee(db_session, "L-100")  # legajo ocupado

    response = client.post("/api/v1/users", json=_payload(role="Empleado", employee=_new_employee(area.id)), headers=it)

    assert response.status_code == 409 and "legajo" in response.json()["detail"]
    assert db_session.query(User).filter_by(email="nora@test.com").count() == 0
    assert db_session.query(Employee).count() == 1  # tampoco se creo empleado
    assert db_session.query(PasswordResetToken).count() == 0 and not mail_outbox


def test_user_is_created_even_if_the_mail_cannot_be_sent(client, db_session, it, monkeypatch):
    monkeypatch.setattr("app.services.account_tokens.send_mail", lambda *args, **kwargs: False)
    response = client.post("/api/v1/users", json=_payload(), headers=it)
    assert response.status_code == 201 and response.json()["invitation_sent"] is False
    assert response.json()["user"]["activation_pending"] is True  # se puede reintentar con "Reenviar invitacion"


def test_create_user_applies_assignment_rules(client, db_session, it):
    employee = _employee(db_session)
    other = _employee(db_session, "E2")

    assert client.post("/api/v1/users", json=_payload(role="Empleado"), headers=it).status_code == 400  # exige empleado
    assert client.post("/api/v1/users", json=_payload(role="Sin rol"), headers=it).status_code == 400
    assert client.post("/api/v1/users", json=_payload(role="Inexistente"), headers=it).status_code == 404
    for index, role in enumerate(("Administrador IT", "HR Manager")):  # solo IT crea cuentas; puede crear cualquier rol
        assert client.post("/api/v1/users", json=_payload(role=role, email=f"p{index}@test.com"), headers=it).status_code == 201

    link = {"mode": "existing", "employee_id": employee.id}
    assert client.post("/api/v1/users", json=_payload(role="Empleado", employee=link), headers=it).status_code == 201
    again = client.post("/api/v1/users", json=_payload(role="Empleado", email="x@test.com", employee=link), headers=it)
    assert again.status_code == 409  # el mismo empleado no puede tener dos cuentas
    assert client.post("/api/v1/users", json=_payload(email="NORA@test.com", role="Analista"), headers=it).status_code == 409
    other.is_active = False
    db_session.commit()
    inactive = {"mode": "existing", "employee_id": other.id}
    assert client.post("/api/v1/users", json=_payload(email="i@test.com", role="Empleado", employee=inactive), headers=it).status_code == 400
    missing = {"mode": "existing", "employee_id": 9999}
    assert client.post("/api/v1/users", json=_payload(email="m@test.com", role="Empleado", employee=missing), headers=it).status_code == 404
    bad_area = _new_employee(9999, legajo="L-7")
    assert client.post("/api/v1/users", json=_payload(email="a@test.com", role="Empleado", employee=bad_area), headers=it).status_code == 404
    assert client.post("/api/v1/users", json=_payload(email="b@test.com", employee={"mode": "otro"}), headers=it).status_code == 422


# --- edicion ---


def test_edit_user_name_and_email(client, db_session, it):
    target = _user(db_session, "Analista", "t@test.com")
    it_user = db_session.query(User).filter_by(email="it@test.com").one()

    ok = client.put(f"/api/v1/users/{target.id}", json={"full_name": "Otro Nombre", "email": "nuevo@test.com"}, headers=it)
    assert ok.status_code == 200 and ok.json()["email"] == "nuevo@test.com" and ok.json()["full_name"] == "Otro Nombre"
    assert client.put(f"/api/v1/users/{target.id}", json={"email": "it@test.com"}, headers=it).status_code == 409
    assert client.put(f"/api/v1/users/{target.id}", json={"email": None}, headers=it).status_code in (400, 422)
    assert client.put(f"/api/v1/users/{target.id}", json={"role": "Empleado"}, headers=it).status_code == 422  # el rol va por /assignment
    assert client.put(f"/api/v1/users/{it_user.id}", json={"full_name": "X"}, headers=it).status_code == 409  # nadie se edita a si mismo
    assert client.put("/api/v1/users/9999", json={"full_name": "X"}, headers=it).status_code == 404


# --- reenviar invitacion ---


def test_resend_invitation_invalidates_the_previous_link(client, db_session, it, mail_outbox):
    client.post("/api/v1/users", json=_payload(), headers=it)
    user = db_session.query(User).filter_by(email="nora@test.com").one()
    first = token_from_mail(mail_outbox[0])

    resent = client.post(f"/api/v1/users/{user.id}/resend-invitation", headers=it)

    assert resent.status_code == 200 and resent.json()["email_sent"] is True
    assert len(mail_outbox) == 2
    second = token_from_mail(mail_outbox[1])
    assert first != second
    old = client.post("/api/v1/auth/reset-password", json={"token": first, "new_password": "nuevaclave123"})
    assert old.status_code == 400  # el enlace anterior ya no sirve
    new = client.post("/api/v1/auth/reset-password", json={"token": second, "new_password": "nuevaclave123"})
    assert new.status_code == 200


def test_resend_invitation_rules(client, db_session, it, mail_outbox):
    active = _user(db_session, "Analista", "active@test.com")
    assert client.post(f"/api/v1/users/{active.id}/resend-invitation", headers=it).status_code == 409  # ya activada
    assert client.post("/api/v1/users/9999/resend-invitation", headers=it).status_code == 404

    client.post("/api/v1/users", json=_payload(), headers=it)  # 1 token de activacion
    pending = db_session.query(User).filter_by(email="nora@test.com").one()
    assert client.post(f"/api/v1/users/{pending.id}/resend-invitation", headers=it).status_code == 200  # 2
    assert client.post(f"/api/v1/users/{pending.id}/resend-invitation", headers=it).status_code == 200  # 3
    limited = client.post(f"/api/v1/users/{pending.id}/resend-invitation", headers=it)
    assert limited.status_code == 429 and len(mail_outbox) == 3


# --- reseteo por IT: mail, nunca una contrasena ---


def test_it_reset_sends_a_mail_and_does_not_touch_the_password(client, db_session, it, mail_outbox):
    target = _user(db_session, "Analista", "t@test.com")
    session = _headers(client, "t@test.com")
    before = target.hashed_password

    response = client.post(f"/api/v1/users/{target.id}/reset-password", headers=it)

    assert response.status_code == 200 and response.json()["email_sent"] is True
    assert "temporary_password" not in response.json() and "password" not in response.text.lower().replace("contrasena", "")
    db_session.refresh(target)
    assert target.hashed_password == before and target.token_version == 0
    assert client.post("/api/v1/auth/login", json={"email": "t@test.com", "password": PASSWORD}).status_code == 200
    assert mail_outbox[0]["To"] == "t@test.com" and "30 minutos" in mail_outbox[0].get_content()

    # Recien al usar el enlace cambia la contrasena y se cierran las sesiones abiertas
    token = token_from_mail(mail_outbox[0])
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": "claveNueva99"}).status_code == 200
    assert client.get("/api/v1/users/me", headers=session).status_code == 401


def test_it_reset_rules(client, db_session, it):
    it_user = db_session.query(User).filter_by(email="it@test.com").one()
    pending = _user(db_session, "Analista", "p@test.com")
    pending.activated_at = None
    db_session.commit()
    active = _user(db_session, "Analista", "a@test.com")

    assert client.post(f"/api/v1/users/{it_user.id}/reset-password", headers=it).status_code == 409  # propia
    assert client.post(f"/api/v1/users/{pending.id}/reset-password", headers=it).status_code == 409  # primero se activa
    assert client.post("/api/v1/users/9999/reset-password", headers=it).status_code == 404
    for _ in range(3):
        assert client.post(f"/api/v1/users/{active.id}/reset-password", headers=it).status_code == 200
    assert client.post(f"/api/v1/users/{active.id}/reset-password", headers=it).status_code == 429


def test_failed_mail_on_reset_is_reported(client, db_session, it, monkeypatch):
    target = _user(db_session, "Analista", "t@test.com")
    monkeypatch.setattr("app.services.account_tokens.send_mail", lambda *args, **kwargs: False)
    response = client.post(f"/api/v1/users/{target.id}/reset-password", headers=it)
    assert response.status_code == 200 and response.json()["email_sent"] is False
