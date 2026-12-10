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
> Si tu base de datos YA tenía a este profesor con la contraseña anterior (`FormuLab2026!`), el seed no la pisa
> (para no sobrescribir una clave que hayas cambiado). Para fijar `Formulab2026!` ejecuta una vez:
> `RESET_TEACHER_PASSWORD=true python seeds/run_seeds.py` (en PowerShell: `$env:RESET_TEACHER_PASSWORD="true"; python seeds/run_seeds.py`).

### Actualizar una base de datos existente
```bash
cd formulab-backend
alembic upgrade head          # aplica 0002: guía, cuota diaria, escalado y variables de investigación
python seeds/run_seeds.py     # agrega/actualiza los 30 ejercicios (idempotente)
```

---

## 4. Despliegue en Railway

1. Crear cuenta en [railway.app](https://railway.app)
2. Crear nuevo proyecto → "New Project"
3. Agregar **PostgreSQL** como plugin
4. Crear servicio `formulab-backend`:
   - Conectar repositorio o subir directorio `formulab-backend/`
   - Variables de entorno a configurar:
     ```
     DATABASE_URL        ← auto-inyectado desde plugin PostgreSQL
     ANTHROPIC_API_KEY   ← tu clave
     SECRET_KEY          ← 64 chars hex
     REFRESH_SECRET_KEY  ← 64 chars hex
     CORS_ORIGINS        ← https://tu-frontend.up.railway.app
     ```
5. Crear servicio `formulab-frontend`:
   - Conectar directorio `formulab-frontend/`
   - Variables de entorno:
     ```
     NEXT_PUBLIC_API_URL ← https://tu-backend.up.railway.app/api/v1
     ```
6. El `railway.toml` del backend ejecuta automáticamente las migraciones y el seed.

Costo estimado: ~$10-15 USD/mes (plan Hobby).

---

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
