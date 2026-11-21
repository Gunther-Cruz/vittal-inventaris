"""Record terminal disposal of cabinets and monitors."""

from alembic import op
import sqlalchemy as sa


revision = 'cc4d55dbda16'
down_revision = 'af32d98c170b'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'descarte_ativo',
        sa.Column('id_descarte', sa.Integer(), primary_key=True),
        sa.Column('tipo_ativo', sa.String(length=40), nullable=False),
        sa.Column('id_gabinete', sa.Integer(), sa.ForeignKey('gabinete.id_gabinete')),
        sa.Column('id_monitor', sa.Integer(), sa.ForeignKey('monitor.id_monitor')),
        sa.Column('id_tecnico_responsavel', sa.Integer(), sa.ForeignKey('usuario.id'), nullable=False),
        sa.Column('data_descarte', sa.DateTime(timezone=True), nullable=False),
        sa.Column('motivo_descarte', sa.Text(), nullable=False),
        sa.CheckConstraint(
            "(tipo_ativo = 'COMPUTER_CASE' AND id_gabinete IS NOT NULL AND id_monitor IS NULL) OR "
            "(tipo_ativo = 'MONITOR' AND id_monitor IS NOT NULL AND id_gabinete IS NULL)",
            name='ck_descarte_ativo_target',
        ),
        sa.CheckConstraint("motivo_descarte ~ (chr(92) || 'S')", name='ck_descarte_ativo_reason'),
        sa.UniqueConstraint('id_gabinete', name='uq_descarte_ativo_case'),
        sa.UniqueConstraint('id_monitor', name='uq_descarte_ativo_monitor'),
    )


def downgrade():
    # Prevent concurrent inserts between the history check and dropping the table.
    op.execute('LOCK TABLE descarte_ativo IN ACCESS EXCLUSIVE MODE')
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM descarte_ativo) THEN
                RAISE EXCEPTION 'Asset disposal history prevents this downgrade';
            END IF;
        END;
        $$;
    """)
    op.drop_table('descarte_ativo')
