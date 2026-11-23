"""Explicit new-schema synthetic REGISTRO fixtures, never production defaults/backfill."""
from copy import deepcopy
from sqlalchemy import select
from app.domain.enums import PerfilUsuario
from app.domain.models import Usuario, ProblemType
from app.domain.service_rules import snapshot_rules
from app.extensions import db

def service_actor():
    user = db.session.scalar(select(Usuario).where(Usuario.perfil == PerfilUsuario.TECNICO, Usuario.ativo.is_(True)).order_by(Usuario.id))
    if user is None:
        user = Usuario(nome='Synthetic service maintainer', email='services@example.invalid', senha_hash='unused',
                       perfil=PerfilUsuario.TECNICO, ativo=True)
        db.session.add(user)
        db.session.commit()
    return user

def service_data(data):
    result = dict(data)
    result.setdefault('behavior', 'REGISTRO')
    result.setdefault('allowed_actions', [])
    return result

def fixture_rules(identity):
    return deepcopy(snapshot_rules(db.session.get(ProblemType, identity)))
