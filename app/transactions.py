"""Limited transaction ownership for service operations with committing repositories.

An operation accepts an idle Session or a read-only autobegin transaction. It
refuses caller-owned transactions and pending writes *without* commit/rollback.
This is deliberately not a composable Unit of Work: callers must finish their
own work before invoking a guarded operation. Direct Connection writes bypassing
the Session are outside this contract.
"""

from functools import wraps

from flask_sqlalchemy.session import Session
from sqlalchemy import event
from sqlalchemy.orm import SessionTransactionOrigin

from app.extensions import db
from app.session import WRITE_TRACKING_KEY as _WRITES_KEY


# Marca que a sessão do banco já escreveu algo (antes de gravar).
@event.listens_for(Session, "before_flush")
def _remember_flush(session, flush_context, instances):
    # dirty/new/deleted become empty after flush; retain ownership until the
    # root transaction ends, including when autoflush was triggered by a read.
    session.info[_WRITES_KEY] = True


# Comando que não é leitura também conta como escrita.
@event.listens_for(Session, "do_orm_execute")
def _remember_statement(execute_state):
    # Conservatively treat textual/unknown statements as writes as well.
    if not execute_state.is_select:
        execute_state.session.info[_WRITES_KEY] = True


# Limpa a marca quando a transação termina.
@event.listens_for(Session, "after_transaction_end")
def _forget_writes(session, transaction):
    if transaction.parent is None:
        session.info.pop(_WRITES_KEY, None)


# Desfaz a transação sem esconder o erro original.
def rollback_preserving_error(session, error: BaseException) -> None:
    """Attempt cleanup without replacing the error that rejected the operation."""
    try:
        session.rollback()
    except Exception as rollback_error:
        # Do not include driver messages here: they can contain submitted data.
        error.add_note(f"Session rollback failed ({type(rollback_error).__name__}); discard this Session.")


# TUDO OU NADA: se qualquer passo da operação falhar, o banco volta ao estado de antes (rollback).
def atomic_service_operation(method):
    """Let the repository commit; roll back any failure inside the admitted case.

    Admission happens before the try block so caller work is never discarded.
    Reads may have started a transaction already, so session.begin() is not used.
    Repositories retain their existing commit contract and rollback on commit
    errors; the service also covers validation, helpers and autoflush failures.
    """
    @wraps(method)
    def wrapped(*args, **kwargs):
        # Antes de começar, recusa se já há escrita pendente de outra operação.
        session = db.session()
        transaction = session.get_transaction()
        if (
            not session.is_active
            or session.new
            or session.dirty
            or session.deleted
            or session.info.get(_WRITES_KEY)
            or (transaction is not None and transaction.origin != SessionTransactionOrigin.AUTOBEGIN)
            or session.in_nested_transaction()
        ):
            raise ValueError("Finish pending Session work before this service operation.")

        # Executa a operação; em qualquer erro desfaz tudo e repassa o erro.
        try:
            return method(*args, **kwargs)
        except Exception as error:
            rollback_preserving_error(session, error)
            raise

    return wrapped
