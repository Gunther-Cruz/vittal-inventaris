from flask_migrate import Migrate
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect

from app.session import TrackedSession

csrf = CSRFProtect()
db = SQLAlchemy(session_options={"class_": TrackedSession})
login_manager = LoginManager()
migrate = Migrate()
