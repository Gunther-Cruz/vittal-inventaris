from collections.abc import Mapping
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from app.domain.enums import DisplayConnection, OperationalStatus, PerfilUsuario
from app.domain.ram import has_mixed_memory_values
from app.domain.models import (
    ComputerCase,
    ComputerCaseAllocation,
    Laboratory,
    Monitor,
    MonitorAllocation,
    Usuario,
    Workstation,
)
from app.extensions import db
from app.repositories.computer_case_allocation_repository import ComputerCaseAllocationRepository
from app.repositories.computer_case_repository import ComputerCaseRepository
from app.repositories.case_configuration_repository import CaseConfigurationRepository
from app.repositories.laboratory_repository import LaboratoryRepository
from app.repositories.monitor_allocation_repository import MonitorAllocationRepository
from app.repositories.monitor_repository import MonitorRepository
from app.repositories.ticket_repository import TicketRepository
from app.repositories.workstation_repository import WorkstationRepository
from app.transactions import atomic_service_operation
from app.services.allocation_errors import (
    AllocationConflictError,
    WorkstationOccupiedError,
    translate_allocation_conflict,
)
from app.services.asset_field_errors import AssetFieldError, translate_identifier_conflict
from app.services.service_authorization import require_actor
from app.services.asset_disposal_service import AssetDisposalService
from app.domain.field_limits import (
    ASSET_TAG_MAX, BATCH_MAX, LABORATORY_CODE_MAX, LABORATORY_NAME_MAX, LABORATORY_PAVILION_MAX,
    MANUFACTURER_MAX, MODEL_MAX, SCREEN_SIZE_MAX, SERIAL_NUMBER_MAX, WORKSTATION_CODE_MAX,
)


# ESTOQUE E ESTRUTURA FÍSICA: laboratórios, estações, gabinetes, monitores e movimentações.
class InventoryService:
    """Use cases for physical structure, inventory, movements, and asset lifecycle."""

    ASSIGNED_STATUS_CHANGE_MESSAGE = (
        "Assigned assets must have their status changed through unassignment or service order."
    )
    MANUAL_STATUS_CHANGE_MESSAGE = (
        "Asset status must be changed through assignment, unassignment, or service order."
    )
    WORKSTATION_MAP_COLUMNS = 4
    COMPUTER_CASE_ADMINISTRATIVE_FIELDS = frozenset({"serial_number", "batch", "notes"})
    COMPUTER_CASE_TRANSPORT_FIELDS = frozenset({"csrf_token"})
    MONITOR_EDITABLE_FIELDS = frozenset({"model"})
    MONITOR_TRANSPORT_FIELDS = frozenset({"csrf_token"})
    FIXED_MONITOR_MESSAGE = (
        "Depois do cadastro, apenas o modelo do monitor pode ser corrigido. "
        "Reparos são feitos na ordem de serviço e a substituição do monitor, pela movimentação."
    )
    # Authorization matrix of 2026-11-20, re-checked against the persisted user
    # inside every writing use case so that it also holds outside the routes.
    STRUCTURE_ROLES = (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR)
    ASSET_ROLES = (PerfilUsuario.TECNICO,)
    INVALID_ACTIVITY_MESSAGE = "Informe um valor de atividade válido (verdadeiro ou falso). A situação não foi alterada."
    WORKSTATION_EDITABLE_FIELDS = frozenset({"notes", "code"})  # "code" accepted only if unchanged
    WORKSTATION_TRANSPORT_FIELDS = frozenset({"csrf_token"})
    FIXED_WORKSTATION_MESSAGE = (
        "A estação é um posto físico fixo: código, laboratório e posição não podem ser alterados na edição comum."
    )
    OCCUPIED_WORKSTATION_MESSAGE = (
        "A estação está ocupada. Retire ou realoque o gabinete e o monitor antes de arquivá-la."
    )

    # Recebe os repositórios (ou cria os padrões) usados pelo serviço.
    def __init__(
        self,
        laboratory_repository: LaboratoryRepository | None = None,
        workstation_repository: WorkstationRepository | None = None,
        computer_case_repository: ComputerCaseRepository | None = None,
        monitor_repository: MonitorRepository | None = None,
        computer_case_allocation_repository: ComputerCaseAllocationRepository | None = None,
        monitor_allocation_repository: MonitorAllocationRepository | None = None,
        case_configuration_repository: CaseConfigurationRepository | None = None,
        ticket_repository: TicketRepository | None = None,
    ) -> None:
        self.laboratory_repository = laboratory_repository or LaboratoryRepository()
        self.workstation_repository = workstation_repository or WorkstationRepository()
        self.computer_case_repository = computer_case_repository or ComputerCaseRepository()
        self.monitor_repository = monitor_repository or MonitorRepository()
        self.computer_case_allocation_repository = (
            computer_case_allocation_repository or ComputerCaseAllocationRepository()
        )
        self.monitor_allocation_repository = monitor_allocation_repository or MonitorAllocationRepository()
        self.case_configuration_repository = case_configuration_repository or CaseConfigurationRepository()
        self.ticket_repository = ticket_repository or TicketRepository()

    # -------------------------------------------------------------------------
    # Laboratories
    # -------------------------------------------------------------------------

    # Cadastra um laboratório; o código não pode se repetir.
    def create_laboratory(self, data: Mapping[str, object], actor=None) -> Laboratory:
        require_actor(actor, self.STRUCTURE_ROLES)
        laboratory = self._build_laboratory(data)
        if self.laboratory_repository.find_by_code(laboratory.code) is not None:
            raise AssetFieldError("code", "Código: já existe um laboratório com este código.")

        return self.laboratory_repository.save(laboratory)

    # Edita os dados do laboratório, mantendo o código único.
    @atomic_service_operation
    def update_laboratory(self, laboratory: Laboratory, data: Mapping[str, object], actor=None) -> Laboratory:
        require_actor(actor, self.STRUCTURE_ROLES)
        code, name, pavilion = self._laboratory_texts(data)
        existing = self.laboratory_repository.find_by_code(code)
        if existing is not None and existing.id != laboratory.id:
            raise AssetFieldError("code", "Código: já existe um laboratório com este código.")
        notes = self._normalize_optional_text(data.get("notes", ""))
        laboratory.code = code
        laboratory.name = name
        laboratory.pavilion = pavilion
        laboratory.notes = notes
        return self.laboratory_repository.commit(laboratory)

    # Ativa ou desativa o laboratório; o registro nunca é apagado.
    @atomic_service_operation
    def set_laboratory_status(self, laboratory: Laboratory, active: bool, actor=None) -> Laboratory:
        """Deactivate or reactivate a laboratory; its record is always retained.

        The row lock serializes this change with allocations, which hold the
        same row in shared mode while they check that the laboratory is active.
        """
        require_actor(actor, self.STRUCTURE_ROLES)
        if not isinstance(active, bool):
            raise ValueError(self.INVALID_ACTIVITY_MESSAGE)
        locked = self.laboratory_repository.lock_for_update(laboratory.id)
        if locked is None:
            raise ValueError("Laboratório não encontrado.")
        locked.active = active
        return self.laboratory_repository.commit(locked)

    # Lista todos os laboratórios (telas internas).
    def list_laboratories(self) -> list[Laboratory]:
        return self.laboratory_repository.list_all()

    # Lista só os laboratórios ativos (tela pública do chamado).
    def list_public_laboratories(self) -> list[Laboratory]:
        return self.laboratory_repository.list_active()

    # Busca um laboratório pelo id.
    def get_laboratory(self, laboratory_id: int) -> Laboratory:
        laboratory = self.laboratory_repository.find_by_id(laboratory_id)
        if laboratory is None:
            raise LookupError("Laboratory not found.")

        return laboratory

    # Lê e valida código, nome e pavilhão do laboratório.
    def _laboratory_texts(self, data: Mapping[str, object]) -> tuple[str, str, str]:
        """Required laboratory texts, within the column limits (80/160/80)."""
        return (
            self._checked_text(data.get("code", ""), "code", "Código", LABORATORY_CODE_MAX, uppercase=True),
            self._checked_text(data.get("name", ""), "name", "Nome", LABORATORY_NAME_MAX),
            self._checked_text(data.get("pavilion", ""), "pavilion", "Pavilhão", LABORATORY_PAVILION_MAX),
        )

    # Monta o laboratório novo a partir do formulário; ele nasce ativo.
    def _build_laboratory(self, data: Mapping[str, object]) -> Laboratory:
        code, name, pavilion = self._laboratory_texts(data)
        return Laboratory(
            code=code,
            name=name,
            pavilion=pavilion,
            active=True,
            notes=self._normalize_optional_text(data.get("notes", "")),
        )

    # -------------------------------------------------------------------------
    # Workstations
    # -------------------------------------------------------------------------

    # Cadastra uma estação no laboratório; o código não pode se repetir no mesmo laboratório.
    def create_workstation(self, laboratory: Laboratory, data: Mapping[str, object], actor=None) -> Workstation:
        require_actor(actor, self.STRUCTURE_ROLES)
        workstation = self._build_workstation(laboratory, data)
        if self.workstation_repository.find_by_code_in_laboratory(laboratory.id, workstation.code):
            raise AssetFieldError("code", "Código: já existe uma estação com este código neste laboratório.")

        return self.workstation_repository.save(workstation)

    # Edita a estação: só as observações mudam, porque a estação é um posto físico fixo.
    def update_workstation(self, workstation: Workstation, data: Mapping[str, object], actor=None) -> Workstation:
        """Common edition changes only the notes: a workstation is a fixed physical post.

        Code, laboratory and the calculated map position keep the identity that
        movement records and tickets reference, so they cannot be edited here.
        Creation and archiving are separate operations and are not affected.
        """
        require_actor(actor, self.STRUCTURE_ROLES)
        if set(data) - self.WORKSTATION_EDITABLE_FIELDS - self.WORKSTATION_TRANSPORT_FIELDS:
            raise ValueError(self.FIXED_WORKSTATION_MESSAGE)
        if "code" in data and str(data["code"]).strip().upper() != workstation.code:
            raise ValueError(self.FIXED_WORKSTATION_MESSAGE)
        workstation.notes = self._normalize_optional_text(data.get("notes", ""))
        return self.workstation_repository.commit(workstation)

    # ARQUIVA OU REATIVA A ESTAÇÃO. O registro nunca é apagado.
    @atomic_service_operation
    def set_workstation_status(self, workstation: Workstation, active: bool, actor=None) -> Workstation:
        """Archive (active=False) or reactivate a workstation, retaining its record.

        Archiving is the only way a workstation leaves use, even if it was never
        used, and it requires the case and monitor to be withdrawn first. The
        station row lock is the one allocations take, so an allocation and an
        archive of the same station cannot both succeed.
        """
        require_actor(actor, self.STRUCTURE_ROLES)
        if not isinstance(active, bool):
            raise ValueError(self.INVALID_ACTIVITY_MESSAGE)
        locked = self.workstation_repository.lock_for_allocation(workstation.id)
        if locked is None:
            raise ValueError("Estação não encontrada.")
        # Estação com gabinete ou monitor não pode ser arquivada: primeiro é preciso retirar os ativos.
        if not active and (
            locked.current_computer_case_id is not None
            or locked.current_monitor_id is not None
            or self.computer_case_allocation_repository.find_active_by_workstation(locked.id) is not None
            or self.monitor_allocation_repository.find_active_by_workstation(locked.id) is not None
        ):
            raise WorkstationOccupiedError(self.OCCUPIED_WORKSTATION_MESSAGE)
        # Para reativar a estação, o laboratório dela precisa estar ativo.
        if active and not locked.active:
            # Same lock order as an allocation (station, then laboratory in shared
            # mode): a concurrent laboratory deactivation waits for this change.
            laboratory = self.laboratory_repository.lock_for_share(locked.laboratory_id)
            if laboratory is None or not laboratory.active:
                raise ValueError("O laboratório desta estação está desativado. Reative o laboratório antes de reativar a estação.")
        locked.active = active
        return self.workstation_repository.commit(locked)

    # Lista as estações de um laboratório (opcionalmente com o gabinete e o monitor atuais).
    def list_workstations_by_laboratory(
        self, laboratory: Laboratory, *, include_bindings: bool = False,
    ) -> list[Workstation]:
        if include_bindings:
            return self.workstation_repository.list_by_laboratory(laboratory.id, include_bindings=True)
        return self.workstation_repository.list_by_laboratory(laboratory.id)

    # Lista as estações ativas para a tela pública; laboratório inativo não mostra nenhuma.
    def list_public_workstations_by_laboratory(self, laboratory: Laboratory) -> list[Workstation]:
        if not laboratory.active:
            return []

        return self.workstation_repository.list_active_by_laboratory(laboratory.id)

    # Ids das estações com chamado aberto (para destacar no mapa).
    def list_workstation_ids_with_open_problems(self, laboratory: Laboratory) -> set[int]:
        return self.ticket_repository.list_workstation_ids_with_open_problems(laboratory.id)

    # Busca uma estação pelo id.
    def get_workstation(self, workstation_id: int) -> Workstation:
        workstation = self.workstation_repository.find_by_id(workstation_id)
        if workstation is None:
            raise LookupError("Workstation not found.")

        return workstation

    # Monta a estação nova, já com a posição no mapa.
    def _build_workstation(self, laboratory: Laboratory, data: Mapping[str, object]) -> Workstation:
        map_position_x, map_position_y = self._calculate_next_workstation_position(laboratory)
        return Workstation(
            laboratory_id=laboratory.id,
            code=self._checked_text(data.get("code", ""), "code", "Código", WORKSTATION_CODE_MAX, uppercase=True),
            map_position_x=map_position_x,
            map_position_y=map_position_y,
            active=True,
            notes=self._normalize_optional_text(data.get("notes", "")),
        )

    # Calcula a próxima posição no mapa, preenchendo linhas de 4 colunas.
    def _calculate_next_workstation_position(self, laboratory: Laboratory) -> tuple[int, int]:
        workstations = self.workstation_repository.list_by_laboratory(laboratory.id)
        next_index = len(workstations)
        x = (next_index % self.WORKSTATION_MAP_COLUMNS) + 1
        y = (next_index // self.WORKSTATION_MAP_COLUMNS) + 1
        return x, y

    # -------------------------------------------------------------------------
    # Computer cases
    # -------------------------------------------------------------------------

    # Cadastro direto de gabinete é bloqueado: o gabinete só entra pela coleta (cadastro inicial).
    @atomic_service_operation
    def create_computer_case(self, data: Mapping[str, object]) -> ComputerCase:
        raise ValueError('Importe uma coleta e confirme sua solicitação de cadastro; cadastro direto de gabinete não é permitido.')

    # Edita os dados administrativos do gabinete (série, lote e observações).
    @atomic_service_operation
    @translate_identifier_conflict
    def update_computer_case(
        self,
        computer_case: ComputerCase,
        data: Mapping[str, object],
        actor=None,
    ) -> ComputerCase:
        require_actor(actor, self.ASSET_ROLES)
        self._reject_manual_operational_status(data)
        # Admission happens in the outer guard before locking/querying. Lock
        # the case first, then recheck versions in this write transaction, even
        # if the GET rendered a legacy form before a confirmation appeared.
        computer_case = self.computer_case_repository.lock_for_update(computer_case.id)
        if computer_case is None:
            raise ValueError("Computer case no longer exists. Refresh and try again.")
        # Gabinete descartado não pode mais ser editado.
        AssetDisposalService().require_eligible('COMPUTER_CASE', computer_case.id)
        return self._update_computer_case_administration(computer_case, data)

    # Aplica a edição: só série, lote e observações; o hardware vem da coleta, não do formulário.
    def _update_computer_case_administration(
        self, computer_case: ComputerCase, data: Mapping[str, object],
    ) -> ComputerCase:
        allowed = self.COMPUTER_CASE_ADMINISTRATIVE_FIELDS | self.COMPUTER_CASE_TRANSPORT_FIELDS
        if set(data) - allowed:
            raise ValueError(
                "A confirmed configuration exists. Only serial number, batch and notes can be edited here."
            )
        # Explicit empty/None clears the optional field; omitted fields remain
        # unchanged. Validate the candidate serial before any tracked mutation.
        values = {
            name: self._normalize_optional_text(
                data[name] if data[name] is not None else "", uppercase=name == "serial_number",
            )
            for name in self.COMPUTER_CASE_ADMINISTRATIVE_FIELDS if name in data
        }
        serial = values.get("serial_number", computer_case.serial_number)
        for name, label, limit in (("serial_number", "Número de série", SERIAL_NUMBER_MAX), ("batch", "Lote", BATCH_MAX)):
            value = values.get(name)
            if value is not None and ("\x00" in value or any(0xD800 <= ord(c) <= 0xDFFF for c in value)):
                raise AssetFieldError(name, f"{label}: contém caracteres inválidos.")
            if value is not None and len(value) > limit:
                raise AssetFieldError(name, f"{label}: no máximo {limit} caracteres (informado: {len(value)}).")
        # O número de série não pode se repetir em outro gabinete.
        existing = self.computer_case_repository.find_by_serial_number(serial)
        if existing is not None and existing.id != computer_case.id:
            raise AssetFieldError("serial_number", "Serial number already exists.")
        for name, value in values.items():
            setattr(computer_case, name, value)
        return self.computer_case_repository.commit(computer_case)

    # Diz se o gabinete já tem configuração confirmada (versão 1 ou maior).
    def has_confirmed_computer_case_configuration(self, computer_case: ComputerCase) -> bool:
        # Resolving an expired ORM identity can itself trigger autoflush before
        # entering the repository. Keep that lazy load read-only as well.
        with db.session.no_autoflush:
            return self.case_configuration_repository.exists_for_computer_case(computer_case.id)

    # Diz se há uma coleta esperando a revisão do técnico para este gabinete.
    def has_pending_computer_case_review(self, computer_case: ComputerCase) -> bool:
        return self.case_configuration_repository.has_pending_review(computer_case.id)

    # Junta a configuração atual e o histórico de versões para a tela do gabinete.
    def get_computer_case_configuration_details(self, computer_case: ComputerCase) -> dict[str, object]:
        with db.session.no_autoflush:
            current = self.case_configuration_repository.find_current_by_computer_case(computer_case.id)
            if current is None:
                return {"current": None, "history": [], "memory_bytes": None, "storage_bytes": None}
            modules = current["memory_modules"]
            stored_case = self.case_configuration_repository.case_snapshot(computer_case.id)
            return {
                "current": current,
                "history": self.case_configuration_repository.list_by_computer_case(computer_case.id),
                "memory_bytes": current["memory_bytes"],
                "ram_manufacturers_mixed": has_mixed_memory_values(modules, "fabricante"),
                "ram_frequencies_mixed": has_mixed_memory_values(modules, "frequencia_hz"),
                "storage_bytes": self.case_configuration_repository.storage_capacity(current["configuration_id"]),
                "cpu_details": self.case_configuration_repository.observation_snapshot(stored_case['cpu_details_collection_id'])
                    if stored_case and stored_case['cpu_details_collection_id'] else None,
                "motherboard_details": self.case_configuration_repository.observation_snapshot(stored_case['motherboard_details_collection_id'])
                    if stored_case and stored_case['motherboard_details_collection_id'] else None,
            }

    # Mudar o status à mão é bloqueado: ele muda pela alocação, pela retirada ou pela OS.
    def set_computer_case_status(
        self,
        computer_case: ComputerCase,
        operational_status: object,
    ) -> ComputerCase:
        raise ValueError(self.MANUAL_STATUS_CHANGE_MESSAGE)

    # Para a listagem: onde cada gabinete está e o resumo da configuração.
    def get_computer_case_list_details(self, computer_cases: list[ComputerCase]):
        case_ids = [computer_case.id for computer_case in computer_cases]
        return (
            self.computer_case_allocation_repository.list_active_locations(case_ids),
            self.case_configuration_repository.list_current_summaries(case_ids),
        )

    # Lista todos os gabinetes.
    def list_computer_cases(self) -> list[ComputerCase]:
        return self.computer_case_repository.list_all()

    # Busca um gabinete pelo número de patrimônio.
    def find_computer_case_by_asset_tag(self, asset_tag: str) -> ComputerCase | None:
        return self.computer_case_repository.find_by_asset_tag(asset_tag)

    # Gabinetes que podem ser alocados: funcionais, desalocados e não descartados.
    def list_available_computer_cases(self) -> list[ComputerCase]:
        # Two set queries instead of one allocation lookup per asset (was N+1).
        disposed = AssetDisposalService().repository.disposed_ids('COMPUTER_CASE')
        allocated = self.computer_case_allocation_repository.list_active_computer_case_ids()
        return [
            computer_case
            for computer_case in self.computer_case_repository.list_all()
            if computer_case.id not in disposed and computer_case.operational_status == OperationalStatus.FUNCIONAL_DESALOCADO
            and computer_case.id not in allocated
        ]

    # Ids dos gabinetes alocados agora.
    def list_assigned_computer_case_ids(self) -> set[int]:
        return self.computer_case_allocation_repository.list_active_computer_case_ids()

    # Busca um gabinete pelo id.
    def get_computer_case(self, computer_case_id: int) -> ComputerCase:
        computer_case = self.computer_case_repository.find_by_id(computer_case_id)
        if computer_case is None:
            raise LookupError("Computer case not found.")

        return computer_case

    # -------------------------------------------------------------------------
    # Monitors
    # -------------------------------------------------------------------------

    # Cadastra um monitor (feito à mão, ao contrário do gabinete); patrimônio e série não se repetem.
    @atomic_service_operation
    @translate_identifier_conflict
    def create_monitor(self, data: Mapping[str, object], actor=None) -> Monitor:
        require_actor(actor, self.ASSET_ROLES)
        self._reject_manual_operational_status(data)
        monitor = self._build_monitor(data)
        self._ensure_unique_monitor_identifiers(monitor)
        return self.monitor_repository.save(monitor)

    # Edita o monitor: depois do cadastro só o modelo pode ser corrigido.
    @atomic_service_operation
    def update_monitor(self, monitor: Monitor, data: Mapping[str, object], actor=None) -> Monitor:
        """After registration only the model can be corrected.

        Every other registration field is refused here, so the rule also holds
        for requests that bypass the form. Repair belongs to the service order
        and replacing the whole monitor belongs to the movement flow.
        """
        require_actor(actor, self.ASSET_ROLES)
        self._reject_manual_operational_status(data)
        if set(data) - self.MONITOR_EDITABLE_FIELDS - self.MONITOR_TRANSPORT_FIELDS:
            raise ValueError(self.FIXED_MONITOR_MESSAGE)
        model = self._checked_text(data.get("model", ""), "model", "Modelo", MODEL_MAX)
        monitor = AssetDisposalService().lock_eligible('MONITOR', monitor.id)
        monitor.model = model
        return self.monitor_repository.commit(monitor)

    # Mudar o status do monitor à mão é bloqueado, como no gabinete.
    def set_monitor_status(self, monitor: Monitor, operational_status: object) -> Monitor:
        raise ValueError(self.MANUAL_STATUS_CHANGE_MESSAGE)

    # Lista todos os monitores.
    def list_monitors(self) -> list[Monitor]:
        return self.monitor_repository.list_all()

    # Monitores que podem ser alocados: funcionais, desalocados e não descartados.
    def list_available_monitors(self) -> list[Monitor]:
        disposed = AssetDisposalService().repository.disposed_ids('MONITOR')
        allocated = self.monitor_allocation_repository.list_active_monitor_ids()
        return [
            monitor
            for monitor in self.monitor_repository.list_all()
            if monitor.id not in disposed and monitor.operational_status == OperationalStatus.FUNCIONAL_DESALOCADO
            and monitor.id not in allocated
        ]

    # Ids dos monitores alocados agora.
    def list_assigned_monitor_ids(self) -> set[int]:
        return self.monitor_allocation_repository.list_active_monitor_ids()

    # Busca um monitor pelo id.
    def get_monitor(self, monitor_id: int) -> Monitor:
        monitor = self.monitor_repository.find_by_id(monitor_id)
        if monitor is None:
            raise LookupError("Monitor not found.")

        return monitor

    # Monta o monitor novo; ele nasce "funcional desalocado".
    def _build_monitor(self, data: Mapping[str, object]) -> Monitor:
        return Monitor(
            **self._prepare_monitor_data(data),
            operational_status=OperationalStatus.FUNCIONAL_DESALOCADO,
        )

    # Valida cada campo do formulário do monitor dentro do limite da coluna.
    def _prepare_monitor_data(self, data: Mapping[str, object]) -> dict[str, object]:
        values = {}
        # Limits are checked on the value that will be stored (upper-casing can
        # lengthen text), before anything is written, and name the field.
        values["asset_tag"] = self._checked_text(
            data.get("asset_tag", ""), "asset_tag", "Patrimônio", ASSET_TAG_MAX, uppercase=True,
        )
        values["serial_number"] = self._checked_text(
            data.get("serial_number", ""), "serial_number", "Número de série", SERIAL_NUMBER_MAX,
            required=False, uppercase=True,
        )
        values["manufacturer"] = self._checked_text(
            data.get("manufacturer", ""), "manufacturer", "Fabricante", MANUFACTURER_MAX,
        )
        values["model"] = self._checked_text(data.get("model", ""), "model", "Modelo", MODEL_MAX)
        values["screen_size_inches"] = self._normalize_screen_size(data.get("screen_size_inches", ""))
        values["display_connection"] = self._normalize_display_connection(data.get("display_connection", ""))
        values["notes"] = self._normalize_optional_text(data.get("notes", ""))
        return values

    # Confere que patrimônio e número de série não se repetem em outro monitor.
    def _ensure_unique_monitor_identifiers(self, monitor: Monitor) -> None:
        existing_asset = self.monitor_repository.find_by_asset_tag(monitor.asset_tag)
        if existing_asset is not None and existing_asset.id != monitor.id:
            raise AssetFieldError("asset_tag", "Asset tag already exists.")

        existing_serial = self.monitor_repository.find_by_serial_number(monitor.serial_number)
        if existing_serial is not None and existing_serial.id != monitor.id:
            raise AssetFieldError("serial_number", "Serial number already exists.")

    # -------------------------------------------------------------------------
    # Current bindings and movements
    # -------------------------------------------------------------------------

    # ALOCA UM GABINETE NA ESTAÇÃO (movimentação de entrada).
    @atomic_service_operation
    @translate_allocation_conflict
    def assign_computer_case_to_workstation(
        self,
        computer_case: ComputerCase,
        workstation: Workstation,
        technician: Usuario,
        data: Mapping[str, object],
    ) -> ComputerCaseAllocation:
        actor = require_actor(technician, self.ASSET_ROLES)
        # Trava o gabinete e a estação, para que duas operações não aloquem ao mesmo tempo; gabinete descartado é recusado.
        computer_case = AssetDisposalService().lock_eligible('COMPUTER_CASE', computer_case.id)
        workstation = self.workstation_repository.lock_for_allocation(workstation.id)
        if workstation is None:
            raise ValueError('Estação não encontrada.')
        # Regras: estação e laboratório ativos, gabinete funcional desalocado, estação sem gabinete e gabinete sem outra alocação.
        self._ensure_can_assign_asset_to_workstation(workstation, computer_case, "computer case")
        if workstation.current_computer_case_id is not None:
            raise ValueError("Workstation already has a computer case.")
        if self.computer_case_allocation_repository.find_active_by_computer_case(computer_case.id):
            raise ValueError("Computer case already has an active allocation.")

        # Grava a movimentação (quem, quando e motivo), liga o gabinete à estação e muda o status para "em funcionamento".
        allocation = ComputerCaseAllocation(
            computer_case_id=computer_case.id,
            workstation_id=workstation.id,
            technician_id=actor.id,
            movement_reason=self._normalize_movement_reason(data.get("movement_reason", "")),
            notes=self._normalize_optional_text(data.get("notes", "")),
        )
        workstation.current_computer_case = computer_case
        computer_case.operational_status = OperationalStatus.EM_FUNCIONAMENTO
        db.session.add(allocation)
        return self.computer_case_allocation_repository.commit(allocation)

    # RETIRA O GABINETE DA ESTAÇÃO (movimentação de saída).
    @atomic_service_operation
    @translate_allocation_conflict
    def unassign_computer_case_from_workstation(
        self,
        workstation: Workstation,
        technician: Usuario,
        data: Mapping[str, object],
        *,
        expected_allocation_id: int | None = None,
    ) -> ComputerCaseAllocation:
        actor = require_actor(technician, self.ASSET_ROLES)
        if workstation.current_computer_case_id is None or workstation.current_computer_case is None:
            self._require_current_allocation(expected_allocation_id is None)
            raise ValueError("Workstation has no computer case.")

        allocation = self.computer_case_allocation_repository.find_active_by_workstation(workstation.id)
        if allocation is None or allocation.computer_case_id != workstation.current_computer_case_id:
            self._require_current_allocation(expected_allocation_id is None)
            raise ValueError("Active computer case allocation not found.")
        if expected_allocation_id is not None:
            self._require_current_allocation(allocation.id == expected_allocation_id)

        # O técnico escolhe o novo status (funcional desalocado, em manutenção ou desativado); o motivo é obrigatório.
        new_status = self._normalize_unassignment_status(data.get("operational_status", ""))
        movement_reason = self._normalize_movement_reason(data.get("movement_reason", ""))
        notes = self._normalize_optional_text(data.get("notes", ""))
        allocation_id, asset_id, workstation_id = allocation.id, allocation.computer_case_id, workstation.id
        # Keep the exact identity read above. Share the asset-first order with
        # assignment and disposal, then let the existing predicates detect a
        # stale movement or slot without ever replacing that expected identity.
        AssetDisposalService().lock_eligible('COMPUTER_CASE', asset_id)
        # Fecha a alocação (data de fim, quem retirou e motivo), esvazia a estação e muda o status. Se algo mudou no meio, tudo é desfeito.
        # Do not dirty the old ORM snapshots. Each SQL predicate is checked by
        # the database; any mismatch raises inside the P1 B rollback boundary.
        # Closing the exact allocation first also protects a later reuse of A.
        with db.session.no_autoflush:
            self._require_current_allocation(self.computer_case_allocation_repository.close_if_open(
                allocation_id, asset_id, workstation_id, end_at=datetime.now(timezone.utc),
                withdrawal_technician_id=actor.id, withdrawal_reason=movement_reason, withdrawal_notes=notes,
            ))
            self._require_current_allocation(self.workstation_repository.clear_computer_case_if_current(
                workstation_id, asset_id, allocation_id,
            ))
            self._require_current_allocation(self.computer_case_repository.set_unassigned_status_if_operating(
                asset_id, new_status,
            ))
        return self.computer_case_allocation_repository.commit_unassignment(allocation)

    # ALOCA UM MONITOR NA ESTAÇÃO (mesmas regras do gabinete).
    @atomic_service_operation
    @translate_allocation_conflict
    def assign_monitor_to_workstation(
        self,
        monitor: Monitor,
        workstation: Workstation,
        technician: Usuario,
        data: Mapping[str, object],
    ) -> MonitorAllocation:
        actor = require_actor(technician, self.ASSET_ROLES)
        monitor = AssetDisposalService().lock_eligible('MONITOR', monitor.id)
        workstation = self.workstation_repository.lock_for_allocation(workstation.id)
        if workstation is None:
            raise ValueError('Estação não encontrada.')
        self._ensure_can_assign_asset_to_workstation(workstation, monitor, "monitor")
        if workstation.current_monitor_id is not None:
            raise ValueError("Workstation already has a monitor.")
        if self.monitor_allocation_repository.find_active_by_monitor(monitor.id):
            raise ValueError("Monitor already has an active allocation.")

        # Grava a movimentação do monitor e muda o status dele para "em funcionamento".
        allocation = MonitorAllocation(
            monitor_id=monitor.id,
            workstation_id=workstation.id,
            technician_id=actor.id,
            movement_reason=self._normalize_movement_reason(data.get("movement_reason", "")),
            notes=self._normalize_optional_text(data.get("notes", "")),
        )
        workstation.current_monitor = monitor
        monitor.operational_status = OperationalStatus.EM_FUNCIONAMENTO
        db.session.add(allocation)
        return self.monitor_allocation_repository.commit(allocation)

    # RETIRA O MONITOR DA ESTAÇÃO (mesmas regras do gabinete).
    @atomic_service_operation
    @translate_allocation_conflict
    def unassign_monitor_from_workstation(
        self,
        workstation: Workstation,
        technician: Usuario,
        data: Mapping[str, object],
        *,
        expected_allocation_id: int | None = None,
    ) -> MonitorAllocation:
        actor = require_actor(technician, self.ASSET_ROLES)
        if workstation.current_monitor_id is None or workstation.current_monitor is None:
            self._require_current_allocation(expected_allocation_id is None)
            raise ValueError("Workstation has no monitor.")

        allocation = self.monitor_allocation_repository.find_active_by_workstation(workstation.id)
        if allocation is None or allocation.monitor_id != workstation.current_monitor_id:
            self._require_current_allocation(expected_allocation_id is None)
            raise ValueError("Active monitor allocation not found.")
        if expected_allocation_id is not None:
            self._require_current_allocation(allocation.id == expected_allocation_id)

        new_status = self._normalize_unassignment_status(data.get("operational_status", ""))
        movement_reason = self._normalize_movement_reason(data.get("movement_reason", ""))
        notes = self._normalize_optional_text(data.get("notes", ""))
        allocation_id, asset_id, workstation_id = allocation.id, allocation.monitor_id, workstation.id
        AssetDisposalService().lock_eligible('MONITOR', asset_id)
        # Fecha a alocação, esvazia a estação e muda o status do monitor: tudo ou nada.
        # Mirror the case protocol without changing the independent slot or
        # assigning stale relationships that a later flush could write back.
        with db.session.no_autoflush:
            self._require_current_allocation(self.monitor_allocation_repository.close_if_open(
                allocation_id, asset_id, workstation_id, end_at=datetime.now(timezone.utc),
                withdrawal_technician_id=actor.id, withdrawal_reason=movement_reason, withdrawal_notes=notes,
            ))
            self._require_current_allocation(self.workstation_repository.clear_monitor_if_current(
                workstation_id, asset_id, allocation_id,
            ))
            self._require_current_allocation(self.monitor_repository.set_unassigned_status_if_operating(
                asset_id, new_status,
            ))
        return self.monitor_allocation_repository.commit_unassignment(allocation)

    # Erro de conflito: outra operação mudou a alocação ao mesmo tempo.
    @staticmethod
    def _require_current_allocation(matched: bool) -> None:
        if not matched:
            raise AllocationConflictError(
                "The allocation changed in another operation. Refresh and review before trying again."
            )

    # Histórico de onde o gabinete já esteve.
    def list_computer_case_allocations(self, computer_case: ComputerCase) -> list[ComputerCaseAllocation]:
        return self.computer_case_allocation_repository.list_by_computer_case(computer_case.id)

    # Histórico de onde o monitor já esteve.
    def list_monitor_allocations(self, monitor: Monitor) -> list[MonitorAllocation]:
        return self.monitor_allocation_repository.list_by_monitor(monitor.id)

    # Histórico dos gabinetes que passaram pela estação.
    def list_workstation_computer_case_allocations(
        self,
        workstation: Workstation,
    ) -> list[ComputerCaseAllocation]:
        return self.computer_case_allocation_repository.list_by_workstation(workstation.id)

    # Histórico dos monitores que passaram pela estação.
    def list_workstation_monitor_allocations(self, workstation: Workstation) -> list[MonitorAllocation]:
        return self.monitor_allocation_repository.list_by_workstation(workstation.id)

    # -------------------------------------------------------------------------
    # Upgrades and disposal
    # -------------------------------------------------------------------------

    # Asset lifecycle use cases will keep traceability by responsible technician.

    # -------------------------------------------------------------------------
    # Inventory queries
    # -------------------------------------------------------------------------

    # Analytical inventory queries must consume VITTAL PostgreSQL data.

    # Texto obrigatório: tira os espaços e recusa vazio.
    @staticmethod
    def _normalize_required_text(value: object, message: str) -> str:
        normalized = str(value).strip()
        if not normalized:
            raise ValueError(message)

        return normalized

    # Motivo da movimentação: obrigatório, com até 255 caracteres.
    @staticmethod
    def _normalize_movement_reason(value: object) -> str:
        reason = InventoryService._normalize_required_text(value, "Movement reason is required.")
        if len(reason) > 255:
            raise ValueError("Movement reason must have at most 255 characters.")
        return reason

    # Texto opcional: vazio vira None.
    @staticmethod
    def _normalize_optional_text(value: object, uppercase: bool = False) -> str | None:
        normalized = str(value).strip()
        if uppercase:
            normalized = normalized.upper()

        return normalized or None

    # Número inteiro opcional.
    @staticmethod
    def _normalize_optional_int(value: object, message: str = "Map positions must be integers.") -> int | None:
        normalized = str(value).strip()
        if not normalized:
            return None

        try:
            return int(normalized)
        except ValueError as exc:
            raise ValueError(message) from exc

    # Valida um texto: obrigatório (se for o caso), sem caracteres inválidos e dentro do limite da coluna.
    @staticmethod
    def _checked_text(
        value: object, field: str, label: str, limit: int, *, required: bool = True, uppercase: bool = False,
    ) -> str | None:
        """Trim, validate against the column limit and return the storable text."""
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise AssetFieldError(field, f"{label}: informe um texto.")
        text = value.strip()
        if uppercase:
            text = text.upper()
        if not text:
            if required:
                raise AssetFieldError(field, f"{label}: campo obrigatório.")
            return None
        if "\x00" in text or any(0xD800 <= ord(char) <= 0xDFFF for char in text):
            raise AssetFieldError(field, f"{label}: contém caracteres inválidos.")
        if len(text) > limit:
            raise AssetFieldError(field, f"{label}: no máximo {limit} caracteres (informado: {len(text)}).")
        return text

    # Valida o tamanho da tela (até 999,99 polegadas, com 2 casas).
    @staticmethod
    def _normalize_screen_size(value: object) -> Decimal | None:
        """Accept only what NUMERIC(5,2) can store: 0 < size <= 999.99, 2 decimals."""
        message = "Tamanho da tela: informe um número entre 0,01 e 999,99, com até duas casas decimais."
        text = str(value if value is not None else "").strip().replace(",", ".")
        if not text:
            return None
        try:
            number = Decimal(text)
        except InvalidOperation:
            raise AssetFieldError("screen_size_inches", message) from None
        if not number.is_finite() or number <= 0 or number > Decimal(str(SCREEN_SIZE_MAX)):
            raise AssetFieldError("screen_size_inches", message)
        if number != number.quantize(Decimal("0.01")):
            raise AssetFieldError("screen_size_inches", message)
        return number.quantize(Decimal("0.01"))

    # Número decimal opcional.
    @staticmethod
    def _normalize_optional_decimal(value: object, message: str) -> Decimal | None:
        normalized = str(value).strip().replace(",", ".")
        if not normalized:
            return None

        try:
            return Decimal(normalized)
        except InvalidOperation as exc:
            raise ValueError(message) from exc

    # Converte o texto no status operacional.
    @staticmethod
    def _normalize_operational_status(value: object) -> OperationalStatus:
        normalized = str(value).strip().upper()
        try:
            return OperationalStatus(normalized)
        except ValueError as exc:
            raise ValueError("Invalid operational status.") from exc

    # Status permitidos na retirada: funcional desalocado, em manutenção ou desativado.
    @staticmethod
    def _normalize_unassignment_status(value: object) -> OperationalStatus:
        status = InventoryService._normalize_operational_status(value)
        if status not in (
            OperationalStatus.FUNCIONAL_DESALOCADO,
            OperationalStatus.EM_MANUTENCAO,
            OperationalStatus.DESATIVADO,
        ):
            raise ValueError("Invalid unassignment status.")

        return status

    # Ativo fora de estação não pode estar "em funcionamento".
    @staticmethod
    def _ensure_unassigned_asset_status(status: OperationalStatus) -> None:
        if status == OperationalStatus.EM_FUNCIONAMENTO:
            raise ValueError("Unassigned assets cannot be in operation.")

    # Recusa formulário que tente mudar o status diretamente.
    def _reject_manual_operational_status(self, data: Mapping[str, object]) -> None:
        if "operational_status" in data:
            raise ValueError(self.MANUAL_STATUS_CHANGE_MESSAGE)

    # Confere que um gabinete "em funcionamento" está alocado.
    def _ensure_computer_case_status_is_consistent(self, computer_case: ComputerCase) -> None:
        active_allocation = self.computer_case_allocation_repository.find_active_by_computer_case(computer_case.id)
        if computer_case.operational_status == OperationalStatus.EM_FUNCIONAMENTO and active_allocation is None:
            raise ValueError("Computer case in operation must be assigned to a workstation.")

    # Confere que um monitor "em funcionamento" está alocado.
    def _ensure_monitor_status_is_consistent(self, monitor: Monitor) -> None:
        active_allocation = self.monitor_allocation_repository.find_active_by_monitor(monitor.id)
        if monitor.operational_status == OperationalStatus.EM_FUNCIONAMENTO and active_allocation is None:
            raise ValueError("Monitor in operation must be assigned to a workstation.")

    # Gabinete alocado não muda de status à mão; desalocado não pode ficar "em funcionamento".
    def _ensure_computer_case_status_change_is_allowed(
        self,
        computer_case: ComputerCase,
        requested_status: OperationalStatus,
    ) -> None:
        has_active_allocation = self._computer_case_has_active_allocation(computer_case)
        if has_active_allocation and requested_status != computer_case.operational_status:
            raise ValueError(self.ASSIGNED_STATUS_CHANGE_MESSAGE)

        if not has_active_allocation:
            self._ensure_unassigned_asset_status(requested_status)

    # Mesma regra para o monitor.
    def _ensure_monitor_status_change_is_allowed(
        self,
        monitor: Monitor,
        requested_status: OperationalStatus,
    ) -> None:
        has_active_allocation = self._monitor_has_active_allocation(monitor)
        if has_active_allocation and requested_status != monitor.operational_status:
            raise ValueError(self.ASSIGNED_STATUS_CHANGE_MESSAGE)

        if not has_active_allocation:
            self._ensure_unassigned_asset_status(requested_status)

    # Diz se o gabinete tem alocação ativa.
    def _computer_case_has_active_allocation(self, computer_case: ComputerCase) -> bool:
        if computer_case.id is None:
            return False

        return self.computer_case_allocation_repository.find_active_by_computer_case(computer_case.id) is not None

    # Diz se o monitor tem alocação ativa.
    def _monitor_has_active_allocation(self, monitor: Monitor) -> bool:
        if monitor.id is None:
            return False

        return self.monitor_allocation_repository.find_active_by_monitor(monitor.id) is not None

    # REGRAS PARA RECEBER UM ATIVO: estação ativa, laboratório ativo e ativo funcional desalocado.
    def _ensure_can_assign_asset_to_workstation(
        self,
        workstation: Workstation,
        asset: ComputerCase | Monitor,
        asset_label: str,
    ) -> None:
        if not workstation.active:
            raise ValueError("Inactive workstations cannot receive assets.")
        # Shared row lock: a concurrent deactivation waits for this allocation,
        # and an allocation that starts after it sees the new state.
        laboratory = self.laboratory_repository.lock_for_share(workstation.laboratory_id)
        if laboratory is None or not laboratory.active:
            raise ValueError("Inactive laboratories cannot receive assets.")
        if asset.operational_status != OperationalStatus.FUNCIONAL_DESALOCADO:
            raise ValueError(f"Only unassigned functional {asset_label}s can be assigned.")

    # Converte o tipo de conexão de vídeo do monitor.
    @staticmethod
    def _normalize_display_connection(value: object) -> DisplayConnection | None:
        normalized = str(value).strip().upper()
        if not normalized:
            return None

        try:
            return DisplayConnection(normalized)
        except ValueError as exc:
            raise ValueError("Invalid display connection.") from exc
