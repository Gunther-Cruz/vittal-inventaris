"""Confirmed configuration reads and administrative writes, using real PostgreSQL.

Concurrency tests observe PostgreSQL blocking PIDs before releasing the other
transaction. They never use an elapsed sleep as evidence that a lock was taken.
"""
from copy import deepcopy
from datetime import timedelta
import json
import os
from pathlib import Path
import re
import threading
import time
import unittest
from unittest.mock import patch

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app import create_app
from app.domain.enums import (PerfilUsuario, CollectionOrigin, CollectionProfile,
                              CollectionProcessingStatus, CollectionReviewStatus)
from app.domain.models import CaseConfiguration, Collection, ComputerCase, Laboratory, Usuario
from app.extensions import db
from app.repositories.case_configuration_repository import CaseConfigurationRepository
from app.services.inventory_service import InventoryService
from tests.test_service_order_structures import seed_reference_rows, snapshot, STAMP


GIB = 1073741824
FROZEN_FIELDS = (
    "asset_tag", "manufacturer", "model", "processor_model", "processor_frequency_ghz",
    "motherboard_model", "installed_memory_gb", "memory_technology", "memory_speed_mhz",
    "memory_slots_total", "memory_slots_usage", "storage_description", "power_supply_description",
    "operating_system", "cpu_model", "memory_modules", "storage_devices", "bios_version",
    "unexpected", "operational_status",
)


def memory_report(modules):
    """Since 45e6c97bf2a3 a version reads its RAM occurrences from the origin receipt."""
    return {"dados": {"configuracao": {"memoria": {"modulos": deepcopy(modules)}}}}


def set_origin_modules(session, configuration, modules):
    origin = session.get(Collection, configuration.source_collection_id)
    origin.report = memory_report(modules)


def add_source_collection(session, identity, asset_tag, external_id, modules=None):
    source = Collection(external_collection_id=external_id, content_hash="c" * 64, asset_tag=asset_tag,
                        format_version=1, collected_at=STAMP + timedelta(hours=1), received_at=STAMP + timedelta(hours=1),
                        origin=CollectionOrigin.AGENT, profile=CollectionProfile.PASSIVE, is_valid=True,
                        processing_status=CollectionProcessingStatus.RECEIVED,
                        report=memory_report(modules) if modules is not None else {}, comparison_version=1,
                        controlled_signature="d" * 64, computer_case_id=identity)
    session.add(source)
    session.flush()
    return source


def seed_configuration_read_fixture():
    """Synthetic committed versions with duplicate component occurrences."""
    ids = seed_reference_rows()
    case = db.session.get(ComputerCase, ids["cases"][0])
    case.serial_number = "SERIAL-OLD"
    case.batch = "Batch old"
    case.notes = "Notes old"
    case.processor_model = "LEGACY-CPU-DO-NOT-USE"
    case.processor_frequency_ghz = 9.99
    case.motherboard_model = "LEGACY-BOARD-DO-NOT-USE"
    case.installed_memory_gb = 999
    case.storage_description = "LEGACY-STORAGE-DO-NOT-USE"
    case.operating_system = "LEGACY-OS-DO-NOT-USE"
    case.power_supply_model = "Independent legacy PSU"
    other = db.session.get(ComputerCase, ids["cases"][1])
    other.serial_number = "SERIAL-DUP"
    base = db.session.get(CaseConfiguration, ids["configurations"][0])
    base.cpu_model = "Confirmed CPU v1"
    modules = [{"slot": "SLOT-X", "fabricante": "Synthetic RAM", "modelo": "RAM-DUP",
                "capacidade_bytes": 4 * GIB, "frequencia_hz": 1333000000}] * 2
    source = add_source_collection(db.session, ids["cases"][0], "S10-1", "s106-v2", modules=modules)
    values = {attr.key: deepcopy(getattr(base, attr.key))
              for attr in sa.inspect(CaseConfiguration).column_attrs
              if attr.key not in ("id", "reported_memory_modules")}
    # Since b3e8d41c7a20 each version stores its own confirmed RAM summary.
    values.update(ram_manufacturer="Synthetic RAM", ram_total_capacity_bytes=8 * GIB, ram_frequency_hz=1333000000)
    values.update(version_number=2, source_collection_id=source.id, confirmed_at=STAMP + timedelta(hours=1),
                  cpu_model="Confirmed CPU v2", motherboard_model="Confirmed Board v2",
                  os_identifier="Confirmed OS", os_version="2",
                  storage_devices=[{"fabricante": "Synthetic disk", "modelo": "DISK-DUP", "tipo": "SSD",
                                    "capacidade_bytes": 128 * GIB, "firmware": "FW-SYNTH"}] * 3)
    current = CaseConfiguration(**values)
    db.session.add(current)
    # A received proposal is deliberately different; reads must not use it.
    pending = add_source_collection(db.session, ids["cases"][0], "S10-1", "s106-pending")
    pending.review_status = CollectionReviewStatus.PENDING
    pending.review_created_at = STAMP
    pending.reference_configuration_id = ids["configurations"][0]
    pending.different_components = ["CPU"]
    pending.controlled_proposal = {"cpu": {"modelo": "PENDING-DO-NOT-USE"}}
    pending.report = {"private_fixture": "RAW-REPORT-DO-NOT-USE"}
    db.session.commit()
    ids["current"] = current.id
    ids["legacy"] = ids["cases"][1]
    # This fixture remains confirmed too; create a third, genuinely legacy case.
    # Vigente: o gabinete não guarda mais CPU/memória; "legado" = gabinete sem configuração confirmada.
    legacy = ComputerCase(asset_tag="S106-LEGACY", manufacturer="Synthetic", model="Legacy model",
                          operational_status=other.operational_status)
    db.session.add(legacy)
    db.session.commit()
    ids["legacy"] = legacy.id
    db.session.remove()
    return ids


class ConfirmedComputerCaseConfigurationTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app("testing", env_file=None)
        self.context = self.app.app_context()
        self.context.push()
        self.addCleanup(self.context.pop)
        if db.engine.dialect.name != "postgresql":
            self.skipTest("PostgreSQL JSONB and row-lock contracts require the disposable PostgreSQL runner.")
        db.create_all()
        self.addCleanup(self.cleanup_database)
        self.ids = seed_configuration_read_fixture()
        # Vigente: serviços exigem ator persistido; cria o técnico de preparo já no início para os
        # instantâneos de antes/depois não registrarem a criação tardia dele.
        from tests._legacy_prep import _prep_actor
        _prep_actor()
        db.session.remove()
        self.service = InventoryService()
        self.observations = []

    def cleanup_database(self):
        directory = os.environ.get("VITTAL_CONFIGURATION_EVIDENCE")
        if directory:
            def sanitize(value):
                if isinstance(value, dict):
                    return {key: "<omitted>" if key == "senha_hash" else sanitize(item)
                            for key, item in value.items()}
                if isinstance(value, (list, tuple)):
                    return [sanitize(item) for item in value]
                return value
            (Path(directory) / (self._testMethodName + ".json")).write_text(
                json.dumps(sanitize(self.observations), indent=2, default=str), encoding="utf-8")
        db.session.remove()
        db.drop_all()

    def case(self, key="cases"):
        identity = self.ids[key][0] if key == "cases" else self.ids[key]
        return db.session.get(ComputerCase, identity)

    def durable_case(self, identity=None):
        with Session(db.engine) as reader:
            row = reader.get(ComputerCase, identity or self.ids["cases"][0])
            return {attr.key: getattr(row, attr.key) for attr in sa.inspect(ComputerCase).column_attrs}

    def login(self, role=PerfilUsuario.TECNICO):
        user = db.session.get(Usuario, self.ids["users"][0])
        user.perfil = role
        db.session.commit()
        client = self.app.test_client()
        with client.session_transaction() as session:
            session["_user_id"] = str(self.ids["users"][0])
            session["_fresh"] = True
        db.session.remove()
        # These tests keep an outer application context; clear Flask-Login's
        # request-user cache when deliberately switching synthetic clients.
        from flask import g
        g.pop("_login_user", None)
        g.pop("csrf_token", None)
        return client

    def token(self, client, path):
        response = client.get(path)
        self.assertEqual(200, response.status_code)
        return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', response.get_data(as_text=True)).group(1)

    def test_current_is_highest_version_history_order_and_independent_totals(self):
        before = snapshot()
        details = self.service.get_computer_case_configuration_details(self.case())
        self.assertEqual(2, details["current"]["version_number"])
        self.assertEqual("Confirmed CPU v2", details["current"]["cpu_model"])
        self.assertEqual([2, 1], [row["version_number"] for row in details["history"]])
        self.assertEqual(8 * GIB, details["memory_bytes"])
        self.assertEqual(384 * GIB, details["storage_bytes"])
        self.assertEqual(2, len(details["current"]["memory_modules"]))
        self.assertEqual(3, len(details["current"]["storage_devices"]))
        self.assertEqual(before, snapshot())
        self.observations.append({"current": dict(details["current"]), "history": [dict(r) for r in details["history"]],
                                  "memory_bytes": details["memory_bytes"], "storage_bytes": details["storage_bytes"],
                                  "read_only": True})

    def test_repository_projections_do_not_flush_or_return_dirty_orm_values(self):
        before = snapshot()
        # Load parents before dirtying either, avoiding fixture autoflush.
        case = self.case()
        row = db.session.get(CaseConfiguration, self.ids["current"])
        row.cpu_model = "UNCOMMITTED-DO-NOT-USE"
        case.notes = "Uncommitted caller note"
        transaction = db.session().get_transaction()
        with patch.object(db.session(), "flush", side_effect=AssertionError("Read must not flush")), \
             patch.object(db.session(), "commit", side_effect=AssertionError("Read must not commit")), \
             patch.object(db.session(), "rollback", side_effect=AssertionError("Read must not roll back")):
            self.assertTrue(self.service.has_confirmed_computer_case_configuration(case))
            details = self.service.get_computer_case_configuration_details(case)
        self.assertEqual("Confirmed CPU v2", details["current"]["cpu_model"])
        self.assertEqual("UNCOMMITTED-DO-NOT-USE", row.cpu_model)
        self.assertIs(transaction, db.session().get_transaction())
        self.assertEqual(before, snapshot())
        db.session.rollback()

    def test_configuration_reads_with_expired_case_do_not_flush_caller_work(self):
        case = self.case()
        db.session.expire(case)
        pending = Laboratory(code="READ-PENDING", name="Pending caller", pavilion="Synthetic", active=True)
        db.session.add(pending)
        before = snapshot()
        with patch.object(db.session(), "flush", side_effect=AssertionError("Expired identity read must not flush caller work")):
            self.assertTrue(self.service.has_confirmed_computer_case_configuration(case))
            details = self.service.get_computer_case_configuration_details(case)
        self.assertEqual(2, details["current"]["version_number"])
        self.assertIn(pending, db.session.new)
        self.assertEqual(before, snapshot())
        db.session.rollback()

    def test_confirmed_template_autoescapes_and_does_not_dump_malformed_json(self):
        row = db.session.get(CaseConfiguration, self.ids["current"])
        row.cpu_model = '<script>alert("synthetic")</script>'
        set_origin_modules(db.session, row, [{"modelo": {"private_nested_marker": "Must not dump"}, "capacidade_bytes": GIB}])
        row.storage_devices = [{"firmware": {"private_firmware_marker": "Must not dump"}}]
        db.session.commit()
        client = self.login()
        html = client.get(f'/computer-cases/{self.ids["cases"][0]}').get_data(as_text=True)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn('<script>alert', html)
        self.assertNotIn("private_nested_marker", html)
        self.assertNotIn("private_firmware_marker", html)
        self.assertIn("Desconhecido", html)

    def test_incomplete_capacities_never_produce_partial_totals_or_legacy_fallback(self):
        for modules, disks in (([{"capacidade_bytes": GIB}, {}], [{"capacidade_bytes": "bad"}]),
                               ([{}], [{}]), ([{"capacidade_bytes": True}], [{"capacidade_bytes": -1}])):
            with self.subTest(modules=modules, disks=disks):
                row = db.session.get(CaseConfiguration, self.ids["current"])
                # Structural JSONB arrays allow incomplete values; do not fake
                # normalized import data or weaken any persistence constraint.
                set_origin_modules(db.session, row, modules)
                row.storage_devices = disks
                db.session.commit()
                details = self.service.get_computer_case_configuration_details(self.case())
                # RAM total comes from the confirmed summary on the case, never
                # recomputed from (possibly incomplete) origin occurrences.
                self.assertEqual(8 * GIB, details["memory_bytes"])
                self.assertIsNone(details["storage_bytes"])

    def test_confirmed_http_detail_frequency_duplicates_no_raw_data_and_read_only(self):
        client = self.login()
        before = snapshot()
        statements = []
        def record(connection, cursor, statement, parameters, context, many):
            statements.append(statement)
        sa.event.listen(db.engine, "before_cursor_execute", record)
        try:
            response = client.get(f'/computer-cases/{self.ids["cases"][0]}')
        finally:
            sa.event.remove(db.engine, "before_cursor_execute", record)
        self.assertEqual(200, response.status_code)
        html = response.get_data(as_text=True)
        # Interface de 04/12: capacidades inteiras sem casas decimais e origem em português.
        for text in ("Confirmed CPU v2", "Confirmed Board v2", "Confirmed OS", "8 GiB", "384 GiB",
                     "Independent legacy PSU", "Synthetic actor 0", "Agente"):
            self.assertIn(text, html)
        # Resumo confirmado da RAM (1) e as duas ocorrências da coleta de origem (2).
        self.assertEqual(3, html.count("1333,0 MHz"))
        self.assertEqual(2, html.count("RAM-DUP"))
        self.assertEqual(3, html.count("DISK-DUP"))
        for text in ("LEGACY-CPU-DO-NOT-USE", "LEGACY-BOARD-DO-NOT-USE", "LEGACY-STORAGE-DO-NOT-USE",
                     "LEGACY-OS-DO-NOT-USE", "PENDING-DO-NOT-USE", "RAW-REPORT-DO-NOT-USE", "9.99",
                     "senha_hash", "proposta_controlada"):
            self.assertNotIn(text, html)
        configuration_html = html.split('id="configuracao"', 1)[1].split('id="movimentacoes"', 1)[0]
        # The existing navigation shows the viewer's own email. The new
        # configuration/history sections must not expose any author's email.
        self.assertNotIn("@example.invalid", configuration_html)
        self.assertFalse(any(re.match(r"\s*(INSERT|UPDATE|DELETE)\b", sql, re.I) for sql in statements))
        self.assertEqual(before, snapshot())
        self.observations.append({"get_status": response.status_code, "statements": statements,
                                  "frequency": "1333,0 MHz", "durable_state_unchanged": True})

    def test_form_has_only_three_administrative_inputs_and_csrf(self):
        client = self.login()
        html = client.get(f'/computer-cases/{self.ids["cases"][0]}/edit').get_data(as_text=True)
        names = re.findall(r'<(?:input|textarea|select)\b[^>]*\bname="([^"]+)"', html)
        self.assertEqual({"serial_number", "batch", "notes", "csrf_token"}, set(names))
        self.assertIn("S10-1", html)
        self.assertNotIn('name="asset_tag"', html)

    def test_administrative_update_only_and_optional_clear_to_null(self):
        case = self.case()
        before = self.durable_case()
        rest_before = snapshot()
        self.service.update_computer_case(case, {"serial_number": " new-serial ", "batch": " New batch ",
                                                "notes": " New note "})
        expected = dict(before, serial_number="NEW-SERIAL", batch="New batch", notes="New note")
        self.assertEqual(expected, self.durable_case())
        after = snapshot()
        for name in rest_before:
            if name != ComputerCase.__tablename__:
                self.assertEqual(rest_before[name], after[name], name)
        self.service.update_computer_case(case, {"serial_number": "", "batch": None, "notes": "  "})
        self.assertEqual(dict(before, serial_number=None, batch=None, notes=None), self.durable_case())
        self.observations.append({"before": before, "after_update": expected, "after_clear": self.durable_case(),
                                  "other_tables_unchanged": True})

    def test_omitted_administration_is_preserved_and_idle_or_read_autobegin_accepted(self):
        case = self.case()
        db.session.expunge(case)
        db.session.rollback()
        self.assertIsNone(db.session().get_transaction())
        self.service.update_computer_case(case, {"notes": "Idle accepted"})
        durable = self.durable_case()
        self.assertEqual("SERIAL-OLD", durable["serial_number"])
        self.assertEqual("Batch old", durable["batch"])
        self.assertEqual("Idle accepted", durable["notes"])
        case = self.case()
        self.service.update_computer_case(case, {})
        self.assertEqual(durable, self.durable_case())

    def test_duplicate_serial_validated_before_any_administrative_mutation_and_session_recovers(self):
        case = self.case()
        before = snapshot()
        mutations = []
        def changed(target, value, oldvalue, initiator):
            mutations.append(initiator.key)
        fields = [getattr(ComputerCase, key) for key in ("serial_number", "batch", "notes")]
        for field in fields:
            sa.event.listen(field, "set", changed)
        try:
            with self.assertRaisesRegex(ValueError, "Serial number already exists"):
                self.service.update_computer_case(case, {"serial_number": "serial-dup", "notes": "Must not persist"})
        finally:
            for field in fields:
                sa.event.remove(field, "set", changed)
        self.assertEqual([], mutations)
        self.assertEqual(before, snapshot())
        self.service.update_computer_case(case, {"notes": "Valid recovery"})
        self.assertEqual("Valid recovery", self.durable_case()["notes"])

    def test_every_forbidden_field_rejects_whole_payload_and_allows_later_operation(self):
        case = self.case()
        for field in FROZEN_FIELDS:
            with self.subTest(field=field):
                before = snapshot()
                with self.assertRaises(ValueError):
                    self.service.update_computer_case(case, {field: "Forbidden synthetic", "notes": "Rejected note"})
                self.assertEqual(before, snapshot())
                self.assertTrue(db.session().is_active)
        self.service.update_computer_case(case, {"notes": "Valid after rejection"})
        self.assertEqual("Valid after rejection", self.durable_case()["notes"])
        self.observations.append({"rejected_fields": list(FROZEN_FIELDS), "whole_payload_preserved": True,
                                  "recovery": self.durable_case()})

    def test_failure_after_flush_rolls_back_only_admitted_attempt_and_recovers(self):
        case = self.case()
        before = snapshot()
        def fail_after_flush(asset):
            db.session.flush()
            raise RuntimeError("Synthetic failure after flush")
        with patch.object(self.service.computer_case_repository, "commit", side_effect=fail_after_flush):
            with self.assertRaisesRegex(RuntimeError, "Synthetic failure after flush"):
                self.service.update_computer_case(case, {"notes": "Flushed then rejected"})
        self.assertEqual(before, snapshot())
        self.service.update_computer_case(case, {"notes": "Recovered after flush"})
        self.assertEqual("Recovered after flush", self.durable_case()["notes"])

    def test_pending_bulk_work_refused_before_lock_caller_can_commit_or_rollback(self):
        for api in ("bulk_save_objects", "bulk_insert_mappings", "bulk_update_mappings"):
            for decision in ("commit", "rollback"):
                with self.subTest(api=api, decision=decision):
                    db.session.remove()
                    case = self.case()
                    before = self.durable_case()
                    code = f"BULK-{api}-{decision}"
                    if api == "bulk_save_objects":
                        db.session.bulk_save_objects([Laboratory(code=code, name=code, pavilion="Synthetic", active=True)])
                    elif api == "bulk_insert_mappings":
                        db.session.bulk_insert_mappings(Laboratory, [dict(code=code, name=code, pavilion="Synthetic", active=True)])
                    else:
                        db.session.bulk_update_mappings(Laboratory, [{"id": self.ids["lab"], "name": code}])
                    session = db.session()
                    transaction = session.get_transaction()
                    state = sa.inspect(case)
                    expired = set(state.expired_attributes)
                    with patch.object(self.service.computer_case_repository, "lock_for_update") as lock, \
                         patch.object(session, "commit", side_effect=AssertionError("Caller owns commit")), \
                         patch.object(session, "rollback", side_effect=AssertionError("Caller owns rollback")):
                        with self.assertRaisesRegex(ValueError, "Finish pending Session work"):
                            self.service.update_computer_case(case, {"notes": "Forbidden admission"})
                        lock.assert_not_called()
                    self.assertIs(transaction, session.get_transaction())
                    self.assertEqual(expired, set(state.expired_attributes))
                    self.assertEqual(before, self.durable_case())
                    own_count = session.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == code))
                    self.assertEqual(1, own_count, "The API must really write, not be blocked")
                    with Session(db.engine) as reader:
                        self.assertEqual(0, reader.scalar(sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == code)))
                    getattr(session, decision)()
                    with Session(db.engine) as reader:
                        self.assertEqual(int(decision == "commit"), reader.scalar(
                            sa.select(sa.func.count()).select_from(Laboratory).where(Laboratory.name == code)))
                    self.service.update_computer_case(case, {"notes": code})
                    self.assertEqual(code, self.durable_case()["notes"])
                    self.observations.append({"api": api, "caller_decision": decision, "real_pending_write": True,
                                              "no_service_lock_or_mutation": True, "recovered": True})

    def test_pending_orm_work_flushed_or_unflushed_and_explicit_transaction_preserved(self):
        for kind in ("dirty", "new", "flushed", "explicit"):
            with self.subTest(kind=kind):
                db.session.remove()
                case = self.case()
                session = db.session()
                if kind == "dirty":
                    case.notes = "Caller dirty note"
                elif kind in ("new", "flushed"):
                    session.add(Laboratory(code="PENDING-" + kind, name="Caller", pavilion="Synthetic", active=True))
                    if kind == "flushed":
                        session.flush()
                else:
                    session.rollback()
                    session.begin()
                transaction = session.get_transaction()
                with patch.object(self.service.computer_case_repository, "lock_for_update") as lock, \
                     patch.object(session, "commit", side_effect=AssertionError("No caller commit")), \
                     patch.object(session, "rollback", side_effect=AssertionError("No caller rollback")):
                    with self.assertRaisesRegex(ValueError, "Finish pending Session work"):
                        self.service.update_computer_case(case, {"notes": "Do not run"})
                    lock.assert_not_called()
                self.assertIs(transaction, session.get_transaction())
                session.rollback()
        self.service.update_computer_case(case, {"notes": "Recovered markers"})
        self.assertEqual("Recovered markers", self.durable_case()["notes"])

    def test_http_valid_update_clear_rejection_csrf_and_permissions(self):
        identity = self.ids["cases"][0]
        path = f"/computer-cases/{identity}/edit"
        client = self.login()
        token = self.token(client, path)
        before = snapshot()
        self.assertEqual(400, client.post(path, data={"notes": "No CSRF"}).status_code)
        self.assertEqual(before, snapshot())
        response = client.post(path, data={"notes": "Rejected HTTP", "asset_tag": "BAD", "csrf_token": token})
        self.assertEqual(400, response.status_code)
        self.assertIn("aqui só é possível editar série, lote e observação".encode(), response.data)
        self.assertEqual(before, snapshot())
        response = client.post(path, data={"serial_number": " http-serial ", "batch": "", "notes": "HTTP note", "csrf_token": token})
        self.assertEqual(302, response.status_code)
        durable = self.durable_case()
        self.assertEqual("HTTP-SERIAL", durable["serial_number"])
        self.assertIsNone(durable["batch"])
        self.assertEqual("HTTP note", durable["notes"])
        for role in (PerfilUsuario.COORDENADOR, PerfilUsuario.PROFESSOR):
            other = self.login(role)
            self.assertEqual(200 if role == PerfilUsuario.COORDENADOR else 403,
                             other.get(f"/computer-cases/{identity}").status_code)
            self.assertEqual(403, other.get(path).status_code)
            # A valid token isolates authorization from CSRF rejection.
            signed_token = self.token(other, "/auth/perfil")
            self.assertEqual(403, other.post(path, data={"notes": "Denied", "csrf_token": signed_token}).status_code)
        public = self.app.test_client()
        from flask import g
        g.pop("_login_user", None)
        self.assertEqual(302, public.get(f"/computer-cases/{identity}").status_code)
        self.assertEqual("HTTP note", self.durable_case()["notes"])

    def test_no_version_preserves_legacy_form_detail_and_update(self):
        # Vigente: gabinete sem configuração confirmada também só edita série, lote e observação.
        case = self.case("legacy")
        details = self.service.get_computer_case_configuration_details(case)
        self.assertIsNone(details["current"])
        self.assertEqual([], details["history"])
        self.service.update_computer_case(case, {"serial_number": "legacy-sn", "batch": "L1", "notes": "Nota legado"})
        self.assertEqual("LEGACY-SN", self.durable_case(self.ids["legacy"])["serial_number"])
        with self.assertRaises(ValueError):
            self.service.update_computer_case(case, {"asset_tag": "S106-LEGACY", "model": "Updated legacy",
                                                   "processor_model": "Updated legacy CPU"})
        self.assertEqual("Legacy model", self.durable_case(self.ids["legacy"])["model"])
        client = self.login()
        path = f'/computer-cases/{self.ids["legacy"]}'
        html = client.get(path).get_data(as_text=True)
        self.assertIn("Nenhuma configuração confirmada para este gabinete.", html)
        form = client.get(path + "/edit").get_data(as_text=True)
        self.assertIn('name="serial_number"', form)
        self.assertNotIn('name="asset_tag"', form)
        self.assertNotIn('name="processor_model"', form)

    def test_version_created_between_get_and_post_rejects_stale_legacy_form(self):
        client = self.login()
        path = f'/computer-cases/{self.ids["legacy"]}/edit'
        token = self.token(client, path)
        self.assertIn('name="serial_number"', client.get(path).get_data(as_text=True))
        with Session(db.engine) as publisher:
            base = publisher.get(CaseConfiguration, self.ids["current"])
            values = {attr.key: deepcopy(getattr(base, attr.key)) for attr in sa.inspect(CaseConfiguration).column_attrs if attr.key != "id"}
            # Existing source collection belongs to another case, so publish
            # a version for the legacy fixture using its own collection.
            source = add_source_collection(publisher, self.ids["legacy"], "S106-LEGACY", "s106-after-get")
            values.update(computer_case_id=self.ids["legacy"], version_number=1, source_collection_id=source.id,
                          cpu_anchor_collection_id=source.id, motherboard_anchor_collection_id=source.id)
            publisher.add(CaseConfiguration(**values))
            publisher.commit()
        before = snapshot()
        response = client.post(path, data={"asset_tag": "STALE", "notes": "Stale note", "csrf_token": token})
        self.assertEqual(400, response.status_code)
        self.assertEqual(before, snapshot())

    def wait_for_blocking(self, waiting_pid, holder_pid):
        deadline = time.monotonic() + 15
        with db.engine.connect() as observer:
            while time.monotonic() < deadline:
                blockers = observer.execute(sa.text("select pg_blocking_pids(:pid)"), {"pid": waiting_pid}).scalar_one()
                if holder_pid in blockers:
                    self.observations.append({"waiting_pid": waiting_pid, "holder_pid": holder_pid, "blocking_observed": True})
                    return
                time.sleep(0.01)
        self.fail("PostgreSQL did not confirm the expected row-lock dependency")

    def test_case_lock_waits_for_publisher_then_checks_new_version(self):
        """A version committed while the edit waits is visible before mutation."""
        identity = self.ids["legacy"]
        engine = db.engine
        ready = threading.Event()
        start = threading.Event()
        result = {}
        holder = engine.connect()
        transaction = holder.begin()
        holder_pid = holder.execute(sa.text("select pg_backend_pid()")).scalar_one()
        holder.execute(sa.select(ComputerCase.id).where(ComputerCase.id == identity).with_for_update()).one()
        def edit():
            with self.app.app_context():
                try:
                    case = db.session.get(ComputerCase, identity)
                    result["pid"] = db.session.scalar(sa.select(sa.func.pg_backend_pid()))
                    ready.set()
                    if not start.wait(15):
                        raise RuntimeError("Synthetic synchronization timeout")
                    InventoryService().update_computer_case(case, {"asset_tag": "STALE", "notes": "Must not persist"})
                    result["outcome"] = "unexpected success"
                except Exception as error:
                    result["outcome"] = type(error).__name__
                    result["message"] = str(error)
                    result["active"] = db.session().is_active
                finally:
                    db.session.remove()
        worker = threading.Thread(target=edit)
        try:
            worker.start()
            self.assertTrue(ready.wait(15))
            start.set()
            self.wait_for_blocking(result["pid"], holder_pid)
            # All publisher writes use the same connection while holding the
            # approved first-level case lock. No approval service is invented.
            with Session(bind=holder, join_transaction_mode="rollback_only") as publisher:
                source = add_source_collection(publisher, identity, "S106-LEGACY", "s106-concurrent-publisher")
                base = publisher.get(CaseConfiguration, self.ids["current"])
                values = {attr.key: deepcopy(getattr(base, attr.key)) for attr in sa.inspect(CaseConfiguration).column_attrs if attr.key != "id"}
                values.update(computer_case_id=identity, version_number=1, source_collection_id=source.id,
                              cpu_anchor_collection_id=source.id, motherboard_anchor_collection_id=source.id)
                publisher.add(CaseConfiguration(**values))
                publisher.flush()
            transaction.commit()
            worker.join(15)
            self.assertFalse(worker.is_alive())
            self.assertEqual("ValueError", result["outcome"])
            self.assertIn("Only serial number, batch and notes", result["message"])  # mensagem do serviço (a tela traduz)
            self.assertTrue(result["active"])
            self.assertNotEqual("STALE", self.durable_case(identity)["asset_tag"])
            with Session(engine) as reader:
                self.assertEqual(1, reader.scalar(sa.select(sa.func.count()).select_from(CaseConfiguration).where(CaseConfiguration.computer_case_id == identity)))
            self.observations.append(result)
        finally:
            if transaction.is_active:
                transaction.rollback()
            holder.close()
            start.set()
            worker.join(20)

    def test_confirmed_administration_preserves_active_allocation_status_and_dates(self):
        from app.domain.models import Workstation
        case = self.case()
        station = db.session.get(Workstation, self.ids["station"])
        actor = db.session.get(Usuario, self.ids["users"][0])
        allocation = self.service.assign_computer_case_to_workstation(case, station, actor, {"movement_reason": "Synthetic install"})
        allocation_id = allocation.id
        before = snapshot()
        self.service.update_computer_case(case, {"serial_number": None, "batch": "New allocated batch", "notes": "New allocated note"})
        after = snapshot()
        for name in before:
            if name != ComputerCase.__tablename__:
                self.assertEqual(before[name], after[name], name)
        self.assertEqual(self.durable_case()["operational_status"], case.operational_status)
        self.observations.append({"allocation_id": allocation_id, "before": before, "after": after,
                                  "binding_history_status_dates_preserved": True})

    def test_real_database_failure_is_not_masked_and_session_recovers(self):
        case = self.case()
        before = snapshot()
        # Simulate a serial becoming unavailable after the precheck; let the
        # real unique constraint fail instead of replacing the commit method.
        # Vigente: a violação real da unicidade é traduzida em erro de campo em português (AssetFieldError).
        from app.services.asset_field_errors import AssetFieldError
        with patch.object(self.service.computer_case_repository, "find_by_serial_number", return_value=None):
            with self.assertRaises(AssetFieldError) as caught:
                self.service.update_computer_case(case, {"serial_number": "SERIAL-DUP", "notes": "Must roll back"})
        self.assertEqual("serial_number", caught.exception.field)
        self.assertIn("número de série", str(caught.exception))
        self.assertEqual(before, snapshot())
        self.service.update_computer_case(case, {"notes": "Recovered real error"})
        self.assertEqual("Recovered real error", self.durable_case()["notes"])
        self.observations.append({"translated_field_error": caught.exception.field, "preserved": True, "recovered": True})

    def test_publisher_waits_until_administrative_commit_releases_case_lock(self):
        engine = db.engine
        identity = self.ids["cases"][0]
        locked = threading.Event()
        release = threading.Event()
        publisher_ready = threading.Event()
        outcomes = {}
        def edit():
            with self.app.app_context():
                try:
                    service = InventoryService()
                    original = service.computer_case_repository.lock_for_update
                    def paused_lock(key):
                        row = original(key)
                        outcomes["editor_pid"] = db.session.scalar(sa.select(sa.func.pg_backend_pid()))
                        locked.set()
                        if not release.wait(20):
                            raise RuntimeError("Synthetic editor synchronization timeout")
                        return row
                    service.computer_case_repository.lock_for_update = paused_lock
                    service.update_computer_case(db.session.get(ComputerCase, identity), {"notes": "Committed before publication"})
                    outcomes["edit"] = "committed"
                except Exception as error:
                    outcomes["edit"] = type(error).__name__
                finally:
                    db.session.remove()
        def publish():
            try:
                with engine.begin() as connection:
                    outcomes["publisher_pid"] = connection.execute(sa.text("select pg_backend_pid()")).scalar_one()
                    publisher_ready.set()
                    connection.execute(sa.select(ComputerCase.id).where(ComputerCase.id == identity).with_for_update()).one()
                    with Session(bind=connection, join_transaction_mode="rollback_only") as session:
                        base = session.get(CaseConfiguration, self.ids["current"])
                        values = {attr.key: deepcopy(getattr(base, attr.key)) for attr in sa.inspect(CaseConfiguration).column_attrs if attr.key != "id"}
                        source = add_source_collection(session, identity, "S10-1", "s106-after-administration")
                        values.update(version_number=3, source_collection_id=source.id)
                        session.add(CaseConfiguration(**values))
                        session.flush()
                outcomes["publish"] = "committed"
            except Exception as error:
                outcomes["publish"] = type(error).__name__
        editor = threading.Thread(target=edit)
        publisher = threading.Thread(target=publish)
        try:
            editor.start()
            self.assertTrue(locked.wait(15))
            publisher.start()
            self.assertTrue(publisher_ready.wait(15))
            self.wait_for_blocking(outcomes["publisher_pid"], outcomes["editor_pid"])
            release.set()
            editor.join(20)
            publisher.join(20)
            self.assertFalse(editor.is_alive())
            self.assertFalse(publisher.is_alive())
            self.assertEqual("committed", outcomes["edit"])
            self.assertEqual("committed", outcomes["publish"])
            self.assertEqual("Committed before publication", self.durable_case()["notes"])
            with Session(engine) as reader:
                self.assertEqual([1, 2, 3], list(reader.scalars(sa.select(CaseConfiguration.version_number).where(
                    CaseConfiguration.computer_case_id == identity).order_by(CaseConfiguration.version_number))))
            self.observations.append(outcomes)
        finally:
            release.set()
            editor.join(25)
            if publisher.ident is not None:
                publisher.join(25)

