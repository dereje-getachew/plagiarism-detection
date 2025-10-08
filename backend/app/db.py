import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://student:secure_password@db:5432/academic_helper")

engine = create_engine(DATABASE_URL, pool_size=20, max_overflow=10)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Ensure models are imported and tables are created when the app imports db
try:
    # Import models to ensure they are registered on Base.metadata
    from . import models  # type: ignore
    Base.metadata.create_all(bind=engine)
except Exception:
    # If models are not available or DB not reachable at import time, skip
    pass
