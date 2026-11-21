"""Remove purchase dates from computer cases and monitors.

Revision ID: 5534c6651748
Revises: d2e3f4a5b6c7
Create Date: 2026-11-12
"""

from alembic import op
import sqlalchemy as sa


revision = '5534c6651748'
down_revision = 'd2e3f4a5b6c7'
branch_labels = None
depends_on = None


def upgrade():
    op.drop_column('gabinete', 'data_compra')
    op.drop_column('monitor', 'data_compra')


def downgrade():
    # Recreate optional columns only; discarded purchase dates cannot be recovered.
    op.add_column('monitor', sa.Column('data_compra', sa.Date(), nullable=True))
    op.add_column('gabinete', sa.Column('data_compra', sa.Date(), nullable=True))
