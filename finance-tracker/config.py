import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _database_uri():
    # Ordem: DATABASE_URL explícita; senão variáveis injetadas pela integração
    # Neon/Vercel (DATABASE_URL já é a pooled, então vem primeiro).
    uri = (
        os.environ.get("DATABASE_URL")
        or os.environ.get("POSTGRES_URL")
        or os.environ.get("NEON_DATABASE_URL")
    )
    if uri and uri.startswith("postgres://"):
        uri = uri.replace("postgres://", "postgresql://", 1)
    return uri or f"sqlite:///{os.path.join(BASE_DIR, 'finance.db')}"


def _migration_database_uri():
    """URL usada pelas migrações (Alembic). Na Vercel/Neon prefere a conexão
    direta (sem pooler), que suporta DDL/prepared statements sem restrições."""
    uri = os.environ.get("DATABASE_URL_UNPOOLED")
    if uri and uri.startswith("postgres://"):
        uri = uri.replace("postgres://", "postgresql://", 1)
    return uri or _database_uri()


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "chave-insegura-apenas-para-desenvolvimento")
    # Migrações usam a conexão sem pooler quando disponível (Neon); a app usa a pooled.
    MIGRATION_DATABASE_URI = _migration_database_uri()
    SQLALCHEMY_DATABASE_URI = _database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "").lower() in ("1", "true", "yes")
    WTF_CSRF_ENABLED = True
