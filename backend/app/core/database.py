"""Database access. SQL Server remains the default engine; WHERE it lives is configuration, not code.

Resolution order for the connection URL:
  1. DATABASE_URL                      any SQLAlchemy URL (SQL Server on a server / Azure SQL, PostgreSQL, ...). Preferred for deployment.
  2. MSSQL_SERVER (+ MSSQL_DATABASE, MSSQL_USER/MSSQL_PASSWORD, MSSQL_DRIVER)   SQL Server assembled from parts; Windows auth if no user.
  3. the original local development fallback: (localdb)\\MSSQLLocalDB, database basrar_db, Windows authentication.
The engine is created lazily, so importing the application never needs a database driver or a running server (tests, tooling, CI).
"""
import logging
import urllib.parse

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import settings

import os

log = logging.getLogger("basrar")
Base = declarative_base()

_LEGACY_LOCALDB = (
    "Driver={ODBC Driver 17 for SQL Server};"
    r"Server=(localdb)\MSSQLLocalDB;"
    "Database=basrar_db;"
    "Trusted_Connection=yes;"
)
_engine = None
_sessionmaker = None


def build_database_url() -> str:
    if settings.DATABASE_URL:
        return settings.DATABASE_URL
    server = os.getenv("MSSQL_SERVER", "").strip()
    if server:
        driver = os.getenv("MSSQL_DRIVER", "ODBC Driver 18 for SQL Server")
        db = os.getenv("MSSQL_DATABASE", "basrar_db")
        user, pwd = os.getenv("MSSQL_USER", ""), os.getenv("MSSQL_PASSWORD", "")
        trust = os.getenv("MSSQL_TRUST_SERVER_CERTIFICATE", "no")
        if user:
            cs = f"Driver={{{driver}}};Server={server};Database={db};Uid={user};Pwd={pwd};Encrypt=yes;TrustServerCertificate={trust};"
        else:
            cs = f"Driver={{{driver}}};Server={server};Database={db};Trusted_Connection=yes;TrustServerCertificate={trust};"
        return "mssql+pyodbc:///?odbc_connect=" + urllib.parse.quote_plus(cs)
    if settings.IS_PROD:
        raise RuntimeError("No database configured. Set DATABASE_URL (or MSSQL_SERVER) when BASRAR_ENV=production.")
    log.warning("No DATABASE_URL/MSSQL_SERVER set: falling back to the local development SQL Server (localdb).")
    return f"mssql+pyodbc:///?odbc_connect={_LEGACY_LOCALDB}"


def configure_engine(url: str | None = None):
    """(Re)build the engine. Tests call this with an in-memory SQLite URL."""
    global _engine, _sessionmaker
    if _engine is not None:
        _engine.dispose()
    url = url or build_database_url()
    kw = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kw["connect_args"] = {"check_same_thread": False}
        if url in ("sqlite://", "sqlite:///:memory:"):
            kw["poolclass"] = StaticPool
    _engine = create_engine(url, **kw)
    _sessionmaker = sessionmaker(autocommit=False, autoflush=False, bind=_engine)
    return _engine


def get_engine():
    return _engine or configure_engine()


def get_sessionmaker():
    get_engine()
    return _sessionmaker


def get_db():
    db = get_sessionmaker()()
    try:
        yield db
    finally:
        db.close()


def init_schema():
    """Create any missing tables. Existing tables are never altered, so an existing production database keeps working untouched."""
    from app.models import auth as _auth, dataset as _dataset, user as _user  # noqa: F401  (register models)
    Base.metadata.create_all(bind=get_engine())
