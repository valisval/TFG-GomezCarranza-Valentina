# TFG-GomezCarranza-Valentina

## 📋 Descripción

Este proyecto es una aplicación web desarrollada como trabajo final de grado (TFG) el cual centraliza el registro de ausencias, automatiza su clasificación y proporciona herramientas de análisis histórico para la toma de decisiones del área de Recursos Humanos.

---

## 🚀 Características Principales

- **Registro centralizado de ausencias** desde múltiples canales
- **Dashboard de indicadores** con KPIs en tiempo real: índice de ausentismo, validaciones pendientes, ausencias por área
- **Sistema de validaciones** con flujo de aprobación/rechazo y comentarios del validador
- **Módulo de reportes** con filtros de área, período y tipo: indicadores, evolución mensual del índice, índice por área, distribución por tipo, día de inicio, tiempo de validación y vacaciones pendientes; exportable en CSV (el PDF queda para una etapa posterior)
- **Historial completo** con filtros por área, estado, tipo de ausencia y búsqueda por empleado o legajo
- **Análisis predictivo** basado en datos históricos para detección de patrones de ausentismo
- **Gestión de perfil de usuario** con control de sesiones y preferencias de notificación
- **Autenticación segura** con JWT y control de acceso por roles (HR Manager, Coordinador, Analista)

## 🛠️ Tecnologías Utilizadas

- **Frontend**: React
- **Backend**: Python, FastAPI
- **Base de Datos**: PostgreSQL
- **Autenticación**: Supabase Auth
- **Estilos**: Tailwind CSS
- **Despliegue**: Vercel

## 📖 Instalación Rápida

## ⚙️ Requisitos Previos

Antes de comenzar, asegurate de tener instalado:
- **Node.js** 18 o superior
- **npm** 9 o superior
- **Python** 3.11 o superior
- **PostgreSQL** 15 

---

## 📖 Instalación y Configuración

### 1. Clonar el repositorio

```bash
git clone https://github.com/TU_USUARIO/absenceflow.git
cd absenceflow
```

---

### 2. Configurar la base de datos (PostgreSQL)

```sql
-- Conectarse a PostgreSQL y ejecutar:
CREATE DATABASE absenceflow_db;
CREATE USER absenceflow_user WITH PASSWORD 'tu_password_segura';
GRANT ALL PRIVILEGES ON DATABASE absenceflow_db TO absenceflow_user;
```

---

### 3. Configurar y levantar el Backend (FastAPI)

```bash
# Ir al directorio del backend
cd backend

# Crear entorno virtual
python -m venv venv

# Activar entorno virtual
# En Linux/Mac:
source venv/bin/activate
# En Windows:
venv\Scripts\activate

# Instalar dependencias
pip install -r requirements.txt
```

Crear el archivo de variables de entorno:

```bash
cp .env.example .env
```

Editar el archivo `.env` con tus valores:

```env
# Base de datos
DATABASE_URL=postgresql://absenceflow_user:tu_password_segura@localhost:5432/absenceflow_db

# Seguridad JWT
SECRET_KEY=tu_clave_secreta_muy_larga_y_aleatoria
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Configuración general
ENVIRONMENT=development
DEBUG=True
ALLOWED_ORIGINS=http://localhost:5173

# Documentación adjunta (certificados)
ATTACHMENTS_DIR=storage/attachments   # relativa a backend/, o ruta absoluta
ATTACHMENT_MAX_MB=3
ATTACHMENTS_MAX_PER_ABSENCE=3
```

Ejecutar las migraciones:

```bash
alembic upgrade head
```

Iniciar el servidor de desarrollo:

```bash
uvicorn app.main:app --reload --port 8000
```

La API estará disponible en: `http://localhost:8000`  
Documentación interactiva (Swagger): `http://localhost:8000/docs`  
Documentación alternativa (ReDoc): `http://localhost:8000/redoc`

---

### 4. Configurar y levantar el Frontend (React)

```bash
# Desde la raíz del proyecto, ir al directorio del frontend
cd frontend

# Instalar dependencias
npm install
```

Crear el archivo de variables de entorno:

```bash
cp .env.example .env
```

Editar el archivo `.env`:

```env
VITE_API_URL=http://localhost:8000/api/v1
VITE_APP_NAME=AbsenceFlow
```

Iniciar el servidor de desarrollo:

```bash
npm run dev
```

La aplicación estará disponible en: `http://localhost:5173`

---

## 🔌 API — Endpoints Principales

| Módulo | Método | Endpoint | Descripción |
|--------|--------|----------|-------------|
| **Auth** | POST | `/api/v1/auth/login` | Inicio de sesión |
| **Auth** | POST | `/api/v1/auth/refresh` | Renovar token JWT |
| **Ausencias** | GET | `/api/v1/absences` | Listar ausencias con filtros |
| **Ausencias** | POST | `/api/v1/absences` | Registrar nueva ausencia |
| **Ausencias** | GET | `/api/v1/absences/{id}` | Obtener detalle de ausencia |
| **Ausencias** | PUT | `/api/v1/absences/{id}` | Actualizar ausencia |
| **Ausencias** | GET | `/api/v1/me/absences/{id}` | Detalle de una ausencia propia |
| **Adjuntos** | POST | `/api/v1/absences/{id}/attachments` | Subir un archivo (PDF/JPG/PNG, máx. 3 MB, hasta 3 por ausencia) |
| **Adjuntos** | GET | `/api/v1/absences/{id}/attachments/{attachment_id}` | Descargar (solo el empleado, HR Manager y Coordinador) |
| **Adjuntos** | DELETE | `/api/v1/absences/{id}/attachments/{attachment_id}` | Quitar un archivo (ausencia pendiente) |
| **Validaciones** | GET | `/api/v1/validations?status=pending\|approved\|rejected` | Listar validaciones por estado |
| **Validaciones** | PUT | `/api/v1/validations/{id}/approve` | Aprobar (comentario opcional; confirmación si falta el certificado) |
| **Validaciones** | PUT | `/api/v1/validations/{id}/reject` | Rechazar (comentario obligatorio) |
| **Reportes** | GET | `/api/v1/reports/summary?from&to&area_id&absence_type_id` | Indicadores del período: índice, días perdidos, ausencias computables y duración promedio |
| **Reportes** | GET | `/api/v1/reports/by-area?…` | Índice (%) por área, con total, días y tipo más frecuente |
| **Reportes** | GET | `/api/v1/reports/by-type?…` | Distribución por tipo de ausencia |
| **Reportes** | GET | `/api/v1/reports/by-weekday?…` | Ausencias por día de la semana de inicio (lunes a domingo) |
| **Reportes** | GET | `/api/v1/reports/evolution?to&months&area_id&absence_type_id` | Índice (%) mes a mes: 12 meses que terminan en `to` (como máximo, el mes en curso) |
| **Reportes** | GET | `/api/v1/reports/validation-time?…` | Días hábiles promedio entre el registro y la resolución, general y por validador |
| **Reportes** | GET | `/api/v1/reports/pending-vacations?area_id` | Vacaciones pendientes de gozar por área en el período vigente a hoy |
| **Reportes** | GET | `/api/v1/reports/export/csv?from&to&area_id&absence_type_id` | Exportar ausencias en CSV, con los filtros elegidos (estados en español) |
| **Usuarios** | GET | `/api/v1/users/me` | Perfil del usuario autenticado |
| **Usuarios** | PUT | `/api/v1/users/me` | Actualizar perfil |

---

## 👤 Roles y Permisos

Cada endpoint declara explícitamente qué roles pueden usarlo (lista blanca por nombre de rol); cualquier otro rol, incluido **Sin rol**, recibe 403. Las cuentas creadas por un Administrador IT quedan en *Activación pendiente* (no pueden iniciar sesión) hasta que la persona elige su contraseña desde el enlace que recibe por correo: nadie más conoce ni define su contraseña.

| Función | HR Manager | Coordinador | Analista | Empleado | Administrador IT |
|---------|:---------:|:-----------:|:--------:|:--------:|:----------------:|
| Inicio y Mis ausencias (propias, requiere empleado vinculado) | ✅ | ✅ | ✅ | ✅ | ✅ |
| Registrar / ver ausencias de cualquier empleado | ✅ | ✅ | ✅ | solo las suyas | ❌ |
| Validar ausencias (no las propias ni las que cargó) | ✅ | ✅ | ❌ | ❌ | ❌ |
| Dashboard y reportes | ✅ | ✅ | ✅ | ❌ | ❌ |
| Empleados: listar | ✅ | ✅ | ✅ | solo el suyo | ✅ |
| Empleados: crear y editar | ✅ | ❌ | ❌ | ❌ | ✅ (la fecha de ingreso solo se edita por HR Manager) |
| Ajustar saldos a mano | ✅ | ❌ | ❌ | ❌ | ❌ |
| Feriados: gestionar (leerlos, para el calendario y el cálculo de días, pueden todos) | ❌ | ❌ | ❌ | ❌ | ✅ |
| Áreas: gestionar (todos pueden listarlas) | ❌ | ❌ | ❌ | ❌ | ✅ |
| Usuarios: alta (invitación por correo), edición, reenvío de invitación, envío de cambio de contraseña y asignación de rol | ❌ | ❌ | ❌ | ❌ | ✅ |
| Resumen de usuarios | ❌ | ❌ | ❌ | ❌ | ✅ |
| Mi perfil (solo lectura) y pedir cambio de contraseña por correo | ✅ | ✅ | ✅ | ✅ | ✅ |

**Feriados:** solo Administrador IT los gestiona (pantalla, `POST/PUT/DELETE /holidays`, `/holidays/manage` y `/holidays/status`), y es el único que ve el aviso de "No hay feriados cargados". `GET /holidays` sigue abierto a todos los roles. Los feriados con fecha **anterior al mes en curso** no se pueden crear, editar ni borrar (400, "Los feriados de meses ya cerrados no se pueden modificar"): esos meses ya se liquidaron y cambiarían saldos de forma retroactiva. Los del mes en curso y los futuros sí; en la pantalla las filas de meses cerrados no tienen acciones.

Variables de entorno relacionadas con el calendario laboral (`backend/.env.example`): `COMPANY_PROVINCE`, `TIMEZONE` y `HOLIDAY_NEXT_YEAR_WARNING_MONTH`.

### 📅 Fechas de las ausencias

RRHH cierra cada mes para la liquidación de sueldos y un mes cerrado no puede modificarse, por eso **no se pueden registrar ausencias con fecha de inicio anterior a hoy** (hoy según `TIMEZONE`, por defecto Argentina), para ningún tipo:

- Aplica a `POST /absences`, `POST /me/absences` y `PUT /absences/{id}` (no se puede mover el inicio al pasado ni cambiar el tipo de una ausencia que ya empezó; sí se puede editar su motivo o su fecha de fin). Mensaje: "No se pueden registrar ausencias con fecha anterior a hoy".
- **Excepción:** HR Manager, desde Gestión (`POST /absences`), puede registrar fechas pasadas **solo dentro del mes en curso** y con una **nota de carga fuera de término** obligatoria (`late_registration_note`, hasta 500 caracteres, distinta del motivo de la ausencia). La nota no es sensible: la ven HR Manager, Coordinador, Analista y el empleado, y aparece en el historial del detalle ("Registrada fuera de término por …"). Desde "Mis ausencias" HR Manager tiene la regla estricta.
- `seed_demo` simula que cada ausencia se cargó en su momento (las de enfermedad, el mismo día de inicio).

### 📎 Documentación adjunta y tipos sensibles

- **Almacenamiento privado:** los archivos se guardan fuera de cualquier carpeta pública, en `ATTACHMENTS_DIR`, con nombre aleatorio y permisos restrictivos; solo se descargan por un endpoint que verifica permisos. **Incluí esa carpeta en los backups** junto con la base de datos (y en producción montala en un volumen persistente).
- **Validación de contenido:** además de la extensión y el tipo declarado, se verifica la firma real del archivo (PDF/JPG/PNG) y se abre con Pillow para descartar archivos disfrazados.
- **Quién descarga:** el empleado dueño de la ausencia, HR Manager y Coordinador. Analista y Administrador IT no.
- **Tipos sensibles:** `absence_types.is_sensitive` (se configura en `LEAVE_RULES` de `app/seed.py`; hoy enfermedad y ART). Para esos tipos el Analista no ve el motivo ni los nombres de archivo.
- **Certificado faltante:** si el tipo exige certificado, se puede adjuntar después; el validador ve el aviso y debe confirmar explícitamente para aprobar sin él.

### 📊 Índice de ausentismo

`días hábiles de ausencias aprobadas ÷ días hábiles disponibles de los empleados activos × 100`, por período. Solo suman los tipos con `absence_types.counts_for_absenteeism` (se configura en `LEAVE_RULES`; hoy quedan afuera vacaciones y día de cumpleaños por ser ausencias planificadas). El Dashboard muestra qué tipos se incluyen. El período en curso se mide hasta hoy; los días disponibles de cada empleado cuentan desde su fecha de ingreso. Después de migrar, ejecutá `python -m app.seed` para que los valores de `LEAVE_RULES` queden aplicados.

**Una sola fórmula en todas las pantallas.** Dashboard y Reportes salen del mismo cálculo (`services/absenteeism.py`), así que si un número aparece en las dos, coincide:

- **Ausencias computables** (antes "Total ausencias"): las ausencias que alimentan el índice, es decir, aprobadas, de tipos con `counts_for_absenteeism`, de empleados activos y con al menos un día hábil en el período. No incluye vacaciones ni las demás ausencias planificadas, ni las pendientes (esas están en "Validaciones pendientes"). **Días perdidos** = los días hábiles de esas ausencias; **duración promedio** = días perdidos ÷ ausencias computables.
- **Filtros:** área, período y tipo; el tipo solo admite los que cuentan para el índice (uno planificado devuelve 400). El CSV respeta los filtros y lista las ausencias de todos los estados, con su estado.
- **Evolución:** el índice (%), no la cantidad, de los 12 meses que terminan en el fin del período elegido. **Por área:** también el índice, porque las áreas tienen distinta cantidad de empleados.
- **Día de la semana:** cuenta las ausencias que *empiezan* dentro del período.
- **Tiempo de validación:** días hábiles (sin fines de semana ni feriados que excluyen días hábiles, la misma lógica del saldo) desde el día del registro, sin contarlo, hasta el de la resolución, contándolo. Mide las validaciones resueltas dentro del período, de **todos** los tipos (es una métrica de proceso), y se lista por validador en orden alfabético, no por rapidez.
- **Vacaciones pendientes de gozar:** saldo de vacaciones de los empleados activos en el período vigente a hoy; no depende del período ni del tipo elegidos, y un saldo excedido no resta a los demás.
- **Gráficos:** componentes compartidos (`frontend/src/components/charts/`, recharts) con los colores del sistema de diseño; cada uno tiene título con unidad y período, el valor escrito y una alternativa en tabla ("Ver como tabla"). No hay rankings de empleados.

### ✉️ Correo, activación de cuentas y cambio de contraseña

- **Alta de usuario:** el Administrador IT crea la cuenta y se envía un correo "Activá tu cuenta" con un enlace de un solo uso (vence a las 72 h, `ACTIVATION_TOKEN_HOURS`). Mientras no se active la cuenta aparece como *Activación pendiente* y se puede *Reenviar invitación* (cada reenvío invalida el enlace anterior).
- **Cambio de contraseña:** desde *Mi perfil → Contraseña*, desde "¿Olvidaste tu contraseña?" o desde *Usuarios → Enviar cambio de contraseña* (IT) se envía un enlace de un solo uso que vence a los 30 min (`PASSWORD_RESET_TOKEN_MINUTES`). Al usarlo se cierran las demás sesiones.
- **Seguridad de los enlaces:** el token es aleatorio y en la base solo se guarda su hash (SHA-256). El enlace lleva el token en el fragmento (`#token=...`), que no viaja al servidor ni queda en logs. "¿Olvidaste tu contraseña?" responde siempre lo mismo exista o no el email. Límite: 3 enlaces por usuario y por tipo cada 60 min (`TOKEN_REQUESTS_MAX`, `TOKEN_REQUESTS_WINDOW_MINUTES`).
- **Configuración** (`backend/.env`, sin credenciales en el código): `MAIL_BACKEND` (`smtp` | `console`), `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS` y `FRONTEND_URL`.

**Desarrollo con Mailpit** (atrapa los correos localmente, sin enviarlos): levantalo con Docker (`docker run -p 1025:1025 -p 8025:8025 axllent/mailpit`) o con su binario (ver el repositorio axllent/mailpit en GitHub), configurá `SMTP_HOST=localhost`, `SMTP_PORT=1025`, `SMTP_STARTTLS=false` (sin usuario ni contraseña) y abrí http://localhost:8025 para ver los correos. Sin Mailpit, `MAIL_BACKEND=console` imprime el correo (con el enlace) en el log del backend.

---

## 🧪 Datos de demostración

`python -m app.seed_demo` (desde `backend/`, con el venv activo) carga una empresa ficticia de logística y transporte: 12 empleados con cuenta de usuario (8 de Transporte, 2 de Administración —con 1 Coordinador—, 1 Analista de Recursos Humanos y 1 de Sistemas) y unas 52 ausencias de los últimos 12 meses (más ausencias en Transporte, más enfermedad en invierno, vacaciones en verano y 7 pendientes recientes para probar *Validaciones*), más 20 solicitudes **a futuro** ya cargadas.

- **Solo desarrollo:** se rechaza si `ENVIRONMENT` no es `development`, `dev` o `local`. Antes de escribir muestra la base de destino y pide confirmación (`--yes` la omite).
- **Contraseña:** todas las cuentas de demo (`nombre.apellido@demo.example.com`) quedan activadas con la contraseña de `DEMO_PASSWORD` en `backend/.env`; si falta, el script se detiene. Nunca está en el código.
- **Requisitos:** haber corrido antes `python -m app.seed` (roles, tipos de ausencia, feriados 2025, 2026 y 2027 parcial). El script verifica que haya feriados cargados para todos los años que abarcan las ausencias y, si falta alguno, se detiene.
- **Qué se usa:** las ausencias pasan por las mismas validaciones del sistema (saldo, tope por evento, superposición, días hábiles). Los autores y el validador (el Coordinador de Administración, que no puede validar sus propias ausencias) son solo cuentas de demo.
- **Ausencias a futuro:** de hoy al próximo fin de febrero (con un piso de 30 días: si faltan menos, la ventana llega al febrero siguiente y hacen falta sus feriados). Son 20: 13 vacaciones (de 5 a 15 días corridos, concentradas en la segunda quincena de diciembre, enero y febrero), 3 de estudios, 2 días de cumpleaños, 1 mudanza y 1 matrimonio; nunca enfermedad ni ART. Las que empiezan en los próximos 14 días son en su mayoría aprobadas y las más lejanas, en su mayoría pendientes; hay una vacación rechazada por superposición con otras dos personas del área. Siempre hay al menos 2 vacaciones aprobadas en curso durante la semana de la corrida (áreas distintas), para que se vean en el calendario.
  - **Carga simulada:** cada una se registró entre 1 y 30 días antes de hoy (nunca después de hoy ni de su inicio); las aprobadas y la rechazada se validaron después de cargarse y antes de las 00:00 de hoy (hora de `TIMEZONE`). El validador nunca es el empleado ni quien la cargó, y la Coordinadora no valida las suyas.
  - **Mismas reglas que la API** (saldo del período, tope por evento, superposición, días hábiles con feriados, fecha no pasada) y, solo en la demo, un **tope de vacaciones simultáneas por área** (2 en Transporte, 1 en Administración; Recursos Humanos y Sistemas tienen una persona). Lo que no cumple se descarta y se informa el motivo en el resumen; si quedan menos de 15, el script se detiene.
  - El resumen final separa **pasadas** (inicio anterior a hoy) y **futuras**, por estado y por mes de inicio.
- **Repetir:** si ya hay datos de demo, el script se detiene; `--reset` borra **solo** las filas de demo (emails `@demo.example.com` y legajos `DEMO-*`, con sus ausencias pasadas y futuras) y las vuelve a crear. Los datos son reproducibles (semilla fija) y las fechas se calculan respecto del día de la corrida.

---

## 🎨 Sistema de diseño

Fuente de verdad: `design-reference/Sistema de diseño.dc.html` (tokens, tipografías y componentes) y `AbsenceFlow v2.dc.html` (aplicación).

- **Tokens:** variables CSS en `frontend/src/index.css` (canales RGB, para usar opacidad) mapeadas en `tailwind.config.js` (`prussian`, `ice`, `cyan`, `ivory`, `linen`, `ink`, `line`, `pending`, `approved`, `rejected`, `error`, escala tipográfica, radios y sombras). Los tokens viejos `brand` y `primary` siguen para las pantallas que todavía no migraron.
- **Tipografías** autoalojadas con `@fontsource` (Bricolage Grotesque para títulos y cifras, Atkinson Hyperlegible para el cuerpo, JetBrains Mono para códigos). Íconos: `lucide-react`.
- **Componentes base:** `frontend/src/components/ui/` (`Card`, `StatusPill`, `Alert`, `Avatar`, `GlassPanel`, `HeroImage`, `Tooltip`, `StatCard`) y las clases `.btn-primary`, `.btn-secondary` y `.btn-danger`.
- **Imágenes opcionales** (login e Inicio): dejá `login-hero.*` y `home-greeting.*` en `frontend/src/assets/` (ver el README de esa carpeta). Sin imagen se usa un fondo armado con la paleta.
- **Contraste:** el texto cumple AA (4,5:1). Los puntos e íconos de estado cumplen 3:1 contra blanco y contra su propia pastilla: el naranja de "pendiente" pasó de `#E08A2E` (2,68:1) a `#C8751E` (3,49:1 sobre blanco, 3,07:1 sobre Linen) y el verde de "aprobada" de `#2F9E6A` (2,97:1 sobre su pastilla) a `#2E9A67` (3,11:1).
- **Estado de la migración visual:** barra lateral, Inicio y login ya usan el sistema nuevo; el resto de las pantallas se migra en un segundo paso (hoy ya toman la tipografía, el fondo, los botones y los campos nuevos).

---

## 📌 Pendientes

Funcionalidades fuera del alcance actual, anotadas para etapas futuras:

- **Aniversarios y cumpleaños en el calendario de Inicio:** requiere guardar la fecha de nacimiento y contar con el consentimiento de cada persona para mostrarla.
- **Directorio de la organización:** requiere un endpoint aparte que exponga solo nombre y área (sin datos sensibles).
- **Coordinador limitado a su área:** hoy el Coordinador ve y valida las ausencias de todas las áreas; falta el vínculo usuario → área.
- **Provincia por empleado:** hoy la provincia de la empresa se define para todos con `COMPANY_PROVINCE` (`.env`) y determina qué feriados no nacionales cuentan como no hábiles.
- **Carga de feriados de cada año:** `seed.py` incluye 2025, 2026 y 2027 parcial (fuente: ArgentinaDatos, a verificar contra el Boletín Oficial). Para 2028 cargar los feriados desde la pantalla *Gestión → Feriados* o ampliando `HOLIDAYS` en el seed. Editar un feriado recalcula los saldos de forma retroactiva.
- **Feriados 2027 pendientes de decreto:** el seed no incluye los trasladables ni los días puente porque a noviembre de 2026 no hay decreto publicado. Cargarlos desde *Gestión → Feriados* (solo Administrador IT) cuando salga. Las fechas provisorias (regla de la Ley 27.399, solo de referencia, a confirmar contra el decreto) son:

  | Feriado | Fecha original | Fecha provisoria |
  |---|---|---|
  | Paso a la Inmortalidad del General Güemes | jueves 17/06 | lunes 21/06 |
  | Paso a la Inmortalidad del General San Martín | martes 17/08 | lunes 16/08 |
  | Día del Respeto a la Diversidad Cultural | martes 12/10 | lunes 11/10 |
  | Día de la Soberanía Nacional | sábado 20/11 | sábado 20/11 (no se traslada) |
  | Hasta 3 días no laborables con fines turísticos | — | sin fecha (lunes o viernes, los fija el decreto) |
- **Edición de ausencias propias desde "Mis ausencias"** (hoy solo se pueden registrar y consultar).
- **Tipos sensibles también para Coordinadores:** hoy solo se oculta el motivo al Analista; evaluar restringir el motivo de los tipos sensibles (`is_sensitive`) también a los Coordinadores.
- **Límite de solicitudes por IP** en los endpoints públicos de contraseña (hoy el límite es por usuario).
- **Revisar si el rol "Sin rol" y la pantalla de cuenta pendiente siguen haciendo falta:** el autorregistro se eliminó (las cuentas las crea Administrador IT con un rol), así que ya no se crean cuentas nuevas en ese estado. Hoy se conservan para las cuentas que ya existían así.
- **Cierre de períodos con saldos congelados:** hoy los días usados se calculan al consultar, por lo que un cambio retroactivo (por ejemplo, quitar un feriado) puede dejar un saldo negativo, que se muestra en rojo. Falta un cierre de período que congele los saldos y los días usados de los períodos terminados.
- **Cierre de período explícito:** hoy "el mes en curso" es la única frontera de la excepción de HR Manager, así que el día 3 ya no se puede cargar un 28 del mes anterior aunque la liquidación siga abierta. Falta que RRHH marque cada mes como cerrado para liquidación y que esa marca (no el calendario) decida qué fechas se pueden cargar.
- **Módulo de Documentación:** una pantalla con las ausencias que esperan certificado (hoy solo se avisa en el detalle y en la validación con `certificate_missing`).
- **Ajuste manual de saldos desde la interfaz:** existe `PUT /employees/{id}/balance` (HR Manager), pero todavía no hay pantalla para usarlo.

---

## 🧪 Ejecutar Tests

```bash
# Backend
cd backend
pytest tests/ -v

# Con reporte de cobertura
pytest tests/ --cov=app --cov-report=html
```

---

## 🚀 Despliegue en Producción

### Backend en Railway

1. Crear cuenta en [railway.app](https://railway.app)
2. Nuevo proyecto → "Deploy from GitHub repo"
3. Seleccionar el repositorio y la carpeta `/backend`
4. Agregar las variables de entorno de producción
5. Railway detecta automáticamente FastAPI y despliega con Uvicorn

### Base de datos en Railway

1. En el mismo proyecto de Railway → "Add Service" → "PostgreSQL"
2. Railway provee automáticamente la variable `DATABASE_URL`
3. Ejecutar migraciones: `alembic upgrade head`

### Frontend en Vercel

```bash
# Instalar Vercel CLI
npm install -g vercel

# Desde el directorio frontend
vercel --prod
```

---

## 📊 Modelo de datos — Tablas principales

```
employees          → Datos del personal
absences           → Registro de ausencias
absence_types      → Tipos de ausencia (enfermedad, vacaciones, ART, etc.)
validations        → Estado y historial de validación
users              → Usuarios del sistema (RRHH)
roles              → Roles y permisos
```

---

## 🔍 Ejemplos de uso de la API

### Autenticarse

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "sarah@absenceflow.com", "password": "password123"}'
```

### Registrar una ausencia

```bash
curl -X POST http://localhost:8000/api/v1/absences \
  -H "Authorization: Bearer TU_TOKEN_JWT" \
  -H "Content-Type: application/json" \
  -d '{
    "employee_id": 42,
    "absence_type_id": 2,
    "start_date": "2025-10-12",
    "end_date": "2025-10-15",
    "reason": "Cuadro febril con reposo médico indicado"
  }'
```

### Obtener reporte por área

```bash
curl "http://localhost:8000/api/v1/reports/by-area?from=2025-10-01&to=2025-10-31" \
  -H "Authorization: Bearer TU_TOKEN_JWT"
```

---

## 🛡️ Seguridad

- Autenticación mediante **JWT (JSON Web Tokens)** con expiración configurable
- Contraseñas almacenadas con **bcrypt** (factor de costo 12)
- Validación estricta de datos de entrada con **Pydantic v2**
- Control de acceso basado en roles **(RBAC)**
- Comunicación cifrada mediante **HTTPS / SSL** en producción
- Variables sensibles gestionadas exclusivamente mediante **variables de entorno**

---

## 📄 Licencia

Este proyecto fue desarrollado con fines académicos en el marco del Trabajo Final de la carrera de Ingeniería de Software.

---

## 👨‍💻 Contacto

**Valentina Gomez Carranza**  
📧 valentinag2203@gmail.com  
🔗 [github.com/valisval](https://github.com/valisval)

**Link del Proyecto:** [https://github.com/valisval/TFG-GomezCarranza-Valentina](https://github.com/valisval/TFG-GomezCarranza-Valentina)
