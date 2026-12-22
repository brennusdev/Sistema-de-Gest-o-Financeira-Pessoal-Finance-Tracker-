import os

from flask import Flask
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
csrf = CSRFProtect()
login_manager.login_view = "auth.login"
login_manager.login_message = "Faça login para continuar."
login_manager.login_message_category = "info"


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    environment = (os.environ.get("FLASK_ENV") or os.environ.get("APP_ENV") or "").lower()
    if not app.testing and environment in ("production", "prod"):
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError("SECRET_KEY deve ser configurada em produção.")

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    from app import models  # noqa: F401  (garante que os modelos sejam registrados)

    from app.routes.auth import auth_bp
    from app.routes.transacoes import transacoes_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.planejamento import planejamento_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(transacoes_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(planejamento_bp)

    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    environment = (os.environ.get("FLASK_ENV") or os.environ.get("APP_ENV") or "").lower()
    if app.config.get("TESTING") or environment not in ("production", "prod"):
        with app.app_context():
            db.create_all()

    return app
