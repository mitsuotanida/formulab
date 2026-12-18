from contextlib import contextmanager
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.pool import NullPool
from app.config import settings


def _normalize_db_url(url: str) -> str:
    """Force the synchronous psycopg2 driver regardless of how the URL is written.

    Managed Postgres providers (Neon, Heroku, etc.) hand out connection strings in
    several schemes. This app uses sync SQLAlchemy + psycopg2, so rewrite any async
    or legacy scheme to the plain `postgresql://` form that defaults to psycopg2.
    """
    url = url.lstrip("\ufeff").strip()  # un .env guardado como UTF-8 con BOM deja un \ufeff invisible al inicio
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql+asyncpg://"):
        url = "postgresql://" + url[len("postgresql+asyncpg://"):]
    return url


# En serverless cada invocación abre y cierra su conexión (NullPool): el pooler de Supabase administra las conexiones.
_pool_args = {"poolclass": NullPool} if settings.serverless else {}
engine = create_engine(_normalize_db_url(settings.database_url), pool_pre_ping=True, **_pool_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Conexión del dueño de las tablas (migraciones, seeds, pruebas). Si no se define, es la misma que usa la API.
if settings.owner_database_url:
    owner_engine = create_engine(_normalize_db_url(settings.owner_database_url), pool_pre_ping=True, **_pool_args)
else:
    owner_engine = engine
SessionOwner = sessionmaker(autocommit=False, autoflush=False, bind=owner_engine)


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Contexto para Row Level Security (RLS)
#
# La API se conecta con un rol SIN privilegios especiales (formulab_app). Las políticas RLS de la base
# deciden qué filas ve cada uno según dos valores que la API fija al inicio de CADA transacción:
#   app.uid  = id del usuario autenticado
#   app.role = 'student' | 'teacher' (usuario autenticado), 'auth' (login/registro), 'system' (tareas internas)
# ---------------------------------------------------------------------------
@event.listens_for(SessionLocal, "after_begin")
@event.listens_for(SessionOwner, "after_begin")
def _apply_rls_context(session, transaction, connection):
    uid = session.info.get("rls_uid", "")
    role = session.info.get("rls_role", "")
    if uid or role:
        connection.exec_driver_sql("SELECT set_config('app.uid', %s, true), set_config('app.role', %s, true)", (uid, role))


def set_rls_context(db, uid=None, role: str = "") -> None:
    """Fija el contexto RLS de la sesión (vale también para las transacciones siguientes)."""
    db.info["rls_uid"] = str(uid) if uid else ""
    db.info["rls_role"] = role
    db.execute(text("SELECT set_config('app.uid', :u, true), set_config('app.role', :r, true)"),
               {"u": db.info["rls_uid"], "r": role})


@contextmanager
def system_context(db):
    """Eleva temporalmente la sesión al rol interno 'system' (evaluación, XP, insignias) y luego la restaura."""
    prev_uid, prev_role = db.info.get("rls_uid", ""), db.info.get("rls_role", "")
    set_rls_context(db, None, "system")
    try:
        yield
    finally:
        set_rls_context(db, prev_uid or None, prev_role)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_auth_db():
    """Sesión para endpoints sin usuario autenticado todavía (login, registro, recuperación de clave)."""
    db = SessionLocal()
    try:
        set_rls_context(db, None, "auth")
        yield db
    finally:
        db.close()
