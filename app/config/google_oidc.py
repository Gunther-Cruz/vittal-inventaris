"""Validate opt-in Google OIDC settings without contacting the provider."""

import re
from urllib.parse import urlsplit


GOOGLE_CALLBACK_PATH = "/auth/google/callback"
_DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def valid_hosted_domain(domain: str) -> bool:
    return len(domain) <= 253 and _DOMAIN.fullmatch(domain) is not None


def valid_callback_uri(uri: str, *, production: bool) -> bool:
    if uri != uri.strip() or any(ord(character) <= 32 for character in uri):
        return False
    try:
        target = urlsplit(uri)
        port = target.port
    except ValueError:
        return False
    host = target.hostname
    if (
        not host or target.username is not None or target.password is not None
        or port == 0 or target.path != GOOGLE_CALLBACK_PATH
        or "?" in uri or "#" in uri or "\\" in uri
    ):
        return False
    if target.scheme == "https":
        return host in {"localhost", "127.0.0.1", "::1"} or valid_hosted_domain(host)
    return (
        not production and target.scheme == "http"
        and host in {"localhost", "127.0.0.1", "::1"}
    )
