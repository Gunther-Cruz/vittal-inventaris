"""Approved persistence structure; future services own transitions and JSON elements."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import column_property

from app.domain.models.collection import Collection
from app.domain.ram import project_memory_modules
from app.extensions import db


# TABELA configuracao_gabinete: cada VERSÃO aprovada da configuração do gabinete (CPU, placa, BIOS, sistema, resumo da RAM e discos). Nunca é sobrescrita: cada aprovação cria uma linha nova.
class CaseConfiguration(db.Model):
    __tablename__ = 'configuracao_gabinete'

    id = db.Column('id', db.Integer, nullable=False, primary_key=True)
    computer_case_id = db.Column('id_gabinete', db.Integer, nullable=False)
    version_number = db.Column('numero', db.Integer, nullable=False)
    source_collection_id = db.Column('coleta_origem_id', db.Integer, nullable=False)
    confirmed_by_id = db.Column('confirmada_por_id', db.Integer, nullable=False)
    confirmed_at = db.Column('confirmada_em', db.DateTime(timezone=True), nullable=False)
    cpu_manufacturer = db.Column('cpu_fabricante', db.Text, nullable=False)
    cpu_model = db.Column('cpu_modelo', db.Text, nullable=False)
    motherboard_manufacturer = db.Column('placa_fabricante', db.Text, nullable=False)
    motherboard_model = db.Column('placa_modelo', db.Text, nullable=False)
    bios_manufacturer = db.Column('bios_fabricante', db.Text, nullable=False)
    bios_version = db.Column('bios_versao', db.Text, nullable=False)
    bios_date = db.Column('bios_data', db.Date, nullable=False)
    os_identifier = db.Column('so_identificador', db.Text, nullable=False)
    os_version = db.Column('so_versao', db.Text, nullable=False)
    # Resumo da RAM desta versão, calculado dos módulos da coleta de origem:
    # o total soma todos os pentes; fabricante e frequência ficam vazios quando há mistura.
    ram_manufacturer = db.Column('ram_fabricante', db.Text, nullable=True)
    ram_total_capacity_bytes = db.Column('ram_capacidade_total_bytes', db.BigInteger, nullable=False)
    ram_frequency_hz = db.Column('ram_frequencia_hz', db.BigInteger, nullable=True)
    storage_devices = db.Column('discos', JSONB(none_as_null=True).with_variant(db.JSON(none_as_null=True), "sqlite"), nullable=False)
    cpu_anchor_collection_id = db.Column('cpu_coleta_base_id', db.Integer, nullable=False)
    motherboard_anchor_collection_id = db.Column('placa_coleta_base_id', db.Integer, nullable=False)

    # PostgreSQL owns shape/row invariants. JSON element semantics, actor
    # permissions and approval across rows remain future service checks.
    __table_args__ = (
        # O número da versão não se repete no mesmo gabinete.
        db.UniqueConstraint('id_gabinete', 'numero', name='uq_config_case_number'),
        # Cada coleta gera no máximo uma versão.
        db.UniqueConstraint('coleta_origem_id', name='uq_config_source'),
        db.UniqueConstraint('id', 'id_gabinete', name='uq_config_id_case'),
        # O número da versão começa em 1.
        db.CheckConstraint('numero > 0', name='ck_config_positive_number'),
        # CPU, placa, BIOS e sistema não podem estar vazios.
        db.CheckConstraint('length(trim(cpu_fabricante)) > 0 AND length(trim(cpu_modelo)) > 0 AND length(trim(placa_fabricante)) > 0 AND length(trim(placa_modelo)) > 0 AND length(trim(bios_fabricante)) > 0 AND length(trim(bios_versao)) > 0 AND length(trim(so_identificador)) > 0 AND length(trim(so_versao)) > 0', name='ck_config_comparators_nonempty'),
        # A versão sempre tem RAM: o total é positivo; a frequência, quando única, também.
        db.CheckConstraint('ram_capacidade_total_bytes > 0 AND (ram_frequencia_hz IS NULL OR ram_frequencia_hz > 0)', name='ck_config_ram_summary'),
        db.CheckConstraint("discos IS NULL OR (CASE WHEN jsonb_typeof(discos) = 'array' THEN jsonb_array_length(discos) > 0 ELSE FALSE END)", name='ck_config_storage_array').ddl_if(dialect="postgresql"),
        # Ligações com o gabinete, com quem confirmou e com as coletas de origem (sempre do mesmo gabinete).
        db.ForeignKeyConstraint(['id_gabinete'], ['gabinete.id_gabinete'], name='fk_config_case'),
        db.ForeignKeyConstraint(['confirmada_por_id'], ['usuario.id'], name='fk_config_confirmed_by'),
        # Índice para achar rápido a versão mais recente.
        db.Index('ix_config_case_latest', computer_case_id, version_number.desc()),
        db.ForeignKeyConstraint(['coleta_origem_id', 'id_gabinete'], ['coleta.id', 'coleta.id_gabinete'], name='fk_config_source_case', use_alter=True),
        db.ForeignKeyConstraint(['cpu_coleta_base_id', 'id_gabinete'], ['coleta.id', 'coleta.id_gabinete'], name='fk_config_cpu_anchor_case', use_alter=True),
        db.ForeignKeyConstraint(['placa_coleta_base_id', 'id_gabinete'], ['coleta.id', 'coleta.id_gabinete'], name='fk_config_board_anchor_case', use_alter=True),
    )

    computer_case = db.relationship("ComputerCase", back_populates="configurations", foreign_keys=[computer_case_id])
    # Origin and anchors share the case column. They are navigation, not extra
    # writers of that identity; composite database FKs enforce the same case.
    source_collection = db.relationship("Collection", viewonly=True,
        primaryjoin="and_(CaseConfiguration.source_collection_id == Collection.id, CaseConfiguration.computer_case_id == Collection.computer_case_id)",
        foreign_keys=[source_collection_id])
    cpu_anchor_collection = db.relationship("Collection", viewonly=True,
        primaryjoin="and_(CaseConfiguration.cpu_anchor_collection_id == Collection.id, CaseConfiguration.computer_case_id == Collection.computer_case_id)",
        foreign_keys=[cpu_anchor_collection_id])
    motherboard_anchor_collection = db.relationship("Collection", viewonly=True,
        primaryjoin="and_(CaseConfiguration.motherboard_anchor_collection_id == Collection.id, CaseConfiguration.computer_case_id == Collection.computer_case_id)",
        foreign_keys=[motherboard_anchor_collection_id])

    # The fixed origin supplied the mandatory RAM observation for this version.
    # Read only that array from PostgreSQL, never the case's latest receipt.
    reported_memory_modules = column_property(select(
        Collection.report["dados"]["configuracao"]["memoria"]["modulos"],
    ).where(
        Collection.id == source_collection_id,
        Collection.computer_case_id == computer_case_id,
    ).correlate_except(Collection).scalar_subquery())

    # Módulos de memória guardados nesta versão.
    @property
    def memory_modules(self):
        return project_memory_modules(self.reported_memory_modules)
