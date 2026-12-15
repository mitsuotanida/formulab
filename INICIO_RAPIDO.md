# FormuLab — Guía de Inicio Rápido

## Prerrequisitos
- Python 3.12+
- Node.js 20+
- PostgreSQL (local o Railway)
- API key de Anthropic

---

## 1. BACKEND — Configuración local

```bash
cd formulab-backend

# Instalar dependencias
pip install -r requirements.txt

# Crear archivo .env (copiar y completar)
copy .env.example .env
```

Editar `.env`:
```
DATABASE_URL=postgresql://postgres:password@localhost:5432/formulab
ANTHROPIC_API_KEY=sk-ant-...        ← tu clave API de Anthropic
SECRET_KEY=<64 chars hex random>
REFRESH_SECRET_KEY=<64 chars hex random>
CORS_ORIGINS=http://localhost:3000
```

Generar claves secretas:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

```bash
# Crear base de datos
createdb formulab          # o desde pgAdmin

# Ejecutar migraciones
alembic upgrade head

# Cargar datos iniciales (15 ejercicios históricos + 30 del camino escalado + badges + cuenta profesor)
python seeds/run_seeds.py

# Iniciar servidor
uvicorn app.main:app --reload
```

Backend disponible en: http://localhost:8000
Documentación API: http://localhost:8000/api/docs

---

## 2. FRONTEND — Configuración local

```bash
cd formulab-frontend

# Instalar dependencias
npm install

# Crear archivo de entorno
copy .env.local.example .env.local
```

`.env.local` ya tiene:
```
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

```bash
# Iniciar servidor de desarrollo
npm run dev
```

Frontend disponible en: http://localhost:3000

---

## 3. Credenciales iniciales

| Campo    | Valor                    |
|----------|--------------------------|
| Email    | mtanidab@gmail.com       |
| Password | Formulab2026!            |
| Rol      | teacher (profesor)       |

> **Importante:** Cambia la contraseña al primer ingreso desde tu perfil.
>
> El seed vuelve a fijar la clave del profesor (variable `TEACHER_PASSWORD`) en cada despliegue, así que siempre podrás entrar al panel.

### Actualizar una base de datos existente
```bash
cd formulab-backend
alembic upgrade head          # aplica 0005: guía, cuota diaria, escalado y variables de investigación
python seeds/run_seeds.py     # agrega/actualiza los 30 ejercicios (idempotente)
```

---

## 4. Despliegue: Vercel (frontend y API) + Supabase (base de datos)

Sin Render ni Railway. Son **dos proyectos de Vercel** del mismo repositorio.

**A. Base de datos (Supabase)**
1. Project Settings → Database → Connection string → **Session pooler** (puerto 5432). Esa es tu `DATABASE_URL`.
2. Aplica el esquema y los ejercicios una vez desde tu equipo (o con el workflow `Migrar base de datos` de GitHub Actions):
   ```bash
   cd formulab-backend
   set DATABASE_URL=<session pooler>        # PowerShell: $env:DATABASE_URL="..."
   set TEACHER_PASSWORD=<clave del profesor>
   alembic upgrade head
   python seeds/run_seeds.py
   ```
   Para que el workflow funcione, crea los secretos `DATABASE_URL` y `TEACHER_PASSWORD` en GitHub (Settings → Secrets → Actions).

**B. API (proyecto Vercel nuevo, p. ej. `formulabs-api`)**
- Root Directory: `formulab-backend` · Framework: Other. Vercel detecta `api/index.py` y `vercel.json`.
- Variables de entorno: `DATABASE_URL` (para la API usa el **Transaction pooler**, puerto 6543), `SECRET_KEY`, `REFRESH_SECRET_KEY` (64 hex cada una), `ANTHROPIC_API_KEY`, `TEACHER_PASSWORD`, `CORS_ORIGINS` (`["https://formulabs.vercel.app"]`), `FRONTEND_URL` (`https://formulabs.vercel.app`), `ENVIRONMENT=production`, y opcional `RESEND_API_KEY`.
- Settings → Deployment Protection → desactiva **Vercel Authentication** para producción (si no, el navegador recibe 401).
- La evaluación con IA se hace dentro de la petición (≈10–15 s con Sonnet 5.5; límite configurado: 60 s).

**C. Frontend (proyecto Vercel `formulabs`)**
- Root Directory: `formulab-frontend`.
- Variable `NEXT_PUBLIC_API_URL` = `https://<tu-api>.vercel.app/api/v1` y redespliega (se incorpora al compilar).
- Desactiva también **Vercel Authentication** en producción.

Verificación: abre `https://<tu-api>.vercel.app/health` (debe responder `{"status":"ok"}`) y luego entra al frontend.

## 4b. Seguridad por estudiante (RLS) y rol de la base de datos

La migración **0006** activa Row Level Security real: la API ya **no** se conecta como dueño de la base (`postgres`), sino con un rol sin privilegios especiales, `formulab_app`. Cada transacción declara quién es (estudiante, docente o sistema) y la base solo entrega las filas que le corresponden: cada estudiante ve únicamente sus envíos, su progreso y su perfil; el docente ve todo; el ranking solo muestra apodos, XP, nivel y racha.

Pasos en Supabase (una sola vez, después de correr `alembic upgrade head` con la cadena del dueño):
1. En **SQL Editor** ejecuta, con una contraseña larga y aleatoria que tú elijas:
   ```sql
   alter role formulab_app with password '<CONTRASEÑA-LARGA>';
   ```
2. Arma la cadena de la API con ese rol. Con el pooler de transacciones el usuario lleva el id del proyecto:
   `postgresql://formulab_app.<project-ref>:<CONTRASEÑA-LARGA>@<host-del-pooler>:6543/postgres`
3. Esa cadena es la `DATABASE_URL` del proyecto Vercel de la **API**. Las migraciones y el seed siguen usando la cadena del dueño (`postgres`, Session pooler 5432), tanto en tu equipo como en el workflow de GitHub.
4. Las pruebas pueden correr con el rol de RLS: `TEST_DATABASE_URL` (dueño) + `TEST_APP_DATABASE_URL` (rol `formulab_app`).

Límites honestos: las políticas confían en lo que la API declara en cada transacción (no hay Supabase Auth), de modo que protegen contra errores de filtros en el código, contra consultas directas por la API pública de Supabase (bloqueadas) y contra escalamientos (el rol no puede cambiar `role` ni `email`). No protegen si alguien controla el código del backend. La tabla de ejercicios es legible para todos los roles (incluye la pauta); los esquemas de la API la ocultan.

## 4c. Nómina de estudiantes y claves (sin correo)

- **Importar:** menú *Importar nómina* (profesor) → CSV con `correo` y `rut` (opcional `nombre`, `apellidos`). Primero "Revisar sin crear" y luego "Crear cuentas".
- **Clave provisoria:** el RUT completo sin puntos ni guion (p. ej. `123456785`). El RUT se valida (dígito verificador) y **no se guarda**. En el primer ingreso se exige cambiar la clave.
- **Olvidos:** *Estudiantes → Restablecer clave* genera una provisoria nueva (se muestra una sola vez) y exige cambiarla.
- Las cuentas importadas quedan verificadas; no dependen de correos.

## 5. Estructura del proyecto

```
05_FORMULAB/
├── formulab-backend/       ← FastAPI + PostgreSQL + Claude AI
│   ├── app/               ← Código principal
│   ├── alembic/           ← Migraciones DB
│   └── seeds/             ← Datos iniciales (15 ejercicios + badges)
├── formulab-frontend/      ← Next.js 14 + Tailwind (dark mode)
│   └── app/               ← Páginas de la aplicación
└── INICIO_RAPIDO.md        ← Este archivo
```

---

## 6. Funcionalidades principales

| Función | Descripción |
|---------|-------------|
| **Login/Registro** | Cuentas de estudiante y profesor |
| **Guía de formulación** | Primera pantalla del estudiante: índices, sumatorias, variables, función objetivo, restricciones y clasificación (`/guia`) |
| **Ejercicios escalados** | 30 ejercicios en 3 niveles (Básico → Intermedio → Avanzado) + 15 históricos; cada nivel se desbloquea aprobando (≥ 70) 5 básicos / 6 intermedios |
| **Cómo jugar** | Explica la rúbrica de 100 puntos, el XP y la receta para el máximo puntaje (`/como-jugar`) |
| **Límite diario** | Máximo 5 envíos a la IA por estudiante y día (hora de Chile). Un error técnico de la IA no descuenta |
| **Formulación** | Editor de texto con notación matemática |
| **Evaluación IA** | Retroalimentación formativa (prompt v2.0, ver `PROMPT_RETROALIMENTACION_IA.md`): variables 25, FO 25, restricciones 40, clasificación 10; fortalezas, errores con código, correcciones prioritarias y siguiente paso |
| **Gamificación** | XP, 6 niveles (Intern→Principal), 11 badges, streaks |
| **Leaderboard** | Ranking semanal y total |
| **Panel admin** | Desempeño por estudiante, línea de tiempo, heatmap de RAs, generar ejercicios con IA |
| **Investigación** | `/admin/research`: curva de aprendizaje, errores frecuentes, dificultad real por ejercicio, uso por hora; datasets CSV anonimizados (solo con consentimiento) |
| **Export** | CSV de estudiantes, RAs y datasets de investigación (un registro por envío y por estudiante) |


---

## 7. Pruebas

Las pruebas usan una base de datos APARTE (nunca la de desarrollo) y una IA simulada:

```bash
cd formulab-backend
createdb formulab_test
set DATABASE_URL=postgresql://postgres:CLAVE@localhost:5432/formulab_test   # (PowerShell: $env:DATABASE_URL="...")
alembic upgrade head
set TEST_DATABASE_URL=%DATABASE_URL%
python -m pytest tests -q
```

Para probar la interfaz completa sin gastar créditos de IA: `python tests/dev_server_fake_ai.py` (puerto 8000).

## 8. Reglas del juego (configurables en `.env`)

| Regla | Valor por defecto | Variable |
|-------|-------------------|----------|
| Envíos a la IA por día | 5 | `DAILY_SUBMISSION_LIMIT` |
| Zona horaria del "día" | America/Santiago | `APP_TIMEZONE` |
| Aprobados para abrir Intermedio / Avanzado | 5 básicos / 6 intermedios | `UNLOCK_MEDIUM_REQUIRED` / `UNLOCK_HARD_REQUIRED` |
| Puntaje de aprobación | 70 | `PASS_SCORE` |
| XP | Solo se premia mejorar el mejor puntaje del ejercicio (anti-farming) | — |
