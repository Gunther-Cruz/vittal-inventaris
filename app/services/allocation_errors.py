"""Translate only the database's known allocation uniqueness conflicts."""

from functools import wraps

from sqlalchemy.exc import IntegrityError


ALLOCATION_CONSTRAINTS = frozenset({
    'uq_computer_case_allocation_open_asset', 'uq_computer_case_allocation_open_station',
    'uq_monitor_allocation_open_asset', 'uq_monitor_allocation_open_station',
    'ix_estacao_trabalho_id_gabinete_atual', 'ix_estacao_trabalho_id_monitor_atual',
})


class AllocationConflictError(ValueError):
    """A concurrent allocation won; the caller must refresh before retrying."""


class WorkstationOccupiedError(ValueError):
    """A workstation that still holds a case or monitor cannot be archived.

    Distinct from invalid input: the request is well formed, but the current
    state refuses it, and nothing was written.
    """


def translate_allocation_conflict(method):
    """Keep unexpected integrity errors intact; the outer atomic guard cleans up.

    PostgreSQL exposes stable constraint names via psycopg2 diagnostics. Do not
    classify errors by matching SQL or arbitrary driver messages, or expose them
    in a user-facing ValueError. Repositories still own their final commit.
    """
    @wraps(method)
    def wrapped(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except IntegrityError as error:
            diagnostic = getattr(error.orig, 'diag', None)
            if (getattr(error.orig, 'pgcode', None) == '23505'
                    and getattr(diagnostic, 'constraint_name', None) in ALLOCATION_CONSTRAINTS):
                raise AllocationConflictError(
                    'The asset or workstation was allocated by another operation. Refresh and try again.'
                ) from None
            raise
    return wrapped
