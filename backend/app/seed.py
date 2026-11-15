"""Carga de datos iniciales: roles, tipos de ausencia y sus reglas de saldo.

Los saldos (leave_balances) no se cargan aca: se crean al primer uso a partir de estas reglas.
Correr despues de `alembic upgrade head` (la migracion renombra codigos de tipos ya existentes).

Ejecutar con: python -m app.seed
"""

from datetime import date

from sqlalchemy import func

from app.database import Base, SessionLocal, engine
from app.models.absence_type import AbsenceType
from app.models.holiday import Holiday
from app.models.role import Role

ROLES = [
    {"name": "HR Manager",       "description": "Administra usuarios, valida ausencias y accede a todos los reportes"},
    {"name": "Coordinador",      "description": "Valida ausencias de su área y accede a reportes"},
    {"name": "Analista",         "description": "Registra ausencias y consulta reportes"},
    {"name": "Empleado",         "description": "Registra únicamente sus propias ausencias"},
    {"name": "Administrador IT", "description": "Acceso técnico amplio y gestión del sistema"},
    {"name": "Sin rol",          "description": "Usuario sin permisos asignados"},
]

# requires_certificate: True para paternidad, matrimonio, ambos fallecimientos y estudios.
# TODO: confirmar con RRHH que todos esos tipos exigen certificado.
ABSENCE_TYPES = [
    {"code": "enfermedad",                     "name": "Enfermedad",                                      "requires_certificate": True},
    {"code": "art",                            "name": "ART / Accidente laboral",                         "requires_certificate": True},
    {"code": "vacaciones",                     "name": "Vacaciones",                                      "requires_certificate": False},
    {"code": "cumpleanos",                     "name": "Día de cumpleaños",                               "requires_certificate": False},
    {"code": "paternidad",                     "name": "Licencia por paternidad",                         "requires_certificate": True},  # TODO confirmar
    {"code": "matrimonio",                     "name": "Licencia por matrimonio",                         "requires_certificate": True},  # TODO confirmar
    {"code": "fallecimiento_familiar_directo", "name": "Licencia por fallecimiento (padre/cónyuge/hijo)", "requires_certificate": True},  # TODO confirmar
    {"code": "fallecimiento_hermano",          "name": "Licencia por fallecimiento (hermano)",            "requires_certificate": True},  # TODO confirmar
    {"code": "mudanza",                        "name": "Mudanza",                                         "requires_certificate": False},
    {"code": "estudios",                       "name": "Estudios / Examen",                               "requires_certificate": True},  # TODO confirmar
]

# Regla de cupo de vacaciones por antiguedad (LCT arts. 150, 153 y 154, modif. Ley 27.802/2026, mas politica
# de la empresa). La logica en app/services/vacations.py no tiene ningun valor fijo: todo sale de aca.
VACATION_QUOTA_RULE = {
    "kind": "seniority",
    # La antiguedad se mide al 31/12 del anio del periodo, comparando fechas contra hire_date.
    "seniority_reference": {"month": 12, "day": 31},
    # Tramos con limite superior INCLUSIVO en anios ("no excede de N"): con exactamente 5 anios
    # corresponde el primer tramo; con 5 anios y 1 dia, el segundo. up_to_years=None: sin limite.
    "tiers": [
        {"up_to_years": 5, "days": 15},  # politica de la empresa (mejora el minimo legal)
        {"up_to_years": 10, "days": 21},
        {"up_to_years": 20, "days": 28},  # TODO: confirmar si la empresa mejora tambien los tramos superiores
        {"up_to_years": None, "days": 35},  # TODO: idem
    ],
    # Ingreso desde el corte (1/7) del anio del periodo: proporcional, 1 dia cada `divisor` dias trabajados
    # hasta el 31/12, aproximado con dias habiles desde hire_date y redondeado hacia abajo.
    "proration": {"cutoff": {"month": 7, "day": 1}, "divisor": 20},
}


def _rule(**overrides) -> dict:
    """Reglas de saldo de un tipo de ausencia, con los valores por defecto (sin cupo, habiles, anio calendario)."""
    return {
        "annual_days": None,  # cupo anual por empleado (None = sin cupo anual)
        "days_per_event": None,  # tope de dias por evento (None = sin tope)
        "counts_business_days": True,  # True = habiles (lunes a viernes); False = corridos
        "period_start_month": 1,  # inicio del periodo del saldo; 1/1 = anio calendario
        "period_start_day": 1,
        "quota_rule": None,  # cupo calculado (vacaciones); None = cupo fijo (annual_days)
        "is_sensitive": False,  # tipo sensible (salud): se oculta el motivo y los nombres de archivo a roles sin necesidad
        "counts_for_absenteeism": True,  # False = ausencia planificada: no entra en el indice de ausentismo
        **overrides,
    }


# Reglas de saldo por tipo de ausencia (clave = code).
LEAVE_RULES = {
    "enfermedad": _rule(is_sensitive=True),  # TODO: definir si tiene tope
    "art": _rule(is_sensitive=True),  # TODO: definir si tiene tope
    "cumpleanos": _rule(counts_for_absenteeism=False),  # planificada. TODO: definir dias por anio
    # Vacaciones: periodo desde el 1/10; corridos; el cupo sale de VACATION_QUOTA_RULE.
    # No se valida que caigan entre octubre y abril ni que se tomen de corrido (la Ley 27.802 permite
    # acordar otras fechas y fraccionarlas): solo importa descontar del periodo correcto.
    "vacaciones": _rule(
        counts_business_days=False,
        period_start_month=10,
        period_start_day=1,
        quota_rule=VACATION_QUOTA_RULE,
        counts_for_absenteeism=False,  # planificada
    ),
    # Licencias especiales (politica de la empresa)
    "paternidad": _rule(days_per_event=5, counts_business_days=True),
    "matrimonio": _rule(days_per_event=10, counts_business_days=False),
    "fallecimiento_familiar_directo": _rule(days_per_event=3, counts_business_days=False),
    # TODO: confirmar si el dia de fallecimiento de hermano es habil o corrido.
    "fallecimiento_hermano": _rule(days_per_event=1, counts_business_days=True),
    # TODO: confirmar si la mudanza cuenta dias habiles o corridos y si tiene tope anual (annual_days).
    "mudanza": _rule(days_per_event=2, counts_business_days=True, annual_days=None),
    # Examen: 2 dias corridos por evento, maximo 10 por anio calendario.
    "estudios": _rule(days_per_event=2, counts_business_days=False, annual_days=10),
}


# Feriados 2025, 2026 y 2027 (parcial). Fuente: ArgentinaDatos (https://api.argentinadatos.com/v1/feriados/<anio>), contrastada
# parcialmente con la prensa (La Nacion, La Gaceta, Infobae). Base legal: Ley 27.399; 2025: Decreto 1027/2024
# (dias no laborables con fines turisticos) y Resolucion 139/2025 (traslado del feriado del 12/10 al 10/10);
# 2026: Resolucion 164/2025 de Jefatura de Gabinete.
# TODO: verificar todas las fechas contra el Boletin Oficial.
# Formato: (fecha, nombre, kind, jurisdiccion, excluye_dias_habiles)
#   kind: "feriado" | "no_laborable" (puentes turisticos: el descanso depende del empleador)
#   jurisdiccion: None = nacional; o codigo ISO 3166-2:AR (AR-B Buenos Aires, AR-C CABA, AR-X Cordoba).
# Los puentes NO excluyen dias habiles por defecto; RRHH lo puede cambiar por feriado desde la aplicacion.
HOLIDAYS = [
    # --- 2025 ---
    (date(2025, 1, 1), "Año Nuevo", "feriado", None, True),
    (date(2025, 3, 3), "Carnaval", "feriado", None, True),
    (date(2025, 3, 4), "Carnaval", "feriado", None, True),
    (date(2025, 3, 24), "Día Nacional de la Memoria por la Verdad y la Justicia", "feriado", None, True),
    (date(2025, 4, 2), "Día del Veterano y de los Caídos en la Guerra de Malvinas", "feriado", None, True),
    # Jueves Santo: no laborable por Ley 27.399 art. 7 / costumbre; el descanso depende del empleador.
    (date(2025, 4, 17), "Jueves Santo", "no_laborable", None, False),
    (date(2025, 4, 18), "Viernes Santo", "feriado", None, True),
    (date(2025, 5, 1), "Día del Trabajador", "feriado", None, True),
    (date(2025, 5, 2), "Puente turístico no laborable", "no_laborable", None, False),
    (date(2025, 5, 25), "Día de la Revolución de Mayo", "feriado", None, True),
    (date(2025, 6, 16), "Paso a la Inmortalidad del General Martín Güemes (17/6)", "feriado", None, True),
    (date(2025, 6, 20), "Paso a la Inmortalidad del General Manuel Belgrano", "feriado", None, True),
    (date(2025, 7, 9), "Día de la Independencia", "feriado", None, True),
    (date(2025, 8, 15), "Puente turístico no laborable", "no_laborable", None, False),
    (date(2025, 8, 17), "Paso a la Inmortalidad del General José de San Martín", "feriado", None, True),
    # ArgentinaDatos lo clasifica como "puente", pero fue un feriado nacional: el del 12/10 (domingo) se trasladó
    # al viernes 10/10 (Resolución 139/2025). Se carga como feriado y sin la entrada duplicada del 12/10.
    (date(2025, 10, 10), "Feriado del 12 de octubre (trasladado al viernes 10)", "feriado", None, True),
    (date(2025, 11, 21), "Puente turístico no laborable", "no_laborable", None, False),
    (date(2025, 11, 24), "Día de la Soberanía Nacional (20/11)", "feriado", None, True),
    (date(2025, 12, 8), "Día de la Inmaculada Concepción de María", "feriado", None, True),
    (date(2025, 12, 25), "Navidad", "feriado", None, True),
    # --- 2026 ---
    (date(2026, 1, 1), "Año Nuevo", "feriado", None, True),
    (date(2026, 2, 16), "Carnaval", "feriado", None, True),
    (date(2026, 2, 17), "Carnaval", "feriado", None, True),
    (date(2026, 3, 23), "Puente turístico no laborable", "no_laborable", None, False),
    (date(2026, 3, 24), "Día Nacional de la Memoria por la Verdad y la Justicia", "feriado", None, True),
    (date(2026, 4, 2), "Día del Veterano y de los Caídos en la Guerra de Malvinas", "feriado", None, True),
    (date(2026, 4, 3), "Viernes Santo", "feriado", None, True),
    (date(2026, 5, 1), "Día del Trabajador", "feriado", None, True),
    (date(2026, 5, 25), "Día de la Revolución de Mayo", "feriado", None, True),
    (date(2026, 6, 15), "Paso a la Inmortalidad del General Martín Güemes (17/6)", "feriado", None, True),
    (date(2026, 6, 20), "Paso a la Inmortalidad del General Manuel Belgrano", "feriado", None, True),
    (date(2026, 7, 9), "Día de la Independencia", "feriado", None, True),
    (date(2026, 7, 10), "Puente turístico no laborable", "no_laborable", None, False),
    (date(2026, 8, 17), "Paso a la Inmortalidad del General José de San Martín", "feriado", None, True),
    (date(2026, 10, 12), "Día del Respeto a la Diversidad Cultural", "feriado", None, True),
    # Decreto 1103/2026, art. 2° (nacional), art. 3° (Córdoba y CABA) y art. 4° (Provincia de Buenos Aires).
    # TODO: confirmar el nombre oficial de los feriados no nacionales del 10/11 y 11/11.
    (date(2026, 11, 9), "Visita de Su Santidad el Papa León XIV", "feriado", None, True),
    (date(2026, 11, 10), "Feriado no nacional (Decreto 1103/2026, art. 3°)", "feriado", "AR-X", True),
    (date(2026, 11, 10), "Feriado no nacional (Decreto 1103/2026, art. 3°)", "feriado", "AR-C", True),
    (date(2026, 11, 11), "Feriado no nacional (Decreto 1103/2026, art. 4°)", "feriado", "AR-B", True),
    (date(2026, 11, 23), "Día de la Soberanía Nacional (20/11)", "feriado", None, True),
    (date(2026, 12, 7), "Puente turístico no laborable", "no_laborable", None, False),
    (date(2026, 12, 8), "Día de la Inmaculada Concepción de María", "feriado", None, True),
    (date(2026, 12, 25), "Navidad", "feriado", None, True),
    # --- 2027 ---
    # Solo los feriados determinables hoy (inamovibles, Carnaval y Semana Santa; Pascua 2027 = 28/03). Fuente:
    # ArgentinaDatos y Ley 27.399. Todavia no hay decreto para 2027, asi que NO se cargan los trasladables
    # (Guemes, San Martin, Diversidad Cultural, Soberania Nacional) ni los dias puente turisticos: se cargan desde
    # la pantalla Feriados cuando se publique el decreto (fechas provisorias en el README).
    # TODO: verificar todas las fechas contra el Boletin Oficial.
    (date(2027, 1, 1), "Año Nuevo", "feriado", None, True),
    (date(2027, 2, 8), "Carnaval", "feriado", None, True),
    (date(2027, 2, 9), "Carnaval", "feriado", None, True),
    (date(2027, 3, 24), "Día Nacional de la Memoria por la Verdad y la Justicia", "feriado", None, True),
    (date(2027, 3, 25), "Jueves Santo", "no_laborable", None, False),
    (date(2027, 3, 26), "Viernes Santo", "feriado", None, True),
    (date(2027, 4, 2), "Día del Veterano y de los Caídos en la Guerra de Malvinas", "feriado", None, True),
    (date(2027, 5, 1), "Día del Trabajador", "feriado", None, True),
    (date(2027, 5, 25), "Día de la Revolución de Mayo", "feriado", None, True),
    (date(2027, 6, 20), "Paso a la Inmortalidad del General Manuel Belgrano", "feriado", None, True),
    (date(2027, 7, 9), "Día de la Independencia", "feriado", None, True),
    (date(2027, 12, 8), "Día de la Inmaculada Concepción de María", "feriado", None, True),
    (date(2027, 12, 25), "Navidad", "feriado", None, True),
]


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        for data in ROLES:
            if not db.query(Role).filter(Role.name == data["name"]).first():
                db.add(Role(**data))

        for data in ABSENCE_TYPES:
            rules = LEAVE_RULES.get(data["code"], {})
            absence_type = db.query(AbsenceType).filter(AbsenceType.code == data["code"]).first()
            if absence_type:
                # Las reglas de saldo se re-aplican para que los valores completados en LEAVE_RULES surtan efecto.
                for field, value in rules.items():
                    setattr(absence_type, field, value)
            else:
                db.add(AbsenceType(**data, **rules))
        db.flush()

        # Feriados: solo se agregan los que faltan. Una vez cargados los administra HR Manager desde la
        # aplicacion, asi que el seed nunca pisa nombre, tipo ni "excluye dias habiles".
        for day, name, kind, jurisdiction, excludes in HOLIDAYS:
            exists = (
                db.query(Holiday)
                .filter(Holiday.date == day, func.coalesce(Holiday.jurisdiction, "") == (jurisdiction or ""))
                .first()
            )
            if not exists:
                db.add(
                    Holiday(
                        date=day, name=name, kind=kind, jurisdiction=jurisdiction, excludes_business_days=excludes
                    )
                )

        db.commit()
        print("Datos iniciales cargados correctamente.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
