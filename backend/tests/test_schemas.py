import pytest
from pydantic import ValidationError
from app.schemas import (
    ParticipantReport, StrengthItem, EvidenceItem, TopImprovement, ImprovementExample,
    PracticeStep, MetricsSnapshot, TeacherReport, ParticipationItem, CommonIssue, NextLessonPlanItem,
)


def test_participant_report_valid():
    r = ParticipantReport(
        student_name="Alice",
        summary="Good session.",
        strengths=[StrengthItem(title="Fluency", evidence=[EvidenceItem(start_ms=0, end_ms=1000, quote="Hello")])],
        top_improvements=[
            TopImprovement(
                title="Verb form",
                why_it_matters="Clarity",
                examples=[ImprovementExample(original="I go", better="I went", start_ms=0, end_ms=500)]
            )
        ],
        practice_plan=[PracticeStep(title="Drill", minutes=5, steps=["Step 1"])],
        metrics_snapshot=MetricsSnapshot(talk_time_percent=25.0, turns=10, wpm=120.0),
    )
    assert r.student_name == "Alice"
    assert r.metrics_snapshot.turns == 10


def test_participant_report_metrics_bounds():
    with pytest.raises(ValidationError):
        MetricsSnapshot(talk_time_percent=150, turns=-1, wpm=0)


def test_teacher_report_valid():
    r = TeacherReport(
        session_summary="Good class.",
        participation=[ParticipationItem(student_name="Alice", talk_time_percent=30.0, turns=5)],
        common_issues=[CommonIssue(title="Tense", description="Mixed tenses", activity_suggestion="Drill")],
        next_lesson_plan=[NextLessonPlanItem(title="Review", duration_min=10, instructions=["Recap"])],
    )
    assert len(r.participation) == 1
    assert r.participation[0].student_name == "Alice"
