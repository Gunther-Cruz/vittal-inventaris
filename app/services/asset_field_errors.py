"""Field-addressed asset errors and translation of known identifier conflicts."""

from functools import wraps

from sqlalchemy.exc import IntegrityError


class AssetFieldError(ValueError):
    """A rejected asset field. ``field`` names the form field to highlight."""

    def __init__(self, field: str, message: str) -> None:
        self.field = field
        super().__init__(message)


# Unique indexes created by the migrations for the identifiers of each asset.
IDENTIFIER_CONSTRAINTS = {
    'ix_monitor_num_patrimonio': ('asset_tag', 'Este patrimônio já foi cadastrado por outra operação. Confira o valor e tente novamente.'),
    'ix_monitor_numero_serie': ('serial_number', 'Este número de série já foi cadastrado por outra operação. Confira o valor e tente novamente.'),
    'ix_gabinete_num_patrimonio': ('asset_tag', 'Este patrimônio já foi cadastrado por outra operação. Confira o valor e tente novamente.'),
    'ix_gabinete_numero_serie': ('serial_number', 'Este número de série já foi cadastrado por outra operação. Confira o valor e tente novamente.'),
}


def translate_identifier_conflict(method):
    """Turn only the known PostgreSQL unique violations into an AssetFieldError.

    The repository already rolled the session back before re-raising, so the
    submitted form data is the only thing the caller still holds. Any other
    integrity error keeps its identity. Classification uses the stable
    constraint name from the driver diagnostics, never the message text.
    """
    @wraps(method)
    def wrapped(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except IntegrityError as error:
            diagnostic = getattr(error.orig, 'diag', None)
            known = IDENTIFIER_CONSTRAINTS.get(getattr(diagnostic, 'constraint_name', None))
            if getattr(error.orig, 'pgcode', None) == '23505' and known is not None:
                raise AssetFieldError(*known) from None
            raise
    return wrapped
