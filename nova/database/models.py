from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(String(100), default="default", index=True)
    speaker = Column(String(50), nullable=False) # 'user', 'assistant', 'system'
    text = Column(Text, nullable=False)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class Memory(Base):
    __tablename__ = "memories"

    key = Column(String(255), primary_key=True, index=True)
    value = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class CommandLog(Base):
    __tablename__ = "commands_log"

    id = Column(Integer, primary_key=True, index=True)
    command = Column(String(1000), nullable=False)
    action_type = Column(String(100), nullable=True)
    permission_level = Column(Integer, default=1)
    status = Column(String(50), default="pending") # 'pending', 'approved', 'denied', 'executed', 'failed'
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
