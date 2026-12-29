from datetime import datetime, timezone
from sqlalchemy import Column, String, Integer, Float, DateTime
from .database import Base, utc_now


class LLMCallLogDB(Base):
    """LLM 調用追蹤表"""
    __tablename__ = 'llm_call_logs'

    id = Column(String(50), primary_key=True)
    timestamp = Column(DateTime, default=utc_now)
    feature = Column(String(100))
    model = Column(String(100))
    model_tier = Column(String(50))
    prompt_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    latency_ms = Column(Integer)
    estimated_cost_usd = Column(Float, default=0.0)
    session_id = Column(String(50), nullable=True)
    project_id = Column(String(50), nullable=True)
    success = Column(Integer, default=1)
