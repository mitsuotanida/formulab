"""guía, escalado de ejercicios, cuota diaria y variables de investigación

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-10
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # usuarios
    op.add_column("users", sa.Column("guide_completed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("research_consent", sa.Boolean, nullable=False, server_default="false"))

    # ejercicios (camino escalado + enunciado con tablas intercaladas)
    op.add_column("exercises", sa.Column("order_index", sa.Integer, nullable=False, server_default="0"))
    op.add_column("exercises", sa.Column("topic", sa.String(200), nullable=True))
    op.add_column("exercises", sa.Column("blocks", postgresql.JSONB, nullable=True))
    op.add_column("exercises", sa.Column("model_class", sa.String(30), nullable=True))

    # envíos (cuota diaria + variables de análisis)
    op.add_column("submissions", sa.Column("attempt_number", sa.Integer, nullable=False, server_default="1"))
    op.add_column("submissions", sa.Column("daily_index", sa.Integer, nullable=False, server_default="1"))
    op.add_column("submissions", sa.Column("local_date", sa.Date, nullable=True))
    op.add_column("submissions", sa.Column("error_codes", postgresql.JSONB, nullable=True))
    op.add_column("submissions", sa.Column("ai_meta", postgresql.JSONB, nullable=True))
    op.add_column("submissions", sa.Column("prompt_version", sa.String(20), nullable=True))
    op.create_index("idx_submissions_user_local_date", "submissions", ["user_id", "local_date"])
    op.create_index("idx_exercises_order", "exercises", ["difficulty", "order_index"])


def downgrade() -> None:
    op.drop_index("idx_exercises_order")
    op.drop_index("idx_submissions_user_local_date")
    for c in ["prompt_version", "ai_meta", "error_codes", "local_date", "daily_index", "attempt_number"]:
        op.drop_column("submissions", c)
    for c in ["model_class", "blocks", "topic", "order_index"]:
        op.drop_column("exercises", c)
    op.drop_column("users", "research_consent")
    op.drop_column("users", "guide_completed_at")
