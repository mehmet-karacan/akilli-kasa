"""hesap_limit_tutari

Revision ID: c3a1bd7e40f2
Revises: 92f818c62aa4
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3a1bd7e40f2"
down_revision: str | None = "92f818c62aa4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("hesap", schema=None) as batch_op:
        batch_op.add_column(sa.Column("limit_tutari", sa.Numeric(18, 2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("hesap", schema=None) as batch_op:
        batch_op.drop_column("limit_tutari")
