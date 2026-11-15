from collections import Counter
from datetime import date, timedelta

import pytest

from app import seed_demo
from app.config import settings
from app.core.security import hash_password, verify_password
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.area import Area
from app.models.employee import Employee
from app.models.holiday import Holiday
from app.models.leave_balance import LeaveBalance
from app.models.role import Role
from app.models.user import User
from app.models.validation import Validation
from app.seed import ABSENCE_TYPES, HOLIDAYS, LEAVE_RULES, VACATION_QUOTA_RULE
from app.seed_demo import DemoError, run
from app.services.balances import get_balance
from app.services.vacations import SeniorityQuotaRule, vacation_days

TODAY = date(2026, 11, 9)
PASSWORD = "demoPassw0rd"


@pytest.fixture()
def base(db_session):
    """Lo que deja `python -m app.seed`: roles, tipos de ausencia con sus reglas y feriados 2025 y 2026."""
    for name in ["HR Manager", "Coordinador", "Analista", "Empleado", "Administrador IT", "Sin rol"]:
        db_session.add(Role(name=name))
    for item in ABSENCE_TYPES:
        db_session.add(AbsenceType(**item, **LEAVE_RULES.get(item["code"], {})))
    for day, name, kind, jurisdiction, excludes in HOLIDAYS:
        db_session.add(Holiday(date=day, name=name, kind=kind, jurisdiction=jurisdiction, excludes_business_days=excludes))
    db_session.commit()
    return db_session


def _run(db, **kwargs):
    kwargs.setdefault("today", TODAY)
    kwargs.setdefault("password", PASSWORD)
    kwargs.setdefault("environment", "development")
    return run(db, **kwargs)


def _signature(db):
    return sorted(
        (a.employee_id, a.absence_type_id, a.start_date, a.end_date, a.status.value) for a in db.query(Absence).all()
    )


# --- seguridad y verificaciones previas ---


@pytest.mark.parametrize("environment", ["production", "staging", "", "PROD"])
def test_refuses_to_run_outside_development(base, environment):
    with pytest.raises(DemoError, match="desarrollo"):
        _run(base, environment=environment)
    assert base.query(User).count() == 0 and base.query(Employee).count() == 0


@pytest.mark.parametrize("environment", ["development", "dev", "local", "Development"])
def test_runs_in_development_environments(base, environment):
    assert len(_run(base, environment=environment).people) == 12


@pytest.mark.parametrize("password", [None, "", "corta", "x" * 73])
def test_stops_without_a_valid_demo_password(base, monkeypatch, password):
    monkeypatch.setattr(settings, "DEMO_PASSWORD", None)
    with pytest.raises(DemoError, match="DEMO_PASSWORD"):
        _run(base, password=password)
    assert base.query(User).count() == 0


def test_demo_password_is_read_from_settings(base, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_PASSWORD", "desdeElEnv99")
    result = _run(base, password=None)
    assert verify_password("desdeElEnv99", result.people[0].user.hashed_password)


def test_stops_when_base_data_is_missing(db_session):
    with pytest.raises(DemoError, match="app.seed"):
        _run(db_session)


@pytest.mark.parametrize("missing_year", [2025, 2026])
def test_stops_if_holidays_are_missing_for_a_spanned_year(base, missing_year):
    base.query(Holiday).filter(Holiday.date >= date(missing_year, 1, 1), Holiday.date <= date(missing_year, 12, 31)).delete()
    base.commit()
    with pytest.raises(DemoError) as error:
        _run(base)
    assert str(missing_year) in str(error.value) and "feriados" in str(error.value)
    assert base.query(User).count() == 0 and base.query(Absence).count() == 0  # nada a medias


def test_holiday_check_covers_every_year_in_the_window(base):
    with pytest.raises(DemoError, match="2027"):  # hoy + 35 dias cae en 2027 y no hay feriados 2027
        _run(base, today=date(2026, 12, 20))
    # con una ventana dentro de 2025-2026 si corre
    assert _run(base, today=date(2026, 6, 20)).absences


def test_seed_loads_2025_holidays_with_the_october_correction():
    h2025 = {day: (kind, excludes) for day, _, kind, jurisdiction, excludes in HOLIDAYS if day.year == 2025 and jurisdiction is None}
    assert len(h2025) == 19
    assert h2025[date(2025, 10, 10)] == ("feriado", True)  # trasladado del 12/10: feriado, no puente
    assert date(2025, 10, 12) not in h2025
    puentes = sorted(day for day, (kind, _) in h2025.items() if kind == "no_laborable")
    assert puentes == [date(2025, 5, 2), date(2025, 8, 15), date(2025, 11, 21)]
    assert all(excludes is False for day, (kind, excludes) in h2025.items() if kind == "no_laborable")


# --- personas y cuentas ---


def test_creates_12_employees_with_linked_activated_accounts(base):
    result = _run(base)

    assert base.query(Employee).count() == 12 and base.query(User).count() == 12
    areas = Counter(p.employee.area_ref.name for p in result.people)
    assert areas == {"Transporte": 8, "Administración": 2, "Recursos Humanos": 1, "Sistemas": 1}
    roles = Counter(p.user.role.name for p in result.people)
    assert roles == {"Empleado": 10, "Coordinador": 1, "Analista": 1}
    coordinator = next(p for p in result.people if p.user.role.name == "Coordinador")
    assert coordinator.employee.area_ref.name == "Administración"
    analyst = next(p for p in result.people if p.user.role.name == "Analista")
    assert analyst.employee.area_ref.name == "Recursos Humanos"

    for person in result.people:
        assert person.user.email.endswith("@demo.example.com") and person.user.email.isascii()
        assert person.employee.legajo.startswith("DEMO-") and person.user.employee_id == person.employee.id
        assert person.user.activation_pending is False and person.user.is_active
        assert verify_password(PASSWORD, person.user.hashed_password)
    assert len({p.user.email for p in result.people}) == 12
    assert len({p.spec.last for p in result.people}) == 12  # apellidos variados


def test_the_password_is_never_in_the_source():
    source = open(seed_demo.__file__, encoding="utf-8").read()
    assert PASSWORD not in source and "DEMO_PASSWORD" in source


def test_areas_are_reused_case_insensitively_and_created_when_missing(base):
    base.add(Area(name="transporte"))
    base.commit()
    _run(base)
    names = sorted(a.name for a in base.query(Area).all())
    assert names == ["Administración", "Recursos Humanos", "Sistemas", "transporte"]  # reutilizó la existente


def test_hire_dates_cover_every_vacation_tier_and_the_proportional_case(base):
    result = _run(base)
    rule = SeniorityQuotaRule.model_validate(VACATION_QUOTA_RULE)
    vacations = base.query(AbsenceType).filter_by(code="vacaciones").one()

    previous_period = {vacation_days(p.employee.hire_date, 2025, rule) for p in result.people}
    assert {35, 28, 21, 15} <= previous_period

    current = {p.spec.first: get_balance(base, p.employee, vacations, TODAY)["allocated_days"] for p in result.people}
    assert {35, 28, 21, 15} <= set(current.values())
    proportional = next(p for p in result.people if p.employee.hire_date >= date(TODAY.year, 7, 1))
    assert proportional.employee.hire_date <= TODAY
    assert 0 < current[proportional.spec.first] < 15  # 1 dia cada 20 trabajados: no es un tramo


# --- ausencias ---


def test_absence_volume_states_and_window(base):
    result = _run(base)
    absences = base.query(Absence).all()
    assert 40 <= len(absences) <= 60

    states = Counter(a.status for a in absences)
    assert 5 <= states[AbsenceStatus.PENDING] <= 8
    assert states[AbsenceStatus.REJECTED] >= 3
    assert states[AbsenceStatus.APPROVED] > len(absences) / 2  # mayoria aprobadas

    window_start = date(TODAY.year - 1, TODAY.month, TODAY.day)
    hires = {p.employee.id: p.employee.hire_date for p in result.people}
    for absence in absences:
        assert absence.start_date >= window_start and absence.end_date <= TODAY + timedelta(days=35)
        assert absence.start_date >= hires[absence.employee_id]


def test_realistic_distribution(base):
    result = _run(base)
    area_of = {p.employee.id: p.employee.area_ref.name for p in result.people}
    type_of = {t.id: t.code for t in base.query(AbsenceType).all()}
    absences = base.query(Absence).all()

    transport = sum(1 for a in absences if area_of[a.employee_id] == "Transporte")
    assert transport > len(absences) - transport  # mas ausencias en Transporte que en el resto
    assert all(area_of[a.employee_id] == "Transporte" for a in absences if type_of[a.absence_type_id] == "art")

    sick = [a for a in absences if type_of[a.absence_type_id] == "enfermedad"]
    assert sum(1 for a in sick if a.start_date.month in (6, 7, 8)) >= 9  # mas enfermedad en invierno
    assert sum(1 for a in sick if a.start_date.month in (6, 7, 8)) > len(sick) / 2
    vacations = [a for a in absences if type_of[a.absence_type_id] == "vacaciones"]
    assert sum(1 for a in vacations if a.start_date.month in (12, 1, 2)) >= 8  # vacaciones en verano


def test_validations_are_done_by_the_demo_coordinator_who_never_validates_their_own(base):
    result = _run(base)
    coordinator = result.coordinator
    demo_user_ids = {p.user.id for p in result.people}

    own = base.query(Absence).filter_by(employee_id=coordinator.employee.id).all()
    assert own and all(a.status == AbsenceStatus.PENDING for a in own)  # sus propias ausencias quedan pendientes

    decided = [a for a in base.query(Absence).all() if a.status != AbsenceStatus.PENDING]
    validations = base.query(Validation).all()
    assert len(validations) == len(decided) and decided
    employee_of_user = {p.user.id: p.employee.id for p in result.people}
    for validation in validations:
        absence = base.get(Absence, validation.absence_id)
        assert validation.validator_id == coordinator.user.id
        assert absence.created_by_id != validation.validator_id  # no valida lo que cargo
        assert absence.employee_id != employee_of_user[validation.validator_id]  # ni lo propio
        assert validation.status.value == absence.status.value
    assert all(a.created_by_id in demo_user_ids for a in base.query(Absence).all())


def test_absences_respect_the_system_rules(base):
    result = _run(base)
    # sin superposiciones entre pendientes y aprobadas de una misma persona
    live = [a for a in base.query(Absence).all() if a.status != AbsenceStatus.REJECTED]
    for person in result.people:
        mine = sorted((a for a in live if a.employee_id == person.employee.id), key=lambda a: a.start_date)
        for first, second in zip(mine, mine[1:]):
            assert first.end_date < second.start_date
    # ningun saldo con cupo queda excedido
    for row in base.query(LeaveBalance).all():
        absence_type = row.absence_type
        reference = date(row.year, absence_type.period_start_month, absence_type.period_start_day)
        balance = get_balance(base, row.employee, absence_type, reference)
        assert balance["available_days"] >= 0, (row.employee.legajo, absence_type.code)


def test_only_demo_accounts_author_or_validate(base):
    real_area = Area(name="Area real")
    base.add(real_area)
    base.flush()
    real_employee = Employee(legajo="REAL-1", first_name="Ana", last_name="Real", area_id=real_area.id, position="X", hire_date=date(2015, 1, 1))
    base.add(real_employee)
    base.flush()
    hr_role = base.query(Role).filter_by(name="HR Manager").one()
    real_user = User(email="valentina@gmail.com", hashed_password=hash_password("claveReal99"), full_name="Valentina", role_id=hr_role.id, employee_id=real_employee.id)
    base.add(real_user)
    base.commit()

    _run(base)

    assert base.query(Absence).filter(Absence.employee_id == real_employee.id).count() == 0
    assert base.query(Absence).filter(Absence.created_by_id == real_user.id).count() == 0
    assert base.query(Validation).filter(Validation.validator_id == real_user.id).count() == 0
    assert base.query(User).filter_by(email="valentina@gmail.com").one().employee_id == real_employee.id


def test_generation_is_deterministic(base):
    _run(base)
    base.commit()
    first = _signature(base)
    _run(base, reset=True)
    assert _signature(base) == first


# --- repetir y --reset ---


def test_rerun_without_reset_stops_and_changes_nothing(base):
    _run(base)
    base.commit()  # como hace main() al terminar
    before = _signature(base)
    with pytest.raises(DemoError, match="--reset"):
        _run(base)
    assert _signature(base) == before and base.query(User).count() == 12


def test_reset_only_deletes_demo_rows(base):
    real_area = Area(name="Area real")
    base.add(real_area)
    base.flush()
    real_employee = Employee(legajo="E-77", first_name="Real", last_name="Persona", area_id=real_area.id, position="X", hire_date=date(2015, 1, 1))
    base.add(real_employee)
    base.flush()
    role = base.query(Role).filter_by(name="Empleado").one()
    survivors = [
        User(email="mia@example.com", hashed_password="x", full_name="Mía", role_id=role.id, employee_id=real_employee.id),
        User(email="otro@mail.demo.example.com", hashed_password="x", full_name="Otro", role_id=role.id),  # subdominio distinto
        User(email="demo@demo.example.com.ar", hashed_password="x", full_name="No es el dominio", role_id=role.id),
    ]
    base.add_all(survivors)
    base.commit()
    _run(base)
    base.commit()

    second = _run(base, reset=True)

    assert second.deleted == {"usuarios": 12, "empleados": 12, "ausencias": 52}
    assert base.query(User).count() == 12 + 3 and base.query(Employee).count() == 12 + 1
    for email in ("mia@example.com", "otro@mail.demo.example.com", "demo@demo.example.com.ar"):
        assert base.query(User).filter_by(email=email).count() == 1
    assert base.query(Employee).filter_by(legajo="E-77").count() == 1
    assert base.query(User).filter(User.email.like("%@demo.example.com")).count() == 12


def test_reset_refuses_if_a_non_demo_account_depends_on_demo_data(base):
    result = _run(base)
    role = base.query(Role).filter_by(name="Empleado").one()
    base.add(User(email="intruso@gmail.com", hashed_password="x", full_name="X", role_id=role.id))
    base.commit()
    stranger = base.query(User).filter_by(email="intruso@gmail.com").one()
    # la ausencia real de un empleado de demo no bloquea, pero una cuenta real vinculada a un legajo DEMO- si
    demo_employee = result.people[0].employee
    base.query(User).filter_by(id=result.people[0].user.id).update({"employee_id": None})
    stranger.employee_id = demo_employee.id
    base.commit()

    with pytest.raises(DemoError, match="No se borra nada"):
        _run(base, reset=True)
    assert base.query(Employee).filter(Employee.legajo.like("DEMO-%")).count() == 12  # nada se borro


# --- linea de comandos ---


def test_cli_refuses_in_production_without_touching_the_database(monkeypatch, capsys):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "DEMO_PASSWORD", PASSWORD)

    def boom():
        raise AssertionError("no debe abrir la base en produccion")

    monkeypatch.setattr(seed_demo, "SessionLocal", boom)
    assert seed_demo.main(["--yes"]) == 1
    assert "desarrollo" in capsys.readouterr().err


def test_cli_stops_clearly_without_demo_password(monkeypatch, capsys):
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "DEMO_PASSWORD", None)
    monkeypatch.setattr(seed_demo, "SessionLocal", lambda: (_ for _ in ()).throw(AssertionError("no debe abrir la base")))
    assert seed_demo.main(["--yes"]) == 1
    assert "DEMO_PASSWORD" in capsys.readouterr().err


def test_cli_asks_for_confirmation_and_cancels_without_writing(base, monkeypatch, capsys):
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "DEMO_PASSWORD", PASSWORD)
    monkeypatch.setattr(seed_demo, "SessionLocal", lambda: base)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")
    base_close = base.close
    base.close = lambda: None  # la sesion de test sigue abierta
    try:
        assert seed_demo.main([]) == 1
    finally:
        base.close = base_close
    out = capsys.readouterr().out
    assert "Base de datos destino" in out and "Cancelado" in out
    assert base.query(User).count() == 0
