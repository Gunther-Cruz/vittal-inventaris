"""Strict reading of explicit true/false form values for activity commands."""

from collections.abc import Mapping

_ACCEPTED = {"true": True, "false": False}


def read_explicit_flag(form: Mapping[str, object], field: str, message: str) -> bool:
    """Return the single, explicit ``true``/``false`` value of ``field``.

    A missing, empty, repeated or any other value raises ``ValueError(message)``
    so the caller can answer in Portuguese and leave the stored state untouched.
    """
    values = form.getlist(field) if hasattr(form, "getlist") else [form[field]] if field in form else []
    if len(values) != 1 or not isinstance(values[0], str) or values[0] not in _ACCEPTED:
        raise ValueError(message)
    return _ACCEPTED[values[0]]
