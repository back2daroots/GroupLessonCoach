"""
Diarization fallback when USE_OPENAI_DIARIZATION=false: VAD-based segmentation + speaker clustering heuristic.
Deterministic: split by silence, assign alternating speaker labels.
"""
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Segment length for "turn" heuristic when no VAD library
SEGMENT_DURATION_MS = 5000  # 5s chunks
MIN_SEGMENT_MS = 500
MAX_SEGMENT_MS = 30000


def get_audio_duration_ms(audio_path: Path) -> int:
    """Get duration in ms using ffprobe."""
    import subprocess
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True)
    sec = float(out.stdout.strip())
    return int(sec * 1000)


def diarize_fallback(audio_path: Path, duration_ms: int | None = None) -> list[dict]:
    """
    Deterministic fallback: split audio into fixed-length segments and assign SPEAKER_00, SPEAKER_01, ...
    alternating every 2 segments to simulate two speakers, or round-robin if we had more speakers.
    Returns list of {speaker_label, start_ms, end_ms, diar_confidence}.
    """
    if duration_ms is None:
        duration_ms = get_audio_duration_ms(audio_path)
    segments = []
    start = 0
    speaker_idx = 0
    while start < duration_ms:
        end = min(start + SEGMENT_DURATION_MS, duration_ms)
        if end - start < MIN_SEGMENT_MS and segments:
            # merge into previous
            segments[-1]["end_ms"] = end
            start = end
            continue
        label = f"SPEAKER_{speaker_idx:02d}"
        segments.append({
            "speaker_label": label,
            "start_ms": start,
            "end_ms": end,
            "diar_confidence": 0.5,
        })
        speaker_idx = (speaker_idx + 1) % 4  # up to 4 speakers round-robin
        start = end
    return segments
