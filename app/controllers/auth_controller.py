from urllib.parse import urlsplit

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.domain.enums import PerfilUsuario
from app.security.decorators import perfis_requeridos
from app.security.google_oidc import GOOGLE_ISSUER, GoogleOIDC, GoogleOIDCRejected
from app.services.auth_service import AuthService
from app.services.google_auth_service import GOOGLE_ATTEMPT_MAX_AGE, GoogleAuthService

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")
_LOCAL_LOGIN_KEY = "local_password_login"
_GOOGLE_BROWSER_COOKIE = "vittal_google_attempt"
_GOOGLE_COOKIE_PATH = "/auth"


@auth_bp.get("/login")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("auth.perfil"))

    return render_template("auth/login.html")


@auth_bp.post("/login")
def login_post():
    if current_user.is_authenticated:
        return redirect(url_for("auth.perfil"))

    email = request.form.get("email", "")
    senha = request.form.get("senha", "")
    usuario = AuthService().autenticar(email, senha)

    if usuario is None:
        flash("Email ou senha invalidos.", "error")
        return render_template("auth/login.html"), 401

    prior_browser = request.cookies.get(_GOOGLE_BROWSER_COOKIE)
    if prior_browser:
        GoogleAuthService().cancel(prior_browser, None)
    nonce = None
    if current_app.config["GOOGLE_OIDC_ENABLED"]:
        nonce = GoogleAuthService().open_local_session(
            usuario.id, int(current_app.permanent_session_lifetime.total_seconds()),
        )
    if not login_user(usuario):
        flash("Email ou senha invalidos.", "error")
        return render_template("auth/login.html"), 401
    if nonce is not None:
        session[_LOCAL_LOGIN_KEY] = {"user_id": usuario.get_id(), "nonce": nonce}
    else:
        session.pop(_LOCAL_LOGIN_KEY, None)

    next_url = request.args.get("next")
    if next_url and _is_safe_next(next_url):
        return _clear_google_cookie(redirect(next_url))

    return _clear_google_cookie(redirect(url_for("auth.perfil")))


@auth_bp.post("/logout")
@login_required
def logout():
    local_session = _local_session_nonce()
    if local_session is not None:
        GoogleAuthService().close_local_session(local_session)
    logout_user()
    session.pop(_LOCAL_LOGIN_KEY, None)
    flash("Sessao encerrada com sucesso.", "success")
    return _clear_google_cookie(redirect(url_for("auth.login")))


@auth_bp.get("/perfil")
@login_required
def perfil():
    return render_template("auth/perfil.html")


@auth_bp.get("/area-tecnica")
@perfis_requeridos(PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR)
def area_tecnica():
    return render_template("auth/area_tecnica.html")


@auth_bp.post("/google/login")
def google_login():
    return _start_google()


@auth_bp.post("/google/link")
def google_link():
    return _start_google(link=True)


@auth_bp.get("/google/callback")
def google_callback():
    provider = _google_provider()
    if request.method != "GET":
        abort(405)
    service = GoogleAuthService()
    local_session = _local_session_nonce()
    user_id = current_user.id if local_session is not None else None
    browser = request.cookies.get(_GOOGLE_BROWSER_COOKIE, "")
    try:
        if current_user.is_authenticated and user_id is None:
            raise GoogleOIDCRejected
        state = _callback_argument("state")
        attempt = service.claim(state, browser, user_id, local_session)
    except GoogleOIDCRejected:
        return _google_result("rejected")

    # A failed exchange or cancellation needs a fresh attempt. Claiming also
    # keeps a second callback from exchanging a code while this one is active.
    try:
        if "error" in request.args or (
            "iss" in request.args and _callback_argument("iss") != GOOGLE_ISSUER
        ):
            raise GoogleOIDCRejected
        code = _callback_argument("code")
        if not code or len(code) > 4096:
            raise GoogleOIDCRejected
        identity = provider.exchange(code, attempt.nonce, attempt.code_verifier)
        user = service.finish(state, browser, user_id, local_session, identity, attempt.password_digest)
        if user_id is None:
            if user is None or not login_user(user):
                raise GoogleOIDCRejected
            session.pop(_LOCAL_LOGIN_KEY, None)
        else:
            return _google_result("linked")
    except GoogleOIDCRejected:
        service.cancel(browser, local_session)
        return _google_result("rejected")
    return _clear_google_cookie(redirect(url_for("auth.perfil")))


@auth_bp.after_request
def protect_google_response(response):
    if request.endpoint in {"auth.google_login", "auth.google_link", "auth.google_callback"}:
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
    return response


def _start_google(*, link: bool = False):
    provider = _google_provider()
    service = GoogleAuthService()
    local_session = _local_session_nonce() if link else None
    if (link and local_session is None) or (not link and current_user.is_authenticated):
        return _google_result("rejected")
    try:
        url, binding = service.start(
            provider,
            request.cookies.get(_GOOGLE_BROWSER_COOKIE),
            user_id=current_user.id if link else None,
            local_session=local_session,
            password=request.form.get("senha", "") if link else "",
        )
    except GoogleOIDCRejected:
        return _google_result("rejected")
    # A late start response can set only the short-lived OIDC cookie. It
    # cannot resurrect the Flask login that a parallel logout just removed.
    session.modified = False
    response = redirect(url, code=303)
    response.set_cookie(
        _GOOGLE_BROWSER_COOKIE, binding, max_age=GOOGLE_ATTEMPT_MAX_AGE,
        path=_GOOGLE_COOKIE_PATH, httponly=True, samesite="Lax",
        secure=current_app.config["SESSION_COOKIE_SECURE"],
    )
    return response


def _clear_google_cookie(response):
    if _GOOGLE_BROWSER_COOKIE in request.cookies:
        response.delete_cookie(
            _GOOGLE_BROWSER_COOKIE, path=_GOOGLE_COOKIE_PATH, httponly=True, samesite="Lax",
            secure=current_app.config["SESSION_COOKIE_SECURE"],
        )
    return response


def _local_session_nonce() -> str | None:
    marker = session.get(_LOCAL_LOGIN_KEY)
    if (
        current_user.is_authenticated and isinstance(marker, dict)
        and marker.get("user_id") == current_user.get_id() and isinstance(marker.get("nonce"), str)
    ):
        return marker["nonce"]
    return None


def _google_provider() -> GoogleOIDC:
    if not current_app.config["GOOGLE_OIDC_ENABLED"]:
        abort(404)
    return GoogleOIDC(current_app.config)


def _callback_argument(name: str) -> str:
    values = request.args.getlist(name)
    if len(values) != 1:
        raise GoogleOIDCRejected
    return values[0]


def _google_result(result: str):
    endpoint = "auth.perfil" if current_user.is_authenticated else "auth.login"
    # An OIDC response that did not open a session must not restore an older
    # cookie after concurrent logout. Send only a fixed result in the URL.
    session.modified = False
    return redirect(url_for(endpoint, google=result))


_BACKSLASH = chr(92)


def _is_safe_next(next_url: str) -> bool:
    """Only an internal absolute path: one slash, then a character that is not a slash or backslash.

    Browsers read a leading slash plus backslash, or two slashes, as another host, and control characters
    can be stripped or reinterpreted, so all of them are refused. A percent-encoded
    backslash is refused too because some clients decode it before navigating.
    """
    if not isinstance(next_url, str) or len(next_url) < 1 or len(next_url) > 2048:
        return False
    if next_url[0] != "/" or (len(next_url) > 1 and next_url[1] in ("/", _BACKSLASH)):
        return False
    if any(ord(char) < 32 or ord(char) == 127 or char == _BACKSLASH for char in next_url):
        return False
    lowered = next_url.lower()
    if lowered.startswith("/%5c") or lowered.startswith("/%2f"):
        return False
    target = urlsplit(next_url)
    return target.scheme == "" and target.netloc == ""
