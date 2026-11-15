"""Datos de demostracion: una empresa ficticia de logistica y transporte con 12 empleados, sus cuentas y ausencias.

Ejecutar con: python -m app.seed_demo [--reset] [--yes]

- Solo corre en desarrollo (ENVIRONMENT = development | dev | local). En cualquier otro entorno se rechaza.
- Requiere haber corrido antes `python -m app.seed` (roles, tipos de ausencia con sus reglas y feriados).
- Las cuentas (@demo.example.com) quedan activadas con la contrasena de DEMO_PASSWORD (.env). Nunca esta en el codigo.
- Las ausencias pasan por las mismas validaciones del sistema (saldo, tope por evento, superposicion, dias habiles).
- Los autores y validadores son solo cuentas de demo: nunca se usan usuarios reales.
- --reset borra unicamente las filas de demo (emails @demo.example.com y legajos DEMO-*) y las vuelve a crear.
"""

import argparse
import random
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import settings
from app.core.roles import ANALISTA, COORDINADOR, EMPLEADO
from app.core.security import hash_password
from app.database import SessionLocal
from app.models.absence import Absence, AbsenceStatus
from app.models.absence_type import AbsenceType
from app.models.area import Area
from app.models.employee import Employee
from app.models.leave_balance import LeaveBalance
from app.models.password_reset_token import PasswordResetToken
from app.models.role import Role
from app.models.user import User
from app.models.validation import Validation, ValidationStatus
from app.schemas.auth import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH
from app.services import clock
from app.services.balances import validate_absence
from app.services.dates import add_years
from app.services.holidays import has_holidays_loaded

DEMO_DOMAIN = "demo.example.com"
LEGAJO_PREFIX = "DEMO-"
DEV_ENVIRONMENTS = {"development", "dev", "local"}
DEMO_SEED = 2026  # semilla fija: cada corrida genera las mismas personas y la misma distribucion

HISTORY_CUTOFF_DAYS = 16  # las ausencias historicas empiezan, a mas tardar, 16 dias antes de hoy
PENDING_AHEAD_DAYS = 35  # las pendientes recientes pueden terminar hasta 35 dias despues de hoy
MAX_ATTEMPTS = 150

SUMMER_MONTHS = {12, 1, 2}
WINTER_MONTHS = {6, 7, 8}


class DemoError(Exception):
    """Motivo claro por el que el script no puede (o no debe) continuar."""


@dataclass(frozen=True)
class PersonSpec:
    first: str
    last: str
    area: str
    position: str
    role: str
    years_ago: int  # antiguedad aproximada respecto del anio de referencia (ver reference_year)
    month: int
    day: int
    male: bool = False  # elegible para licencia por paternidad


# 12 personas ficticias. Los anios de ingreso cubren todos los tramos de vacaciones (antiguedad al 31/12):
#   mas de 20: Matias, Gonzalo | 10 a 20: Lucia, Nicolas, Federico | 5 a 10: Rodrigo, Valeria, Soledad
#   menos de 5: Camila, Agustina, Tomas | ingreso desde el 1/7 del anio (proporcional): Joaquin
PEOPLE = [
    PersonSpec("Matías", "Benítez", "Transporte", "Chofer de larga distancia", EMPLEADO, 23, 4, 14, male=True),
    PersonSpec("Lucía", "Fernández", "Transporte", "Despachante de cargas", EMPLEADO, 12, 2, 17),
    PersonSpec("Rodrigo", "Quiroga", "Transporte", "Chofer de reparto", EMPLEADO, 7, 11, 4, male=True),
    PersonSpec("Camila", "Sosa", "Transporte", "Operaria de depósito", EMPLEADO, 3, 3, 13),
    PersonSpec("Nicolás", "Aguirre", "Transporte", "Autoelevadorista", EMPLEADO, 16, 9, 6, male=True),
    PersonSpec("Gonzalo", "Medina", "Transporte", "Mecánico de flota", EMPLEADO, 25, 3, 12, male=True),
    PersonSpec("Agustina", "Ledesma", "Transporte", "Operaria de carga y descarga", EMPLEADO, 1, 2, 10),
    PersonSpec("Joaquín", "Ríos", "Transporte", "Ayudante de depósito", EMPLEADO, 0, 8, 17, male=True),
    PersonSpec("Valeria", "Domínguez", "Administración", "Coordinadora administrativa", COORDINADOR, 6, 8, 10),
    PersonSpec("Tomás", "Herrera", "Administración", "Asistente administrativo", EMPLEADO, 2, 6, 3, male=True),
    PersonSpec("Soledad", "Cabrera", "Recursos Humanos", "Analista de RR. HH.", ANALISTA, 8, 5, 21),
    PersonSpec("Federico", "Luna", "Sistemas", "Soporte técnico", EMPLEADO, 14, 7, 25, male=True),
]

# (tipo, temporada, cantidad). 45 historicas; con 7 pendientes recientes dan 52 ausencias en total.
HISTORY_PLAN = [
    ("vacaciones", "summer", 9),
    ("vacaciones", "free", 2),
    ("enfermedad", "winter", 10),
    ("enfermedad", "free", 7),
    ("art", "free", 4),
    ("estudios", "free", 4),
    ("cumpleanos", "free", 4),
    ("mudanza", "free", 1),
    ("fallecimiento_familiar_directo", "free", 1),
    ("fallecimiento_hermano", "free", 1),
    ("paternidad", "free", 1),
    ("matrimonio", "free", 1),
]
# Rechazadas: la primera ausencia generada de cada uno de estos tipos
REJECTIONS = {"enfermedad", "vacaciones", "estudios", "mudanza", "cumpleanos"}
# Tipos que una persona toma como maximo una vez en el periodo de la demo
ONCE_PER_PERSON = {"cumpleanos", "mudanza", "paternidad", "matrimonio", "fallecimiento_familiar_directo", "fallecimiento_hermano"}

# Pendientes recientes: 2 del Coordinador (no puede validar las propias) + 5 de otras personas
PENDING_PLAN = [
    ("coordinator", "vacaciones"),
    ("coordinator", "estudios"),
    ("other", "enfermedad"),
    ("other", "vacaciones"),
    ("other", "estudios"),
    ("other", "mudanza"),
    ("other", "enfermedad"),
]

REASONS = {
    "vacaciones": ["Vacaciones de verano", "Vacaciones familiares", "Descanso anual", "Viaje programado"],
    "enfermedad": ["Cuadro gripal con indicación de reposo", "Gastroenteritis", "Control médico", "Lumbalgia", "Faringitis"],
    "art": ["Esguince en maniobra de carga", "Golpe en la descarga de mercadería", "Accidente in itinere", "Lesión en el depósito"],
    "estudios": ["Examen final", "Parcial de la tecnicatura", "Defensa de trabajo práctico"],
    "cumpleanos": ["Día de cumpleaños"],
    "mudanza": ["Mudanza familiar"],
    "fallecimiento_familiar_directo": ["Fallecimiento de familiar directo"],
    "fallecimiento_hermano": ["Fallecimiento de hermano/a"],
    "paternidad": ["Nacimiento de hijo/a"],
    "matrimonio": ["Casamiento"],
}
REJECTION_COMMENTS = [
    "Sin certificado médico adjunto",
    "Superposición con el cierre de inventario",
    "No se presentó la constancia de examen",
    "Fecha no disponible: pico de operación",
    "Ya se tomó el día de cumpleaños este año",
]
APPROVAL_COMMENTS = [None, None, None, "Aprobada", "Conforme"]


@dataclass
class DemoPerson:
    spec: PersonSpec
    employee: Employee
    user: User


@dataclass
class DemoResult:
    people: list[DemoPerson]
    absences: list[Absence]
    deleted: dict[str, int]
    today: date

    @property
    def coordinator(self) -> DemoPerson:
        return next(p for p in self.people if p.spec.role == COORDINADOR)


# --------------------------------------------------------------------------- verificaciones previas


def ensure_development(environment: str | None = None) -> None:
    environment = (environment if environment is not None else settings.ENVIRONMENT or "").strip().lower()
    if environment not in DEV_ENVIRONMENTS:
        raise DemoError(
            f"Este script solo corre en entornos de desarrollo (ENVIRONMENT={environment or 'vacio'}). "
            "Se rechaza para no cargar datos de demostracion donde no corresponde."
        )


def ensure_password(password: str | None = None) -> str:
    password = password if password is not None else settings.DEMO_PASSWORD
    if not password:
        raise DemoError(
            "Falta DEMO_PASSWORD. Definila en backend/.env (la contrasena de las cuentas de demostracion, "
            f"de {PASSWORD_MIN_LENGTH} a {PASSWORD_MAX_LENGTH} caracteres): no se escribe en el codigo."
        )
    if not PASSWORD_MIN_LENGTH <= len(password) <= PASSWORD_MAX_LENGTH:
        raise DemoError(f"DEMO_PASSWORD debe tener entre {PASSWORD_MIN_LENGTH} y {PASSWORD_MAX_LENGTH} caracteres.")
    return password


def _needed_type_codes() -> set[str]:
    return {code for code, *_ in HISTORY_PLAN} | {code for _, code in PENDING_PLAN}


def ensure_prerequisites(db: Session) -> dict[str, AbsenceType]:
    roles = {name for (name,) in db.query(Role.name).all()}
    missing_roles = {EMPLEADO, COORDINADOR, ANALISTA} - roles
    types = {t.code: t for t in db.query(AbsenceType).all()}
    missing_types = _needed_type_codes() - set(types)
    if missing_roles or missing_types:
        raise DemoError(
            "Faltan datos base (roles: "
            f"{', '.join(sorted(missing_roles)) or 'ok'}; tipos de ausencia: {', '.join(sorted(missing_types)) or 'ok'}). "
            "Corré primero `python -m app.seed`."
        )
    if types["vacaciones"].quota_rule is None:
        raise DemoError("El tipo 'vacaciones' no tiene su regla de cupo por antigüedad. Corré `python -m app.seed`.")
    return types


def ensure_holidays(db: Session, first_day: date, last_day: date) -> None:
    """Los dias habiles dependen de los feriados: si falta algun anio abarcado, no se ignora en silencio."""
    missing = [year for year in range(first_day.year, last_day.year + 1) if not has_holidays_loaded(db, year)]
    if missing:
        raise DemoError(
            f"Faltan feriados nacionales cargados para {', '.join(str(y) for y in missing)} "
            f"(las ausencias abarcan del {first_day.isoformat()} al {last_day.isoformat()}). "
            "Agregalos a HOLIDAYS en app/seed.py, corré `python -m app.seed` y volvé a ejecutar."
        )


# --------------------------------------------------------------------------- datos de demo existentes


def _demo_users(db: Session):
    return db.query(User).filter(func.lower(User.email).like(f"%@{DEMO_DOMAIN}"))


def _demo_employees(db: Session):
    return db.query(Employee).filter(Employee.legajo.like(f"{LEGAJO_PREFIX}%"))


def count_demo_rows(db: Session) -> dict[str, int]:
    employee_ids = [e.id for e in _demo_employees(db).all()]
    return {
        "usuarios": _demo_users(db).count(),
        "empleados": len(employee_ids),
        "ausencias": db.query(Absence).filter(Absence.employee_id.in_(employee_ids)).count() if employee_ids else 0,
    }


def delete_demo_rows(db: Session) -> dict[str, int]:
    """Borra solo las filas de demo (usuarios @demo.example.com y empleados DEMO-*, con sus ausencias, validaciones,
    saldos y tokens). Si algo que NO es de demo depende de ellas, se detiene sin borrar nada."""
    users = _demo_users(db).all()
    employees = _demo_employees(db).all()
    user_ids = [u.id for u in users]
    employee_ids = [e.id for e in employees]
    absence_ids = [a.id for a in db.query(Absence.id).filter(Absence.employee_id.in_(employee_ids)).all()] if employee_ids else []

    blockers = []
    if employee_ids and db.query(User).filter(User.employee_id.in_(employee_ids), ~User.id.in_(user_ids or [0])).count():
        blockers.append("hay usuarios que no son de demo vinculados a empleados DEMO-*")
    if user_ids:
        if db.query(Absence).filter(Absence.created_by_id.in_(user_ids), ~Absence.employee_id.in_(employee_ids or [0])).count():
            blockers.append("hay ausencias de empleados reales cargadas por cuentas de demo")
        foreign_validations = db.query(Validation).filter(Validation.validator_id.in_(user_ids))
        if absence_ids:
            foreign_validations = foreign_validations.filter(~Validation.absence_id.in_(absence_ids))
        if foreign_validations.count():
            blockers.append("hay validaciones de ausencias reales hechas por cuentas de demo")
    if blockers:
        raise DemoError("No se borra nada: " + "; ".join(blockers) + ".")

    deleted = {"usuarios": len(users), "empleados": len(employees), "ausencias": len(absence_ids)}
    if absence_ids:
        db.query(Validation).filter(Validation.absence_id.in_(absence_ids)).delete(synchronize_session=False)
        db.query(Absence).filter(Absence.id.in_(absence_ids)).delete(synchronize_session=False)
    if employee_ids:
        db.query(LeaveBalance).filter(LeaveBalance.employee_id.in_(employee_ids)).delete(synchronize_session=False)
    if user_ids:
        db.query(PasswordResetToken).filter(PasswordResetToken.user_id.in_(user_ids)).delete(synchronize_session=False)
        db.query(User).filter(User.id.in_(user_ids)).delete(synchronize_session=False)
    if employee_ids:
        db.query(Employee).filter(Employee.id.in_(employee_ids)).delete(synchronize_session=False)
    db.flush()
    return deleted


# --------------------------------------------------------------------------- personas


def reference_year(today: date) -> int:
    """Anio con el que se arman las fechas de ingreso. Si todavia no paso el 24/8, se usa el anio anterior para
    que el ingreso 'posterior al 1/7' (proporcional) ya haya ocurrido."""
    return today.year if today >= date(today.year, 8, 24) else today.year - 1


def hire_date_of(spec: PersonSpec, today: date) -> date:
    return date(reference_year(today) - spec.years_ago, spec.month, spec.day)


def _ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower().replace(" ", "")


def _get_or_create_area(db: Session, name: str) -> Area:
    area = db.query(Area).filter(func.lower(Area.name) == name.lower()).first()
    if area is None:
        area = Area(name=name)
        db.add(area)
        db.flush()
    return area


def create_people(db: Session, today: date, password: str, now: datetime) -> list[DemoPerson]:
    roles = {r.name: r for r in db.query(Role).all()}
    password_hash = hash_password(password)  # un solo hash: la contrasena es la misma para todas las cuentas
    people = []
    for index, spec in enumerate(PEOPLE, start=1):
        email = f"{_ascii(spec.first)}.{_ascii(spec.last)}@{DEMO_DOMAIN}"
        employee = Employee(
            legajo=f"{LEGAJO_PREFIX}{index:03d}",
            first_name=spec.first,
            last_name=spec.last,
            email=email,
            area_id=_get_or_create_area(db, spec.area).id,
            position=spec.position,
            hire_date=hire_date_of(spec, today),
            is_active=True,
        )
        db.add(employee)
        db.flush()
        user = User(
            email=email,
            hashed_password=password_hash,
            full_name=f"{spec.first} {spec.last}",
            role_id=roles[spec.role].id,
            employee_id=employee.id,
            is_active=True,
            activated_at=now,
        )
        db.add(user)
        db.flush()
        people.append(DemoPerson(spec, employee, user))
    return people


# --------------------------------------------------------------------------- ausencias


def month_ranges(start: date, end: date, months: set[int]) -> list[tuple[date, date]]:
    """Tramos de [start, end] que caen en los meses indicados (p. ej. verano = 12, 1 y 2)."""
    ranges = []
    cursor = date(start.year, start.month, 1)
    while cursor <= end:
        next_month = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1)
        if cursor.month in months:
            low, high = max(cursor, start), min(next_month - timedelta(days=1), end)
            if low <= high:
                ranges.append((low, high))
        cursor = next_month
    return ranges


def _pick_date(rng: random.Random, ranges: list[tuple[date, date]]) -> date:
    total = sum((high - low).days + 1 for low, high in ranges)
    offset = rng.randrange(total)
    for low, high in ranges:
        span = (high - low).days + 1
        if offset < span:
            return low + timedelta(days=offset)
        offset -= span
    raise AssertionError("unreachable")


def _next_weekday(day: date) -> date:
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def _timestamp(day: date, rng: random.Random) -> datetime:
    return datetime(day.year, day.month, day.day, rng.randint(8, 17), rng.randint(0, 59), tzinfo=timezone.utc)


def _length(code: str, rng: random.Random) -> int:
    return {
        "vacaciones": rng.choice([7, 10, 14]),
        "enfermedad": rng.randint(1, 4),
        "art": rng.randint(3, 10),
        "estudios": rng.randint(1, 2),
        "cumpleanos": 1,
        "mudanza": rng.randint(1, 2),
        "fallecimiento_familiar_directo": rng.randint(1, 3),
        "fallecimiento_hermano": 1,
        "paternidad": 5,
        "matrimonio": 10,
    }[code]


class AbsenceGenerator:
    def __init__(self, db: Session, today: date, rng: random.Random, people: list[DemoPerson], types: dict[str, AbsenceType]):
        self.db, self.today, self.rng, self.types = db, today, rng, types
        self.coordinator = next(p for p in people if p.spec.role == COORDINADOR)
        self.analyst = next(p for p in people if p.spec.role == ANALISTA)
        self.people = people
        self.window_start = add_years(today, -1)
        self.history_end = today - timedelta(days=HISTORY_CUTOFF_DAYS)
        self.latest_end = today + timedelta(days=PENDING_AHEAD_DAYS)
        self.used_once: dict[str, set[int]] = defaultdict(set)
        self.created: list[Absence] = []

    # -- seleccion
    def _eligible(self, code: str, start: date, *, include_coordinator: bool) -> list[DemoPerson]:
        people = []
        for person in self.people:
            if person is self.coordinator and not include_coordinator:
                continue
            if person.employee.hire_date > start - timedelta(days=14):
                continue
            if code == "art" and person.spec.area != "Transporte":
                continue
            if code == "paternidad" and not person.spec.male:
                continue
            if code in ONCE_PER_PERSON and person.employee.id in self.used_once[code]:
                continue
            people.append(person)
        return people

    def _creator(self, person: DemoPerson) -> User:
        if person is self.analyst:
            return person.user
        return self.analyst.user if self.rng.random() < 0.25 else person.user

    def _dates(self, code: str, ranges: list[tuple[date, date]]) -> tuple[date, date]:
        start = _pick_date(self.rng, ranges)
        if code == "paternidad":  # lunes a viernes
            start += timedelta(days=(7 - start.weekday()) % 7)
        elif self.types[code].counts_business_days:
            start = _next_weekday(start)
        return start, start + timedelta(days=_length(code, self.rng) - 1)

    def _try_create(self, code: str, ranges, *, include_coordinator: bool, person: DemoPerson | None = None):
        """Sortea fecha y persona hasta que la ausencia cumpla las validaciones del sistema (saldo, tope por evento,
        superposicion, dias habiles). Devuelve (persona, inicio, fin)."""
        absence_type = self.types[code]
        for _ in range(MAX_ATTEMPTS):
            start, end = self._dates(code, ranges)
            if person is not None:
                candidates = [person] if person.employee.hire_date <= start - timedelta(days=14) else []
            else:
                candidates = self._eligible(code, start, include_coordinator=include_coordinator)
            if not candidates:
                continue
            chosen = self.rng.choice(candidates)
            try:
                validate_absence(self.db, chosen.employee, absence_type, start, end)
            except HTTPException:
                continue
            if code in ONCE_PER_PERSON:
                self.used_once[code].add(chosen.employee.id)
            return chosen, start, end
        raise DemoError(f"No se pudo generar una ausencia valida de tipo '{code}'. Revisá las reglas de saldo en app/seed.py.")

    def _add(self, person, code, start, end, status, created_by, created_at, comment=None, validated_at=None) -> Absence:
        absence = Absence(
            employee_id=person.employee.id,
            absence_type_id=self.types[code].id,
            start_date=start,
            end_date=end,
            reason=self.rng.choice(REASONS[code]),
            status=status,
            created_by_id=created_by.id,
            created_at=created_at,
            updated_at=validated_at or created_at,
        )
        self.db.add(absence)
        self.db.flush()  # el siguiente control de superposicion ya la ve
        if status != AbsenceStatus.PENDING:
            self.db.add(
                Validation(
                    absence_id=absence.id,
                    validator_id=self.coordinator.user.id,  # el unico validador de la demo
                    status=ValidationStatus.APPROVED if status == AbsenceStatus.APPROVED else ValidationStatus.REJECTED,
                    comment=comment,
                    validated_at=validated_at,
                )
            )
        self.created.append(absence)
        return absence

    # -- historicas (aprobadas y rechazadas, validadas por el Coordinador)
    def generate_history(self) -> None:
        full_range = [(self.window_start, self.history_end)]
        remaining_rejections = set(REJECTIONS)
        rejection_comments = iter(REJECTION_COMMENTS)
        for code, season, count in HISTORY_PLAN:
            months = {"summer": SUMMER_MONTHS, "winter": WINTER_MONTHS}.get(season)
            ranges = month_ranges(self.window_start, self.history_end, months) if months else full_range
            for _ in range(count):
                # el Coordinador no puede validar sus propias ausencias: las historicas son de otras personas
                person, start, end = self._try_create(code, ranges, include_coordinator=False)
                rejected = code in remaining_rejections
                remaining_rejections.discard(code)
                created_at = _timestamp(max(self.window_start, start - timedelta(days=self.rng.randint(1, 14))), self.rng)
                if code == "enfermedad":  # se carga cuando ya paso o el mismo dia
                    created_at = _timestamp(start + timedelta(days=self.rng.randint(0, 1)), self.rng)
                validated_at = created_at + timedelta(days=self.rng.randint(0, 2), hours=self.rng.randint(1, 6))
                self._add(
                    person, code, start, end,
                    AbsenceStatus.REJECTED if rejected else AbsenceStatus.APPROVED,
                    self._creator(person), created_at,
                    comment=next(rejection_comments) if rejected else self.rng.choice(APPROVAL_COMMENTS),
                    validated_at=validated_at,
                )

    # -- pendientes recientes (para probar Validaciones)
    def generate_pending(self) -> None:
        windows = {
            "enfermedad": (self.today - timedelta(days=3), self.today),
            "vacaciones": (self.today + timedelta(days=8), self.today + timedelta(days=25)),
            "estudios": (self.today + timedelta(days=2), self.today + timedelta(days=20)),
            "mudanza": (self.today + timedelta(days=5), self.today + timedelta(days=25)),
        }
        for who, code in PENDING_PLAN:
            ranges = [windows[code]]
            if who == "coordinator":
                person, start, end = self._try_create(code, ranges, include_coordinator=True, person=self.coordinator)
            else:
                person, start, end = self._try_create(code, ranges, include_coordinator=False)
            created_at = _timestamp(self.today - timedelta(days=self.rng.randint(1, 7)), self.rng)
            self._add(person, code, start, end, AbsenceStatus.PENDING, self._creator(person), created_at)


# --------------------------------------------------------------------------- orquestacion


def run(
    db: Session,
    *,
    today: date,
    password: str | None = None,
    reset: bool = False,
    environment: str | None = None,
    seed: int = DEMO_SEED,
) -> DemoResult:
    """Carga los datos de demo. No hace commit (lo hace quien llama); ante cualquier error deshace todo."""
    try:
        ensure_development(environment)
        password = ensure_password(password)
        types = ensure_prerequisites(db)
        window_start = add_years(today, -1)
        ensure_holidays(db, window_start, today + timedelta(days=PENDING_AHEAD_DAYS))

        existing = count_demo_rows(db)
        deleted = {"usuarios": 0, "empleados": 0, "ausencias": 0}
        if any(existing.values()):
            if not reset:
                raise DemoError(
                    f"Ya hay datos de demo ({existing['usuarios']} usuarios, {existing['empleados']} empleados, "
                    f"{existing['ausencias']} ausencias). Usá --reset para borrarlos y volver a crearlos."
                )
            deleted = delete_demo_rows(db)

        now = datetime.combine(today, datetime.min.time(), tzinfo=timezone.utc) + timedelta(hours=8)
        people = create_people(db, today, password, now)
        generator = AbsenceGenerator(db, today, random.Random(seed), people, types)
        generator.generate_history()
        generator.generate_pending()
        db.flush()
        return DemoResult(people=people, absences=generator.created, deleted=deleted, today=today)
    except Exception:
        db.rollback()
        raise


MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def summarize(result: DemoResult, db: Session) -> str:
    by_id = {p.employee.id: p for p in result.people}
    type_names = {t.id: t.code for t in db.query(AbsenceType).all()}
    areas = Counter(p.spec.area for p in result.people)
    lines = [f"Datos de demo cargados ({len(result.people)} empleados, {len(result.absences)} ausencias)."]
    if any(result.deleted.values()):
        lines.append(f"  (se reemplazaron {result.deleted['usuarios']} usuarios, {result.deleted['empleados']} empleados y {result.deleted['ausencias']} ausencias de demo anteriores)")
    lines += ["", "Empleados por área:"] + [f"  {area}: {count}" for area, count in areas.items()]
    by_area = Counter(by_id[a.employee_id].spec.area for a in result.absences)
    lines += ["", "Ausencias por área:"] + [f"  {area}: {count}" for area, count in by_area.most_common()]
    by_status = Counter(a.status.value for a in result.absences)
    lines += ["", "Ausencias por estado: " + ", ".join(f"{k} {v}" for k, v in sorted(by_status.items()))]
    by_type = Counter(type_names[a.absence_type_id] for a in result.absences)
    lines += ["Ausencias por tipo: " + ", ".join(f"{k} {v}" for k, v in by_type.most_common())]
    by_month = Counter((a.start_date.year, a.start_date.month) for a in result.absences)
    lines += ["Ausencias por mes de inicio: " + ", ".join(f"{MONTHS[m - 1]} {y} ({v})" for (y, m), v in sorted(by_month.items()))]
    pending = [a for a in result.absences if a.status == AbsenceStatus.PENDING]
    lines += ["", "Pendientes de validar (las valida el Coordinador, salvo las propias):"]
    lines += [f"  {by_id[a.employee_id].spec.first} {by_id[a.employee_id].spec.last}: {type_names[a.absence_type_id]} {a.start_date} a {a.end_date}" for a in pending]
    lines += ["", "Cuentas (la contraseña es la de DEMO_PASSWORD en backend/.env):"]
    lines += [f"  {p.user.email:<42} {p.spec.role:<13} {p.spec.area}" for p in result.people]
    return "\n".join(lines)


def _target_database() -> str:
    url = make_url(settings.DATABASE_URL)
    return f"{url.drivername}://{url.host or '(local)'}{':' + str(url.port) if url.port else ''}/{url.database}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Carga datos de demostracion (solo desarrollo).")
    parser.add_argument("--reset", action="store_true", help="borra solo las filas de demo (@demo.example.com y DEMO-*) y las recrea")
    parser.add_argument("--yes", action="store_true", help="no pide confirmacion")
    args = parser.parse_args(argv)

    try:
        ensure_development()
        ensure_password()
    except DemoError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    db = SessionLocal()
    try:
        existing = count_demo_rows(db)
        print(f"Base de datos destino: {_target_database()}")
        if args.reset and any(existing.values()):
            print(f"--reset borrará SOLO datos de demo: {existing['usuarios']} usuarios, {existing['empleados']} empleados, {existing['ausencias']} ausencias.")
        if not args.yes:
            if not sys.stdin.isatty():
                print("ERROR: sin terminal interactiva para confirmar; usá --yes.", file=sys.stderr)
                return 1
            if input("¿Cargar los datos de demo en esta base? [s/N] ").strip().lower() not in {"s", "si", "sí", "y", "yes"}:
                print("Cancelado: no se escribió nada.")
                return 1
        result = run(db, today=clock.today(), reset=args.reset)
        db.commit()
        print(summarize(result, db))
        return 0
    except DemoError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
