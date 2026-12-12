from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.core.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    # Explicit lengths: SQL Server cannot index VARCHAR(max), so an unbounded unique e-mail column cannot be created on a fresh database.
    # (Existing tables are never altered by create_all, so databases created earlier keep working as they are.)
    username = Column(String(120), nullable=False)
    email = Column(String(320), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    datasets = relationship("Dataset", back_populates="owner", cascade="all, delete-orphan")