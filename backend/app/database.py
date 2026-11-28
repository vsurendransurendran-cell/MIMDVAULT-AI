from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from pgvector.psycopg import register_vector
from .config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args={"prepare_threshold": None})
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        try:
            raw = db.connection().connection
            register_vector(raw)
        except Exception:
            pass
        yield db
    finally:
        db.close()
