"""Flask CLI with the same project dotenv source and process precedence."""

import os

from flask.cli import FlaskGroup

from app import create_app
from app.config import read_environment
from app.config.settings import env_bool


cli = FlaskGroup(create_app=create_app, load_dotenv=False)


def main():
    # This CLI has one app per process. Export the snapshot before Click reads
    # FLASK_DEBUG, without allowing Flask to search the caller's cwd for dotenv.
    # The app factory itself never mutates os.environ or caches this snapshot.
    values = read_environment()
    # Click otherwise accepts spellings that our configuration deliberately
    # rejects, and normalizes FLASK_DEBUG before the factory could see them.
    for name in ("FLASK_DEBUG", "SESSION_COOKIE_SECURE", "REMEMBER_COOKIE_SECURE"):
        env_bool(name, False, values)
    for name, value in values.items():
        os.environ.setdefault(name, value)
    cli()


if __name__ == "__main__":
    main()
