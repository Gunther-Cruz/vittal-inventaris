from app.domain.models.service_order_classification_change import ServiceOrderClassificationChange
from app.domain.models.service_order_evidence import ServiceOrderEvidence
from app.domain.models.service_order_attendance import ServiceOrderAttendance
from app.domain.models.computer_case_allocation import ComputerCaseAllocation
from app.domain.models.computer_case import ComputerCase
from app.domain.models.it_asset import ITAssetMixin
from app.domain.models.laboratory import Laboratory
from app.domain.models.monitor import Monitor
from app.domain.models.monitor_allocation import MonitorAllocation
from app.domain.models.problem_type import ProblemType
from app.domain.models.service_order import ServiceOrder
from app.domain.models.ticket import Ticket
from app.domain.models.ticket_history import TicketHistory
from app.domain.models.usuario import Usuario
from app.domain.models.workstation import Workstation
from app.domain.models.collection import Collection
from app.domain.models.collection_attempt import CollectionAttempt
from app.domain.models.registration_request import RegistrationRequest
from app.domain.models.case_configuration import CaseConfiguration
from app.domain.models.asset_disposal import AssetDisposal
from app.domain.models.google_oidc_attempt import GoogleOIDCAttempt, GoogleOIDCLocalSession
from app.domain.models.access_request import AccessRequest
from app.domain import retention  # noqa: F401  (registers physical-delete guards)

__all__ = [
    "AccessRequest",
    "AssetDisposal",
    "GoogleOIDCAttempt",
    "GoogleOIDCLocalSession",
    "ServiceOrderClassificationChange",
    "ServiceOrderEvidence",
    "ServiceOrderAttendance",
    "Collection",
    "CollectionAttempt",
    "RegistrationRequest",
    "CaseConfiguration",
    "ComputerCase",
    "ComputerCaseAllocation",
    "ITAssetMixin",
    "Laboratory",
    "Monitor",
    "MonitorAllocation",
    "ProblemType",
    "ServiceOrder",
    "Ticket",
    "TicketHistory",
    "Usuario",
    "Workstation",
]
