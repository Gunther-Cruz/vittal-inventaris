"""Syntax and exact domain policies for local institutional addresses."""

import re
from collections.abc import Collection

from app.domain.field_limits import EMAIL_MAX


DEFAULT_ACCESS_REQUEST_DOMAINS = frozenset({"riogrande.ifrs.edu.br"})
LEGACY_ACCOUNT_DOMAIN = "ifrs.edu.br"
DEFAULT_PUBLIC_TICKET_DOMAINS = frozenset({
    LEGACY_ACCOUNT_DOMAIN, "riogrande.ifrs.edu.br", "aluno.riogrande.ifrs.edu.br",
})
_DOT_ATOM = re.compile(r"[a-z0-9!#$%&'*+/=?^_`{|}~+-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~+-]+)*")
_DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def valid_email_domain(domain: str) -> bool:
    return len(domain) <= 253 and _DOMAIN.fullmatch(domain) is not None


def normalize_email(value: object, domains: Collection[str]) -> str:
    email = str(value).strip()
    if not email.isascii() or len(email) > EMAIL_MAX:
        raise ValueError("Invalid institutional email.")
    local, _, domain = email.lower().rpartition("@")
    if len(local) > 64 or _DOT_ATOM.fullmatch(local) is None or domain not in domains:
        raise ValueError("Invalid institutional email.")
    return f"{local}@{domain}"
