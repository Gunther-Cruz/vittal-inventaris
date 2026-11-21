"""Activate collection-based registration; empty-case transition, no fake backfill."""
from alembic import op, context
import sqlalchemy as sa

revision='af32d98c170b'
down_revision='9c712ab830e4'
branch_labels=None
depends_on=None

REFERENCES=(('ultima_coleta_elegivel_id','latest_eligible'),('ultima_coleta_relevante_id','latest_relevant'),
    ('coleta_cpu_detalhes_id','cpu_details'),('coleta_placa_detalhes_id','board_details'),
    ('coleta_kernel_id','kernel'),('coleta_boot_id','boot'),('coleta_secure_boot_id','secure_boot'),
    ('coleta_video_id','video'),('coleta_audio_id','audio'),('coleta_rede_id','network'),('coleta_usb_id','usb'))
LEGACY=(('processador_modelo',sa.String(160)),('processador_frequencia_ghz',sa.Numeric(6,2)),
    ('placa_mae_modelo',sa.String(160)),('memoria_instalada_gb',sa.Numeric(6,2)),
    ('memoria_tecnologia',sa.String(80)),('memoria_velocidade_mhz',sa.Integer()),
    ('memoria_slots_total',sa.Integer()),('memoria_slots_ocupacao',sa.String(120)),
    ('armazenamento_descricao',sa.String(255)),('fonte_descricao',sa.String(255)),('sistema_operacional',sa.String(160)))


def _preflight():
    if context.is_offline_mode():
        raise RuntimeError('Initial registration migration requires an online empty-case preflight.')
    # Must run before any DDL in either direction. No row is deleted/converted
    # and no synthetic power supply/configuration is assigned to legacy cases.
    if op.get_bind().execute(sa.text('SELECT EXISTS (SELECT 1 FROM gabinete)')).scalar_one():
        raise RuntimeError('Initial registration transition requires an empty gabinete table and compatible dependencies; existing data was not changed. Plan the transition separately.')


def upgrade():
    _preflight()
    op.add_column('gabinete',sa.Column('fonte_modelo',sa.Text(),nullable=False))
    op.add_column('gabinete',sa.Column('fonte_potencia_watts',sa.Integer(),nullable=False))
    op.add_column('gabinete',sa.Column('fonte_bivolt',sa.Boolean(),nullable=True))
    op.create_check_constraint('ck_case_power_supply','gabinete','length(trim(fonte_modelo)) > 0 AND fonte_potencia_watts > 0')
    for column,suffix in REFERENCES:
        op.add_column('gabinete',sa.Column(column,sa.Integer(),nullable=True))
        op.create_foreign_key('fk_case_'+suffix,'gabinete','coleta',[column,'id_gabinete'],['id','id_gabinete'])
    for column,_ in LEGACY: op.drop_column('gabinete',column)


def downgrade():
    _preflight()
    for column,kind in LEGACY: op.add_column('gabinete',sa.Column(column,kind,nullable=True))
    for column,suffix in reversed(REFERENCES):
        op.drop_constraint('fk_case_'+suffix,'gabinete',type_='foreignkey'); op.drop_column('gabinete',column)
    op.drop_constraint('ck_case_power_supply','gabinete',type_='check')
    for column in ('fonte_bivolt','fonte_potencia_watts','fonte_modelo'): op.drop_column('gabinete',column)
