from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    database_url: str
    owner_database_url: str = ""               # opcional: conexión del dueño (migraciones, seeds, pruebas); la API usa database_url con un rol sujeto a RLS
    anthropic_api_key: str
    secret_key: str
    refresh_secret_key: str
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 30
    cors_origins: List[str] = ["http://localhost:3000", "https://formulabs.vercel.app"]
    environment: str = "development"
    vercel: str = ""                           # Vercel define VERCEL=1 en sus funciones
    resend_api_key: str = ""
    frontend_url: str = "http://localhost:3000"
    from_email: str = "FormuLab <noreply@formulab.app>"

    # --- IA ---
    ai_model: str = "claude-sonnet-5-5"
    ai_effort: str = "low"                     # low | medium | high: profundidad de razonamiento (y costo) de la IA
    ai_max_tokens: int = 6000                  # incluye los tokens de razonamiento
    ai_timeout_seconds: int = 50               # debe quedar bajo el maxDuration de la función (60 s)

    # --- Reglas del juego ---
    daily_submission_limit: int = 5            # intervenciones (envíos a la IA) por estudiante y día
    app_timezone: str = "America/Santiago"     # define cuándo "cambia el día"
    unlock_medium_required: int = 5            # básicos aprobados para abrir Intermedio
    unlock_hard_required: int = 6              # intermedios aprobados para abrir Avanzado
    pass_score: int = 70                       # puntaje mínimo para considerar "aprobado"

    # --- Cuenta de profesor creada por el seed ---
    teacher_email: str = "mtanidab@gmail.com"
    teacher_name: str = "Mitsuo Tanida"
    teacher_password: str = "Formulab2026!"
    reset_teacher_password: bool = False       # true => el seed vuelve a fijar la clave del profesor

    class Config:
        env_file = ".env"
        extra = "ignore"


    @property
    def serverless(self) -> bool:
        return bool(self.vercel)


settings = Settings()
