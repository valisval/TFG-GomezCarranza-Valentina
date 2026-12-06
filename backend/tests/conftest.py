from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app

SQLALCHEMY_TEST_DATABASE_URL = "sqlite:///:memory:"

engine = create_engine(
    SQLALCHEMY_TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def db_session():
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def mail_outbox(monkeypatch):
    """Los tests nunca envian correos reales: se guardan en memoria (app.services.mail.outbox)."""
    from app.config import settings
    from app.services import mail

    monkeypatch.setattr(settings, "MAIL_BACKEND", "memory")
    monkeypatch.setattr(settings, "FRONTEND_URL", "http://front.test")
    mail.outbox.clear()
    yield mail.outbox
    mail.outbox.clear()


# "Hoy" de los tests: anterior a las fechas fijas que usan, para que la regla de "no registrar ausencias con fecha
# anterior a hoy" no dependa del dia en que se corre la suite. Los tests de esa regla (y los que ya fijaban el
# reloj) lo reemplazan con monkeypatch.
TEST_TODAY = date(2026, 1, 1)


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    from app.services import clock

    monkeypatch.setattr(clock, "today", lambda: TEST_TODAY)
    return TEST_TODAY


@pytest.fixture(autouse=True)
def attachments_dir(monkeypatch, tmp_path):
    """Los adjuntos de los tests van a una carpeta temporal, nunca al almacenamiento real."""
    from app.config import settings

    directory = tmp_path / "attachments"
    monkeypatch.setattr(settings, "ATTACHMENTS_DIR", str(directory))
    return directory


@pytest.fixture()
def cast(client, db_session):
    """Un empleado con su cuenta (owner), otro empleado (other) y un usuario por rol de gestion."""
    from app.models.role import Role
    from tests.helpers import _employee, _headers, _user

    for name in ["HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT", "Sin rol"]:
        db_session.add(Role(name=name))
    db_session.commit()
    owner_employee = _employee(db_session, "E1")
    _user(db_session, "Empleado", "owner@test.com", employee=owner_employee)
    _user(db_session, "Empleado", "other@test.com", employee=_employee(db_session, "E2"))
    _user(db_session, "HR Manager", "hr@test.com")
    _user(db_session, "Coordinador", "coord@test.com")
    _user(db_session, "Analista", "anal@test.com")
    _user(db_session, "Administrador IT", "it@test.com")
    return {
        "employee": owner_employee,
        **{key: _headers(client, f"{key}@test.com") for key in ("owner", "other", "hr", "coord", "anal", "it")},
    }
