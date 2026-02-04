"""
Pipeline: media -> ffmpeg extract -> diarization -> transcription -> store segments -> metrics -> reports.
"""
import logging
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Session as SessionModel, Participant, DiarizedSpeaker, Segment, Metric, Report, TeacherReport
from app.storage import storage
from app.openai_transcriber import OpenAITranscriber
from app.openai_reports import OpenAIReportGenerator
from app.diarization import diarize_fallback, get_audio_duration_ms
from app.metrics import compute_participant_metrics

logger = logging.getLogger(__name__)


def run_pipeline(session_id: str, db: Session) -> None:
    try:
        session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if not session or not session.media_path:
            if session:
                session.status = "failed"
                session.error_log = "Session or media not found"
                db.commit()
            return
        session.status = "processing"
        session.error_log = None
        db.commit()

        media_path = Path(session.media_path)
        if not media_path.is_absolute():
            media_path = storage.root / session_id / media_path.name
        if not media_path.exists():
            session.status = "failed"
            session.error_log = "Media file not found"
            db.commit()
            return

        transcriber = OpenAITranscriber()
        audio_16k = transcriber.extract_audio_16k_wav(media_path)
        duration_ms = get_audio_duration_ms(audio_16k)
        session.media_duration_seconds = duration_ms / 1000.0
        db.commit()

        # Diarization
        if settings.use_openai_diarization and settings.openai_api_key:
            try:
                diar_result = transcriber.transcribe_diarized(audio_16k, session.target_language)
                segments_data = diar_result.get("segments", [])
                for s in segments_data:
                    s.setdefault("transcript", "")
                    s.setdefault("asr_confidence", 0.9)
            except Exception as e:
                logger.warning("OpenAI diarization failed, using fallback: %s", e)
                segments_data = []
                for s in diarize_fallback(audio_16k, duration_ms):
                    segments_data.append({**s, "transcript": None, "asr_confidence": None})
        else:
            segments_data = []
            for s in diarize_fallback(audio_16k, duration_ms):
                segments_data.append({**s, "transcript": None, "asr_confidence": None})

        # Unique speaker labels
        speaker_labels = list({s["speaker_label"] for s in segments_data})
        for label in speaker_labels:
            existing = db.query(DiarizedSpeaker).filter(
                DiarizedSpeaker.session_id == session_id,
                DiarizedSpeaker.label == label,
            ).first()
            if not existing:
                db.add(DiarizedSpeaker(session_id=session_id, label=label))

        # Transcription per segment (if not already from diarize API)
        for seg in segments_data:
            if seg.get("transcript") is None:
                try:
                    text = transcriber.transcribe_segment(
                        audio_16k,
                        seg["start_ms"],
                        seg["end_ms"],
                        session.target_language,
                    )
                    seg["transcript"] = text
                    seg["asr_confidence"] = 0.9
                except Exception as e:
                    logger.warning("Segment transcription failed: %s", e)
                    seg["transcript"] = ""
                    seg["asr_confidence"] = 0.0

        # Store segments
        db.query(Segment).filter(Segment.session_id == session_id).delete()
        for s in segments_data:
            db.add(Segment(
                session_id=session_id,
                speaker_label=s["speaker_label"],
                start_ms=s["start_ms"],
                end_ms=s["end_ms"],
                diar_confidence=s.get("diar_confidence"),
                transcript=s.get("transcript") or "",
                asr_confidence=s.get("asr_confidence"),
            ))
        db.commit()

        # Metrics per mapped participant
        all_segments = [{"speaker_label": s.speaker_label, "start_ms": s.start_ms, "end_ms": s.end_ms, "transcript": s.transcript or ""}
                        for s in db.query(Segment).filter(Segment.session_id == session_id).order_by(Segment.start_ms).all()]
        participants = db.query(Participant).filter(Participant.session_id == session_id).all()
        speaker_to_participant = {}
        for ds in db.query(DiarizedSpeaker).filter(DiarizedSpeaker.session_id == session_id, DiarizedSpeaker.mapped_participant_id.isnot(None)).all():
            speaker_to_participant[ds.label] = ds.mapped_participant_id

        for p in participants:
            pid = str(p.id)
            segs = [{"speaker_label": s["speaker_label"], "start_ms": s["start_ms"], "end_ms": s["end_ms"], "transcript": s["transcript"]}
                 for s in all_segments if speaker_to_participant.get(s["speaker_label"]) == pid]
            metrics = compute_participant_metrics(pid, p.name, segs, duration_ms, all_segments)
            db.query(Metric).filter(Metric.participant_id == pid).delete()
            db.add(Metric(participant_id=pid, computed_json=metrics))
        db.commit()

        # Reports: participant + teacher
        report_gen = OpenAIReportGenerator()
        lesson_meta = {"topic": session.topic, "target_language": session.target_language, "focus": session.focus}

        for p in participants:
            pid = str(p.id)
            m = db.query(Metric).filter(Metric.participant_id == pid).first()
            metrics_dict = m.computed_json if m else {}
            segs_for_p = [s for s in all_segments if speaker_to_participant.get(s["speaker_label"]) == pid]
            excerpts = [{"start_ms": s["start_ms"], "end_ms": s["end_ms"], "quote": (s.get("transcript") or "")[:200]} for s in segs_for_p[:12]]
            try:
                report = report_gen.participant_report_generator(p.name, metrics_dict, lesson_meta, excerpts)
                report_dict = report.model_dump()
            except Exception as e:
                logger.warning("Participant report failed: %s", e)
                report = report_gen._participant_report_fallback(p.name, metrics_dict)
                report_dict = report.model_dump()
            db.query(Report).filter(Report.participant_id == pid).delete()
            db.add(Report(participant_id=pid, report_json=report_dict))
        db.commit()

        per_student_metrics = []
        for p in participants:
            m = db.query(Metric).filter(Metric.participant_id == p.id).first()
            if m:
                per_student_metrics.append({"name": p.name, **m.computed_json})
        session_aggregates = {"duration_seconds": session.media_duration_seconds, "total_talk_seconds": sum(x.get("talk_time_seconds", 0) for x in per_student_metrics)}
        try:
            teacher_report = report_gen.teacher_report_generator(session_aggregates, per_student_metrics, [])
            tr_dict = teacher_report.model_dump()
        except Exception as e:
            logger.warning("Teacher report failed: %s", e)
            teacher_report = report_gen._teacher_report_fallback(per_student_metrics)
            tr_dict = teacher_report.model_dump()
        db.query(TeacherReport).filter(TeacherReport.session_id == session_id).delete()
        db.add(TeacherReport(session_id=session_id, report_json=tr_dict))

        session.status = "completed"
        session.error_log = None
        db.commit()
    except Exception as e:
        logger.exception("Pipeline failed: %s", e)
        session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if session:
            session.status = "failed"
            session.error_log = str(e)
            db.commit()


def run_report_regeneration(session_id: str, db: Session) -> None:
    """After speaker mapping: recompute metrics for mapped participants and regenerate reports only."""
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session or session.status not in ("completed", "processing"):
        return
    all_segments = [{"speaker_label": s.speaker_label, "start_ms": s.start_ms, "end_ms": s.end_ms, "transcript": s.transcript or ""}
                    for s in db.query(Segment).filter(Segment.session_id == session_id).order_by(Segment.start_ms).all()]
    duration_ms = int((session.media_duration_seconds or 0) * 1000)
    speaker_to_participant = {}
    for ds in db.query(DiarizedSpeaker).filter(DiarizedSpeaker.session_id == session_id, DiarizedSpeaker.mapped_participant_id.isnot(None)).all():
        speaker_to_participant[ds.label] = str(ds.mapped_participant_id)
    participants = db.query(Participant).filter(Participant.session_id == session_id).all()
    report_gen = OpenAIReportGenerator()
    lesson_meta = {"topic": session.topic, "target_language": session.target_language, "focus": session.focus}
    for p in participants:
        pid = str(p.id)
        segs = [s for s in all_segments if speaker_to_participant.get(s["speaker_label"]) == pid]
        metrics = compute_participant_metrics(pid, p.name, segs, duration_ms, all_segments)
        db.query(Metric).filter(Metric.participant_id == pid).delete()
        db.add(Metric(participant_id=pid, computed_json=metrics))
        excerpts = [{"start_ms": s["start_ms"], "end_ms": s["end_ms"], "quote": (s.get("transcript") or "")[:200]} for s in segs[:12]]
        try:
            report = report_gen.participant_report_generator(p.name, metrics, lesson_meta, excerpts)
            report_dict = report.model_dump()
        except Exception:
            report = report_gen._participant_report_fallback(p.name, metrics)
            report_dict = report.model_dump()
        db.query(Report).filter(Report.participant_id == pid).delete()
        db.add(Report(participant_id=pid, report_json=report_dict))
    per_student_metrics = []
    for p in participants:
        m = db.query(Metric).filter(Metric.participant_id == p.id).first()
        if m:
            per_student_metrics.append({"name": p.name, **m.computed_json})
    session_aggregates = {"duration_seconds": session.media_duration_seconds, "total_talk_seconds": sum(x.get("talk_time_seconds", 0) for x in per_student_metrics)}
    try:
        teacher_report = report_gen.teacher_report_generator(session_aggregates, per_student_metrics, [])
        tr_dict = teacher_report.model_dump()
    except Exception:
        teacher_report = report_gen._teacher_report_fallback(per_student_metrics)
        tr_dict = teacher_report.model_dump()
    db.query(TeacherReport).filter(TeacherReport.session_id == session_id).delete()
    db.add(TeacherReport(session_id=session_id, report_json=tr_dict))
    db.commit()
        logger.exception("Pipeline failed: %s", e)
        session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if session:
            session.status = "failed"
            session.error_log = str(e)
            db.commit()
