from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase, Session
from typing import Generator
from app.core.config import settings

# In SQLAlchemy 2.0, the preferred way is subclassing DeclarativeBase.
class Base(DeclarativeBase):
    pass

# Configure connection pooling and engine settings based on database type
# SQLite does not support pool_size and max_overflow connection properties
is_sqlite = settings.DATABASE_URL.startswith("sqlite")

if is_sqlite:
    engine = create_engine(
        settings.DATABASE_URL,
        connect_args={"check_same_thread": False}
    )
else:
    engine = create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,  # Verifies connection viability before checkout
        pool_size=5,
        max_overflow=10
    )

# Request-scoped session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

def get_db() -> Generator[Session, None, None]:
    """Dependency helper to get database session with automatic cleanup."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
