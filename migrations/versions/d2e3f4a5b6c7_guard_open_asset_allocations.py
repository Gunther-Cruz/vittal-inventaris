"""Guard open allocations after read-only consistency diagnostics.

Revision ID: d2e3f4a5b6c7
Revises: c1d2e3f4a5b6
Create Date: 2026-10-27
"""

from alembic import context, op
import sqlalchemy as sa


revision = 'd2e3f4a5b6c7'
down_revision = 'c1d2e3f4a5b6'
branch_labels = None
depends_on = None

SPECS = (
    ('computer_case', 'gabinete', 'id_gabinete', 'id_gabinete_atual', 'alocacao_gabinete_estacao'),
    ('monitor', 'monitor', 'id_monitor', 'id_monitor_atual', 'alocacao_monitor_estacao'),
)


def diagnose(connection):
    """Return counts and bounded numeric IDs, never rewrite or select a winner.

    This migration intentionally embeds its schema-specific diagnostic instead
    of importing services/models that will evolve after this revision.
    """
    issues = []
    for kind, asset_table, asset_id, current_id, history in SPECS:
        queries = {
            'duplicate_open_asset': f'SELECT {asset_id} AS id FROM {history} WHERE data_fim IS NULL GROUP BY {asset_id} HAVING count(*) > 1',
            'duplicate_open_station': f'SELECT id_estacao AS id FROM {history} WHERE data_fim IS NULL GROUP BY id_estacao HAVING count(*) > 1',
            'open_history_binding_mismatch': f'''SELECT h.id_estacao AS id FROM {history} h
                JOIN estacao_trabalho w ON w.id_estacao=h.id_estacao
                WHERE h.data_fim IS NULL AND w.{current_id} IS DISTINCT FROM h.{asset_id}''',
            'binding_without_open_history': f'''SELECT w.id_estacao AS id FROM estacao_trabalho w
                WHERE w.{current_id} IS NOT NULL AND NOT EXISTS (SELECT 1 FROM {history} h
                WHERE h.id_estacao=w.id_estacao AND h.{asset_id}=w.{current_id} AND h.data_fim IS NULL)''',
            'allocated_asset_status_mismatch': f'''SELECT a.{asset_id} AS id FROM {asset_table} a
                WHERE a.situacao_operacional <> 'EM_FUNCIONAMENTO' AND
                (EXISTS (SELECT 1 FROM {history} h WHERE h.{asset_id}=a.{asset_id} AND h.data_fim IS NULL)
                 OR EXISTS (SELECT 1 FROM estacao_trabalho w WHERE w.{current_id}=a.{asset_id}))''',
            'operating_asset_without_binding': f'''SELECT a.{asset_id} AS id FROM {asset_table} a
                WHERE a.situacao_operacional='EM_FUNCIONAMENTO' AND NOT EXISTS
                (SELECT 1 FROM estacao_trabalho w WHERE w.{current_id}=a.{asset_id})''',
        }
        for rule, query in queries.items():
            count = connection.execute(sa.text(f'SELECT count(*) FROM ({query}) AS conflicts')).scalar_one()
            if count:
                samples = list(connection.execute(sa.text(f'SELECT id FROM ({query}) AS conflicts ORDER BY id LIMIT 10')).scalars())
                issues.append(f'{kind}.{rule}: count={count}, sample_ids={samples}')
    return issues


def upgrade():
    if context.is_offline_mode():
        raise RuntimeError('Allocation diagnostics require an online PostgreSQL migration; offline upgrade is unsupported.')
    connection = op.get_bind()
    if connection.dialect.name != 'postgresql':
        raise RuntimeError('This allocation migration requires PostgreSQL; SQLite metadata remains available for isolated tests.')
    issues = diagnose(connection)
    if issues:
        raise RuntimeError('Cannot apply allocation constraints. No data was repaired. '
                           'Request an explicit reconciliation decision before retrying. ' + '; '.join(issues))
    # Ordinary transactional DDL: no CONCURRENTLY, partial application, cleanup
    # of historical data, or automatic migration of the user's working DB.
    for kind, _, asset_id, _, history in SPECS:
        for role, column in (('asset', asset_id), ('station', 'id_estacao')):
            op.create_index(f'uq_{kind}_allocation_open_{role}', history, [column],
                            unique=True, postgresql_where=sa.text('data_fim IS NULL'))


def downgrade():
    for kind, _, _, _, history in reversed(SPECS):
        for role in ('station', 'asset'):
            op.drop_index(f'uq_{kind}_allocation_open_{role}', table_name=history)
