"""Read-only proof of service continuity across confirmed configuration versions."""
from datetime import timezone
from app.domain.collection_comparison import compare_collection
from app.domain.collection_processing import (CONFIGURATION_FIELDS, configuration_report,
    comparison_algorithm_version, resolve_context_binding)
from app.domain.enums import CollectionReviewStatus
from app.repositories.case_configuration_repository import CaseConfigurationRepository
from app.repositories.collection_repository import CollectionRepository
from app.repositories.collection_processing_repository import CollectionProcessingRepository
from app.domain.collection_json import parse_report


class ConfigurationContinuityService:
    def __init__(self):
        self.repository = CaseConfigurationRepository()
        self.collections = CollectionRepository()

    @staticmethod
    def mapping(configuration):
        return {field: getattr(configuration, field) for field in CONFIGURATION_FIELDS}

    @staticmethod
    def utc(value):
        if value is None or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError('Continuity requires timezone-aware persisted timestamps.')
        return value.astimezone(timezone.utc)

    def evaluate(self, attendance, configuration, collection, groups):
        """No mutation/locks/commit. The caller owns an admitted R3 transaction.

        An ID ordering alone never proves continuity. Each intervening version
        needs its original approved source/decision, and each requested component
        must keep its confirmed state/period after the service's approved origin.
        """
        result = {'status': 'UNCERTAIN', 'reason': 'No approved origin chain proves component continuity.',
            'configuration_ids': [], 'components': sorted(groups)}
        if configuration.computer_case_id != attendance.computer_case_id or collection.computer_case_id != attendance.computer_case_id:
            result.update(status='INCOMPATIBLE', reason='Different computer case.')
            return result
        if configuration.id == attendance.reference_configuration_id:
            result.update(status='PROVEN', reason='The original confirmed reference is unchanged.', configuration_ids=[configuration.id])
            return result
        origin_id = attendance.divergence_source_collection_id
        if origin_id is None:
            # An approved link alone does not establish a transition. Count
            # only distinct origins that prove continuity for this observation.
            proofs = {}
            for link in CollectionProcessingRepository().evidences(attendance_ids=[attendance.id]):
                if link.compared_configuration_id != attendance.reference_configuration_id or not groups <= set(link.related_components):
                    continue
                candidate = self.collections.find_by_id(link.collection_id)
                if (candidate is None or candidate.computer_case_id != attendance.computer_case_id
                        or candidate.review_status != CollectionReviewStatus.APPROVED
                        or candidate.reference_configuration_id != link.compared_configuration_id
                        or not isinstance(candidate.association_context, dict)
                        or candidate.association_context.get('versao_comparacao') != link.comparison_version
                        or self.utc(collection.collected_at) <= self.utc(candidate.review_decided_at)):
                    continue
                proof = self.approved_origin_chain(candidate, configuration, groups)
                if proof['status'] == 'PROVEN':
                    proofs[candidate.id] = proof
            if len(proofs) == 1:
                return next(iter(proofs.values()))
            if proofs:
                result['reason'] = 'Multiple approved origin chains prove continuity for the requested component.'
            return result
        origin = self.collections.find_by_id(origin_id)
        if (origin is None or origin.computer_case_id != attendance.computer_case_id
                or origin.review_status != CollectionReviewStatus.APPROVED
                or origin.reference_configuration_id != attendance.reference_configuration_id):
            return result
        if self.utc(collection.collected_at) <= self.utc(origin.review_decided_at):
            result['reason'] = 'The observation is not later than the approved origin decision.'
            return result
        return self.approved_origin_chain(origin, configuration, groups)

    def approved_origin_chain(self, origin, configuration, groups):
        """Prove the approved origin against the current configuration under R3.

        This also serves late association of the origin itself. The separate
        time check in evaluate applies to subsequent observations, not to the
        collection that established the approved transition.
        """
        result = {'status': 'UNCERTAIN', 'reason': 'No approved origin chain proves component continuity.',
            'configuration_ids': [], 'components': sorted(groups)}
        if (not origin.is_valid or origin.computer_case_id != configuration.computer_case_id
                or origin.review_status != CollectionReviewStatus.APPROVED
                or origin.resulting_configuration_id is None
                or origin.resulting_configuration_id == origin.reference_configuration_id):
            return result
        versions = self.repository.versions(configuration.computer_case_id)
        base = next((row for row in versions if row.id == origin.reference_configuration_id), None)
        if base is None or configuration.version_number <= base.version_number:
            result.update(status='INCOMPATIBLE', reason='The compared configuration is not a proven successor.')
            return result
        chain = [row for row in versions if base.version_number <= row.version_number <= configuration.version_number]
        if not chain or chain[0].id != base.id or chain[-1].id != configuration.id:
            return result
        origin_seen = False
        for previous, current in zip(chain, chain[1:]):
            if current.version_number != previous.version_number + 1:
                return result
            source = self.collections.find_by_id(current.source_collection_id)
            if (source is None or not source.is_valid or source.computer_case_id != configuration.computer_case_id
                    or source.review_status != CollectionReviewStatus.APPROVED
                    or source.reference_configuration_id != previous.id or source.resulting_configuration_id != current.id
                    or source.review_decided_by_id != current.confirmed_by_id
                    or self.utc(source.review_decided_at) != self.utc(current.confirmed_at)):
                return result
            context = source.association_context
            if not isinstance(context, dict) or context.get('origem_configuracao_id') != previous.id:
                return result
            resolve_context_binding(context)
            version = comparison_algorithm_version(context['versao_comparacao'])
            comparison = compare_collection(self.mapping(previous), configuration_report(self.mapping(current)),
                algorithm_version=version)
            if not comparison['valid']:
                return result
            is_origin = source.id == origin.id and current.id == origin.resulting_configuration_id
            if is_origin:
                # The source that established this successor must actually
                # contain the state now claimed as this service's origin.
                parsed = parse_report(self.collections.report_text(origin.id))
                if parsed.errors:
                    return result
                observed = compare_collection(self.mapping(current), parsed.value, algorithm_version=version)
                if not observed['valid'] or any(observed['controlled'][group]['status'] != 'EQUAL' for group in groups):
                    return result
                for group, field in (('CPU', 'cpu_anchor_collection_id'),
                                     ('PLACA_MAE', 'motherboard_anchor_collection_id')):
                    if group in groups:
                        status = comparison['controlled'][group]['status']
                        if status not in ('EQUAL', 'DIFFERENT'):
                            return result
                        expected_anchor = origin.id if status == 'DIFFERENT' else getattr(previous, field)
                        if getattr(current, field) != expected_anchor:
                            return result
                origin_seen = True
            else:
                if any(comparison['controlled'][group]['status'] != 'EQUAL' for group in groups):
                    result['reason'] = 'An intervening confirmed change breaks continuity for the requested component.'
                    return result
                if ('CPU' in groups and previous.cpu_anchor_collection_id != current.cpu_anchor_collection_id
                        or 'PLACA_MAE' in groups and previous.motherboard_anchor_collection_id != current.motherboard_anchor_collection_id):
                    result['reason'] = 'An intervening confirmed component period breaks continuity.'
                    return result
        if origin_seen:
            result.update(status='PROVEN', reason='Approved origin/result chain preserves the requested component and period.',
                configuration_ids=[row.id for row in chain], source_collection_id=origin.id)
        return result
