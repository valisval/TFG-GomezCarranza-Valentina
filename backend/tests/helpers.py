from datetime import date, datetime, timezone

from app.core.security import hash_password
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.area import Area
from app.models.employee import Employee
from app.models.leave_balance import LeaveBalance
from app.models.role import Role
from app.models.user import User

PASSWORD = "password123"
PASSWORD_HASH = hash_password(PASSWORD)  # bcrypt es lento: se calcula una sola vez
YEAR = 2026


def _area(db, name="Logistica"):
    area = db.query(Area).filter(Area.name == name).first()
    if not area:
        area = Area(name=name)
        db.add(area)
        db.commit()
    return area


def _employee(db, legajo="E1", hire_date=date(2020, 1, 1), area="Logistica"):
    employee = Employee(
        legajo=legajo, first_name="Ana", last_name=f"Perez {legajo}", area_id=_area(db, area).id,
        position="Operaria", hire_date=hire_date,
    )
    db.add(employee)
    db.commit()
    return employee


def _user(db, role_name, email, employee=None):
    role = db.query(Role).filter(Role.name == role_name).first() or Role(name=role_name)
    db.add(role)
    db.commit()
    user = User(
        email=email, hashed_password=PASSWORD_HASH, full_name="Usuario",
        role_id=role.id, employee_id=employee.id if employee else None,
        activated_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    return user


def _headers(client, email):
    token = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _type(db, code="vac", **kwargs):
    absence_type = AbsenceType(code=code, name=code, **kwargs)
    db.add(absence_type)
    db.commit()
    return absence_type


def _allocate(db, employee, absence_type, days):
    db.add(LeaveBalance(employee_id=employee.id, absence_type_id=absence_type.id, year=YEAR, allocated_days=days))
    db.commit()


def _payload(employee, absence_type, start, end):
    return {
        "employee_id": employee.id, "absence_type_id": absence_type.id,
        "start_date": start, "end_date": end,
    }


def create_absence(client, headers, employee, absence_type, start, end):
    response = client.post("/api/v1/absences", json=_payload(employee, absence_type, start, end), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def token_from_mail(message) -> str:
    """Token del enlace (#token=...) de un correo guardado en la bandeja en memoria."""
    import re

    match = re.search(r"#token=([\w-]+)", message.get_content())
    assert match, message.get_content()
    return match.group(1)


# --- archivos de prueba para adjuntos ---


def pdf_bytes(padding: int = 0) -> bytes:
    """PDF minimo con estructura valida; `padding` agrega bytes (comentarios) para llegar a un tamano exacto."""
    body = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n" + (b"%" + b"x" * (padding - 2) + b"\n" if padding > 2 else b"")
    return body + b"trailer\n<< /Root 1 0 R >>\n%%EOF\n"


def image_bytes(fmt: str = "PNG") -> bytes:
    import io

    from PIL import Image

    buffer = io.BytesIO()
    Image.new("RGB", (16, 16), (200, 30, 30)).save(buffer, fmt)
    return buffer.getvalue()


def upload(client, headers, absence_id, name="certificado.pdf", data=None, content_type="application/pdf"):
    return client.post(
        f"/api/v1/absences/{absence_id}/attachments",
        files={"file": (name, data if data is not None else pdf_bytes(), content_type)},
        headers=headers,
    )
