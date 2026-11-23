"""CR-01 configuration and entry-point regressions with synthetic secrets only."""

import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from flask import Flask, session
from flask.sessions import SecureCookieSessionInterface

from app import create_app
from app.config import ConfigurationError, get_config
from app.config.settings import EXAMPLE_SECRET_KEYS, PROJECT_ENV_FILE, env_bool
from app.domain.enums import PerfilUsuario
from app.domain.models import Usuario
from app.extensions import db


ROOT = Path(__file__).resolve().parents[1]


class ConfigurationSecurityTestCase(unittest.TestCase):
    def setUp(self):
        runtime_names = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "COMSPEC", "PATHEXT"}
        self.runtime_environment = {name: value for name, value in os.environ.items() if name.upper() in runtime_names}
        self.environment = patch.dict(os.environ, self.runtime_environment, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.key = secrets.token_urlsafe(48)

    def _production(self, **changes):
        values = {"FLASK_ENV": "production", "SECRET_KEY": self.key, "DATABASE_URL": "sqlite:///:memory:"}
        values.update(changes)
        return values

    def _factory(self, values):
        with patch.dict(os.environ, values, clear=True):
            return create_app(env_file=None)

    def test_production_rejects_missing_empty_short_and_example_keys_before_extensions(self):
        for key in (None, "", " " * 40, secrets.token_urlsafe(8), *EXAMPLE_SECRET_KEYS):
            with self.subTest(kind="absent" if key is None else "invalid"):
                values = self._production()
                if key is None:
                    values.pop("SECRET_KEY")
                else:
                    values["SECRET_KEY"] = key
                with patch.object(db, "init_app") as initialize:
                    with self.assertRaises(ConfigurationError) as caught:
                        self._factory(values)
                    initialize.assert_not_called()
                self.assertIn("SECRET_KEY", str(caught.exception))
                if key and key.strip():
                    self.assertTrue(key not in str(caught.exception), "Error must not echo a key value")

    def test_production_accepts_minimum_length_and_keeps_the_supplied_key(self):
        for size in (32, 64):
            key = secrets.token_hex(32)[:size]
            app = self._factory(self._production(SECRET_KEY=key))
            self.assertTrue(app.secret_key == key, "The supplied key must be retained")
            self.assertFalse(app.debug)
            self.assertFalse(app.testing)

    def test_environment_selection_is_explicit_and_unknown_values_fail(self):
        self.assertEqual("development", get_config(env_file=None).ENV)
        for name in ("", "prod", "staging", "PRODUCTION", " production "):
            with self.subTest(environment=name):
                with patch.dict(os.environ, {"FLASK_ENV": name}):
                    with self.assertRaises(ConfigurationError):
                        get_config(env_file=None)
                with self.assertRaises(ConfigurationError):
                    get_config(name, env_file=None)
        with patch.dict(os.environ, {"FLASK_ENV": "production"}):
            self.assertEqual("testing", get_config("testing", env_file=None).ENV)

    def test_boolean_tokens_are_strict_and_consistent(self):
        for name in ("FLASK_DEBUG", "SESSION_COOKIE_SECURE", "REMEMBER_COOKIE_SECURE"):
            for token, expected in (("1", True), ("true", True), ("TRUE", True),
                                    ("0", False), ("false", False), ("FALSE", False)):
                with self.subTest(name=name, token=token):
                    self.assertIs(expected, env_bool(name, not expected, {name: token}))
            for token in ("", " ", "off", "on", "yes", "no", "banana", "2", " false "):
                with self.subTest(name=name, token=token):
                    with self.assertRaises(ConfigurationError):
                        env_bool(name, False, {name: token})

    def test_production_rejects_debug_and_insecure_cookies(self):
        for name, token in (("FLASK_DEBUG", "1"), ("SESSION_COOKIE_SECURE", "false"),
                            ("REMEMBER_COOKIE_SECURE", "0")):
            with self.subTest(name=name):
                with patch.object(db, "init_app") as initialize:
                    with self.assertRaises(ConfigurationError):
                        self._factory(self._production(**{name: token}))
                    initialize.assert_not_called()

    def test_production_cookie_csrf_and_httponly_defaults(self):
        app = self._factory(self._production())
        for name in ("SESSION_COOKIE_SECURE", "REMEMBER_COOKIE_SECURE", "SESSION_COOKIE_HTTPONLY",
                     "REMEMBER_COOKIE_HTTPONLY", "WTF_CSRF_ENABLED"):
            self.assertIs(True, app.config[name])
        for name in ("SESSION_COOKIE_SAMESITE", "REMEMBER_COOKIE_SAMESITE"):
            self.assertEqual("Lax", app.config[name])

        @app.get("/synthetic-cookie")
        def synthetic_cookie():
            session["fixture"] = True
            return "ok"

        response = app.test_client().get("/synthetic-cookie", base_url="https://localhost")
        cookie = response.headers.get("Set-Cookie", "")
        self.assertTrue(all(flag in cookie for flag in ("Secure", "HttpOnly", "SameSite=Lax")),
                        "Synthetic cookie must carry all required attributes")

    def test_samesite_accepts_only_lax_or_strict(self):
        for name in ("SESSION_COOKIE_SAMESITE", "REMEMBER_COOKIE_SAMESITE"):
            app = self._factory(self._production(**{name: "Strict"}))
            self.assertEqual("Strict", app.config[name])
            for value in ("None", "", "invalid"):
                with self.assertRaises(ConfigurationError):
                    self._factory(self._production(**{name: value}))

    def test_database_errors_are_sanitized_and_precede_extension_initialization(self):
        for url in ("", "not-a-url-" + self.key, "unknown://" + self.key):
            with patch.object(db, "init_app") as initialize:
                with self.assertRaises(ConfigurationError) as caught:
                    self._factory(self._production(DATABASE_URL=url))
                initialize.assert_not_called()
                self.assertTrue(self.key not in str(caught.exception), "Error must not echo a database credential")

    def test_testing_stays_isolated_from_development_database(self):
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql://fixture@127.0.0.1:1/unreachable"}):
            app = create_app("testing", env_file=None)
        self.assertEqual("sqlite:///:memory:", app.config["SQLALCHEMY_DATABASE_URI"])
        self.assertFalse(app.debug)
        self.assertFalse(app.config["SESSION_COOKIE_SECURE"])
        self.assertTrue(app.config["WTF_CSRF_ENABLED"])

    def test_process_values_override_dotenv_including_empty_secret(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / ".env"
            file.write_text(f"FLASK_ENV=production\nSECRET_KEY={self.key}\nDATABASE_URL=sqlite:///:memory:\n", encoding="utf-8")
            process_key = secrets.token_urlsafe(48)
            with patch.dict(os.environ, {"SECRET_KEY": process_key}):
                app = create_app(env_file=file)
                self.assertTrue(app.secret_key == process_key, "Process key must take precedence")
            with patch.dict(os.environ, {"SECRET_KEY": ""}):
                with self.assertRaises(ConfigurationError):
                    create_app(env_file=file)
            self.assertNotIn("SECRET_KEY", os.environ)

    def test_factory_rereads_configuration_without_mutating_environment_or_previous_apps(self):
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / ".env"
            file.write_text(f"FLASK_ENV=production\nSECRET_KEY={self.key}\nDATABASE_URL=sqlite:///:memory:\n", encoding="utf-8")
            first = create_app(env_file=file)
            second_key = secrets.token_urlsafe(48)
            file.write_text(f"FLASK_ENV=production\nSECRET_KEY={second_key}\nDATABASE_URL=sqlite:///:memory:\n", encoding="utf-8")
            second = create_app(env_file=file)
            self.assertTrue(first.secret_key == self.key, "First app must keep its snapshot")
            self.assertTrue(second.secret_key == second_key, "Second app must read the new snapshot")
            self.assertNotIn("SECRET_KEY", os.environ)
        for mode in ("development", "production", "testing"):
            values = self._production(FLASK_ENV=mode)
            app = self._factory(values)
            self.assertEqual(mode, app.config["ENV"])
            self.assertEqual(mode == "production", app.config["SESSION_COOKIE_SECURE"])

    def test_dotenv_default_is_anchored_and_literal(self):
        self.assertEqual(ROOT / ".env", PROJECT_ENV_FILE)
        with tempfile.TemporaryDirectory() as directory:
            file = Path(directory) / ".env"
            literal_key = self.key + "${NOT_EXPANDED}"
            file.write_text(f"FLASK_ENV=production\nSECRET_KEY='{literal_key}'\nDATABASE_URL=sqlite:///:memory:\n", encoding="utf-8")
            self.assertTrue(create_app(env_file=file).secret_key == literal_key, "Dotenv values must remain literal")

    def test_legacy_signed_session_is_rejected_but_current_signature_is_accepted(self):
        app = self._factory(self._production())
        with app.app_context():
            db.create_all()
            user = Usuario(nome="Synthetic coordinator", email="configuration@example.invalid",
                           senha_hash="unused", perfil=PerfilUsuario.COORDENADOR, ativo=True)
            db.session.add(user)
            db.session.commit()
            payload = {"_user_id": str(user.id), "_fresh": True}
        # Requests need separate app contexts; Flask-Login caches current_user
        # on g, so keeping the seed context alive would reuse its anonymous user.
        try:
            old_app = Flask("synthetic-old-signer")
            old_app.secret_key = "dev-secret-key"
            old_cookie = SecureCookieSessionInterface().get_signing_serializer(old_app).dumps(payload)
            client = app.test_client()
            client.set_cookie("session", old_cookie, secure=True)
            denied = client.get("/auth/perfil", base_url="https://localhost")
            self.assertEqual(302, denied.status_code)
            self.assertIn("/auth/login", denied.headers.get("Location", ""))
            current_cookie = SecureCookieSessionInterface().get_signing_serializer(app).dumps(payload)
            client.set_cookie("session", current_cookie, secure=True)
            self.assertEqual(200, client.get("/auth/perfil", base_url="https://localhost").status_code)
        finally:
            with app.app_context():
                db.session.remove()
                db.drop_all()

    def _child_environment(self):
        # Keep OS runtime variables only; do not inherit project credentials.
        values = dict(self.runtime_environment)
        values.update(self._production(FLASK_DEBUG="0", SESSION_COOKIE_SECURE="1", REMEMBER_COOKIE_SECURE="true",
                                       SESSION_COOKIE_SAMESITE="Lax", REMEMBER_COOKIE_SAMESITE="Lax"))
        values["PYTHONPATH"] = str(ROOT) + os.pathsep + "E:/WORKSPACE/Personal Space/Projeto TCC/vittal-inventaris/local/qa_stage18_20261118/qa-dependencies"  # QA: .venv sem "requests"
        values["FLASK_SKIP_DOTENV"] = "1"
        return values

    def test_run_py_validates_before_running_and_disables_late_dotenv(self):
        code = """import json,runpy,sys
from unittest.mock import patch
with patch('flask.Flask.run') as run:
    result=runpy.run_path(sys.argv[1],run_name='__main__')
    app=result['app']
    print(json.dumps({'secure':app.config['SESSION_COOKIE_SECURE'], 'debug':app.debug,
                      'late_dotenv_disabled':run.call_args.kwargs['load_dotenv'] is False}))
"""
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run([sys.executable, "-B", "-c", code, str(ROOT / "run.py")],
                                    cwd=directory, env=self._child_environment(), capture_output=True, text=True)
        self.assertEqual(0, result.returncode, "run.py synthetic startup must succeed: "+result.stderr[-500:])
        self.assertEqual({"secure": True, "debug": False, "late_dotenv_disabled": True}, json.loads(result.stdout))

    def test_project_cli_ignores_cwd_dotenv_and_uses_validated_configuration(self):
        code = """import json,os,sys
from flask.cli import with_appcontext
from flask import current_app
from app.cli import cli,main
@cli.command('synthetic-check')
@with_appcontext
def check():
    print(json.dumps({'foreign_dotenv_ignored':os.getenv('VITTAL_FOREIGN_DOTENV_TEST') is None,
                      'secure':current_app.config['SESSION_COOKIE_SECURE'],'debug':current_app.debug}))
sys.argv=['cli','synthetic-check']
main()
"""
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / ".env").write_text("VITTAL_FOREIGN_DOTENV_TEST=unexpected\n", encoding="utf-8")
            values = self._child_environment()
            values.pop("FLASK_SKIP_DOTENV")  # Prove the project CLI disables discovery itself.
            result = subprocess.run([sys.executable, "-B", "-c", code], cwd=directory,
                                    env=values, capture_output=True, text=True)
        self.assertEqual(0, result.returncode, "Project CLI synthetic startup must succeed")
        self.assertEqual({"foreign_dotenv_ignored": True, "secure": True, "debug": False}, json.loads(result.stdout))

    def test_cli_rejects_debug_unknown_environment_and_invalid_tokens(self):
        for args, changes in ((["--debug", "routes"], {}), (["routes"], {"FLASK_ENV": "unknown"}),
                              (["routes"], {"FLASK_DEBUG": "off"})):
            values = self._child_environment()
            values.update(changes)
            result = subprocess.run([sys.executable, "-B", "-m", "app.cli", *args],
                                    cwd=ROOT, env=values, capture_output=True, text=True)
            self.assertNotEqual(0, result.returncode)
            self.assertTrue(self.key not in result.stdout + result.stderr, "CLI errors must not expose the key")

    def test_standard_flask_cli_remains_compatible_with_dotenv_disabled(self):
        result = subprocess.run([sys.executable, "-B", "-m", "flask", "--app", "app:create_app", "routes"],
                                cwd=ROOT, env=self._child_environment(), capture_output=True, text=True)
        self.assertEqual(0, result.returncode, "Conventional Flask CLI must load the validated factory")


if __name__ == "__main__":
    unittest.main()
