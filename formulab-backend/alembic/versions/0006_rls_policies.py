"""Row Level Security real: rol de aplicación, políticas por estudiante y vistas públicas mínimas

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-15

La API deja de conectarse como dueño de las tablas y usa el rol `formulab_app` (sin BYPASSRLS).
Cada transacción declara quién es mediante dos valores (set_config, locales a la transacción):
    app.uid  = id del usuario autenticado
    app.role = 'student' | 'teacher' | 'auth' (login/registro) | 'system' (tareas internas)
Las políticas de abajo usan esos valores: un estudiante solo ve sus propias filas; el docente ve todo.

Idempotente: se puede ejecutar de nuevo sin romper nada.
"""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

TABLES = ["users", "refresh_tokens", "exercises", "submissions", "badges", "user_badges", "ra_tracking"]

STAFF = "app_role() IN ('teacher', 'system')"

# (tabla, comando, USING, WITH CHECK)
POLICIES = [
    # --- users: cada uno su fila; 'auth' para login/registro; el docente ve y crea cuentas
    ("users", "SELECT", "id = app_uid() OR app_role() IN ('teacher', 'auth', 'system')", None),
    ("users", "INSERT", None, "app_role() IN ('auth', 'teacher')"),
    ("users", "UPDATE", "id = app_uid() OR app_role() IN ('teacher', 'auth', 'system')",
     "id = app_uid() OR app_role() IN ('teacher', 'auth', 'system')"),
    # --- tokens de sesión
    ("refresh_tokens", "SELECT", "user_id = app_uid() OR app_role() IN ('auth', 'teacher')", None),
    ("refresh_tokens", "INSERT", None, "user_id = app_uid() OR app_role() = 'auth'"),
    ("refresh_tokens", "UPDATE", "user_id = app_uid() OR app_role() IN ('auth', 'teacher')",
     "user_id = app_uid() OR app_role() IN ('auth', 'teacher')"),
    # --- ejercicios e insignias: lectura general; escritura solo docente/sistema
    ("exercises", "SELECT", "true", None),
    ("exercises", "INSERT", None, STAFF),
    ("exercises", "UPDATE", STAFF, STAFF),
    ("badges", "SELECT", "true", None),
    ("badges", "INSERT", None, STAFF),
    ("badges", "UPDATE", STAFF, STAFF),
    # --- datos del estudiante: solo los suyos (el docente ve todos)
    ("submissions", "SELECT", f"user_id = app_uid() OR {STAFF}", None),
    ("submissions", "INSERT", None, f"user_id = app_uid() OR {STAFF}"),
    ("submissions", "UPDATE", STAFF, STAFF),
    ("user_badges", "SELECT", f"user_id = app_uid() OR {STAFF}", None),
    ("user_badges", "INSERT", None, STAFF),
    ("ra_tracking", "SELECT", f"user_id = app_uid() OR {STAFF}", None),
    ("ra_tracking", "INSERT", None, STAFF),
    ("ra_tracking", "UPDATE", STAFF, STAFF),
]

# Columnas de users que la API puede modificar: NO incluye id, email ni role (un bug no puede volver profesor a nadie).
USER_UPDATABLE = [
    "name", "nickname", "password_hash", "xp", "level", "streak", "last_active_date", "guide_completed_at",
    "research_consent", "must_change_password", "is_verified", "verification_token", "verification_token_expires",
    "reset_token", "reset_token_expires", "updated_at",
]


def _cols(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    if "must_change_password" not in _cols("users"):
        op.add_column("users", sa.Column("must_change_password", sa.Boolean, nullable=False, server_default="false"))

    # Rol de la aplicación (sin contraseña: se define aparte con ALTER ROLE ... PASSWORD; ver INICIO_RAPIDO.md)
    op.execute("""
        DO $$ BEGIN
          IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'formulab_app') THEN
            CREATE ROLE formulab_app LOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
          END IF;
        END $$;
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.app_uid() RETURNS uuid LANGUAGE sql STABLE SET search_path = public, pg_temp AS
        $$ SELECT nullif(current_setting('app.uid', true), '')::uuid $$;
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.app_role() RETURNS text LANGUAGE sql STABLE SET search_path = public, pg_temp AS
        $$ SELECT coalesce(current_setting('app.role', true), '') $$;
    """)

    for t in TABLES:
        op.execute(f"ALTER TABLE public.{t} ENABLE ROW LEVEL SECURITY")
    for table, cmd, using, check in POLICIES:
        name = f"p_{table}_{cmd.lower()}"
        op.execute(f"DROP POLICY IF EXISTS {name} ON public.{table}")
        clauses = (f" USING ({using})" if using else "") + (f" WITH CHECK ({check})" if check else "")
        op.execute(f"CREATE POLICY {name} ON public.{table} FOR {cmd} TO formulab_app{clauses}")

    # Vistas con datos mínimos para el ranking (corren con los privilegios del dueño, por eso saltan RLS:
    # solo exponen apodo/alias, XP, nivel y racha; nunca nombre real, correo ni envíos de otros).
    op.execute("""
        CREATE OR REPLACE VIEW public.leaderboard_view AS
        SELECT u.id AS user_id,
               coalesce(nullif(u.nickname, ''), 'Estudiante ' || substr(md5(u.id::text), 1, 4)) AS display_name,
               u.xp, u.level, u.streak,
               (SELECT count(*) FROM public.submissions s WHERE s.user_id = u.id AND s.score >= 70) AS completed_all,
               (SELECT count(*) FROM public.submissions s WHERE s.user_id = u.id AND s.score >= 70
                   AND s.created_at >= now() - interval '7 days') AS completed_week,
               (SELECT count(*) FROM public.submissions s WHERE s.user_id = u.id
                   AND s.created_at >= now() - interval '7 days') AS subs_week
        FROM public.users u WHERE u.role = 'student'
    """)
    op.execute("CREATE OR REPLACE VIEW public.class_xp_view AS SELECT xp FROM public.users WHERE role = 'student'")

    # Privilegios del rol de la app: solo lo necesario (sin DELETE, sin TRUNCATE, sin DDL)
    op.execute("GRANT USAGE ON SCHEMA public TO formulab_app")
    for t in TABLES:
        op.execute(f"GRANT SELECT, INSERT, UPDATE ON public.{t} TO formulab_app")
    op.execute("REVOKE UPDATE ON public.users FROM formulab_app")
    op.execute("GRANT UPDATE (" + ", ".join(USER_UPDATABLE) + ") ON public.users TO formulab_app")
    op.execute("GRANT SELECT ON public.leaderboard_view, public.class_xp_view TO formulab_app")
    op.execute("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO formulab_app")

    # En Supabase, las tablas y vistas nuevas quedan abiertas a la API pública (anon/authenticated): se cierran.
    op.execute("""
        DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
            EXECUTE 'REVOKE ALL ON public.leaderboard_view, public.class_xp_view FROM anon';
          END IF;
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
            EXECUTE 'REVOKE ALL ON public.leaderboard_view, public.class_xp_view FROM authenticated';
          END IF;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS public.leaderboard_view")
    op.execute("DROP VIEW IF EXISTS public.class_xp_view")
    for table, cmd, _u, _c in POLICIES:
        op.execute(f"DROP POLICY IF EXISTS p_{table}_{cmd.lower()} ON public.{table}")
    # RLS queda activado (como estaba antes de esta migración) y el rol se conserva.
    if "must_change_password" in _cols("users"):
        op.drop_column("users", "must_change_password")
