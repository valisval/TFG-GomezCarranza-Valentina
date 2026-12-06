from datetime import date

import pytest

from app.models.holiday import Holiday
from app.models.leave_balance import LeaveBalance
from app.seed import LEAVE_RULES
from tests.helpers import _employee, _headers, _type, _user, create_absence


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    from app.services import clock

    monkeypatch.setattr(clock, "today", lambda: date(2026, 11, 1))


@pytest.fixture()
def hr(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    return _headers(client, "hr@test.com")


def _vacation(db):
    return _type(db, code="vacaciones", **LEAVE_RULES["vacaciones"])


def _balance(client, hr, employee, absence_type, reference):
    response = client.get(
        f"/api/v1/employees/{employee.id}/balance?absence_type_id={absence_type.id}&reference_date={reference}", headers=hr
    )
    assert response.status_code == 200, response.text
    return response.json()


def _allocated(db, employee, absence_type, period):
    row = db.query(LeaveBalance).filter_by(employee_id=employee.id, absence_type_id=absence_type.id, year=period).one()
    db.refresh(row)
    return row.allocated_days


def _set_hire_date(client, hr, employee, hire_date):
    response = client.put(f"/api/v1/employees/{employee.id}", json={"hire_date": hire_date}, headers=hr)
    assert response.status_code == 200, response.text


def _open_periods(client, hr, employee, vac):
    """Crea (al primer uso) el saldo de un periodo cerrado (2025), el vigente (2026) y uno futuro (2027)."""
    for reference in ("2026-03-01", "2026-11-01", "2027-11-01"):
        _balance(client, hr, employee, vac, reference)


# --- 2. recalculo de saldos al editar hire_date ---


def test_editing_hire_date_recalculates_open_vacation_periods_only(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))  # 11 anios al 31/12/2026 -> 28 dias
    vac = _vacation(db_session)
    _open_periods(client, hr, employee, vac)
    assert [_allocated(db_session, employee, vac, p) for p in (2025, 2026, 2027)] == [28, 28, 28]

    _set_hire_date(client, hr, employee, "2024-01-01")  # 2 anios -> 15 dias

    assert _allocated(db_session, employee, vac, 2025) == 28  # periodo cerrado (termino el 30/9/2026): no cambia
    assert _allocated(db_session, employee, vac, 2026) == 15  # vigente: recalculado
    assert _allocated(db_session, employee, vac, 2027) == 15  # futuro: recalculado


def test_manually_adjusted_balances_are_respected(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))
    vac = _vacation(db_session)
    _open_periods(client, hr, employee, vac)

    adjusted = client.put(
        f"/api/v1/employees/{employee.id}/balance",
        json={"absence_type_id": vac.id, "allocated_days": 30, "reference_date": "2026-11-01"},
        headers=hr,
    )
    assert adjusted.status_code == 200 and adjusted.json()["allocated_days"] == 30
    row = db_session.query(LeaveBalance).filter_by(employee_id=employee.id, year=2026).one()
    assert row.manually_adjusted is True

    _set_hire_date(client, hr, employee, "2024-01-01")

    assert _allocated(db_session, employee, vac, 2026) == 30  # ajustado a mano: se respeta
    assert _allocated(db_session, employee, vac, 2027) == 15  # sin ajuste: recalculado
    # un saldo recalculado automaticamente nunca queda marcado como ajustado
    assert db_session.query(LeaveBalance).filter_by(employee_id=employee.id, year=2027).one().manually_adjusted is False


def test_hire_date_edit_does_not_touch_fixed_quota_balances_or_unchanged_dates(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))
    estudios = _type(db_session, code="estudios", **LEAVE_RULES["estudios"])
    vac = _vacation(db_session)
    _balance(client, hr, employee, estudios, "2026-11-01")
    _balance(client, hr, employee, vac, "2026-11-01")
    db_session.query(LeaveBalance).filter_by(absence_type_id=estudios.id).update({"allocated_days": 7})
    db_session.commit()

    # Misma fecha: no recalcula nada
    db_session.query(LeaveBalance).filter_by(absence_type_id=vac.id).update({"allocated_days": 99})
    db_session.commit()
    _set_hire_date(client, hr, employee, "2015-03-01")
    assert _allocated(db_session, employee, vac, 2026) == 99

    # Fecha distinta: recalcula vacaciones pero no el cupo fijo de estudios
    _set_hire_date(client, hr, employee, "2024-01-01")
    assert _allocated(db_session, employee, vac, 2026) == 15
    assert _allocated(db_session, employee, estudios, 2026) == 7


def test_balance_adjustment_is_only_for_hr_and_for_types_with_quota(client, db_session, hr):
    employee = _employee(db_session)
    with_quota = _type(db_session, code="estudios", annual_days=10)
    without_quota = _type(db_session, code="sin_cupo")
    body = {"absence_type_id": with_quota.id, "allocated_days": 4}

    assert client.put(f"/api/v1/employees/{employee.id}/balance", json=body, headers=hr).status_code == 200
    assert client.put(f"/api/v1/employees/{employee.id}/balance", json={**body, "absence_type_id": without_quota.id}, headers=hr).status_code == 400
    assert client.put(f"/api/v1/employees/{employee.id}/balance", json={**body, "allocated_days": -1}, headers=hr).status_code == 422
    assert client.put("/api/v1/employees/9999/balance", json=body, headers=hr).status_code == 404

    _user(db_session, "Analista", "anal@test.com")
    assert client.put(f"/api/v1/employees/{employee.id}/balance", json=body, headers=_headers(client, "anal@test.com")).status_code == 403


# --- 4. saldo negativo tras un cambio retroactivo ---


def test_negative_balance_after_retroactive_holiday_change_does_not_break_anything(client, db_session, hr, monkeypatch):
    _user(db_session, "Administrador IT", "it@test.com")  # solo IT gestiona feriados
    it = _headers(client, "it@test.com")
    from app.services import clock

    # Se carga el 2/3 el mismo dia: la regla de fechas no permite registrar ausencias con fecha pasada
    monkeypatch.setattr(clock, "today", lambda: date(2026, 3, 2))
    employee = _employee(db_session)
    absence_type = _type(db_session, annual_days=4, counts_business_days=True)
    holiday = Holiday(date=date(2026, 3, 4), name="Feriado", kind="feriado", excludes_business_days=True)
    db_session.add(holiday)
    db_session.commit()
    create_absence(client, hr, employee, absence_type, "2026-03-02", "2026-03-06")  # lun a vie con feriado: 4 dias
    assert _balance(client, hr, employee, absence_type, "2026-03-02")["available_days"] == 0

    # Se elimina el feriado: la ausencia ya existente pasa a consumir 5 dias de un cupo de 4
    assert client.delete(f"/api/v1/holidays/{holiday.id}", headers=it).status_code == 204

    balance = _balance(client, hr, employee, absence_type, "2026-03-02")
    assert (balance["allocated_days"], balance["used_days"], balance["available_days"]) == (4, 5, -1)

    # Los demas endpoints siguen respondiendo con el saldo negativo
    _user(db_session, "Empleado", "emp@test.com", employee=employee)
    me = _headers(client, "emp@test.com")
    rows = client.get("/api/v1/me/balances?reference_date=2026-03-02", headers=me).json()
    assert next(r for r in rows if r["absence_type_id"] == absence_type.id)["available_days"] == -1
    assert client.get("/api/v1/me/summary", headers=me).status_code == 200
    assert client.get("/api/v1/me/absences", headers=me).status_code == 200

    # No se pueden pedir mas dias, con un mensaje que explica el exceso (no "quedan -1")
    over = client.post(
        "/api/v1/absences",
        json={"employee_id": employee.id, "absence_type_id": absence_type.id, "start_date": "2026-04-06", "end_date": "2026-04-06"},
        headers=hr,
    )
    assert over.status_code == 400 and "excedido por 1" in over.json()["detail"]
