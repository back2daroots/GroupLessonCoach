import pytest
from app.auth import create_signed_report_token, verify_signed_report_token


def test_create_and_verify_signed_report_token():
    token = create_signed_report_token("participant-123", "report-456")
    assert isinstance(token, str)
    assert len(token) > 0
    result = verify_signed_report_token(token)
    assert result == ("participant-123", "report-456")


def test_verify_signed_report_token_invalid():
    assert verify_signed_report_token("invalid-token") is None
    assert verify_signed_report_token("") is None


def test_verify_signed_report_token_tampered():
    token = create_signed_report_token("p1", "r1")
    # Tamper with last character
    tampered = token[:-1] + ("x" if token[-1] != "x" else "y")
    assert verify_signed_report_token(tampered) is None
