"""
Per-participant metrics: talk_time_seconds, talk_time_percent, turns_count, avg_turn_length_seconds,
wpm_estimate, pause_ratio, questions_count, overlap_count, responsiveness (turn adjacency).
"""
import re
from typing import Any

WH_WORDS = re.compile(r"\b(what|when|where|which|who|whom|whose|why|how)\b", re.I)
QUESTION_MARK = re.compile(r"\?")


def compute_participant_metrics(
    participant_id: str,
    participant_name: str,
    segments: list[dict],
    total_duration_ms: int,
    all_segments_ordered: list[dict],
) -> dict[str, Any]:
    """Compute metrics for one participant (mapped speaker segments only)."""
    if not segments:
        return {
            "participant_id": participant_id,
            "name": participant_name,
            "talk_time_seconds": 0,
            "talk_time_percent": 0.0,
            "turns_count": 0,
            "avg_turn_length_seconds": 0.0,
            "wpm_estimate": 0.0,
            "pause_ratio": 0.0,
            "questions_count": 0,
            "overlap_count": 0,
            "responsiveness": 0.0,
        }
    talk_ms = sum(s["end_ms"] - s["start_ms"] for s in segments)
    talk_seconds = talk_ms / 1000.0
    total_seconds = total_duration_ms / 1000.0
    talk_time_percent = (talk_ms / total_duration_ms * 100) if total_duration_ms else 0
    turns_count = len(segments)
    avg_turn_length_seconds = talk_seconds / turns_count if turns_count else 0

    word_count = 0
    questions_count = 0
    for s in segments:
        t = (s.get("transcript") or "").strip()
        word_count += len(t.split())
        if "?" in t or WH_WORDS.search(t):
            questions_count += 1
    speaking_minutes = talk_seconds / 60.0
    wpm_estimate = word_count / speaking_minutes if speaking_minutes > 0 else 0

    # Pause ratio: gaps within this speaker's turns (between consecutive segments)
    gaps_ms = 0
    sorted_segs = sorted(segments, key=lambda x: x["start_ms"])
    for i in range(1, len(sorted_segs)):
        gap = sorted_segs[i]["start_ms"] - sorted_segs[i - 1]["end_ms"]
        if gap > 0:
            gaps_ms += gap
    pause_ratio = gaps_ms / talk_ms if talk_ms else 0

    # Overlap: count when this speaker's segment overlaps with next segment (any speaker)
    overlap_count = 0
    for s in segments:
        for other in all_segments_ordered:
            if other is s:
                continue
            if other["speaker_label"] == s["speaker_label"]:
                continue
            if s["start_ms"] < other["end_ms"] and s["end_ms"] > other["start_ms"]:
                overlap_count += 1
                break
    overlap_count = min(overlap_count, len(segments))

    # Responsiveness: turn adjacency — count when this speaker's turn immediately follows another
    responsiveness = 0.0
    if len(all_segments_ordered) >= 2:
        prev_label = None
        for seg in all_segments_ordered:
            if seg["speaker_label"] == segments[0]["speaker_label"] and prev_label is not None:
                responsiveness += 1
            prev_label = seg["speaker_label"]
        responsiveness = responsiveness / max(turns_count, 1)

    return {
        "participant_id": participant_id,
        "name": participant_name,
        "talk_time_seconds": round(talk_seconds, 2),
        "talk_time_percent": round(talk_time_percent, 2),
        "turns_count": turns_count,
        "avg_turn_length_seconds": round(avg_turn_length_seconds, 2),
        "wpm_estimate": round(wpm_estimate, 2),
        "pause_ratio": round(pause_ratio, 2),
        "questions_count": questions_count,
        "overlap_count": overlap_count,
        "responsiveness": round(responsiveness, 2),
    }
