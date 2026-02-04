from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db, SessionLocal
from app.models import Session as SessionModel, Participant, DiarizedSpeaker, Segment, Report, TeacherReport, MagicLinkToken
from app.schemas import (
    SessionCreate, SessionOut, ParticipantsSet, ParticipantOut, DiarizedSpeakerOut,
    SpeakerMapRequest, SegmentOut, MagicLinkRequest, MagicLinkVerify,
)
from app.storage import storage
from app.auth import generate_magic_token, create_signed_report_token, verify_signed_report_token
from app.tasks import enqueue_process, enqueue_report_regen
from datetime import datetime, timedelta


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage.root.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="GroupLessonCoach API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ----- Sessions -----
@app.post("/sessions", response_model=SessionOut)
def create_session(body: SessionCreate, db: Session = Depends(get_db)):
    s = SessionModel(
        title=body.title,
        topic=body.topic,
        target_language=body.target_language,
        focus=body.focus,
        status="draft",
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    return s


@app.post("/sessions/{session_id}/upload")
def upload_media(session_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    ext = Path(file.filename or "audio").suffix.lower()
    if ext not in (".mp3", ".mp4", ".m4a", ".wav", ".webm"):
        raise HTTPException(400, "Unsupported format. Use mp3, mp4, m4a, wav, or webm.")
    path = storage.save_original(session_id, file.filename or "upload", file.file)
    s.media_path = str(path)
    s.status = "uploaded"
    db.commit()
    return {"media_path": s.media_path, "status": s.status}


@app.post("/sessions/{session_id}/participants")
def set_participants(session_id: str, body: ParticipantsSet, db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    db.query(Participant).filter(Participant.session_id == session_id).delete()
    for name in body.names:
        db.add(Participant(session_id=session_id, name=name.strip()))
    db.commit()
    return {"participants": body.names}


@app.post("/sessions/{session_id}/process")
def process_session(session_id: str, db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    job_id = enqueue_process(session_id)
    if not job_id:
        raise HTTPException(503, "Could not enqueue job")
    return {"job_id": job_id, "status": "processing"}


@app.get("/sessions/{session_id}", response_model=SessionOut)
def get_session(session_id: str, db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    return s


@app.get("/sessions/{session_id}/participants", response_model=list[ParticipantOut])
def list_participants(session_id: str, db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    return db.query(Participant).filter(Participant.session_id == session_id).all()


@app.get("/sessions/{session_id}/speakers", response_model=list[DiarizedSpeakerOut])
def list_speakers(session_id: str, db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    return db.query(DiarizedSpeaker).filter(DiarizedSpeaker.session_id == session_id).all()


@app.post("/sessions/{session_id}/speakers/map")
def map_speakers(session_id: str, body: SpeakerMapRequest, db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    for m in body.mappings:
        ds = db.query(DiarizedSpeaker).filter(
            DiarizedSpeaker.session_id == session_id,
            DiarizedSpeaker.label == m.speaker_label,
        ).first()
        if ds:
            ds.mapped_participant_id = m.participant_id
    db.commit()
    enqueue_report_regen(session_id)
    return {"mapped": len(body.mappings)}


@app.get("/sessions/{session_id}/teacher-report")
def get_teacher_report(session_id: str, db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    tr = db.query(TeacherReport).filter(TeacherReport.session_id == session_id).order_by(TeacherReport.created_at.desc()).first()
    if not tr:
        raise HTTPException(404, "Teacher report not ready")
    return tr.report_json


@app.get("/sessions/{session_id}/segments", response_model=list[SegmentOut])
def list_segments(session_id: str, db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s:
        raise HTTPException(404, "Session not found")
    segs = db.query(Segment).filter(Segment.session_id == session_id).order_by(Segment.start_ms).all()
    return [SegmentOut(id=str(seg.id), speaker_label=seg.speaker_label, start_ms=seg.start_ms, end_ms=seg.end_ms, transcript=seg.transcript) for seg in segs]


@app.get("/sessions/{session_id}/media")
def serve_media(session_id: str, start: float = Query(0, description="Start time in seconds"), db: Session = Depends(get_db)):
    s = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not s or not s.media_path:
        raise HTTPException(404, "Media not found")
    path = Path(s.media_path)
    if not path.is_absolute():
        path = storage.root / session_id / path.name
    if not path.exists():
        raise HTTPException(404, "Media file not found")
    return FileResponse(path, media_type="audio/mpeg" if path.suffix == ".mp3" else "audio/wav")


# ----- Student report (signed link) -----
@app.get("/reports/{participant_id}")
def get_report_by_token(participant_id: str, token: str = Query(...), db: Session = Depends(get_db)):
    verified = verify_signed_report_token(token)
    if not verified or verified[0] != participant_id:
        raise HTTPException(403, "Invalid or expired link")
    report = db.query(Report).filter(Report.participant_id == participant_id).order_by(Report.created_at.desc()).first()
    if not report:
        raise HTTPException(404, "Report not found")
    return {"report": report.report_json, "report_id": str(report.id)}


@app.get("/sessions/{session_id}/participants/{participant_id}/share-link")
def get_share_link(session_id: str, participant_id: str, db: Session = Depends(get_db)):
    p = db.query(Participant).filter(Participant.session_id == session_id, Participant.id == participant_id).first()
    if not p:
        raise HTTPException(404, "Participant not found")
    report = db.query(Report).filter(Report.participant_id == participant_id).order_by(Report.created_at.desc()).first()
    if not report:
        raise HTTPException(404, "Report not ready")
    token = create_signed_report_token(participant_id, str(report.id))
    base = getattr(settings, "magic_link_base_url", "http://localhost:3000") or "http://localhost:3000"
    return {"url": f"{base}/r?participant_id={participant_id}&token={token}", "token": token}


# ----- Magic link auth -----
@app.post("/auth/magic-link")
def request_magic_link(body: MagicLinkRequest, db: Session = Depends(get_db)):
    token = generate_magic_token()
    expires = datetime.utcnow() + timedelta(minutes=15)
    db.add(MagicLinkToken(email=body.email, token=token, expires_at=expires))
    db.commit()
    link = f"{settings.magic_link_base_url}/auth/callback?token={token}"
    # In production send email; for MVP log or return in response for dev
    return {"message": "If this email is registered, you will receive a link.", "dev_link": link}


@app.post("/auth/verify")
def verify_magic_link(body: MagicLinkVerify, db: Session = Depends(get_db)):
    row = db.query(MagicLinkToken).filter(MagicLinkToken.token == body.token, MagicLinkToken.used == False).first()
    if not row or row.expires_at < datetime.utcnow():
        raise HTTPException(401, "Invalid or expired token")
    row.used = True
    db.commit()
    return {"email": row.email, "verified": True}


# ----- Health -----
@app.get("/health")
def health():
    return {"status": "ok"}
