"""Physical-delete guard for structure, assets and movement history.

Laboratories, workstations, computer cases, monitors and their allocation
records are retained. Laboratories are deactivated, workstations archived and
assets discarded through their own flows; none of them is ever removed.

This ORM guard rejects the delete before SQL is emitted. PostgreSQL enforces the
same rule for Core and manual statements through the triggers created by the
retention migration (``b7c8d9e0f1a2``); it is the guard that matters when the
Session is bypassed.
"""

from sqlalchemy import event

from app.domain.models.computer_case import ComputerCase
from app.domain.models.computer_case_allocation import ComputerCaseAllocation
from app.domain.models.laboratory import Laboratory
from app.domain.models.monitor import Monitor
from app.domain.models.monitor_allocation import MonitorAllocation
from app.domain.models.workstation import Workstation

RETENTION_MESSAGE = (
    "Registros de estrutura física, ativos e movimentações são preservados e não podem ser excluídos. "
    "Desative o laboratório, arquive a estação ou registre o descarte do ativo."
)

PROTECTED_MODELS = (
    Laboratory,
    Workstation,
    ComputerCase,
    Monitor,
    ComputerCaseAllocation,
    MonitorAllocation,
)


class RetentionError(RuntimeError):
    """A physical delete of a retained record was attempted."""


def _reject_delete(mapper, connection, target):
    raise RetentionError(RETENTION_MESSAGE)


for _model in PROTECTED_MODELS:
    event.listen(_model, "before_delete", _reject_delete)
