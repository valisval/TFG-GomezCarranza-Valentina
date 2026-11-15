from datetime import datetime, timezone

from app.models.role import Role
from app.models.user import User
from app.core.security import hash_password


def _create_user(db_session, email="analista@absenceflow.com", password="password123"):
    role = Role(name="Analista", description="Analista de RRHH")
    db_session.add(role)
    db_session.commit()
    db_session.refresh(role)

    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name="Usuario de Prueba",
        role_id=role.id,
        activated_at=datetime.now(timezone.utc),
    )
    db_session.add(user)
    db_session.commit()
    return user


def test_login_success(client, db_session):
    _create_user(db_session)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "analista@absenceflow.com", "password": "password123"},
    )

    assert response.status_code == 200
    assert "access_token" in response.json()


def test_login_invalid_credentials(client, db_session):
    _create_user(db_session)

    response = client.post(
        "/api/v1/auth/login",
        json={"email": "analista@absenceflow.com", "password": "contrasena_incorrecta"},
    )

    assert response.status_code == 401


def test_registration_endpoint_no_longer_exists(client, db_session):
    body = {"email": "nuevo@absenceflow.com", "password": "password123", "full_name": "Nuevo Usuario"}
    assert client.post("/api/v1/auth/register", json=body).status_code in (404, 405)


def test_sin_rol_user_can_login_and_read_own_profile(client, db_session):
    # Cuentas "Sin rol" ya existentes (ya no se crean nuevas por autorregistro)
    role = Role(name="Sin rol")
    db_session.add(role)
    db_session.commit()
    db_session.add(
        User(
            email="nuevo@absenceflow.com",
            hashed_password=hash_password("password123"),
            full_name="Nuevo Usuario",
            role_id=role.id,
            activated_at=datetime.now(timezone.utc),
        )
    )
    db_session.commit()

    token = client.post(
        "/api/v1/auth/login", json={"email": "nuevo@absenceflow.com", "password": "password123"}
    ).json()["access_token"]
    me = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})

    assert me.status_code == 200
    assert me.json()["role"]["name"] == "Sin rol"
