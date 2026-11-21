"""Query-string contract shared by the internal list screens.

* A recognised field left blank clears that filter.
* An unknown parameter, a repeated key or an invalid value is rejected as a
  whole (the caller answers HTTP 400 with the form and a Portuguese message);
  the list must never be shown as if a filter had been applied.
* A valid filter with no matching rows is a normal answer (empty state).
"""

from collections.abc import Mapping

INVALID_FILTER_STATUS = 400


class FilterError(ValueError):
    """The submitted query string violates the filter contract."""


def read_filters(args: Mapping, spec: Mapping[str, tuple[str, Mapping[str, str]]]) -> dict[str, str]:
    """Return ``{field: canonical value}`` for the filters actually applied.

    ``spec`` maps each recognised field to ``(label, accepted)`` where
    ``accepted`` maps the case-folded accepted spelling to the canonical value
    handed to the service. Raises :class:`FilterError` with a user-facing
    message at the first violation.
    """
    unknown = sorted(set(args) - set(spec))
    if unknown:
        raise FilterError('Parâmetro de filtro não reconhecido: %s.' % ', '.join(unknown))
    clean: dict[str, str] = {}
    for name, (label, accepted) in spec.items():
        values = args.getlist(name) if hasattr(args, 'getlist') else [args[name]] if name in args else []
        if len(values) > 1:
            raise FilterError('O filtro "%s" foi enviado mais de uma vez; escolha um único valor.' % label)
        if not values or not str(values[0]).strip():
            continue
        canonical = accepted.get(str(values[0]).strip().casefold())
        if canonical is None:
            raise FilterError('Valor inválido para o filtro "%s". Escolha uma das opções da lista.' % label)
        clean[name] = canonical
    return clean


def accepted_values(values) -> dict[str, str]:
    """Build the case-folded acceptance map from canonical option values."""
    return {str(value).casefold(): str(value) for value in values}
