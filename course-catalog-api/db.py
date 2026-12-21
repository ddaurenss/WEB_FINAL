from datetime import datetime
from sqlalchemy import DateTime, MetaData, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from config import settings

def normalize_database_url(url: str) -> str:
    # Render provides postgres:// or postgresql:// URLs. This project uses
    # psycopg 3, so make the driver explicit instead of relying on psycopg2.
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url

NAMING_CONVENTION = {
    "ix": "%(table_name)s_%(column_0_N_name)s_idx",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "fk": "%(table_name)s_%(column_0_name)s_fkey",
    "pk": "%(table_name)s_pkey",
}
class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)
    type_annotation_map = {str: Text, datetime: DateTime(timezone=True)}

engine = create_engine(normalize_database_url(settings.database_url), echo=settings.sql_echo)
SessionLocal = sessionmaker(engine)

def get_db():
    with SessionLocal() as db:
        yield db
