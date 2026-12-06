from datetime import date

import pytest

from app.config import settings
from app.models.holiday import Holiday
from app.seed import HOLIDAYS
from app.services.dates import count_days
from tests.helpers import _employee, _headers, _payload, _type, _user, create_absence


@pytest.fixture()
def hr(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    return _headers(client, "hr@test.com")


@pytest.fixture()
def it(client, db_session):
    _user(db_session, "Administrador IT", "it@test.com")
    return _headers(client, "it@test.com")


def _holiday(db, day, name="Feriado", kind="feriado", jurisdiction=None, excludes=True):
    holiday = Holiday(date=day, name=name, kind=kind, jurisdiction=jurisdiction, excludes_business_days=excludes)
    db.add(holiday)
    db.commit()
    return holiday


def _balance(client, hr, employee, absence_type, reference="2026-03-02"):
    response = client.get(
        f"/api/v1/employees/{employee.id}/balance?absence_type_id={absence_type.id}&reference_date={reference}",
        headers=hr,
    )
    assert response.status_code == 200, response.text
    return response.json()


# --- calculo de dias habiles ---


def test_count_days_excludes_holidays_only_for_business_days():
    wednesday = date(2026, 3, 4)
    holidays = frozenset({wednesday, date(2026, 3, 7)})  # miercoles + un sabado
    assert count_days(date(2026, 3, 2), date(2026, 3, 6), True, holidays) == 4  # lun a vie sin el miercoles
    assert count_days(date(2026, 3, 2), date(2026, 3, 8), True, holidays) == 4  # el sabado no se descuenta dos veces
    assert count_days(date(2026, 3, 2), date(2026, 3, 6), False, holidays) == 5  # corridos: no afecta


def test_holiday_is_not_counted_against_business_day_quota(client, db_session, hr):
    employee = _employee(db_session)
    vac = _type(db_session, annual_days=10, counts_business_days=True)
    _holiday(db_session, date(2026, 3, 4))  # miercoles

    create_absence(client, hr, employee, vac, "2026-03-02", "2026-03-06")  # lun a vie

    assert _balance(client, hr, employee, vac)["used_days"] == 4


def test_holiday_lets_a_per_event_limit_stretch(client, db_session, hr):
    employee = _employee(db_session)
    paternidad = _type(db_session, days_per_event=5, counts_business_days=True)
    _holiday(db_session, date(2026, 3, 4))

    # lun 2 a lun 9 = 6 dias habiles sin feriado; con el miercoles feriado son 5
    create_absence(client, hr, employee, paternidad, "2026-03-02", "2026-03-09")


def test_range_with_only_holidays_and_weekends_is_rejected(client, db_session, hr):
    employee = _employee(db_session)
    absence_type = _type(db_session, counts_business_days=True)
    _holiday(db_session, date(2026, 3, 4))

    response = client.post("/api/v1/absences", json=_payload(employee, absence_type, "2026-03-04", "2026-03-04"), headers=hr)
    assert response.status_code == 400 and "ningun dia habil" in response.json()["detail"]


def test_calendar_day_types_ignore_holidays(client, db_session, hr):
    employee = _employee(db_session)
    corridos = _type(db_session, annual_days=10, counts_business_days=False)
    _holiday(db_session, date(2026, 3, 4))

    create_absence(client, hr, employee, corridos, "2026-03-02", "2026-03-06")

    assert _balance(client, hr, employee, corridos)["used_days"] == 5


def test_non_working_day_only_excludes_when_flag_is_set(client, it, db_session, hr):
    employee = _employee(db_session)
    absence_type = _type(db_session, annual_days=10, counts_business_days=True)
    puente = _holiday(db_session, date(2026, 3, 4), kind="no_laborable", excludes=False)

    create_absence(client, hr, employee, absence_type, "2026-03-02", "2026-03-06")
    assert _balance(client, hr, employee, absence_type)["used_days"] == 5  # el puente cuenta como habil

    edit = client.put(f"/api/v1/holidays/{puente.id}", json={"excludes_business_days": True}, headers=it)
    assert edit.status_code == 200
    assert _balance(client, hr, employee, absence_type)["used_days"] == 4  # ahora no cuenta


def test_vacation_proration_excludes_holidays(db_session):
    from app.seed import VACATION_QUOTA_RULE
    from app.services.vacations import SeniorityQuotaRule, vacation_days

    rule = SeniorityQuotaRule.model_validate(VACATION_QUOTA_RULE)
    hire = date(2026, 12, 1)  # 23 dias habiles sin feriados -> 1 dia
    assert vacation_days(hire, 2026, rule) == 1
    many = frozenset({date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 25)})  # 20 habiles -> 1 dia
    assert vacation_days(hire, 2026, rule, many) == 1
    assert vacation_days(hire, 2026, rule, many | {date(2026, 12, 10)}) == 0  # 19 habiles -> 0


# --- jurisdiccion ---


def test_company_province_selects_which_regional_holidays_apply(client, db_session, hr, monkeypatch):
    employee = _employee(db_session)
    absence_type = _type(db_session, annual_days=10, counts_business_days=True)
    _holiday(db_session, date(2026, 3, 4), "Nacional")
    _holiday(db_session, date(2026, 3, 5), "Cordoba", jurisdiction="AR-X")
    _holiday(db_session, date(2026, 3, 6), "CABA", jurisdiction="AR-C")
    create_absence(client, hr, employee, absence_type, "2026-03-02", "2026-03-06")  # lun a vie

    monkeypatch.setattr(settings, "COMPANY_PROVINCE", None)
    assert _balance(client, hr, employee, absence_type)["used_days"] == 4  # solo el nacional
    monkeypatch.setattr(settings, "COMPANY_PROVINCE", "AR-X")
    assert _balance(client, hr, employee, absence_type)["used_days"] == 3  # nacional + Cordoba
    monkeypatch.setattr(settings, "COMPANY_PROVINCE", "AR-B")
    assert _balance(client, hr, employee, absence_type)["used_days"] == 4  # Buenos Aires no tiene propios aca


def test_calendar_endpoint_returns_only_applicable_holidays(client, it, db_session, hr, monkeypatch):
    _holiday(db_session, date(2026, 11, 9), "Papa")
    _holiday(db_session, date(2026, 11, 10), "Cordoba", jurisdiction="AR-X")
    _holiday(db_session, date(2026, 11, 10), "CABA", jurisdiction="AR-C")
    _holiday(db_session, date(2026, 11, 11), "Buenos Aires", jurisdiction="AR-B")

    monkeypatch.setattr(settings, "COMPANY_PROVINCE", "AR-C")
    rows = client.get("/api/v1/holidays?from=2026-11-01&to=2026-11-30", headers=hr).json()
    assert [row["name"] for row in rows] == ["Papa", "CABA"]

    manage = client.get("/api/v1/holidays/manage?year=2026", headers=it).json()
    assert len(manage) == 4  # HR ve todas las jurisdicciones


# --- anios sin feriados cargados ---


def test_missing_holidays_year_warns_but_still_calculates(client, db_session, hr):
    employee = _employee(db_session)
    business = _type(db_session, code="habiles", counts_business_days=True)
    calendar = _type(db_session, code="corridos", counts_business_days=False)

    created = client.post("/api/v1/absences", json=_payload(employee, business, "2026-03-02", "2026-03-03"), headers=hr)
    assert created.status_code == 201
    assert any("2026" in warning for warning in created.json()["warnings"])
    assert any("2026" in w for w in _balance(client, hr, employee, business)["warnings"])

    # Tipos en dias corridos no dependen de los feriados: sin aviso
    other = client.post("/api/v1/absences", json=_payload(employee, calendar, "2026-04-06", "2026-04-07"), headers=hr)
    assert other.json()["warnings"] == []

    # Con feriados nacionales cargados para el anio, desaparece el aviso
    _holiday(db_session, date(2026, 5, 1))
    again = client.post("/api/v1/absences", json=_payload(employee, business, "2026-06-01", "2026-06-02"), headers=hr)
    assert again.json()["warnings"] == []


def test_holiday_status_reports_missing_years(client, it, db_session, hr, monkeypatch):
    from app.services import clock

    # Antes del 1/10 solo se avisa por el anio en curso
    monkeypatch.setattr(clock, "today", lambda: date(2026, 9, 30))
    status = client.get("/api/v1/holidays/status", headers=it).json()
    assert status["year"] == 2026 and status["missing_years"] == [2026]

    # Desde el 1/10 tambien por el anio siguiente
    monkeypatch.setattr(clock, "today", lambda: date(2026, 10, 1))
    assert client.get("/api/v1/holidays/status", headers=it).json()["missing_years"] == [2026, 2027]

    _holiday(db_session, date(2026, 5, 1))
    assert client.get("/api/v1/holidays/status", headers=it).json()["missing_years"] == [2027]
    _holiday(db_session, date(2027, 1, 1))
    assert client.get("/api/v1/holidays/status", headers=it).json()["missing_years"] == []


def test_holiday_next_year_warning_month_is_configurable(client, it, db_session, hr, monkeypatch):
    from app.services import clock

    monkeypatch.setattr(clock, "today", lambda: date(2026, 9, 15))
    monkeypatch.setattr(settings, "HOLIDAY_NEXT_YEAR_WARNING_MONTH", 9)
    assert client.get("/api/v1/holidays/status", headers=it).json()["missing_years"] == [2026, 2027]


def test_it_can_manage_holidays(client, db_session):
    _user(db_session, "Administrador IT", "it@test.com")
    it = _headers(client, "it@test.com")
    created = client.post("/api/v1/holidays", json={"date": "2027-01-01", "name": "Anio Nuevo"}, headers=it)
    assert created.status_code == 201
    holiday_id = created.json()["id"]
    assert client.put(f"/api/v1/holidays/{holiday_id}", json={"name": "Otro"}, headers=it).status_code == 200
    assert client.get("/api/v1/holidays/manage?year=2027", headers=it).status_code == 200
    assert client.delete(f"/api/v1/holidays/{holiday_id}", headers=it).status_code == 204


# --- ABM de feriados (Administrador IT) ---


def test_holiday_crud(client, it, db_session):
    created = client.post(
        "/api/v1/holidays",
        json={"date": "2027-01-01", "name": "Anio Nuevo", "kind": "feriado", "excludes_business_days": True},
        headers=it,
    )
    assert created.status_code == 201
    holiday_id = created.json()["id"]
    assert created.json()["jurisdiction"] is None

    duplicate = client.post("/api/v1/holidays", json={"date": "2027-01-01", "name": "Otro"}, headers=it)
    assert duplicate.status_code == 409
    # Misma fecha en otra jurisdiccion: permitido
    assert client.post(
        "/api/v1/holidays", json={"date": "2027-01-01", "name": "Regional", "jurisdiction": "AR-X"}, headers=it
    ).status_code == 201

    updated = client.put(f"/api/v1/holidays/{holiday_id}", json={"name": "Año Nuevo", "kind": "no_laborable"}, headers=it)
    assert updated.status_code == 200 and updated.json()["name"] == "Año Nuevo" and updated.json()["kind"] == "no_laborable"
    # Mover a una fecha/jurisdiccion ocupada
    assert client.put(f"/api/v1/holidays/{holiday_id}", json={"jurisdiction": "AR-X"}, headers=it).status_code == 409
    assert client.put(f"/api/v1/holidays/{holiday_id}", json={"name": None}, headers=it).status_code in (400, 422)

    assert client.delete(f"/api/v1/holidays/{holiday_id}", headers=it).status_code == 204
    assert client.delete(f"/api/v1/holidays/{holiday_id}", headers=it).status_code == 404
    assert client.put("/api/v1/holidays/999999", json={"name": "x"}, headers=it).status_code == 404


def test_holiday_validation(client, it, hr):
    base = {"date": "2027-02-01", "name": "x"}
    assert client.post("/api/v1/holidays", json={**base, "jurisdiction": "Cordoba"}, headers=it).status_code == 422
    assert client.post("/api/v1/holidays", json={**base, "kind": "otro"}, headers=it).status_code == 422
    assert client.post("/api/v1/holidays", json={"date": "2027-02-01", "name": ""}, headers=it).status_code == 422


# --- datos del seed ---


def test_seed_holidays_are_consistent():
    keys = [(day, jurisdiction) for day, _name, _kind, jurisdiction, _ in HOLIDAYS]
    assert len(keys) == len(set(keys))
    assert {day.year for day, *_ in HOLIDAYS} == {2025, 2026, 2027}
    for _day, _name, kind, _jurisdiction, excludes in HOLIDAYS:
        assert kind in ("feriado", "no_laborable")
        if kind == "no_laborable":
            assert excludes is False  # los puentes no excluyen dias habiles por defecto
    by_key = {(d, j): (n, k) for d, n, k, j, _ in HOLIDAYS}
    assert (date(2026, 11, 9), None) in by_key
    for province in ("AR-X", "AR-C"):
        assert (date(2026, 11, 10), province) in by_key
    assert (date(2026, 11, 11), "AR-B") in by_key


# --- solo Administrador IT gestiona feriados ---


def test_hr_manager_cannot_manage_holidays_but_can_still_read_them(client, db_session, hr):
    holiday = _holiday(db_session, date(2026, 3, 4))
    assert client.get("/api/v1/holidays?from=2026-03-01&to=2026-03-31", headers=hr).status_code == 200
    assert client.get("/api/v1/holidays/manage?year=2026", headers=hr).status_code == 403
    assert client.get("/api/v1/holidays/status", headers=hr).status_code == 403
    assert client.post("/api/v1/holidays", json={"date": "2026-04-01", "name": "x"}, headers=hr).status_code == 403
    assert client.put(f"/api/v1/holidays/{holiday.id}", json={"name": "x"}, headers=hr).status_code == 403
    assert client.delete(f"/api/v1/holidays/{holiday.id}", headers=hr).status_code == 403


# --- los meses cerrados no se tocan ---

CLOSED = "Los feriados de meses ya cerrados no se pueden modificar"


@pytest.fixture()
def march_18(monkeypatch):
    from app.services import clock

    monkeypatch.setattr(clock, "today", lambda: date(2026, 3, 18))  # el mes en curso empieza el 2026-03-01


def test_holidays_before_the_current_month_cannot_be_edited_or_deleted(client, db_session, it, march_18):
    february = _holiday(db_session, date(2026, 2, 27))
    for response in (
        client.put(f"/api/v1/holidays/{february.id}", json={"name": "Otro nombre"}, headers=it),
        client.put(f"/api/v1/holidays/{february.id}", json={"excludes_business_days": False}, headers=it),
        client.put(f"/api/v1/holidays/{february.id}", json={"date": "2026-04-10"}, headers=it),  # ni sacarlo del mes cerrado
        client.delete(f"/api/v1/holidays/{february.id}", headers=it),
    ):
        assert response.status_code == 400
        assert response.json()["detail"] == CLOSED
    db_session.refresh(february)
    assert (february.date, february.name) == (date(2026, 2, 27), "Feriado")


def test_holidays_of_the_current_and_future_months_can_be_created_edited_and_deleted(client, db_session, it, march_18):
    first_day = client.post("/api/v1/holidays", json={"date": "2026-03-01", "name": "Primero"}, headers=it)
    future = client.post("/api/v1/holidays", json={"date": "2026-04-10", "name": "Futuro"}, headers=it)
    assert first_day.status_code == 201 and future.status_code == 201
    march_id, april_id = first_day.json()["id"], future.json()["id"]

    assert client.put(f"/api/v1/holidays/{march_id}", json={"name": "Editado"}, headers=it).status_code == 200
    assert client.put(f"/api/v1/holidays/{march_id}", json={"date": "2026-03-20"}, headers=it).status_code == 200
    assert client.put(f"/api/v1/holidays/{april_id}", json={"date": "2026-05-01"}, headers=it).status_code == 200
    assert client.delete(f"/api/v1/holidays/{march_id}", headers=it).status_code == 204
    assert client.delete(f"/api/v1/holidays/{april_id}", headers=it).status_code == 204


def test_holidays_cannot_be_created_or_moved_into_a_closed_month(client, db_session, it, march_18):
    created = client.post("/api/v1/holidays", json={"date": "2026-02-27", "name": "Viejo"}, headers=it)
    assert created.status_code == 400 and created.json()["detail"] == CLOSED
    assert db_session.query(Holiday).count() == 0

    march = _holiday(db_session, date(2026, 3, 20))
    moved = client.put(f"/api/v1/holidays/{march.id}", json={"date": "2026-02-27"}, headers=it)
    assert moved.status_code == 400 and moved.json()["detail"] == CLOSED
    db_session.refresh(march)
    assert march.date == date(2026, 3, 20)
