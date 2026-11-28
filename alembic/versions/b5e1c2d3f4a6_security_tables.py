"""security tables: pin_lockouts, vault_sessions

PIN xato urinishlari va Mini App seyf sessiyalarini bazada saqlash
(restartdan keyin ham brute-force himoyasi saqlanib qolishi uchun).

Revision ID: b5e1c2d3f4a6
Revises: 407772fbad08
Create Date: 2026-11-28 16:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b5e1c2d3f4a6'
down_revision: Union[str, Sequence[str], None] = '407772fbad08'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TZ = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        "pin_lockouts",
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.telegram_id", ondelete="CASCADE"),
                  primary_key=True, autoincrement=False),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", TZ, nullable=True),
        sa.Column("updated_at", TZ, nullable=False),
    )
    op.create_table(
        "vault_sessions",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey("users.telegram_id", ondelete="CASCADE"), nullable=False),
        sa.Column("expires_at", TZ, nullable=False),
        sa.Column("created_at", TZ, nullable=False),
    )
    op.create_index("ix_vault_sessions_user_id", "vault_sessions", ["user_id"])
    op.create_index("ix_vault_sessions_expires_at", "vault_sessions", ["expires_at"])


def downgrade() -> None:
    op.drop_table("vault_sessions")
    op.drop_table("pin_lockouts")
