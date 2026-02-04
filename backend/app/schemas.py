from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


# ----- ParticipantReport (strict JSON schema for LLM output) -----
class EvidenceItem(BaseModel):
    start_ms: int
    end_ms: int
    quote: str = Field(..., max_length=200)


class StrengthItem(BaseModel):
    title: str
    evidence: list[EvidenceItem] = Field(default_factory=list, max_length=5)


class ImprovementExample(BaseModel):
    original: str = Field(..., max_length=200)
    better: str = Field(..., max_length=200)
    start_ms: int
    end_ms: int


class TopImprovement(BaseModel):
    title: str
    why_it_matters: str = Field(..., max_length=500)
    examples: list[ImprovementExample] = Field(default_factory=list, max_length=3)


class PracticeStep(BaseModel):
    title: str
    minutes: int = Field(..., ge=1, le=15)
    steps: list[str] = Field(default_factory=list, max_length=5)


class MetricsSnapshot(BaseModel):
    talk_time_percent: float = Field(..., ge=0, le=100)
    turns: int = Field(..., ge=0)
    wpm: float = Field(..., ge=0)


class ParticipantReport(BaseModel):
    student_name: str
    summary: str = Field(..., max_length=1000)
    strengths: list[StrengthItem] = Field(default_factory=list, max_length=5)
    top_improvements: list[TopImprovement] = Field(default_factory=list, max_length=3)
    practice_plan: list[PracticeStep] = Field(default_factory=list, max_length=3)
    metrics_snapshot: MetricsSnapshot


# ----- TeacherReport -----
class ParticipationItem(BaseModel):
    student_name: str
    talk_time_percent: float = Field(..., ge=0, le=100)
    turns: int = Field(..., ge=0)


class CommonIssue(BaseModel):
    title: str
    description: str = Field(..., max_length=500)
    activity_suggestion: str = Field(..., max_length=500)


class NextLessonPlanItem(BaseModel):
    title: str
    duration_min: int = Field(..., ge=1, le=60)
    instructions: list[str] = Field(default_factory=list, max_length=10)


class TeacherReport(BaseModel):
    session_summary: str = Field(..., max_length=2000)
    participation: list[ParticipationItem] = Field(default_factory=list)
    common_issues: list[CommonIssue] = Field(default_factory=list, max_length=10)
    next_lesson_plan: list[NextLessonPlanItem] = Field(default_factory=list, max_length=10)


# ----- API request/response schemas -----
class SessionCreate(BaseModel):
    title: str | None = None
    topic: str | None = None
    target_language: str | None = None
    focus: str | None = None  # fluency | accuracy | interactions


class SessionOut(BaseModel):
    id: str
    created_at: datetime
    title: str | None
    topic: str | None
    target_language: str | None
    focus: str | None
    status: str
    media_path: str | None
    media_duration_seconds: float | None
    error_log: str | None

    class Config:
        from_attributes = True


class ParticipantCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=256)


class ParticipantsSet(BaseModel):
    names: list[str] = Field(..., min_length=1, max_length=50)


class ParticipantOut(BaseModel):
    id: str
    session_id: str
    name: str

    class Config:
        from_attributes = True


class DiarizedSpeakerOut(BaseModel):
    id: str
    session_id: str
    label: str
    mapped_participant_id: str | None

    class Config:
        from_attributes = True


class SpeakerMap(BaseModel):
    speaker_label: str
    participant_id: str


class SpeakerMapRequest(BaseModel):
    mappings: list[SpeakerMap]


class SegmentOut(BaseModel):
    id: str
    speaker_label: str
    start_ms: int
    end_ms: int
    transcript: str | None

    class Config:
        from_attributes = True


class MagicLinkRequest(BaseModel):
    email: str = Field(..., min_length=1)


class MagicLinkVerify(BaseModel):
    token: str
