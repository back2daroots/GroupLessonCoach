import secrets
from datetime import datetime, timedelta
from typing import Optional

from itsdangerous import URLSafeTimedSerializer, BadSignature
from app.config import settings


def generate_magic_token() -> str:
    return secrets.token_urlsafe(32)


def create_signed_report_token(participant_id: str, report_id: str) -> str:
    serializer = URLSafeTimedSerializer(settings.secret_key, salt="report-token")
    payload = f"{participant_id}:{report_id}"
    return serializer.dumps(payload)


def verify_signed_report_token(token: str, max_age_seconds: int = 60 * 60 * 24 * 365) -> Optional[tuple[str, str]]:
    serializer = URLSafeTimedSerializer(settings.secret_key, salt="report-token")
    try:
        payload = serializer.loads(token, max_age=max_age_seconds)
        parts = payload.split(":", 1)
        if len(parts) == 2:
            return (parts[0], parts[1])
    except BadSignature:
        pass
    return None
