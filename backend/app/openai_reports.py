"""
OpenAI report generation: Responses API with strict JSON schema.
ParticipantReport and TeacherReport with Pydantic validation and repair.
"""
import json
import logging
from typing import Any

from openai import OpenAI
from app.config import settings
from app.schemas import ParticipantReport, TeacherReport

logger = logging.getLogger(__name__)

PARTICIPANT_REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_name": {"type": "string"},
        "summary": {"type": "string"},
        "strengths": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "evidence": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"start_ms": {"type": "integer"}, "end_ms": {"type": "integer"}, "quote": {"type": "string"}},
                            "required": ["start_ms", "end_ms", "quote"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["title", "evidence"],
                "additionalProperties": False,
            },
        },
        "top_improvements": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                    "examples": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {"original": {"type": "string"}, "better": {"type": "string"}, "start_ms": {"type": "integer"}, "end_ms": {"type": "integer"}},
                            "required": ["original", "better", "start_ms", "end_ms"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["title", "why_it_matters", "examples"],
                "additionalProperties": False,
            },
        },
        "practice_plan": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"title": {"type": "string"}, "minutes": {"type": "integer"}, "steps": {"type": "array", "items": {"type": "string"}}},
                "required": ["title", "minutes", "steps"],
                "additionalProperties": False,
            },
        },
        "metrics_snapshot": {
            "type": "object",
            "properties": {"talk_time_percent": {"type": "number"}, "turns": {"type": "integer"}, "wpm": {"type": "number"}},
            "required": ["talk_time_percent", "turns", "wpm"],
            "additionalProperties": False,
        },
    },
    "required": ["student_name", "summary", "strengths", "top_improvements", "practice_plan", "metrics_snapshot"],
    "additionalProperties": False,
}

TEACHER_REPORT_SCHEMA = {
    "type": "object",
    "properties": {
        "session_summary": {"type": "string"},
        "participation": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"student_name": {"type": "string"}, "talk_time_percent": {"type": "number"}, "turns": {"type": "integer"}},
                "required": ["student_name", "talk_time_percent", "turns"],
                "additionalProperties": False,
            },
        },
        "common_issues": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"title": {"type": "string"}, "description": {"type": "string"}, "activity_suggestion": {"type": "string"}},
                "required": ["title", "description", "activity_suggestion"],
                "additionalProperties": False,
            },
        },
        "next_lesson_plan": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"title": {"type": "string"}, "duration_min": {"type": "integer"}, "instructions": {"type": "array", "items": {"type": "string"}}},
                "required": ["title", "duration_min", "instructions"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["session_summary", "participation", "common_issues", "next_lesson_plan"],
    "additionalProperties": False,
}


class OpenAIReportGenerator:
    def __init__(self, api_key: str | None = None):
        self.client = OpenAI(api_key=api_key or settings.openai_api_key)
        self.model = settings.openai_report_model

    def _call_responses_api(self, instructions: str, user_content: str, schema: dict, schema_name: str) -> dict:
        """Use Chat Completions with response_format json_schema for strict JSON (Responses API compatible pattern)."""
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": instructions},
                {"role": "user", "content": user_content},
            ],
            response_format={"type": "json_schema", "json_schema": {"name": schema_name, "strict": True, "schema": schema}},
        )
        text = resp.choices[0].message.content
        return json.loads(text) if isinstance(text, str) else text

    def participant_report_generator(
        self,
        participant_name: str,
        metrics: dict,
        lesson_metadata: dict,
        excerpts: list[dict],
    ) -> ParticipantReport:
        """Generate ParticipantReport JSON; validate with Pydantic; repair up to 2 times then template fallback."""
        instructions = (
            "You are a constructive language lesson coach. Generate a personalized participant report as JSON. "
            "Focus on intelligibility and communication effectiveness; avoid accent bias. "
            "Use only short evidence quotes (max 25 words). Max 3 improvements, max 3 practice items. "
            "Output must match the exact JSON schema provided."
        )
        user = json.dumps({
            "participant_name": participant_name,
            "lesson_metadata": lesson_metadata,
            "metrics": metrics,
            "excerpts": excerpts[:12],
        }, indent=2)
        for attempt in range(3):
            try:
                data = self._call_responses_api(instructions, user, PARTICIPANT_REPORT_SCHEMA, "ParticipantReport")
                return ParticipantReport.model_validate(data)
            except Exception as e:
                if attempt < 2:
                    user = user + f"\n\nValidation error (repair and output valid JSON only): {e}"
                    continue
                return self._participant_report_fallback(participant_name, metrics)
        return self._participant_report_fallback(participant_name, metrics)

    def _participant_report_fallback(self, student_name: str, metrics: dict) -> ParticipantReport:
        from app.schemas import StrengthItem, EvidenceItem, TopImprovement, ImprovementExample, PracticeStep, MetricsSnapshot
        return ParticipantReport(
            student_name=student_name,
            summary="Report generation is temporarily unavailable. Here are your session metrics.",
            strengths=[StrengthItem(title="Participation", evidence=[EvidenceItem(start_ms=0, end_ms=0, quote="—")])],
            top_improvements=[],
            practice_plan=[PracticeStep(title="Review recording", minutes=5, steps=["Listen to key moments"])],
            metrics_snapshot=MetricsSnapshot(
                talk_time_percent=metrics.get("talk_time_percent", 0),
                turns=metrics.get("turns_count", 0),
                wpm=metrics.get("wpm_estimate", 0),
            ),
        )

    def teacher_report_generator(
        self,
        session_aggregates: dict,
        per_student_metrics: list[dict],
        top_excerpt_clusters: list[dict],
    ) -> TeacherReport:
        """Generate TeacherReport JSON; validate; repair then template fallback."""
        instructions = (
            "You are a language lesson coach. Generate a teacher dashboard report as JSON. "
            "Include participation balance, common class issues with activity suggestions, and next lesson plan. "
            "Output must match the exact JSON schema provided."
        )
        user = json.dumps({
            "session_aggregates": session_aggregates,
            "per_student_metrics": per_student_metrics,
            "top_excerpt_clusters": top_excerpt_clusters,
        }, indent=2)
        for attempt in range(3):
            try:
                data = self._call_responses_api(instructions, user, TEACHER_REPORT_SCHEMA, "TeacherReport")
                return TeacherReport.model_validate(data)
            except Exception as e:
                if attempt < 2:
                    user = user + f"\n\nValidation error (repair and output valid JSON only): {e}"
                    continue
                return self._teacher_report_fallback(per_student_metrics)
        return self._teacher_report_fallback(per_student_metrics)

    def _teacher_report_fallback(self, per_student_metrics: list[dict]) -> TeacherReport:
        from app.schemas import ParticipationItem, CommonIssue, NextLessonPlanItem
        participation = [
            ParticipationItem(student_name=m.get("name", "—"), talk_time_percent=m.get("talk_time_percent", 0), turns=m.get("turns_count", 0))
            for m in per_student_metrics
        ]
        return TeacherReport(
            session_summary="Report generation is temporarily unavailable. Review participation metrics below.",
            participation=participation,
            common_issues=[],
            next_lesson_plan=[NextLessonPlanItem(title="Review", duration_min=5, instructions=["Review session recording"])],
        )
