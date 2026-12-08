from app.extensions import db


# TABELA descarte_ativo: baixa patrimonial de um gabinete ou de um monitor (quem, quando e motivo).
class AssetDisposal(db.Model):
    """Terminal historical fact for one cabinet or monitor."""

    __tablename__ = 'descarte_ativo'
    __table_args__ = (
        # O descarte aponta para exatamente um ativo: gabinete ou monitor.
        db.CheckConstraint(
            "(tipo_ativo = 'COMPUTER_CASE' AND id_gabinete IS NOT NULL AND id_monitor IS NULL) OR "
            "(tipo_ativo = 'MONITOR' AND id_monitor IS NOT NULL AND id_gabinete IS NULL)",
            name='ck_descarte_ativo_target',
        ),
        # O motivo não pode ser vazio.
        db.CheckConstraint("motivo_descarte ~ (chr(92) || 'S')", name='ck_descarte_ativo_reason').ddl_if(dialect='postgresql'),
        # Um ativo só pode ser descartado uma vez.
        db.UniqueConstraint('id_gabinete', name='uq_descarte_ativo_case'),
        db.UniqueConstraint('id_monitor', name='uq_descarte_ativo_monitor'),
    )

    id = db.Column('id_descarte', db.Integer, primary_key=True)
    target_type = db.Column('tipo_ativo', db.String(40), nullable=False)
    computer_case_id = db.Column('id_gabinete', db.Integer, db.ForeignKey('gabinete.id_gabinete'))
    monitor_id = db.Column('id_monitor', db.Integer, db.ForeignKey('monitor.id_monitor'))
    technician_id = db.Column('id_tecnico_responsavel', db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    disposed_at = db.Column('data_descarte', db.DateTime(timezone=True), nullable=False)
    reason = db.Column('motivo_descarte', db.Text, nullable=False)
    technician = db.relationship('Usuario', viewonly=True)
