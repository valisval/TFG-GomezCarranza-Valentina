"""Reportes: cada metrica sale del mismo calculo del indice de ausentismo (el del Dashboard), asi que los numeros que
aparecen en las dos pantallas coinciden. Aca se prueba cada calculo, los filtros y esa coincidencia."""

from datetime import date, datetime, timezone

import pytest

from app.models.absence import Absence, AbsenceStatus
from app.models.holiday import Holiday
from app.models.validation import Validation, ValidationStatus
from app.services import clock
from tests.helpers import YEAR, _allocate, _area, _employee, _headers, _type, _user

TODAY = date(2026, 6, 30)  # los meses de marzo ya terminaron
MARCH = "from=2026-03-01&to=2026-03-31"  # 22 dias habiles (lun 2/3 a mar 31/3)


@pytest.fixture(autouse=True)
def frozen_today(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: TODAY)


@pytest.fixture()
def hr(client, db_session):
    _user(db_session, "HR Manager", "hr@test.com")
    return _headers(client, "hr@test.com")


def get(client, hr, path, query=MARCH):
    response = client.get(f"/api/v1/reports/{path}?{query}", headers=hr)
    assert response.status_code == 200, response.text
    return response.json()


def absence(db, employee, absence_type, start, end, status=AbsenceStatus.APPROVED, created_at=None):
    row = Absence(
        employee_id=employee.id, absence_type_id=absence_type.id, start_date=date.fromisoformat(start),
        end_date=date.fromisoformat(end), status=status, created_by_id=1,
    )
    if created_at:
        row.created_at = created_at
    db.add(row)
    db.commit()
    return row


@pytest.fixture()
def world(db_session):
    """Dos areas (Transporte: 2 empleados, Deposito: 1), un tipo que cuenta (enfermedad), otro que tambien
    (accidente) y uno planificado (vacaciones)."""
    return {
        "t1": _employee(db_session, "T1", area="Transporte"),
        "t2": _employee(db_session, "T2", area="Transporte"),
        "d1": _employee(db_session, "D1", area="Deposito"),
        "sick": _type(db_session, code="enfermedad", counts_for_absenteeism=True),
        "accident": _type(db_session, code="accidente", counts_for_absenteeism=True),
        "vac": _type(db_session, code="vacaciones", counts_for_absenteeism=False),
    }


# --- indicadores del periodo ---


def test_summary_counts_days_absences_and_average_duration(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-04")  # 2 dias habiles
    absence(db_session, world["d1"], world["accident"], "2026-03-10", "2026-03-12")  # 3
    absence(db_session, world["t2"], world["sick"], "2026-03-16", "2026-03-16")  # 1
    summary = get(client, hr, "summary")
    assert summary["computable_absences"] == 3
    assert summary["absence_days"] == 6 and summary["available_days"] == 3 * 22
    assert summary["average_duration_days"] == 2.0  # 6 dias / 3 ausencias
    assert summary["absenteeism_rate"] == round(6 / 66 * 100, 2)


def test_average_duration_is_one_decimal_and_zero_without_absences(client, db_session, hr, world):
    assert get(client, hr, "summary")["average_duration_days"] == 0.0
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-04")
    absence(db_session, world["t2"], world["sick"], "2026-03-10", "2026-03-12")
    absence(db_session, world["d1"], world["sick"], "2026-03-16", "2026-03-16")
    assert get(client, hr, "summary")["average_duration_days"] == 2.0  # 6 / 3
    absence(db_session, world["d1"], world["sick"], "2026-03-18", "2026-03-18")
    assert get(client, hr, "summary")["average_duration_days"] == 1.8  # 7 / 4 = 1.75


def test_only_the_absences_of_the_index_are_computable(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-03")  # cuenta
    absence(db_session, world["t1"], world["sick"], "2026-03-04", "2026-03-04", AbsenceStatus.PENDING)
    absence(db_session, world["t1"], world["sick"], "2026-03-05", "2026-03-05", AbsenceStatus.REJECTED)
    absence(db_session, world["t1"], world["vac"], "2026-03-09", "2026-03-13")  # planificada
    world["d1"].is_active = False
    db_session.commit()
    absence(db_session, world["d1"], world["sick"], "2026-03-16", "2026-03-16")  # empleado inactivo
    absence(db_session, world["t2"], world["sick"], "2026-05-04", "2026-05-05")  # fuera del periodo
    summary = get(client, hr, "summary")
    assert summary["computable_absences"] == 1 and summary["absence_days"] == 1


def test_an_absence_with_no_business_day_inside_the_period_is_not_counted(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-02-27", "2026-03-01")  # vie 27/2 a dom 1/3: en marzo, solo el domingo
    absence(db_session, world["t2"], world["sick"], "2026-03-03", "2026-03-03")
    summary = get(client, hr, "summary")
    assert summary["computable_absences"] == 1 and summary["absence_days"] == 1


def test_the_current_period_counts_only_up_to_today(client, db_session, hr, world, monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: date(2026, 3, 6))
    absence(db_session, world["t1"], world["sick"], "2026-03-04", "2026-03-10")
    absence(db_session, world["t2"], world["sick"], "2026-03-09", "2026-03-10")  # todavia no empezo: no computa
    summary = get(client, hr, "summary")
    assert summary["computable_absences"] == 1 and summary["absence_days"] == 3
    assert get(client, hr, "by-weekday")[2]["absences"] == 1  # y no suma en el dia de inicio


# --- indice por area ---


def test_by_area_has_the_rate_per_area_not_the_count(client, db_session, hr, world):
    # Transporte tiene 2 empleados y Deposito 1: con la misma cantidad de ausencias, el indice de Deposito duplica
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-04")
    absence(db_session, world["d1"], world["sick"], "2026-03-03", "2026-03-04")
    rows = {row["area"]: row for row in get(client, hr, "by-area")}
    assert rows["Transporte"]["computable_absences"] == rows["Deposito"]["computable_absences"] == 1
    assert rows["Transporte"]["available_days"] == 44 and rows["Deposito"]["available_days"] == 22
    assert rows["Transporte"]["absenteeism_rate"] == round(2 / 44 * 100, 2)
    assert rows["Deposito"]["absenteeism_rate"] == round(2 / 22 * 100, 2)


def test_by_area_top_type_with_ties_broken_by_days_then_name(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-03")
    absence(db_session, world["t1"], world["sick"], "2026-03-05", "2026-03-05")
    absence(db_session, world["t2"], world["accident"], "2026-03-10", "2026-03-10")
    absence(db_session, world["d1"], world["sick"], "2026-03-10", "2026-03-10")
    absence(db_session, world["d1"], world["accident"], "2026-03-16", "2026-03-18")  # empate 1-1: gana el de mas dias
    rows = {row["area"]: row for row in get(client, hr, "by-area")}
    assert rows["Transporte"]["top_type"] == "enfermedad"  # 2 contra 1
    assert rows["Deposito"]["top_type"] == "accidente"
    absence(db_session, world["d1"], world["sick"], "2026-03-24", "2026-03-25")  # ahora enfermedad 2 contra accidente 1
    assert {row["area"]: row["top_type"] for row in get(client, hr, "by-area")}["Deposito"] == "enfermedad"


def test_by_area_without_absences_has_no_top_type(client, db_session, hr, world):
    assert all(row["top_type"] is None for row in get(client, hr, "by-area"))


# --- distribucion por tipo ---


def test_by_type_distribution_and_shares(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-04")
    absence(db_session, world["t2"], world["sick"], "2026-03-10", "2026-03-10")
    absence(db_session, world["d1"], world["sick"], "2026-03-16", "2026-03-16")
    absence(db_session, world["d1"], world["accident"], "2026-03-17", "2026-03-19")
    absence(db_session, world["t1"], world["vac"], "2026-03-23", "2026-03-27")  # planificada: no aparece
    rows = get(client, hr, "by-type")
    assert [(r["code"], r["absences"], r["absence_days"], r["share_pct"]) for r in rows] == [
        ("enfermedad", 3, 4, 75.0),
        ("accidente", 1, 3, 25.0),
    ]


def test_by_type_is_empty_without_absences(client, hr, world):
    assert get(client, hr, "by-type") == []


# --- dia de la semana de inicio ---


def test_by_weekday_counts_the_start_day_inside_the_period(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-02", "2026-03-03")  # lunes
    absence(db_session, world["t2"], world["sick"], "2026-03-09", "2026-03-09")  # lunes
    absence(db_session, world["d1"], world["sick"], "2026-03-06", "2026-03-10")  # viernes
    absence(db_session, world["d1"], world["accident"], "2026-02-26", "2026-03-04")  # empezo antes: no suma
    rows = get(client, hr, "by-weekday")
    assert [r["weekday"] for r in rows] == [0, 1, 2, 3, 4, 5, 6]
    assert [r["absences"] for r in rows] == [2, 0, 0, 0, 1, 0, 0]


# --- coincidencia entre pantallas ---


def test_every_metric_adds_up_to_the_same_numbers_as_the_dashboard_summary(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-04")
    absence(db_session, world["t2"], world["accident"], "2026-03-10", "2026-03-12")
    absence(db_session, world["d1"], world["sick"], "2026-03-16", "2026-03-16")
    absence(db_session, world["d1"], world["vac"], "2026-03-23", "2026-03-27")
    summary = get(client, hr, "summary")
    areas = get(client, hr, "by-area")
    types = get(client, hr, "by-type")
    weekdays = get(client, hr, "by-weekday")
    march = next(r for r in get(client, hr, "evolution", "months=4") if r["period"] == "2026-03")

    assert summary["computable_absences"] == 3
    assert sum(r["computable_absences"] for r in areas) == summary["computable_absences"]
    assert sum(r["absence_days"] for r in areas) == summary["absence_days"]
    assert sum(r["absences"] for r in types) == summary["computable_absences"]
    assert sum(r["absence_days"] for r in types) == summary["absence_days"]
    assert sum(r["absences"] for r in weekdays) == summary["computable_absences"]  # todas empiezan en el periodo
    assert march["absenteeism_rate"] == summary["absenteeism_rate"]
    assert march["computable_absences"] == summary["computable_absences"]


# --- evolucion del indice ---


def test_evolution_is_the_rate_over_twelve_months_ending_at_the_period_end(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-04")
    default = get(client, hr, "evolution", "")
    assert len(default) == 12 and default[-1]["period"] == "2026-06"  # sin "to": hasta el mes en curso
    rows = get(client, hr, "evolution", "to=2026-03-31")
    assert len(rows) == 12
    assert (rows[0]["period"], rows[-1]["period"]) == ("2025-04", "2026-03")
    assert rows[-1]["absenteeism_rate"] == round(2 / (3 * 22) * 100, 2) and rows[-1]["absence_days"] == 2
    assert rows[0]["absenteeism_rate"] == 0.0


def test_evolution_end_is_capped_at_the_current_month(client, hr, world):
    rows = get(client, hr, "evolution", "to=2027-12-31&months=3")
    assert [r["period"] for r in rows] == ["2026-04", "2026-05", "2026-06"]


# --- filtros ---


def test_area_and_type_filters_apply_to_every_metric(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-04")
    absence(db_session, world["d1"], world["accident"], "2026-03-10", "2026-03-12")
    transport = world["t1"].area_id
    sick = world["sick"].id

    by_area = get(client, hr, "summary", f"{MARCH}&area_id={transport}")
    assert (by_area["computable_absences"], by_area["absence_days"], by_area["available_days"]) == (1, 2, 44)
    by_type = get(client, hr, "summary", f"{MARCH}&absence_type_id={sick}")
    assert (by_type["computable_absences"], by_type["absence_days"], by_type["available_days"]) == (1, 2, 66)

    assert [r["area"] for r in get(client, hr, "by-area", f"{MARCH}&area_id={transport}")] == ["Transporte"]
    assert [r["code"] for r in get(client, hr, "by-type", f"{MARCH}&area_id={transport}")] == ["enfermedad"]
    assert [r["code"] for r in get(client, hr, "by-type", f"{MARCH}&absence_type_id={world['accident'].id}")] == ["accidente"]
    assert sum(r["absences"] for r in get(client, hr, "by-weekday", f"{MARCH}&area_id={transport}")) == 1
    march = get(client, hr, "evolution", f"to=2026-03-31&area_id={world['d1'].area_id}")[-1]
    assert march["absence_days"] == 3 and march["available_days"] == 22


def test_filters_reject_unknown_area_unknown_type_and_planned_types(client, hr, world):
    assert client.get(f"/api/v1/reports/summary?{MARCH}&area_id=9999", headers=hr).status_code == 404
    assert client.get(f"/api/v1/reports/summary?{MARCH}&absence_type_id=9999", headers=hr).status_code == 404
    planned = client.get(f"/api/v1/reports/by-type?{MARCH}&absence_type_id={world['vac'].id}", headers=hr)
    assert planned.status_code == 400 and "no cuenta" in planned.json()["detail"]
    assert client.get(f"/api/v1/reports/evolution?absence_type_id={world['vac'].id}", headers=hr).status_code == 400


# --- tiempo de validacion ---


def validate(db, absence_row, validator, resolved_at, status=ValidationStatus.APPROVED):
    db.add(Validation(absence_id=absence_row.id, validator_id=validator.id, status=status, validated_at=resolved_at))
    db.commit()


def at(day, hour=15):
    return datetime(2026, 3, day, hour, 0, tzinfo=timezone.utc)


@pytest.fixture()
def validators(db_session):
    ana = _user(db_session, "Coordinador", "ana@test.com")
    ana.full_name = "Ana Perez"
    luis = _user(db_session, "HR Manager", "luis@test.com")
    luis.full_name = "Luis Gomez"
    db_session.commit()
    return ana, luis


def test_validation_time_counts_business_days_without_weekends(client, db_session, hr, world, validators):
    ana, _luis = validators
    # registrada el viernes 6, resuelta el martes 10: lun y mar = 2 dias habiles (el fin de semana no cuenta)
    row = absence(db_session, world["t1"], world["sick"], "2026-03-12", "2026-03-12", created_at=at(6))
    validate(db_session, row, ana, at(10))
    report = get(client, hr, "validation-time")
    assert report["validations"] == 1 and report["average_business_days"] == 2.0


def test_validation_time_skips_holidays_that_exclude_business_days(client, db_session, hr, world, validators):
    ana, _luis = validators
    db_session.add(Holiday(date=date(2026, 3, 9), name="Feriado", kind="feriado", excludes_business_days=True))
    db_session.add(Holiday(date=date(2026, 3, 10), name="Puente", kind="no_laborable", excludes_business_days=False))
    db_session.commit()
    row = absence(db_session, world["t1"], world["sick"], "2026-03-12", "2026-03-12", created_at=at(6))
    validate(db_session, row, ana, at(11))  # lun 9 feriado (no cuenta); mar 10 puente (cuenta) y mie 11
    assert get(client, hr, "validation-time")["average_business_days"] == 2.0


def test_validation_time_same_day_is_zero_and_weekend_registration_counts_from_monday(client, db_session, hr, world, validators):
    ana, _luis = validators
    same_day = absence(db_session, world["t1"], world["sick"], "2026-03-12", "2026-03-12", created_at=at(9, 12))
    validate(db_session, same_day, ana, at(9, 16))
    saturday = absence(db_session, world["t2"], world["sick"], "2026-03-13", "2026-03-13", created_at=at(7))
    validate(db_session, saturday, ana, at(9))  # sabado -> lunes: 1
    assert get(client, hr, "validation-time")["average_business_days"] == 0.5  # (0 + 1) / 2


def test_validation_time_overall_and_by_validator_sorted_by_name(client, db_session, hr, world, validators):
    ana, luis = validators
    for index, (validator, resolved) in enumerate([(luis, 4), (ana, 4), (ana, 6)]):
        row = absence(db_session, world["t1"], world["sick"], f"2026-03-{12 + index}", f"2026-03-{12 + index}", created_at=at(2))
        validate(db_session, row, validator, at(resolved))  # lun 2 -> mer 4: 2; lun 2 -> vie 6: 4
    report = get(client, hr, "validation-time")
    assert report["validations"] == 3
    assert report["average_business_days"] == round((2 + 2 + 4) / 3, 1)
    assert report["by_validator"] == [
        {"validator_name": "Ana Perez", "validations": 2, "average_business_days": 3.0},
        {"validator_name": "Luis Gomez", "validations": 1, "average_business_days": 2.0},
    ]  # alfabetico, no por rapidez


def test_validation_time_includes_every_type_and_every_resolution(client, db_session, hr, world, validators):
    ana, _luis = validators
    planned = absence(db_session, world["t1"], world["vac"], "2026-03-23", "2026-03-27", created_at=at(2))
    validate(db_session, planned, ana, at(3))
    rejected = absence(db_session, world["t2"], world["sick"], "2026-03-12", "2026-03-12", created_at=at(2))
    validate(db_session, rejected, ana, at(5), ValidationStatus.REJECTED)
    report = get(client, hr, "validation-time")
    assert report["validations"] == 2 and report["average_business_days"] == 2.0  # (1 + 3) / 2


def test_validation_time_uses_the_resolution_date_for_the_period_and_the_argentine_day(client, db_session, hr, world, validators):
    ana, _luis = validators
    inside = absence(db_session, world["t1"], world["sick"], "2026-03-12", "2026-03-12", created_at=at(2))
    validate(db_session, inside, ana, at(5))
    outside = absence(db_session, world["t2"], world["sick"], "2026-03-13", "2026-03-13", created_at=at(2))
    validate(db_session, outside, ana, datetime(2026, 4, 1, 15, tzinfo=timezone.utc))
    assert get(client, hr, "validation-time")["validations"] == 1
    # 01:00 UTC del 1/4 son las 22:00 del 31/3 en Argentina: entra en marzo
    late = absence(db_session, world["d1"], world["sick"], "2026-03-16", "2026-03-16", created_at=at(2))
    validate(db_session, late, ana, datetime(2026, 4, 1, 1, tzinfo=timezone.utc))
    assert get(client, hr, "validation-time")["validations"] == 2


def test_validation_time_respects_area_and_type_filters_and_handles_no_data(client, db_session, hr, world, validators):
    ana, _luis = validators
    assert get(client, hr, "validation-time") == {"validations": 0, "average_business_days": None, "by_validator": []}
    transport = absence(db_session, world["t1"], world["sick"], "2026-03-12", "2026-03-12", created_at=at(2))
    validate(db_session, transport, ana, at(3))  # 1
    deposit = absence(db_session, world["d1"], world["accident"], "2026-03-13", "2026-03-13", created_at=at(2))
    validate(db_session, deposit, ana, at(6))  # 4
    assert get(client, hr, "validation-time", f"{MARCH}&area_id={world['d1'].area_id}")["average_business_days"] == 4.0
    assert get(client, hr, "validation-time", f"{MARCH}&absence_type_id={world['sick'].id}")["average_business_days"] == 1.0


# --- vacaciones pendientes de gozar ---


@pytest.fixture()
def vacation(db_session, world):
    vacation = world["vac"]
    vacation.annual_days = 10
    vacation.counts_business_days = True
    db_session.commit()
    for key in ("t1", "t2", "d1"):
        _allocate(db_session, world[key], vacation, 10)
    return vacation


def test_pending_vacations_by_area_in_the_current_period(client, db_session, hr, world, vacation):
    absence(db_session, world["t1"], vacation, "2026-03-09", "2026-03-13")  # 5 dias usados
    absence(db_session, world["d1"], vacation, "2026-03-02", "2026-03-04", AbsenceStatus.PENDING)  # 3 (pendiente tambien reserva)
    absence(db_session, world["t2"], vacation, "2026-03-16", "2026-03-16", AbsenceStatus.REJECTED)  # no descuenta
    report = client.get("/api/v1/reports/pending-vacations", headers=hr).json()
    assert (report["period_start"], report["period_end"]) == (f"{YEAR}-01-01", f"{YEAR}-12-31")
    rows = {r["area"]: r for r in report["areas"]}
    assert (rows["Transporte"]["employees"], rows["Transporte"]["allocated_days"]) == (2, 20)
    assert (rows["Transporte"]["used_days"], rows["Transporte"]["pending_days"]) == (5, 15)
    assert (rows["Deposito"]["used_days"], rows["Deposito"]["pending_days"]) == (3, 7)
    assert report["total_pending_days"] == 22
    assert [r["area"] for r in report["areas"]] == ["Deposito", "Transporte"]


def test_pending_vacations_ignore_inactive_employees_and_an_overdrawn_balance_does_not_offset_others(client, db_session, hr, world, vacation):
    world["t2"].is_active = False
    db_session.commit()
    absence(db_session, world["t1"], vacation, "2026-03-02", "2026-03-13")  # 10 dias: saldo 0
    absence(db_session, world["d1"], vacation, "2026-03-16", "2026-03-27")  # 10 dias: saldo 0
    absence(db_session, world["d1"], vacation, "2026-04-06", "2026-04-07", AbsenceStatus.PENDING)  # excedido por 2
    report = client.get("/api/v1/reports/pending-vacations", headers=hr).json()
    rows = {r["area"]: r for r in report["areas"]}
    assert rows["Transporte"]["employees"] == 1 and rows["Transporte"]["pending_days"] == 0
    assert rows["Deposito"]["pending_days"] == 0  # el exceso no resta
    assert report["total_pending_days"] == 0


def test_pending_vacations_area_filter_and_no_vacation_type(client, db_session, hr, world, vacation):
    transport = world["t1"].area_id
    report = client.get(f"/api/v1/reports/pending-vacations?area_id={transport}", headers=hr).json()
    assert [r["area"] for r in report["areas"]] == ["Transporte"] and report["total_pending_days"] == 20
    assert client.get("/api/v1/reports/pending-vacations?area_id=9999", headers=hr).status_code == 404


def test_pending_vacations_without_a_vacation_type_is_empty(client, db_session, hr):
    _employee(db_session, "E1")
    assert client.get("/api/v1/reports/pending-vacations", headers=hr).json() == {
        "period_start": None, "period_end": None, "areas": [], "total_pending_days": 0,
    }


# --- CSV con los filtros ---


def test_csv_respects_area_and_type_filters(client, db_session, hr, world):
    absence(db_session, world["t1"], world["sick"], "2026-03-03", "2026-03-04")
    absence(db_session, world["d1"], world["accident"], "2026-03-10", "2026-03-12", AbsenceStatus.PENDING)
    absence(db_session, world["d1"], world["sick"], "2026-03-16", "2026-03-16", AbsenceStatus.REJECTED)

    def rows(query):
        response = client.get(f"/api/v1/reports/export/csv?{query}", headers=hr)
        assert response.status_code == 200
        return response.text.strip().splitlines()[1:]

    assert len(rows(MARCH)) == 3  # el CSV lista todas, con su estado
    assert [line.split(",")[2] for line in rows(f"{MARCH}&area_id={world['t1'].area_id}")] == ["Transporte"]
    assert len(rows(f"{MARCH}&absence_type_id={world['sick'].id}")) == 2
    both = rows(f"{MARCH}&area_id={world['d1'].area_id}&absence_type_id={world['sick'].id}")
    assert len(both) == 1 and both[0].endswith("Rechazada")
    assert client.get(f"/api/v1/reports/export/csv?absence_type_id={world['vac'].id}", headers=hr).status_code == 400
