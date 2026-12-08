"""Google OIDC transport and verified institutional identity."""

import base64
from dataclasses import dataclass
import hashlib
import hmac
import time
from urllib.parse import urlencode

import requests
from google.auth import jwt
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request
from google.oauth2 import id_token


AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_ISSUER = "https://accounts.google.com"
REQUEST_TIMEOUT = 5


# Recusa do login Google, sem dados do provedor na mensagem.
class GoogleOIDCRejected(Exception):
    """Expected refusal with no provider data in the error."""


# Identidade confirmada: id do Google e e-mail.
@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str


# LOGIN PELO GOOGLE (conta institucional).
class GoogleOIDC:
    # Lê do config o cliente do Google e os domínios aceitos.
    def __init__(self, config):
        self.client_id = config["GOOGLE_OIDC_CLIENT_ID"]
        self.client_secret = config["GOOGLE_OIDC_CLIENT_SECRET"]
        self.redirect_uri = config["GOOGLE_OIDC_REDIRECT_URI"]
        self.domains = config["GOOGLE_OIDC_HOSTED_DOMAINS"]

    # Monta o link para a tela de login do Google (com state, nonce e PKCE contra fraude).
    def authorization_url(self, state: str, nonce: str, verifier: str) -> str:
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        return f"{AUTHORIZATION_URL}?" + urlencode({
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid email",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge.decode("ascii").rstrip("="),
            "code_challenge_method": "S256",
        })

    # Troca o código devolvido pelo Google pelo token e confere a assinatura do token.
    def exchange(self, code: str, nonce: str, verifier: str) -> GoogleIdentity:
        try:
            with requests.Session() as transport:
                response = transport.post(TOKEN_URL, data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "redirect_uri": self.redirect_uri,
                    "code_verifier": verifier,
                }, timeout=REQUEST_TIMEOUT, allow_redirects=False)
                if response.status_code != 200:
                    raise GoogleOIDCRejected
                body = response.json()
                token = body.get("id_token") if isinstance(body, dict) else None
                if not isinstance(token, str) or jwt.decode_header(token).get("alg") != "RS256":
                    raise GoogleOIDCRejected

                request = Request(session=transport)

                def certificates(url, method="GET", body=None, headers=None, **kwargs):
                    kwargs.setdefault("timeout", REQUEST_TIMEOUT)
                    return request(url, method, body, headers, **kwargs)

                claims = id_token.verify_oauth2_token(token, certificates, audience=self.client_id)
        except (GoogleAuthError, requests.RequestException, ValueError, TypeError, KeyError, AttributeError):
            raise GoogleOIDCRejected from None

        return self._institutional_identity(claims, nonce)

    # CONFERE O TOKEN: é para este sistema, não expirou, o domínio é institucional e o e-mail foi verificado.
    def _institutional_identity(self, claims, nonce: str) -> GoogleIdentity:
        actual_nonce = claims.get("nonce")
        domain = claims.get("hd")
        subject = claims.get("sub")
        email = claims.get("email")
        now = int(time.time())
        issued = claims.get("iat")
        expires = claims.get("exp")
        not_before = claims.get("nbf", issued)
        if (
            claims.get("aud") != self.client_id
            or claims.get("azp", self.client_id) != self.client_id
            or not isinstance(actual_nonce, str) or not actual_nonce.isascii()
            or not hmac.compare_digest(actual_nonce, nonce)
            or type(issued) is not int or type(expires) is not int or type(not_before) is not int
            or issued > now or not_before > now or expires <= now or expires <= issued
            or not isinstance(domain, str) or domain.lower() not in self.domains
            or claims.get("email_verified") is not True
            or not isinstance(email, str) or not 0 < len(email) <= 255
            or email.count("@") != 1 or email.startswith("@") or email.endswith("@")
            or any(character.isspace() or not character.isprintable() for character in email)
            or not isinstance(subject, str) or not 0 < len(subject) <= 255
            or not subject.isascii() or not subject.isprintable() or any(character.isspace() for character in subject)
        ):
            raise GoogleOIDCRejected
        return GoogleIdentity(subject, email.lower())
