"""
OpenAI transcription: Audio Transcriptions endpoint.
Supports gpt-4o-mini-transcribe (configurable). Diarization via gpt-4o-transcribe-diarize when enabled.
"""
import json
import logging
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from openai import OpenAI
from app.config import settings

logger = logging.getLogger(__name__)

DIARIZE_MODEL = "gpt-4o-transcribe-diarize"


class OpenAITranscriber:
    def __init__(self, api_key: str | None = None):
        self.client = OpenAI(api_key=api_key or settings.openai_api_key)
        self.model = settings.openai_transcribe_model
        self.use_diarization = settings.use_openai_diarization

    def extract_audio_16k_wav(self, media_path: Path) -> Path:
        """Extract mono 16kHz wav for processing using ffmpeg."""
        out = media_path.parent / "audio_16k.wav"
        cmd = [
            "ffmpeg", "-y", "-i", str(media_path),
            "-ac", "1", "-ar", "16000",
            "-acodec", "pcm_s16le",
            str(out),
        ]
        subprocess.run(cmd, check=True, capture_output=True)
        return out

    def _transcribe_with_retry(self, audio_path: Path, language: str | None = None, **kwargs) -> Any:
        import time
        for attempt in range(3):
            try:
                with open(audio_path, "rb") as f:
                    resp = self.client.audio.transcriptions.create(
                        file=f,
                        model=kwargs.get("model", self.model),
                        language=language or None,
                        **{k: v for k, v in kwargs.items() if k != "model"},
                    )
                return resp
            except Exception as e:
                wait = 2 ** attempt
                logger.warning("Transcription attempt %s failed: %s; retry in %ss", attempt + 1, e, wait)
                time.sleep(wait)
        raise RuntimeError("Transcription failed after retries")

    def transcribe_diarized(self, audio_path: Path, language: str | None = None) -> dict:
        """Use gpt-4o-transcribe-diarize; returns diarized segments."""
        with open(audio_path, "rb") as f:
            resp = self.client.audio.transcriptions.create(
                file=f,
                model=DIARIZE_MODEL,
                language=language,
                response_format="diarized_json",
                chunking_strategy="auto",
            )
        # API returns object with .segments, .duration, .text
        segments = []
        for seg in getattr(resp, "segments", []) or []:
            start = getattr(seg, "start", 0) or 0
            end = getattr(seg, "end", 0) or 0
            speaker = getattr(seg, "speaker", "unknown") or "unknown"
            text = getattr(seg, "text", "") or ""
            segments.append({
                "speaker_label": str(speaker) if not str(speaker).startswith("SPEAKER") else str(speaker),
                "start_ms": int(start * 1000),
                "end_ms": int(end * 1000),
                "diar_confidence": 0.9,
                "transcript": text.strip(),
                "asr_confidence": 0.9,
            })
        return {"segments": segments, "duration_seconds": getattr(resp, "duration", None)}

    def transcribe_simple(self, audio_path: Path, language: str | None = None) -> str:
        """Single block transcription (no diarization)."""
        resp = self._transcribe_with_retry(audio_path, language=language)
        return getattr(resp, "text", "") or str(resp)

    def transcribe_segment(self, audio_path: Path, start_ms: int, end_ms: int, language: str | None = None) -> str:
        """Transcribe a segment by extracting slice with ffmpeg then calling API."""
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            start_s = start_ms / 1000.0
            duration_s = (end_ms - start_ms) / 1000.0
            cmd = [
                "ffmpeg", "-y", "-i", str(audio_path),
                "-ss", str(start_s), "-t", str(duration_s),
                "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le",
                str(tmp_path),
            ]
            subprocess.run(cmd, check=True, capture_output=True)
            return self.transcribe_simple(tmp_path, language=language)
        finally:
            if tmp_path.exists():
                tmp_path.unlink()
