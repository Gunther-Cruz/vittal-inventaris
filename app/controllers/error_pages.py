"""Portuguese standard error pages, so Werkzeug's English defaults never reach the user.

The listed status codes have their own text, every other HTTP error gets a
generic Portuguese page, and an unexpected failure (500) gets one too. The
status code and the Allow header are preserved, and no technical detail or
traceback is ever shown. Blueprint handlers (the public ticket 404, the upload
413) keep precedence over these application-level ones.

For an unexpected failure Flask has already written the traceback to the log
before calling the handler; the database session is rolled back before the page
is rendered, so the next request starts from a usable session. With debug or
testing enabled Flask re-raises instead, so the debugger and test failures stay
visible.
"""

from flask import Flask, current_app
from werkzeug.exceptions import HTTPException

from app.extensions import db

_MESSAGES = {
    400: ("Solicitação inválida", "Não foi possível processar a solicitação. Confira os dados enviados ou recarregue a página e tente de novo."),
    403: ("Acesso negado", "Você não tem permissão para realizar esta ação."),
    404: ("Página não encontrada", "O endereço acessado não existe ou o registro não está disponível."),
    405: ("Método não permitido", "Esta operação não é aceita neste endereço."),
    500: ("Erro inesperado", "Ocorreu um erro inesperado ao processar a solicitação. Tente novamente; se o problema continuar, avise a coordenação."),
}
_GENERIC = ("Não foi possível concluir a solicitação", "A solicitação não pôde ser concluída. Tente novamente ou volte ao início.")

_PAGE = (
    '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">'
    '<meta name="viewport" content="width=device-width, initial-scale=1">'
    "<title>{title} | VITTAL Inventaris</title></head>"
    "<body><main><h1>{title}</h1><p>{text}</p>"
    '<p><a href="/">Voltar ao início</a></p></main></body></html>'
)


def _render(error: HTTPException):
    if error.code == 500:
        _release_database_session()
    title, text = _MESSAGES.get(error.code, _GENERIC)
    headers = {"Content-Type": "text/html; charset=utf-8"}
    allow = dict(error.get_headers()).get("Allow")
    if allow:
        headers["Allow"] = allow
    return _PAGE.format(title=title, text=text), error.code, headers


def _release_database_session() -> None:
    """Undo whatever the failed request left open; never let this hide the error page."""
    try:
        db.session.rollback()
    except Exception as error:  # the page must still be rendered
        current_app.logger.error("Rollback after an unexpected error failed (%s).", type(error).__name__)


def register_error_pages(app: Flask) -> None:
    for code in _MESSAGES:
        app.register_error_handler(code, _render)
    # Any other HTTP error (401, 408, 413 outside the upload, 429, 503...).
    app.register_error_handler(HTTPException, _render)
