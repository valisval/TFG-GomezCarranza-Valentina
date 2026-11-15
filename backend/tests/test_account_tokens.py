import hashlib
from datetime import timedelta

import pytest

from app.config import settings
from app.models.password_reset_token import PasswordResetToken
from app.models.role import Role
from app.models.user import User
from app.services import clock, mail
from app.services.account_tokens import mask_email
from tests.helpers import PASSWORD, _headers, _user, token_from_mail

NEW_PASSWORD = "claveNueva123"
INVALID_LINK = "El enlace no es valido o ya vencio. Pedi uno nuevo."


@pytest.fixture()
def clock_control(monkeypatch):
    """Permite avanzar el reloj para simular vencimientos y la ventana del limite de solicitudes."""
    state = {"now": clock.now()}
    monkeypatch.setattr(clock, "now", lambda: state["now"])
    return lambda **delta: state.update(now=state["now"] + timedelta(**delta))


def _forgot(client, email):
    return client.post("/api/v1/auth/forgot-password", json={"email": email})


def _reset(client, token, password=NEW_PASSWORD):
    return client.post("/api/v1/auth/reset-password", json={"token": token, "new_password": password})


def _login_status(client, email, password):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password}).status_code


def _pending_user(db, email="p@test.com", role="Analista"):
    user = _user(db, role, email)
    user.activated_at = None
    user.hashed_password = "!"
    db.commit()
    return user


# --- reset: token valido ---


def test_valid_reset_token_changes_the_password_once(client, db_session, mail_outbox):
    user = _user(db_session, "Analista", "a@test.com")
    _forgot(client, "a@test.com")
    token = token_from_mail(mail_outbox[0])
    assert f"http://front.test/reset-password#token={token}" in mail_outbox[0].get_content()

    response = _reset(client, token)

    assert response.status_code == 200
    assert _login_status(client, "a@test.com", NEW_PASSWORD) == 200
    assert _login_status(client, "a@test.com", PASSWORD) == 401
    db_session.refresh(user)
    assert user.token_version == 1


def test_using_a_token_closes_the_other_sessions(client, db_session, mail_outbox):
    _user(db_session, "Analista", "a@test.com")
    open_session = _headers(client, "a@test.com")
    _forgot(client, "a@test.com")

    assert _reset(client, token_from_mail(mail_outbox[0])).status_code == 200

    assert client.get("/api/v1/users/me", headers=open_session).status_code == 401


def test_only_the_token_hash_is_stored(client, db_session, mail_outbox):
    _user(db_session, "Analista", "a@test.com")
    _forgot(client, "a@test.com")
    raw = token_from_mail(mail_outbox[0])

    row = db_session.query(PasswordResetToken).one()
    assert row.token_hash == hashlib.sha256(raw.encode()).hexdigest()
    assert raw not in (row.token_hash, row.purpose) and len(raw) >= 40
    assert row.used_at is None and row.purpose == "reset"
    assert row.expires_at.replace(tzinfo=None) - row.created_at.replace(tzinfo=None) == timedelta(minutes=30)


# --- reset: vencido, ya usado, inexistente: mismo error ---


def test_expired_reset_token_is_rejected(client, db_session, mail_outbox, clock_control):
    _user(db_session, "Analista", "a@test.com")
    _forgot(client, "a@test.com")
    token = token_from_mail(mail_outbox[0])

    clock_control(minutes=29)
    assert _reset(client, "x" + token[1:]).status_code == 400  # (token equivocado, a modo de control)

    clock_control(minutes=2)  # ya pasaron 31 minutos
    response = _reset(client, token)
    assert response.status_code == 400 and response.json()["detail"] == INVALID_LINK
    assert _login_status(client, "a@test.com", NEW_PASSWORD) == 401 and _login_status(client, "a@test.com", PASSWORD) == 200


def test_token_is_valid_right_up_to_its_expiry(client, db_session, mail_outbox, clock_control):
    _user(db_session, "Analista", "a@test.com")
    _forgot(client, "a@test.com")
    clock_control(minutes=29, seconds=59)
    assert _reset(client, token_from_mail(mail_outbox[0])).status_code == 200


def test_used_token_cannot_be_used_again(client, db_session, mail_outbox):
    _user(db_session, "Analista", "a@test.com")
    _forgot(client, "a@test.com")
    token = token_from_mail(mail_outbox[0])

    assert _reset(client, token).status_code == 200
    again = _reset(client, token, "otraClave456")
    assert again.status_code == 400 and again.json()["detail"] == INVALID_LINK
    assert _login_status(client, "a@test.com", NEW_PASSWORD) == 200  # la contrasena no volvio a cambiar


def test_unknown_expired_and_used_tokens_get_the_same_answer(client, db_session, mail_outbox, clock_control):
    _user(db_session, "Analista", "a@test.com")
    _forgot(client, "a@test.com")
    used = token_from_mail(mail_outbox[0])
    _reset(client, used)
    _forgot(client, "a@test.com")
    expired = token_from_mail(mail_outbox[1])
    clock_control(minutes=31)

    answers = {(r.status_code, r.text) for r in (_reset(client, used), _reset(client, expired), _reset(client, "no-existe"))}
    assert len(answers) == 1 and answers.pop()[0] == 400


def test_new_request_invalidates_the_previous_link(client, db_session, mail_outbox):
    _user(db_session, "Analista", "a@test.com")
    _forgot(client, "a@test.com")
    _forgot(client, "a@test.com")
    first, second = (token_from_mail(m) for m in mail_outbox)

    assert _reset(client, first).status_code == 400
    assert _reset(client, second).status_code == 200


def test_password_rules_apply_and_a_failed_attempt_keeps_the_token(client, db_session, mail_outbox):
    _user(db_session, "Analista", "a@test.com")
    _forgot(client, "a@test.com")
    token = token_from_mail(mail_outbox[0])

    assert _reset(client, token, "corta").status_code == 422  # menos de 8
    assert _reset(client, token, "x" * 73).status_code == 422  # mas de 72
    assert _reset(client, token, "x" * 72).status_code == 200  # el maximo permitido


def test_using_one_link_invalidates_every_pending_link_of_the_user(client, db_session, mail_outbox, monkeypatch):
    user = _pending_user(db_session)
    from app.services.account_tokens import ACTIVATION, RESET, issue_token

    activation = issue_token(db_session, user, ACTIVATION)
    reset = issue_token(db_session, user, RESET)
    db_session.commit()

    assert _reset(client, reset).status_code == 200
    assert _reset(client, activation).status_code == 400


# --- olvido de contrasena: respuesta siempre igual ---


def test_forgot_password_answers_the_same_for_every_case(client, db_session, mail_outbox):
    _user(db_session, "Analista", "exists@test.com")
    inactive = _user(db_session, "Analista", "inactive@test.com")
    inactive.is_active = False
    db_session.commit()

    answers = [
        _forgot(client, email)
        for email in ("exists@test.com", "EXISTS@test.com", "inactive@test.com", "nobody@test.com", "otro@dominio.org")
    ]
    assert {(r.status_code, r.text) for r in answers} == {(200, answers[0].text)}
    assert answers[0].json()["message"].startswith("Si el email existe")
    # El correo solo sale para cuentas existentes y activas (sin distinguir mayusculas)
    assert [m["To"] for m in mail_outbox] == ["exists@test.com", "exists@test.com"]


def test_forgot_password_is_identical_when_the_rate_limit_is_exceeded(client, db_session, mail_outbox, clock_control):
    _user(db_session, "Analista", "a@test.com")
    texts = []
    for _ in range(settings.TOKEN_REQUESTS_MAX + 2):
        response = _forgot(client, "a@test.com")
        texts.append((response.status_code, response.text))
    assert len(set(texts)) == 1  # mismo status y mismo cuerpo aun superado el limite
    assert len(mail_outbox) == settings.TOKEN_REQUESTS_MAX == 3  # pero no se envian mas correos

    clock_control(minutes=61)  # pasada la ventana, vuelve a funcionar
    _forgot(client, "a@test.com")
    assert len(mail_outbox) == 4


def test_forgot_password_validates_the_email_format_only(client):
    assert client.post("/api/v1/auth/forgot-password", json={"email": "no-es-un-mail"}).status_code == 422


def test_forgot_password_for_a_pending_account_activates_it(client, db_session, mail_outbox):
    user = _pending_user(db_session)
    _forgot(client, "p@test.com")
    assert _reset(client, token_from_mail(mail_outbox[0])).status_code == 200
    db_session.refresh(user)
    assert user.activation_pending is False and _login_status(client, "p@test.com", NEW_PASSWORD) == 200


# --- cambio de contrasena desde el perfil (autenticado) ---


def test_request_password_change_masks_the_email_and_sends_the_link(client, db_session, mail_outbox):
    _user(db_session, "Analista", "sarah@dominio.com")
    headers = _headers(client, "sarah@dominio.com")

    response = client.post("/api/v1/auth/request-password-change", headers=headers)

    assert response.status_code == 200
    assert response.json()["email_masked"] == "s***@dominio.com"
    assert response.json()["message"] == "Te enviamos un correo a s***@dominio.com con las instrucciones"
    assert mail_outbox[0]["To"] == "sarah@dominio.com"
    assert _reset(client, token_from_mail(mail_outbox[0])).status_code == 200


def test_request_password_change_is_rate_limited(client, db_session, mail_outbox, clock_control):
    _user(db_session, "Analista", "a@test.com")
    headers = _headers(client, "a@test.com")

    for _ in range(3):
        assert client.post("/api/v1/auth/request-password-change", headers=headers).status_code == 200
    limited = client.post("/api/v1/auth/request-password-change", headers=headers)
    assert limited.status_code == 429 and limited.headers["Retry-After"] == "3600" and len(mail_outbox) == 3

    clock_control(minutes=61)
    assert client.post("/api/v1/auth/request-password-change", headers=headers).status_code == 200


def test_request_password_change_needs_login_and_reports_mail_failures(client, db_session, monkeypatch):
    assert client.post("/api/v1/auth/request-password-change").status_code == 401
    _user(db_session, "Sin rol", "sr@test.com")  # cualquier cuenta autenticada, incluido "Sin rol"
    headers = _headers(client, "sr@test.com")
    monkeypatch.setattr("app.services.account_tokens.send_mail", lambda *args, **kwargs: False)
    assert client.post("/api/v1/auth/request-password-change", headers=headers).status_code == 502


def test_rate_limits_are_per_user_and_per_purpose(client, db_session, mail_outbox):
    _user(db_session, "Analista", "a@test.com")
    _user(db_session, "Analista", "b@test.com")
    for _ in range(5):
        _forgot(client, "a@test.com")
    _forgot(client, "b@test.com")
    assert [m["To"] for m in mail_outbox].count("a@test.com") == 3 and [m["To"] for m in mail_outbox].count("b@test.com") == 1


# --- activacion ---


def _invite(client, db_session, mail_outbox):
    admin = _user(db_session, "Administrador IT", "it@test.com")
    if not db_session.query(Role).filter_by(name="Analista").first():
        db_session.add(Role(name="Analista"))
        db_session.commit()
    headers = _headers(client, "it@test.com")
    created = client.post("/api/v1/users", json={"first_name": "Nora", "last_name": "Suarez", "email": "nora@test.com", "role": "Analista"}, headers=headers)
    assert created.status_code == 201, created.text
    return headers, admin, token_from_mail(mail_outbox[0])


def test_valid_activation_sets_the_password_and_enables_login(client, db_session, mail_outbox):
    _, _, token = _invite(client, db_session, mail_outbox)
    nora = db_session.query(User).filter_by(email="nora@test.com").one()
    assert nora.activation_pending is True

    assert _reset(client, token).status_code == 200

    db_session.refresh(nora)
    assert nora.activation_pending is False and nora.token_version == 1
    assert _login_status(client, "nora@test.com", NEW_PASSWORD) == 200
    # el enlace era de un solo uso
    assert _reset(client, token).status_code == 400


def test_expired_activation_leaves_the_account_pending(client, db_session, mail_outbox, clock_control):
    headers, _, token = _invite(client, db_session, mail_outbox)
    row = db_session.query(PasswordResetToken).one()
    assert row.expires_at.replace(tzinfo=None) - row.created_at.replace(tzinfo=None) == timedelta(hours=72)

    clock_control(hours=71, minutes=59)
    # un minuto antes de vencer todavia sirve: lo comprobamos con otra invitacion para no consumir esta
    clock_control(minutes=2)  # ahora si: 72h y 1 min
    response = _reset(client, token)

    assert response.status_code == 400 and response.json()["detail"] == INVALID_LINK
    nora = db_session.query(User).filter_by(email="nora@test.com").one()
    assert nora.activation_pending is True and _login_status(client, "nora@test.com", NEW_PASSWORD) == 401


def test_activation_link_is_valid_until_72_hours(client, db_session, mail_outbox, clock_control):
    _, _, token = _invite(client, db_session, mail_outbox)
    clock_control(hours=71, minutes=59)
    assert _reset(client, token).status_code == 200


def test_activation_lifetime_is_configurable(client, db_session, mail_outbox, clock_control, monkeypatch):
    monkeypatch.setattr(settings, "ACTIVATION_TOKEN_HOURS", 1)
    _, _, token = _invite(client, db_session, mail_outbox)
    assert "1 horas" in mail_outbox[0].get_content()
    clock_control(hours=1, minutes=1)
    assert _reset(client, token).status_code == 400


def test_resending_the_invitation_invalidates_the_previous_one(client, db_session, mail_outbox):
    headers, _, first = _invite(client, db_session, mail_outbox)
    nora = db_session.query(User).filter_by(email="nora@test.com").one()

    assert client.post(f"/api/v1/users/{nora.id}/resend-invitation", headers=headers).status_code == 200
    second = token_from_mail(mail_outbox[1])

    assert _reset(client, first).status_code == 400
    assert _reset(client, second).status_code == 200
    assert _login_status(client, "nora@test.com", NEW_PASSWORD) == 200


# --- utilidades y correo ---


def test_mask_email():
    assert mask_email("sarah@dominio.com") == "s***@dominio.com"
    assert mask_email("a@x.org") == "a***@x.org"


def test_smtp_backend_uses_the_configured_server(monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            calls.append(("starttls",))

        def login(self, user, password):
            calls.append(("login", user, password))

        def send_message(self, message):
            calls.append(("send", message["To"], message["From"], message["Subject"]))

    monkeypatch.setattr("app.services.mail.smtplib.SMTP", FakeSMTP)
    for name, value in dict(MAIL_BACKEND="smtp", SMTP_HOST="smtp.test", SMTP_PORT=2525, SMTP_USER="u", SMTP_PASSWORD="p", SMTP_FROM="App <app@test>", SMTP_STARTTLS=True).items():
        monkeypatch.setattr(settings, name, value)

    assert mail.send_mail("dest@test.com", "Asunto", "Cuerpo") is True
    assert calls == [("connect", "smtp.test", 2525), ("starttls",), ("login", "u", "p"), ("send", "dest@test.com", "App <app@test>", "Asunto")]

    # Sin STARTTLS ni usuario (Mailpit en desarrollo)
    calls.clear()
    monkeypatch.setattr(settings, "SMTP_STARTTLS", False)
    monkeypatch.setattr(settings, "SMTP_USER", "")
    assert mail.send_mail("dest@test.com", "Asunto", "Cuerpo") is True
    assert [c[0] for c in calls] == ["connect", "send"]


def test_mail_failures_never_raise(monkeypatch):
    def boom(*args, **kwargs):
        raise OSError("sin conexion")

    monkeypatch.setattr("app.services.mail.smtplib.SMTP", boom)
    monkeypatch.setattr(settings, "MAIL_BACKEND", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.test")
    assert mail.send_mail("dest@test.com", "Asunto", "Cuerpo") is False
    monkeypatch.setattr(settings, "SMTP_HOST", "")  # sin servidor configurado
    assert mail.send_mail("dest@test.com", "Asunto", "Cuerpo") is False


def test_console_backend_is_refused_in_production(monkeypatch):
    monkeypatch.setattr(settings, "MAIL_BACKEND", "console")
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    assert mail.send_mail("dest@test.com", "Asunto", "Cuerpo con enlace") is False
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    assert mail.send_mail("dest@test.com", "Asunto", "Cuerpo con enlace") is True
