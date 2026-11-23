from collections.abc import Mapping

from app.domain.enums import ProblemScope
from app.domain.field_limits import PROBLEM_TYPE_NAME_MAX
from app.domain.models import ProblemType
from app.repositories.problem_type_repository import ProblemTypeRepository


from copy import deepcopy
from app.domain.enums import PerfilUsuario, ServiceBehavior
from app.domain.service_rules import SERVICE_CATALOG, RESERVED_CODES, LEGACY_CODES, validate_rules
from app.services.service_authorization import require_actor
from app.transactions import atomic_service_operation

INITIAL_PROBLEM_TYPES = tuple({'code': code, 'scope': ProblemScope(scope), 'name': name,
    'behavior': behavior, 'allowed_actions': deepcopy(actions)} for code,scope,name,behavior,actions in SERVICE_CATALOG)


class ProblemTypeService:
    """Use cases for technical problem classifications used by maintenance workflows."""

    CODE_RANGES = {
        ProblemScope.LABORATORY: (1000, 1999),
        ProblemScope.WORKSTATION: (2000, 2999),
        ProblemScope.COMPUTER_CASE: (3000, 3999),
        ProblemScope.MONITOR: (4000, 4999),
    }

    STABLE_FIELD_MESSAGE = "Problem type code and scope cannot be changed after creation."

    def __init__(self, problem_type_repository: ProblemTypeRepository | None = None) -> None:
        self.problem_type_repository = problem_type_repository or ProblemTypeRepository()

    @atomic_service_operation
    def create_problem_type(self, data: Mapping[str, object], user=None) -> ProblemType:
        require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        code = self._normalize_code(data.get('code'))
        if code in RESERVED_CODES or code in LEGACY_CODES:
            raise ValueError('Code is reserved for the service catalogue or historical meanings.')
        problem_type = self._build_problem_type(data)
        self._ensure_code_matches_scope(problem_type.code, problem_type.scope)
        self._ensure_unique_code(problem_type.code)
        return self.problem_type_repository.save(problem_type)

    @atomic_service_operation
    def update_problem_type(self, problem_type: ProblemType, data: Mapping[str, object], user=None) -> ProblemType:
        """Update only descriptive fields so historical statistics keep their original meaning."""
        require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        self._ensure_stable_fields_were_not_submitted(data)
        current = self.problem_type_repository.find_current_by_id(problem_type.id)
        if current is None:
            raise ValueError('Service no longer exists.')
        name = self._checked_name(data.get('name', current.name))
        description = self._normalize_optional_text(data.get('description', current.description))
        behavior = self._behavior(data.get('behavior', current.behavior))
        actions = self._actions(data, current.allowed_actions)
        actions = validate_rules(current.scope, behavior, actions)
        current.name, current.description = name, description
        current.behavior, current.allowed_actions = behavior, actions
        return self.problem_type_repository.commit(current)

    @atomic_service_operation
    def set_problem_type_status(self, problem_type: ProblemType, active: bool, user=None) -> ProblemType:
        require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        if not isinstance(active, bool):
            raise ValueError('Active must be boolean.')
        current = self.problem_type_repository.find_current_by_id(problem_type.id)
        if current is None:
            raise ValueError('Service no longer exists.')
        current.active = active
        return self.problem_type_repository.commit(current)

    def list_problem_types(self, filters: dict | None = None) -> list[ProblemType]:
        normalized_filters = self._normalize_filters(filters or {})
        return self.problem_type_repository.list_all(normalized_filters)

    def list_active_by_scope(self, scope: ProblemScope | str) -> list[ProblemType]:
        return self.problem_type_repository.list_active_by_scope(self._normalize_scope(scope))

    def get_problem_type(self, problem_type_id: int) -> ProblemType:
        problem_type = self.problem_type_repository.find_by_id(problem_type_id)
        if problem_type is None:
            raise LookupError("Problem type not found.")

        return problem_type

    @atomic_service_operation
    def seed_initial_problem_types(self) -> dict[str, int]:
        """Trusted CLI entry: reserved numeric identity, never mutable name matching.

        Normal service creation cannot claim these or historical codes. Existing
        reserved identity+scope rows may be maintained legitimately; validate but
        never replace their mutable names, activity, behavior or permissions.
        """
        candidates = [self._build_problem_type(item) for item in INITIAL_PROBLEM_TYPES]
        if len({row.code for row in candidates}) != 22 or RESERVED_CODES & LEGACY_CODES:
            raise ValueError('Catalogue codes must be distinct and not historical.')
        pending = []
        skipped = 0
        for row in candidates:
            self._ensure_code_matches_scope(row.code, row.scope)
            existing = self.problem_type_repository.find_by_code(row.code)
            if existing is None:
                pending.append(row)
            else:
                if existing.scope != row.scope:
                    raise ValueError(f'Incompatible catalogue collision at code {row.code}.')
                validate_rules(existing.scope, existing.behavior, existing.allowed_actions)
                skipped += 1
        self.problem_type_repository.save_all(pending)
        return {'created': len(pending), 'skipped': skipped}

    @staticmethod
    def _actions(data, fallback=None):
        if 'allowed_actions' in data:
            return data['allowed_actions']
        if 'action_pairs' in data:
            values = data.getlist('action_pairs') if hasattr(data, 'getlist') else data['action_pairs']
            if not isinstance(values, list):
                raise ValueError('Select explicit action pairs.')
            result = []
            for value in values:
                if value == '':
                    continue
                if not isinstance(value, str) or value.count(':') != 1:
                    raise ValueError('Invalid action pair.')
                component, action = value.split(':')
                result.append({'componente': component, 'acao': action})
            return result
        if fallback is None:
            raise ValueError('Select explicit action pairs (an empty array is permitted).')
        return deepcopy(fallback)

    def _build_problem_type(self, data: Mapping[str, object]) -> ProblemType:
        code = self._normalize_code(data.get("code", ""))
        scope = self._normalize_scope(data.get("scope", ""))
        return ProblemType(
            code=code,
            scope=scope,
            name=self._checked_name(data.get("name", "")),
            description=self._normalize_optional_text(data.get("description", "")),
            active=True,
            behavior=self._behavior(data.get('behavior')),
            allowed_actions=validate_rules(scope, self._behavior(data.get('behavior')), self._actions(data)),
        )

    def _normalize_filters(self, filters: dict) -> dict:
        normalized: dict[str, object] = {}

        scope = filters.get("scope")
        if scope:
            normalized["scope"] = self._normalize_scope(scope)

        active = filters.get("active")
        if active in (True, False):
            normalized["active"] = active
        elif isinstance(active, str) and active.lower() in {"true", "false"}:
            normalized["active"] = active.lower() == "true"

        return normalized

    @staticmethod
    def _behavior(value: object) -> ServiceBehavior:
        try:
            return value if isinstance(value, ServiceBehavior) else ServiceBehavior(value)
        except ValueError:
            raise ValueError("Selecione um comportamento de serviço válido.") from None

    @staticmethod
    def _checked_name(value: object) -> str:
        """Required name within the column limit; the message names the field."""
        name = str(value).strip() if value is not None else ""
        if not name:
            raise ValueError("Nome: campo obrigatório.")
        if "\x00" in name or any(0xD800 <= ord(char) <= 0xDFFF for char in name):
            raise ValueError("Nome: contém caracteres inválidos.")
        if len(name) > PROBLEM_TYPE_NAME_MAX:
            raise ValueError(f"Nome: no máximo {PROBLEM_TYPE_NAME_MAX} caracteres (informado: {len(name)}).")
        return name

    @staticmethod
    def _normalize_required_text(value: object, message: str) -> str:
        normalized = str(value).strip() if value is not None else ""
        if not normalized:
            raise ValueError(message)

        return normalized

    @staticmethod
    def _normalize_optional_text(value: object) -> str | None:
        normalized = str(value).strip() if value is not None else ""
        return normalized or None

    @staticmethod
    def _normalize_code(value: object) -> int:
        try:
            code = int(str(value).strip())
        except (TypeError, ValueError) as exc:
            raise ValueError("Problem type code must be an integer.") from exc

        if code < 1000 or code > 4999:
            raise ValueError("Problem type code must be between 1000 and 4999.")

        return code

    @staticmethod
    def _normalize_scope(value: ProblemScope | str) -> ProblemScope:
        if isinstance(value, ProblemScope):
            return value

        normalized = (str(value).strip() if value is not None else "").upper()
        try:
            return ProblemScope(normalized)
        except ValueError as exc:
            raise ValueError("Invalid problem scope.") from exc

    def _ensure_code_matches_scope(self, code: int, scope: ProblemScope) -> None:
        first_code, last_code = self.CODE_RANGES[scope]
        if not first_code <= code <= last_code:
            raise ValueError(
                f"O código {code} é incompatível com o escopo {scope.value}. "
                f"Faixa esperada: {first_code}-{last_code}."
            )

    def _ensure_unique_code(self, code: int) -> None:
        if self.problem_type_repository.find_by_code(code) is not None:
            raise ValueError("Problem type code already exists.")

    def _ensure_stable_fields_were_not_submitted(self, data: Mapping[str, object]) -> None:
        # Code and scope are classification keys; changing them would corrupt future trend analysis.
        if "code" in data or "scope" in data:
            raise ValueError(self.STABLE_FIELD_MESSAGE)
