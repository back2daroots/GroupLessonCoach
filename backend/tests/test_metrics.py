import pytest
from app.metrics import compute_participant_metrics


def test_compute_participant_metrics_empty():
    out = compute_participant_metrics(
        "p1", "Alice", [], 60000, []
    )
    assert out["participant_id"] == "p1"
    assert out["name"] == "Alice"
    assert out["talk_time_seconds"] == 0
    assert out["talk_time_percent"] == 0.0
    assert out["turns_count"] == 0
    assert out["wpm_estimate"] == 0.0


def test_compute_participant_metrics_single_segment():
    segments = [
        {"speaker_label": "SPEAKER_00", "start_ms": 0, "end_ms": 5000, "transcript": "Hello world one two three four five"}
    ]
    all_segments = list(segments)
    out = compute_participant_metrics("p1", "Alice", segments, 60000, all_segments)
    assert out["talk_time_seconds"] == 5.0
    assert out["talk_time_percent"] == pytest.approx(5000 / 60000 * 100)
    assert out["turns_count"] == 1
    assert out["wpm_estimate"] == pytest.approx(10 / (5 / 60))  # 10 words in 5 sec = 120 wpm


def test_compute_participant_metrics_multiple_turns():
    segments = [
        {"speaker_label": "A", "start_ms": 0, "end_ms": 3000, "transcript": "Hi there"},
        {"speaker_label": "A", "start_ms": 5000, "end_ms": 8000, "transcript": "How are you"},
    ]
    all_segments = list(segments)
    out = compute_participant_metrics("p1", "Alice", segments, 10000, all_segments)
    assert out["turns_count"] == 2
    assert out["talk_time_seconds"] == 6.0
    assert out["talk_time_percent"] == pytest.approx(60.0)
