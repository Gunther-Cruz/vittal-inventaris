"""Persistence and current target context for explicit OS attendances."""
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import func, select
from app.domain.local_time import local_day_start_utc
from app.domain.models import AssetDisposal, ComputerCase, Monitor, Workstation, Laboratory, ServiceOrder, ServiceOrderAttendance
from app.extensions import db


# ACESSO AO BANCO: atendimentos das OS e histórico de manutenção.
class ServiceOrderAttendanceRepository:
    TARGETS = {'COMPUTER_CASE': (ComputerCase, 'computer_case_id'), 'MONITOR': (Monitor, 'monitor_id'),
               'WORKSTATION': (Workstation, 'workstation_id'), 'LABORATORY': (Laboratory, 'laboratory_id')}

    def find_by_id(self, identity):
        return db.session.get(ServiceOrderAttendance, identity, populate_existing=True)

    def case_ids(self, order_id):
        identities = set(db.session.scalars(select(ServiceOrderAttendance.computer_case_id)
            .where(ServiceOrderAttendance.service_order_id == order_id)))
        identities.add(db.session.scalar(select(ServiceOrder.computer_case_id).where(ServiceOrder.id == order_id)))
        return identities - {None}

    # Trava os gabinetes em ordem de id.
    def lock_cases(self, identities):
        for identity in sorted(identities):
            db.session.execute(select(ComputerCase).where(ComputerCase.id == identity).with_for_update()
                .execution_options(populate_existing=True)).scalar_one_or_none()

    # Trava os atendimentos da OS.
    def lock_attendances(self, order_id):
        return list(db.session.scalars(select(ServiceOrderAttendance).where(ServiceOrderAttendance.service_order_id == order_id)
            .order_by(ServiceOrderAttendance.id).with_for_update().execution_options(populate_existing=True)))

    def target(self, kind, identity):
        return db.session.get(self.TARGETS[kind][0], identity, populate_existing=True)

    # Alvos que podem ser escolhidos no atendimento.
    def target_choices(self, kind, *, include_disposed=False, identity=None, excluded_ids=()):
        model, field = self.TARGETS[kind]
        if kind == "LABORATORY":
            statement = select(
                model.id, model.code, model.name, model.pavilion, model.active,
            ).order_by(model.code)
        elif kind == "WORKSTATION":
            statement = select(
                model.id, model.code, model.active,
                Laboratory.code.label("laboratory_code"),
                Laboratory.name.label("laboratory_name"),
                Laboratory.active.label("laboratory_active"),
            ).select_from(model).join(
                Laboratory, model.laboratory_id == Laboratory.id,
            ).order_by(Laboratory.code, model.code)
        else:
            disposed_asset_id = getattr(AssetDisposal, field)
            workstation_asset_id = getattr(Workstation, f"current_{field}")
            statement = (
                select(
                    model.id, model.asset_tag, model.manufacturer, model.model, model.operational_status,
                    disposed_asset_id.is_not(None).label("disposed"),
                    Workstation.code.label("station_code"),
                    Laboratory.code.label("laboratory_code"),
                )
                .select_from(model)
                .outerjoin(AssetDisposal, disposed_asset_id == model.id)
                .outerjoin(Workstation, workstation_asset_id == model.id)
                .outerjoin(Laboratory, Workstation.laboratory_id == Laboratory.id)
                .order_by(model.asset_tag)
            )
            if not include_disposed:
                statement = statement.where(disposed_asset_id.is_(None))
        if identity is not None:
            statement = statement.where(model.id == identity)
        if excluded_ids:
            statement = statement.where(model.id.not_in(excluded_ids))
        with db.session.no_autoflush:
            return list(db.session.execute(statement).mappings())

    # Local registrado do alvo (laboratório e estação) no momento do atendimento.
    def context(self, kind, identity):
        target = self.target(kind, identity)
        if target is None:
            raise ValueError('Attendance target no longer exists.')
        station = None
        if kind == 'WORKSTATION':
            station = target
        elif kind in ('COMPUTER_CASE', 'MONITOR'):
            column = Workstation.current_computer_case_id if kind == 'COMPUTER_CASE' else Workstation.current_monitor_id
            station = db.session.scalar(select(Workstation).where(column == identity).execution_options(populate_existing=True))
        lab = self.target('LABORATORY', station.laboratory_id) if station else (target if kind == 'LABORATORY' else None)
        result = {}
        if lab:
            result.update(laboratorio_id=lab.id, laboratorio_nome=lab.name)
        if station:
            result.update(estacao_id=station.id, estacao_codigo=station.code)
        return result

    def add(self, attendance):
        db.session.add(attendance)

    @staticmethod
    def effective_context(context):
        """Context registered with the attendance, honouring its last complement."""
        chain = (context or {}).get('complementos')
        return chain[-1]['depois'] if chain else (context or {})

    # Busca no histórico de manutenção por alvo, local e período.
    def search_history(self, *, kind=None, identity=None, laboratory_id=None, workstation_id=None,
                       start=None, end=None):
        """Attendances combined by target, registered location and period.

        The period uses the completion instant, or the registration instant when
        the attendance is not completed. Location uses the context recorded with
        the attendance (plus its complement), not where the asset is today.
        """
        moment = func.coalesce(ServiceOrderAttendance.completed_at, ServiceOrderAttendance.registered_at)
        statement = select(ServiceOrderAttendance)
        if kind is not None and identity is not None:
            statement = statement.where(getattr(ServiceOrderAttendance, self.TARGETS[kind][1]) == identity)
        if start is not None:
            statement = statement.where(moment >= local_day_start_utc(start))
        # The last day the parser accepts (9999-12-31) has no "next day" to use
        # as an exclusive bound; every instant is already within it.
        if end is not None and end < date.max:
            statement = statement.where(moment < local_day_start_utc(end + timedelta(days=1)))
        rows = list(db.session.scalars(statement.order_by(moment, ServiceOrderAttendance.id)))
        if laboratory_id is not None or workstation_id is not None:
            def matches(row):
                context = self.effective_context(row.context)
                return ((laboratory_id is None or context.get('laboratorio_id') == laboratory_id)
                        and (workstation_id is None or context.get('estacao_id') == workstation_id))
            rows = [row for row in rows if matches(row)]
        return rows

    def history(self, kind, identity):
        column = getattr(ServiceOrderAttendance, self.TARGETS[kind][1])
        return list(db.session.scalars(select(ServiceOrderAttendance).where(column == identity)
            .order_by(ServiceOrderAttendance.registered_at, ServiceOrderAttendance.id)))
