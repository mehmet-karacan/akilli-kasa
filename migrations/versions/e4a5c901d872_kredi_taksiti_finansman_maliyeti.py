"""kredi_taksiti_finansman_maliyeti

Revision ID: e4a5c901d872
Revises: d8e41a906b35
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e4a5c901d872"
down_revision: str | None = "d8e41a906b35"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("kredi_taksiti", schema=None) as batch_op:
        batch_op.add_column(sa.Column("finansman_maliyeti", sa.Numeric(18, 2), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("kredi_taksiti", schema=None) as batch_op:
        batch_op.drop_column("finansman_maliyeti")
