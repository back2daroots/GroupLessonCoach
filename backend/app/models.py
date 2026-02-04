import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, ForeignKey, DateTime, Text, JSON, BigInteger
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.database import Base


def gen_uuid():
    return str(uuid.uuid4())


class Session(Base):
    __tablename__ = "sessions"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    title = Column(String(512), nullable=True)
    topic = Column(String(512), nullable=True)
    target_language = Column(String(32), nullable=True)
    focus = Column(String(64), nullable=True)  # fluency / accuracy / interactions
    status = Column(String(32), default="draft")  # draft, uploaded, processing, completed, failed
    media_path = Column(String(1024), nullable=True)
    media_duration_seconds = Column(Float, nullable=True)
    error_log = Column(Text, nullable=True)
    teacher_email = Column(String(256), nullable=True)

    participants = relationship("Participant", back_populates="session", cascade="all, delete-orphan")
    diarized_speakers = relationship("DiarizedSpeaker", back_populates="session", cascade="all, delete-orphan")
    segments = relationship("Segment", back_populates="session", cascade="all, delete-orphan")
    teacher_reports = relationship("TeacherReport", back_populates="session", cascade="all, delete-orphan")


class Participant(Base):
    __tablename__ = "participants"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    session_id = Column(UUID(as_uuid=False), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(256), nullable=False)

    session = relationship("Session", back_populates="participants")
    diarized_speakers = relationship("DiarizedSpeaker", back_populates="mapped_participant")
    metrics = relationship("Metric", back_populates="participant", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="participant", cascade="all, delete-orphan")


class DiarizedSpeaker(Base):
    __tablename__ = "diarized_speakers"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    session_id = Column(UUID(as_uuid=False), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    label = Column(String(64), nullable=False)  # SPEAKER_00, A, etc.
    mapped_participant_id = Column(UUID(as_uuid=False), ForeignKey("participants.id", ondelete="SET NULL"), nullable=True)

    session = relationship("Session", back_populates="diarized_speakers")
    mapped_participant = relationship("Participant", back_populates="diarized_speakers")


class Segment(Base):
    __tablename__ = "segments"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    session_id = Column(UUID(as_uuid=False), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    speaker_label = Column(String(64), nullable=False)
    start_ms = Column(BigInteger, nullable=False)
    end_ms = Column(BigInteger, nullable=False)
    diar_confidence = Column(Float, nullable=True)
    transcript = Column(Text, nullable=True)
    asr_confidence = Column(Float, nullable=True)

    session = relationship("Session", back_populates="segments")


class Metric(Base):
    __tablename__ = "metrics"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    participant_id = Column(UUID(as_uuid=False), ForeignKey("participants.id", ondelete="CASCADE"), nullable=False)
    computed_json = Column(JSON, nullable=False)

    participant = relationship("Participant", back_populates="metrics")


class Report(Base):
    __tablename__ = "reports"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    participant_id = Column(UUID(as_uuid=False), ForeignKey("participants.id", ondelete="CASCADE"), nullable=False)
    report_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    participant = relationship("Participant", back_populates="reports")


class TeacherReport(Base):
    __tablename__ = "teacher_reports"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    session_id = Column(UUID(as_uuid=False), ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False)
    report_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    session = relationship("Session", back_populates="teacher_reports")


class MagicLinkToken(Base):
    __tablename__ = "magic_link_tokens"

    id = Column(UUID(as_uuid=False), primary_key=True, default=gen_uuid)
    email = Column(String(256), nullable=False)
    token = Column(String(128), nullable=False, unique=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    used = Column(Boolean, default=False)
