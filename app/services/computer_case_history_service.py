"""Read cabinet history within the actor's existing inventory and OS access."""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone

from app.domain.enums import PerfilUsuario
from app.domain.local_time import local_day_start_utc
from app.repositories.computer_case_history_repository import ComputerCaseHistoryRepository
from app.security.permissions import can_view_asset_allocations, can_view_service_orders
from app.services.service_authorization import require_actor


@dataclass
class HistoryPage:
    asset: object
    topics: dict[str, str]
    subject: str
    start_date: str
    end_date: str
    events: list = field(default_factory=list)
    next_cursor: str | None = None
    error: str | None = None


class ComputerCaseHistoryService:
    PAGE_SIZE = 25

    def __init__(self):
        self.repository = ComputerCaseHistoryRepository()

    def history(self, case_id, user, query):
        actor = require_actor(user, (PerfilUsuario.TECNICO, PerfilUsuario.COORDENADOR))
        if not 0 < case_id <= 2_147_483_647:
            raise LookupError("Gabinete não encontrado.")
        asset = self.repository.case_summary(case_id)
        if asset is None:
            raise LookupError("Gabinete não encontrado.")

        topics = {}
        if can_view_asset_allocations(actor):
            topics["movimentacao"] = "Movimentações"
        if can_view_service_orders(actor):
            topics["manutencao"] = "Manutenção"
        topics["descarte"] = "Descarte"
        if actor.perfil == PerfilUsuario.TECNICO:
            topics.update(configuracao="Versões de configuração", coletas="Coletas e observações", decisoes="Decisões de revisão")

        subject = query.get("assunto", "")
        page = HistoryPage(
            asset, topics, subject if subject in topics else "",
            query.get("inicio", ""), query.get("fim", ""),
        )
        try:
            if subject and subject not in topics:
                raise ValueError("Selecione um assunto disponível.")
            start, stop = self._period(page.start_date, page.end_date)
            selected = (subject,) if subject else tuple(topics)
            cursor = self._cursor(query.get("antes", ""), selected)
        except ValueError as error:
            page.error = str(error)
            return page

        page.events, has_more = self.repository.events(case_id, selected, start, stop, cursor, self.PAGE_SIZE)
        if has_more:
            tail, _detail = page.events[-1]
            page.next_cursor = f"{tail.occurred_at.isoformat()}|{tail.kind}|{tail.event_id}"
        return page

    @staticmethod
    def _period(start, end):
        try:
            start_day = date.fromisoformat(start) if start else None
            end_day = date.fromisoformat(end) if end else None
            if (start_day and start_day.isoformat() != start) or (end_day and end_day.isoformat() != end):
                raise ValueError
            # Days are the institution's calendar days (America/Sao_Paulo); storage stays UTC.
            first = local_day_start_utc(start_day) if start_day else None
            # 9999-12-31 has no next day for the exclusive bound; no upper limit is needed then.
            stop = local_day_start_utc(end_day + timedelta(days=1)) if end_day and end_day < date.max else None
        except (ValueError, OverflowError):
            raise ValueError("Informe datas válidas para o período.") from None
        if first is not None and stop is not None and first >= stop:
            raise ValueError("A data inicial precisa ser igual ou anterior à data final.")
        return first, stop

    @staticmethod
    def _cursor(value, topics):
        if not value:
            return None
        kinds_by_topic = {
            "movimentacao": ("allocated", "removed"),
            "manutencao": ("attendance",),
            "descarte": ("disposal",),
            "configuracao": ("configuration", "review"),
            "coletas": ("collection",),
            "decisoes": ("review",),
        }
        allowed = {kind for topic in topics for kind in kinds_by_topic[topic]}
        try:
            if len(value) > 90:
                raise ValueError
            raw_instant, kind, raw_identity = value.split("|")
            instant = datetime.fromisoformat(raw_instant)
            identity = int(raw_identity)
            if kind not in allowed or instant.utcoffset() is None or not 0 < identity <= 2_147_483_647:
                raise ValueError
            return instant.astimezone(timezone.utc), kind, identity
        except (ValueError, OverflowError):
            raise ValueError("Página indisponível. Volte ao início do histórico.") from None
