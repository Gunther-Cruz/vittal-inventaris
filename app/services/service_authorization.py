"""Persisted authorization for service/catalog mutations, independent of form IDs."""
from sqlalchemy import inspect
from app.domain.models import Usuario
from app.repositories.usuario_repository import UsuarioRepository

# SEGUNDA BARREIRA DE PERMISSÃO, dentro dos serviços: relê o usuário no banco e confere se está ativo e tem o perfil. Vale mesmo se alguém chamar o serviço sem passar pela rota.
def require_actor(user, roles):
    if hasattr(user, '_get_current_object'):
        user = user._get_current_object()
    state = inspect(user, raiseerr=False)
    if not isinstance(user, Usuario) or state is None or state.identity is None:
        raise PermissionError('An active persisted user with the required role is required.')
    current = UsuarioRepository().find_current_by_id(state.identity[0])
    if current is None or not current.ativo or current.perfil not in roles:
        raise PermissionError('An active persisted user with the required role is required.')
    return current
