"""Keep provider callback query parameters out of Werkzeug access records."""

import logging
import re
from urllib.parse import unquote

from app.config.google_oidc import GOOGLE_CALLBACK_PATH


_REQUEST_TARGET = re.compile(r"(\b[A-Z]+ )([^\s?]+)\?.*(?= HTTP/\d)")


# Tira os parâmetros do retorno do Google do log de acesso (não gravar código de login).
class _CallbackQueryFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        match = _REQUEST_TARGET.search(message)
        if match and unquote(match[2]) == GOOGLE_CALLBACK_PATH:
            record.msg = message[:match.start()] + match[1] + match[2] + message[match.end():]
            record.args = ()
        return True


_callback_filter = _CallbackQueryFilter()


# Liga esse filtro no log do servidor.
def protect_oidc_access_log() -> None:
    logging.getLogger("werkzeug").addFilter(_callback_filter)
