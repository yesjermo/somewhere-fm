"""profile handles for shareable pages

Revision ID: c3d1a7e5b912
Revises: 9b56721868a0
Create Date: 2026-12-07 00:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c3d1a7e5b912'
down_revision: Union[str, Sequence[str], None] = '9b56721868a0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('profiles') as batch:
        batch.add_column(sa.Column('handle', sa.String(length=24), nullable=True))
        batch.create_index('ix_profiles_handle', ['handle'], unique=True)


def downgrade() -> None:
    with op.batch_alter_table('profiles') as batch:
        batch.drop_index('ix_profiles_handle')
        batch.drop_column('handle')
