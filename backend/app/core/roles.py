"""Nombres de rol del sistema. Siempre se compara por nombre, nunca por id."""

HR_MANAGER = "HR Manager"
COORDINADOR = "Coordinador"
ANALISTA = "Analista"
EMPLEADO = "Empleado"
ADMIN_IT = "Administrador IT"
SIN_ROL = "Sin rol"

# Grupos de roles usados en las listas blancas de los endpoints.
BUSINESS_ROLES = (HR_MANAGER, COORDINADOR, ANALISTA)  # operan sobre datos de ausentismo de todos
ABSENCE_ROLES = (HR_MANAGER, COORDINADOR, ANALISTA, EMPLEADO)  # Empleado: solo lo propio
VALIDATOR_ROLES = (HR_MANAGER, COORDINADOR)
# Usuarios y areas: solo Administrador IT (altas, activaciones, roles, resets).
USER_ADMIN_ROLES = (ADMIN_IT,)
AREA_ADMIN_ROLES = (ADMIN_IT,)
# Datos maestros que gestionan RRHH e IT: empleados, areas y feriados (IT sigue sin ver ausencias ni saldos).
MASTER_DATA_ROLES = (HR_MANAGER, ADMIN_IT)
# Feriados (alta, edicion, baja y estado de carga): solo Administrador IT. Editarlos recalcula saldos de forma retroactiva.
# Leer los que rigen (GET /holidays) sigue abierto a todos los roles: lo usan el calendario y el calculo de dias.
HOLIDAY_ADMIN_ROLES = (ADMIN_IT,)
# Roles que solo Administrador IT puede asignar (o quitar).
PRIVILEGED_ROLES = (ADMIN_IT, HR_MANAGER)

# TODO (pendiente): el Coordinador deberia validar y ver solo las ausencias de su area.
# Hoy no hay vinculo usuario -> area, asi que ve y valida todas las areas.
