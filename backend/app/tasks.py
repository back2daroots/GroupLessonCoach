"""Enqueue pipeline and report-regen jobs."""
import os
from redis import Redis
from rq import Queue

QUEUE_NAME = "grouplesson"


def _queue():
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    return Queue(QUEUE_NAME, connection=Redis.from_url(redis_url))


def enqueue_process(session_id: str) -> str | None:
    job = _queue().enqueue("app.worker.run_session_pipeline", session_id, job_timeout="30m")
    return job.id if job else None


def enqueue_report_regen(session_id: str) -> str | None:
    job = _queue().enqueue("app.worker.run_report_regen", session_id, job_timeout="10m")
    return job.id if job else None
