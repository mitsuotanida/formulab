"""guía, escalado de ejercicios, cuota diaria y variables de investigación

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-10

Idempotente: 0004 puede reconstruir el esquema desde los modelos (que ya incluyen estas
columnas), por eso cada alteración se protege con una verificación previa.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def _cols(table: str) -> set[str]:
    return {c["name"] for c in sa.inspect(op.get_bind()).get_columns(table)}


def _indexes(table: str) -> set[str]:
    return {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(table)}


def _add(table: str, column: sa.Column) -> None:
    if column.name not in _cols(table):
        op.add_column(table, column)


def upgrade() -> None:
    # usuarios
    _add("users", sa.Column("guide_completed_at", sa.DateTime(timezone=True), nullable=True))
    _add("users", sa.Column("research_consent", sa.Boolean, nullable=False, server_default="false"))

    # ejercicios (camino escalado + enunciado con tablas intercaladas)
    _add("exercises", sa.Column("order_index", sa.Integer, nullable=False, server_default="0"))
    _add("exercises", sa.Column("topic", sa.String(200), nullable=True))
    _add("exercises", sa.Column("blocks", postgresql.JSONB, nullable=True))
    _add("exercises", sa.Column("model_class", sa.String(30), nullable=True))

    # envíos (cuota diaria + variables de análisis)
    _add("submissions", sa.Column("attempt_number", sa.Integer, nullable=False, server_default="1"))
    _add("submissions", sa.Column("daily_index", sa.Integer, nullable=False, server_default="1"))
    _add("submissions", sa.Column("local_date", sa.Date, nullable=True))
    _add("submissions", sa.Column("error_codes", postgresql.JSONB, nullable=True))
    _add("submissions", sa.Column("ai_meta", postgresql.JSONB, nullable=True))
    _add("submissions", sa.Column("prompt_version", sa.String(20), nullable=True))
    if "idx_submissions_user_local_date" not in _indexes("submissions"):
        op.create_index("idx_submissions_user_local_date", "submissions", ["user_id", "local_date"])
    if "idx_exercises_order" not in _indexes("exercises"):
        op.create_index("idx_exercises_order", "exercises", ["difficulty", "order_index"])


def downgrade() -> None:
    if "idx_exercises_order" in _indexes("exercises"):
        op.drop_index("idx_exercises_order")
    if "idx_submissions_user_local_date" in _indexes("submissions"):
        op.drop_index("idx_submissions_user_local_date")
    for table, cols in (("submissions", ["prompt_version", "ai_meta", "error_codes", "local_date", "daily_index", "attempt_number"]),
                        ("exercises", ["model_class", "blocks", "topic", "order_index"]),
                        ("users", ["research_consent", "guide_completed_at"])):
        for c in cols:
            if c in _cols(table):
                op.drop_column(table, c)
