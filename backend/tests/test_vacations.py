from datetime import date

import pytest

from app.models.leave_balance import LeaveBalance
from app.seed import ABSENCE_TYPES, LEAVE_RULES, VACATION_QUOTA_RULE
from app.services.dates import period_bounds, period_of
from app.services.vacations import SeniorityQuotaRule, vacation_days
from tests.helpers import _employee, _headers, _payload, _type, _user, create_absence

RULE = SeniorityQuotaRule.model_validate(VACATION_QUOTA_RULE)


@pytest.fixture()
def hr(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    return _headers(client, "hr@test.com")


def _seed_type(db, code):
    """Tipo de ausencia con las reglas reales de seed.py (nada fijo en el test)."""
    return _type(db, code=code, **LEAVE_RULES[code])


def _balance(client, hr, employee, absence_type, reference_date):
    response = client.get(
        f"/api/v1/employees/{employee.id}/balance?absence_type_id={absence_type.id}&reference_date={reference_date}",
        headers=hr,
    )
    assert response.status_code == 200, response.text
    return response.json()


# --- periodos ---


def test_period_of_starts_on_october_first():
    assert period_of(date(2026, 9, 30), 10, 1) == 2025
    assert period_of(date(2026, 10, 1), 10, 1) == 2026
    assert period_of(date(2027, 1, 15), 10, 1) == 2026
    assert period_of(date(2026, 12, 31), 1, 1) == 2026
    assert period_bounds(2026, 10, 1) == (date(2026, 10, 1), date(2027, 9, 30))
    assert period_bounds(2026, 1, 1) == (date(2026, 1, 1), date(2026, 12, 31))


# --- dias por antiguedad: limites EXCLUSIVOS (compara fechas contra el 31/12) ---


@pytest.mark.parametrize(
    "hire_date, expected",
    [
        (date(2021, 12, 31), 15),  # exactamente 5 anios -> primer tramo
        (date(2021, 12, 30), 21),  # 5 anios + 1 dia -> segundo tramo
        (date(2016, 12, 31), 21),  # exactamente 10 anios
        (date(2016, 12, 30), 28),  # 10 anios + 1 dia
        (date(2006, 12, 31), 28),  # exactamente 20 anios
        (date(2006, 12, 30), 35),  # 20 anios + 1 dia
        (date(2025, 1, 1), 15),  # ingreso anterior al corte del anio: tramo (no proporcional)
        (date(2026, 6, 30), 15),  # un dia antes del corte 1/7
    ],
)
def test_vacation_days_tier_boundaries(hire_date, expected):
    assert vacation_days(hire_date, 2026, RULE) == expected


def test_vacation_days_leap_day_hire():
    # 29/2/2016: su aniversario 10 cae el 28/2/2026 en un anio no bisiesto -> ya excede 10 anios al 31/12/2026
    assert vacation_days(date(2016, 2, 29), 2026, RULE) == 28


def test_vacation_days_proration_and_rounding_down():
    assert vacation_days(date(2026, 7, 1), 2026, RULE) == 6  # 132 dias habiles // 20
    assert vacation_days(date(2026, 12, 1), 2026, RULE) == 1  # 23 // 20 = 1 (hacia abajo)
    assert vacation_days(date(2026, 12, 15), 2026, RULE) == 0  # menos de 20 dias habiles
    assert vacation_days(date(2027, 1, 1), 2026, RULE) == 0  # ingreso posterior al periodo


# --- vacaciones de punta a punta ---


def test_vacation_balance_created_on_first_use_from_seniority(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))  # 11 anios al 31/12/2026 -> 28
    vac = _seed_type(db_session, "vacaciones")

    balance = _balance(client, hr, employee, vac, "2026-11-01")

    assert balance["period"] == 2026
    assert balance["period_start"] == "2026-10-01" and balance["period_end"] == "2027-09-30"
    assert (balance["allocated_days"], balance["used_days"], balance["available_days"]) == (28, 0, 28)
    assert balance["counts_business_days"] is False
    assert db_session.query(LeaveBalance).filter_by(employee_id=employee.id, year=2026).one().allocated_days == 28


def test_vacation_balance_does_not_overwrite_manual_adjustment(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))
    vac = _seed_type(db_session, "vacaciones")
    db_session.add(LeaveBalance(employee_id=employee.id, absence_type_id=vac.id, year=2026, allocated_days=30))
    db_session.commit()

    assert _balance(client, hr, employee, vac, "2026-11-01")["allocated_days"] == 30


def test_vacations_across_december_january_are_valid_and_use_calendar_days(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))
    vac = _seed_type(db_session, "vacaciones")

    create_absence(client, hr, employee, vac, "2026-12-28", "2027-01-03")  # 7 dias corridos, un solo periodo

    assert _balance(client, hr, employee, vac, "2027-02-01")["used_days"] == 7


def test_vacation_discounts_from_the_right_period(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))
    vac = _seed_type(db_session, "vacaciones")

    create_absence(client, hr, employee, vac, "2026-11-02", "2026-11-04")  # periodo 2026 (3 dias)
    create_absence(client, hr, employee, vac, "2027-02-01", "2027-02-02")  # tambien periodo 2026 (2 dias)
    create_absence(client, hr, employee, vac, "2027-10-04", "2027-10-04")  # periodo 2027
    create_absence(client, hr, employee, vac, "2026-09-28", "2026-09-29")  # periodo 2025

    assert _balance(client, hr, employee, vac, "2026-12-01")["used_days"] == 5
    assert _balance(client, hr, employee, vac, "2027-10-05")["used_days"] == 1
    assert _balance(client, hr, employee, vac, "2026-09-30")["used_days"] == 2


def test_vacation_cannot_span_two_periods(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))
    vac = _seed_type(db_session, "vacaciones")

    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-09-30", "2026-10-02"), headers=hr)
    assert response.status_code == 400 and "dos periodos" in response.json()["detail"]


def test_vacation_does_not_require_october_april_window(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2015, 3, 1))
    vac = _seed_type(db_session, "vacaciones")
    # Julio: fuera de octubre-abril, y fraccionada en dos tramos no contiguos: ambas validas
    create_absence(client, hr, employee, vac, "2027-07-05", "2027-07-06")
    create_absence(client, hr, employee, vac, "2027-07-20", "2027-07-21")


def test_vacation_proration_through_api(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2026, 7, 1))
    vac = _seed_type(db_session, "vacaciones")

    assert _balance(client, hr, employee, vac, "2026-11-01")["allocated_days"] == 6


def test_vacation_exceeding_balance_is_rejected(client, db_session, hr):
    employee = _employee(db_session, hire_date=date(2026, 12, 1))  # 1 dia
    vac = _seed_type(db_session, "vacaciones")

    response = client.post("/api/v1/absences", json=_payload(employee, vac, "2026-12-14", "2026-12-15"), headers=hr)
    assert response.status_code == 400 and "Saldo insuficiente" in response.json()["detail"]


# --- licencias especiales (reglas de seed.py) ---


def test_paternity_five_business_days_per_event(client, db_session, hr):
    employee = _employee(db_session)
    paternidad = _seed_type(db_session, "paternidad")

    # 2026-03-02 es lunes: lun a vie = 5 habiles
    create_absence(client, hr, employee, paternidad, "2026-03-02", "2026-03-06")
    over = client.post("/api/v1/absences", json=_payload(employee, paternidad, "2026-04-06", "2026-04-13"), headers=hr)
    assert over.status_code == 400 and "por evento" in over.json()["detail"]  # 6 habiles


def test_marriage_ten_calendar_days_per_event(client, db_session, hr):
    employee = _employee(db_session)
    matrimonio = _seed_type(db_session, "matrimonio")

    create_absence(client, hr, employee, matrimonio, "2026-03-02", "2026-03-11")  # 10 corridos
    over = client.post("/api/v1/absences", json=_payload(employee, matrimonio, "2026-06-01", "2026-06-11"), headers=hr)
    assert over.status_code == 400 and "por evento" in over.json()["detail"]


def test_bereavement_three_calendar_days(client, db_session, hr):
    employee = _employee(db_session)
    duelo = _seed_type(db_session, "fallecimiento_familiar_directo")

    create_absence(client, hr, employee, duelo, "2026-03-06", "2026-03-08")  # vie a dom, corridos
    over = client.post("/api/v1/absences", json=_payload(employee, duelo, "2026-06-01", "2026-06-04"), headers=hr)
    assert over.status_code == 400


def test_exam_two_days_per_event_and_ten_per_calendar_year(client, db_session, hr):
    employee = _employee(db_session)
    estudios = _seed_type(db_session, "estudios")

    too_long = client.post("/api/v1/absences", json=_payload(employee, estudios, "2026-03-02", "2026-03-04"), headers=hr)
    assert too_long.status_code == 400 and "por evento" in too_long.json()["detail"]

    for start, end in [("03-02", "03-03"), ("03-04", "03-05"), ("03-06", "03-07"), ("03-08", "03-09"), ("03-10", "03-11")]:
        create_absence(client, hr, employee, estudios, f"2026-{start}", f"2026-{end}")  # 5 x 2 = 10 dias

    over = client.post("/api/v1/absences", json=_payload(employee, estudios, "2026-03-12", "2026-03-13"), headers=hr)
    assert over.status_code == 400 and "Saldo insuficiente" in over.json()["detail"]
    # Anio calendario siguiente: saldo nuevo
    create_absence(client, hr, employee, estudios, "2027-03-02", "2027-03-03")


# --- configuracion del seed ---


def test_seed_config_is_consistent():
    codes = {item["code"] for item in ABSENCE_TYPES}
    assert set(LEAVE_RULES) <= codes
    assert {"fallecimiento_familiar_directo", "fallecimiento_hermano", "paternidad", "matrimonio"} <= codes
    assert not {"fallecimiento_1", "fallecimiento_2"} & codes
    certificate = {item["code"]: item["requires_certificate"] for item in ABSENCE_TYPES}
    for code in ("paternidad", "matrimonio", "fallecimiento_familiar_directo", "fallecimiento_hermano", "estudios"):
        assert certificate[code] is True
    assert LEAVE_RULES["vacaciones"]["counts_business_days"] is False
