import os

from flask import Flask, render_template
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
csrf = CSRFProtect()
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri=os.environ.get("RATELIMIT_STORAGE_URL", "memory://"),
    storage_options={"socket_connect_timeout": 5, "socket_timeout": 5}
    if os.environ.get("RATELIMIT_STORAGE_URL", "").startswith(("redis://", "rediss://"))
    else None,
)
login_manager.login_view = "auth.login"
login_manager.login_message = "Faça login para continuar."
login_manager.login_message_category = "info"


def _is_serverless():
    return bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if _is_serverless() and "SQLALCHEMY_ENGINE_OPTIONS" not in app.config:
        # Na Vercel cada invocação é um contêiner efêmero e reutilizável (Fluid
        # compute). Pools locais de conexão não devem sobreviver entre
        # invocações: use a URL pooled do Neon e descarte conexões ociosas rápido.
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "pool_size": 1,
            "max_overflow": 4,
            "pool_timeout": 10,
        }
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    environment = (os.environ.get("FLASK_ENV") or os.environ.get("APP_ENV") or "").lower()
    if not app.testing and environment in ("production", "prod"):
        if not os.environ.get("SECRET_KEY"):
            raise RuntimeError("SECRET_KEY deve ser configurada em produção.")
        if os.environ.get("RATELIMIT_STORAGE_URL", "memory://").startswith("memory://"):
            app.logger.warning(
                "RATELIMIT_STORAGE_URL usa memória: contadores de rate limit são perdidos a cada restart e não são compartilhados entre instâncias."
            )
        if str(app.config.get("SQLALCHEMY_DATABASE_URI", "")).startswith("sqlite"):
            app.logger.warning("Produção usando SQLite: os dados podem ser perdidos em redeploys.")

    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)

    from app import models  # noqa: F401  (garante que os modelos sejam registrados)

    from app.routes.auth import auth_bp
    from app.routes.transacoes import transacoes_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.planejamento import planejamento_bp
    from app.routes.categorias import categorias_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(transacoes_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(planejamento_bp)
    app.register_blueprint(categorias_bp)

    @app.get("/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return {"status": "unhealthy"}, 503
        return {"status": "ok"}, 200

    @app.errorhandler(SQLAlchemyError)
    def handle_db_error(error):
        db.session.rollback()
        app.logger.exception("Erro de banco de dados: %s", error)
        return render_template("erro.html", mensagem="Não foi possível concluir a operação. Tente novamente."), 503

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; "
            "script-src 'self' https://cdnjs.cloudflare.com; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com data:; "
            "img-src 'self' data:; "
            "connect-src 'self'; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
        )
        if environment in ("production", "prod"):
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response

    environment = (os.environ.get("FLASK_ENV") or os.environ.get("APP_ENV") or "").lower()
    if app.config.get("TESTING") or environment not in ("production", "prod"):
        with app.app_context():
            db.create_all()

    return app
