from datetime import date

import pytest

from app.config import settings
from app.models.absence import Absence, AbsenceStatus
from app.models.employee import Employee
from app.models.holiday import Holiday
from app.seed import LEAVE_RULES
from app.services import clock
from tests.helpers import _area, _employee, _headers, _type, _user, create_absence

NOW = date(2026, 6, 30)  # hoy "congelado" para que los periodos de marzo ya hayan terminado


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: NOW)


@pytest.fixture()
def hr(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    return _headers(client, "hr@test.com")


def _summary(client, hr, start="2026-03-02", end="2026-03-13", path="summary"):
    response = client.get(f"/api/v1/reports/{path}?from={start}&to={end}", headers=hr)
    assert response.status_code == 200, response.text
    return response.json()


def _approved(db, employee, absence_type, start, end, status=AbsenceStatus.APPROVED):
    absence = Absence(
        employee_id=employee.id, absence_type_id=absence_type.id, start_date=date.fromisoformat(start),
        end_date=date.fromisoformat(end), status=status, created_by_id=1,
    )
    db.add(absence)
    db.commit()
    return absence


@pytest.fixture()
def two(db_session):
    """Dos empleados activos, antiguos, y un tipo que cuenta para el ausentismo."""
    return _employee(db_session, "E1"), _employee(db_session, "E2"), _type(db_session, code="enfermedad", counts_for_absenteeism=True)


# --- formula: dias de ausencia aprobados / dias habiles disponibles x 100 ---


def test_rate_is_absence_days_over_available_business_days(client, db_session, hr, two):
    first, _second, sick = two
    _approved(db_session, first, sick, "2026-03-03", "2026-03-04")  # 2 dias

    summary = _summary(client, hr)  # 2 al 13 de marzo: 10 dias habiles x 2 empleados
    assert summary["available_days"] == 20 and summary["absence_days"] == 2
    assert summary["absenteeism_rate"] == 10.0


def test_weekends_and_holidays_are_not_available_days(client, db_session, hr, two):
    db_session.add(Holiday(date=date(2026, 3, 4), name="Feriado", kind="feriado", excludes_business_days=True))
    db_session.add(Holiday(date=date(2026, 3, 5), name="Puente", kind="no_laborable", excludes_business_days=False))
    db_session.commit()
    assert _summary(client, hr)["available_days"] == 2 * 9  # el feriado se descuenta; el puente que no excluye, no


def test_province_holidays_only_count_for_the_company_province(client, db_session, hr, two, monkeypatch):
    db_session.add(Holiday(date=date(2026, 3, 4), name="Provincial", kind="feriado", jurisdiction="AR-X", excludes_business_days=True))
    db_session.commit()
    monkeypatch.setattr(settings, "COMPANY_PROVINCE", None)
    assert _summary(client, hr)["available_days"] == 20
    monkeypatch.setattr(settings, "COMPANY_PROVINCE", "AR-X")
    assert _summary(client, hr)["available_days"] == 18


def test_only_business_days_of_an_absence_count_even_for_calendar_day_types(client, db_session, hr, two):
    first, _second, sick = two
    corridos = _type(db_session, code="licencia", counts_business_days=False, counts_for_absenteeism=True)
    _approved(db_session, first, corridos, "2026-03-06", "2026-03-09")  # vie a lun: 4 corridos, 2 habiles
    assert _summary(client, hr)["absence_days"] == 2


def test_absence_days_are_clipped_to_the_period(client, db_session, hr, two):
    first, _second, sick = two
    _approved(db_session, first, sick, "2026-02-26", "2026-03-04")  # jue 26/2 a mie 4/3: en el periodo, mar 2 al 4
    _approved(db_session, first, sick, "2026-03-12", "2026-03-20")  # en el periodo, 12 y 13
    assert _summary(client, hr)["absence_days"] == 3 + 2


def test_pending_and_rejected_absences_do_not_count(client, db_session, hr, two):
    first, _second, sick = two
    _approved(db_session, first, sick, "2026-03-03", "2026-03-04", status=AbsenceStatus.PENDING)
    _approved(db_session, first, sick, "2026-03-05", "2026-03-06", status=AbsenceStatus.REJECTED)
    summary = _summary(client, hr)
    assert summary["absence_days"] == 0 and summary["absenteeism_rate"] == 0.0


def test_only_types_flagged_for_absenteeism_count_and_the_response_lists_them(client, db_session, hr, two):
    first, _second, sick = two
    vacations = _type(db_session, code="vacaciones", counts_for_absenteeism=False)
    _approved(db_session, first, sick, "2026-03-03", "2026-03-03")
    _approved(db_session, first, vacations, "2026-03-09", "2026-03-13")

    summary = _summary(client, hr)
    assert summary["absence_days"] == 1
    assert [t["code"] for t in summary["included_types"]] == ["enfermedad"]
    assert [t["code"] for t in summary["excluded_types"]] == ["vacaciones"]
    assert summary["computable_absences"] == 1  # las vacaciones (planificadas) no se computan, igual que en el indice


def test_seed_does_not_count_planned_absences(client, db_session):
    assert {code for code, rule in LEAVE_RULES.items() if not rule["counts_for_absenteeism"]} == {"vacaciones", "cumpleanos"}


def test_inactive_employees_are_excluded_from_both_sides(client, db_session, hr, two):
    first, second, sick = two
    second.is_active = False
    db_session.commit()
    _approved(db_session, second, sick, "2026-03-03", "2026-03-04")
    summary = _summary(client, hr)
    assert summary["available_days"] == 10 and summary["absence_days"] == 0 and summary["active_employees"] == 1


def test_an_employee_hired_mid_period_is_available_only_from_the_hire_date(client, db_session, hr):
    _employee(db_session, "E1")
    _employee(db_session, "E2", hire_date=date(2026, 3, 9))  # lunes de la segunda semana
    assert _summary(client, hr)["available_days"] == 10 + 5


def test_current_period_is_measured_up_to_today(client, db_session, hr, two, monkeypatch):
    first, _second, sick = two
    monkeypatch.setattr(clock, "today", lambda: date(2026, 3, 6))  # viernes de la primera semana
    _approved(db_session, first, sick, "2026-03-04", "2026-03-10")  # solo lo que ya paso: mar 4 al vie 6
    summary = _summary(client, hr, "2026-03-01", "2026-03-31")
    assert summary["effective_end"] == "2026-03-06" and summary["period_end"] == "2026-03-31"
    assert summary["available_days"] == 2 * 5  # lun 2 a vie 6
    assert summary["absence_days"] == 3
    assert summary["absenteeism_rate"] == 30.0


def test_a_future_period_has_nothing_to_measure(client, db_session, hr, two):
    summary = _summary(client, hr, "2026-08-03", "2026-08-14")
    assert summary["available_days"] == 0 and summary["absenteeism_rate"] == 0.0


def test_a_period_without_business_days_gives_zero_not_an_error(client, db_session, hr, two):
    summary = _summary(client, hr, "2026-03-07", "2026-03-08")  # sabado y domingo
    assert summary["available_days"] == 0 and summary["absenteeism_rate"] == 0.0


def test_rate_is_rounded_to_two_decimals_and_never_explodes_like_the_old_one(client, db_session, hr):
    for index in range(36):
        _employee(db_session, f"E{index}")
    sick = _type(db_session, code="enfermedad", counts_for_absenteeism=True)
    employees = db_session.query(Employee).all()
    for index in range(72):  # 72 ausencias de 1 dia sobre 36 empleados: la formula vieja daba 200%
        _approved(db_session, employees[index % 36], sick, f"2026-03-{3 + index // 36:02d}", f"2026-03-{3 + index // 36:02d}")
    summary = _summary(client, hr)
    assert summary["absence_days"] == 72 and summary["available_days"] == 36 * 10
    assert summary["absenteeism_rate"] == 20.0 and summary["absenteeism_rate"] <= 100


def test_rate_rounding(client, db_session, hr):
    for index in range(3):
        _employee(db_session, f"E{index}")
    sick = _type(db_session, code="enfermedad", counts_for_absenteeism=True)
    _approved(db_session, db_session.query(Employee).first(), sick, "2026-03-03", "2026-03-03")
    assert _summary(client, hr, "2026-03-02", "2026-03-06")["absenteeism_rate"] == 6.67  # 1 / 15


# --- otros indicadores y su periodo ---


def test_computable_absences_pending_validations_and_active_employees(client, db_session, hr, two):
    first, second, sick = two
    mudanza = _type(db_session, code="mudanza")
    _approved(db_session, first, sick, "2026-03-03", "2026-03-04")
    _approved(db_session, second, mudanza, "2026-03-09", "2026-03-09", status=AbsenceStatus.PENDING)
    _approved(db_session, second, sick, "2026-03-10", "2026-03-10", status=AbsenceStatus.REJECTED)
    _approved(db_session, second, sick, "2026-05-04", "2026-05-05", status=AbsenceStatus.PENDING)  # fuera del periodo

    summary = _summary(client, hr)
    # Computables = las del indice: solo la aprobada de un tipo que cuenta (ni la pendiente ni la rechazada ni la de mayo)
    assert summary["computable_absences"] == 1
    assert summary["pending_validations"] == 2  # estado de HOY, no depende del periodo
    assert summary["active_employees"] == 2


def test_default_period_is_the_current_month_measured_to_today(client, db_session, hr, two):
    summary = client.get("/api/v1/reports/summary", headers=hr).json()
    assert (summary["period_start"], summary["period_end"], summary["effective_end"]) == ("2026-06-01", "2026-06-30", "2026-06-30")


@pytest.mark.parametrize(
    "query",
    ["from=2026-03-01", "to=2026-03-31", "from=2026-03-31&to=2026-03-01", "from=2020-01-01&to=2026-12-31", "from=hoy&to=2026-03-01"],
)
def test_period_validation(client, hr, query):
    assert client.get(f"/api/v1/reports/summary?{query}", headers=hr).status_code in (400, 422)


def test_by_area_uses_the_same_formula_and_adds_up(client, db_session, hr):
    transport, admin = _employee(db_session, "E1", area="Transporte"), _employee(db_session, "E2", area="Administracion")
    _employee(db_session, "E3", area="Transporte")
    _area(db_session, "Sistemas")  # sin empleados: no aparece
    sick = _type(db_session, code="enfermedad", counts_for_absenteeism=True)
    _approved(db_session, transport, sick, "2026-03-03", "2026-03-04")  # 2 dias
    _approved(db_session, admin, sick, "2026-03-05", "2026-03-05")  # 1 dia

    rows = {row["area"]: row for row in _summary(client, hr, path="by-area")}
    assert set(rows) == {"Transporte", "Administracion"}
    assert rows["Transporte"]["available_days"] == 20 and rows["Transporte"]["absence_days"] == 2
    assert rows["Transporte"]["absenteeism_rate"] == 10.0 and rows["Administracion"]["absenteeism_rate"] == 10.0
    total = _summary(client, hr)
    assert sum(r["available_days"] for r in rows.values()) == total["available_days"]
    assert sum(r["absence_days"] for r in rows.values()) == total["absence_days"]
    assert sum(r["computable_absences"] for r in rows.values()) == total["computable_absences"] == 2


def test_an_area_with_employees_and_no_absences_shows_zero(client, db_session, hr):
    _employee(db_session, "E1", area="Transporte")
    rows = _summary(client, hr, path="by-area")
    assert rows == [
        {"area": "Transporte", "computable_absences": 0, "absence_days": 0, "available_days": 10, "absenteeism_rate": 0.0, "top_type": None}
    ]


def test_monthly_evolution(client, db_session, hr, two):
    first, _second, sick = two
    _approved(db_session, first, sick, "2026-03-03", "2026-03-04")

    rows = client.get("/api/v1/reports/evolution?months=4", headers=hr).json()
    assert [r["period"] for r in rows] == ["2026-03", "2026-04", "2026-05", "2026-06"]
    march = rows[0]
    march_summary = _summary(client, hr, "2026-03-01", "2026-03-31")
    assert march["absence_days"] == 2 and march["available_days"] == march_summary["available_days"] == 2 * 22
    assert march["absenteeism_rate"] == march_summary["absenteeism_rate"] == 4.55
    assert client.get("/api/v1/reports/evolution", headers=hr).json()[-1]["period"] == "2026-06"
    assert len(client.get("/api/v1/reports/evolution", headers=hr).json()) == 12
    assert client.get("/api/v1/reports/evolution?months=0", headers=hr).status_code == 422


# --- CSV ---


def test_csv_states_are_in_spanish_and_respect_the_period(client, db_session, hr, two):
    first, second, sick = two
    _approved(db_session, first, sick, "2026-03-03", "2026-03-04", status=AbsenceStatus.APPROVED)
    _approved(db_session, second, sick, "2026-03-05", "2026-03-06", status=AbsenceStatus.PENDING)
    _approved(db_session, second, sick, "2026-03-09", "2026-03-10", status=AbsenceStatus.REJECTED)
    _approved(db_session, first, sick, "2026-05-04", "2026-05-05", status=AbsenceStatus.APPROVED)

    everything = client.get("/api/v1/reports/export/csv", headers=hr)
    assert everything.headers["content-type"].startswith("text/csv")
    lines = everything.text.strip().splitlines()
    assert lines[0] == "legajo,empleado,area,tipo,inicio,fin,estado" and len(lines) == 5
    assert {line.rsplit(",", 1)[1] for line in lines[1:]} == {"Aprobada", "Pendiente", "Rechazada"}
    for english in ("approved", "pending", "rejected"):
        assert english not in everything.text

    march = client.get("/api/v1/reports/export/csv?from=2026-03-01&to=2026-03-31", headers=hr)
    assert len(march.text.strip().splitlines()) == 4  # sin la de mayo
    assert "2026-03-01_2026-03-31" in march.headers["content-disposition"]
    overlapping = client.get("/api/v1/reports/export/csv?from=2026-03-04&to=2026-03-04", headers=hr).text.strip().splitlines()
    assert len(overlapping) == 2  # una ausencia que se superpone con el periodo entra aunque empiece antes
    assert client.get("/api/v1/reports/export/csv?from=2026-03-31&to=2026-03-01", headers=hr).status_code == 400
    assert client.get("/api/v1/reports/export/csv?from=2026-03-01", headers=hr).status_code == 400
