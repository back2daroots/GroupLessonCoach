"""
RQ worker: run pipeline job for session_id.
"""
import os
import logging
from redis import Redis
from rq import Worker, Queue, Connection
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.pipeline import run_pipeline, run_report_regeneration

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

QUEUE_NAME = "grouplesson"


def run_session_pipeline(session_id: str) -> None:
    db: Session = SessionLocal()
    try:
        run_pipeline(session_id, db)
    finally:
        db.close()


def run_report_regen(session_id: str) -> None:
    db: Session = SessionLocal()
    try:
        run_report_regeneration(session_id, db)
    finally:
        db.close()


def main():
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    redis_conn = Redis.from_url(redis_url)
    with Connection(redis_conn):
        q = Queue(QUEUE_NAME)
        worker = Worker([q], connection=redis_conn)
        worker.work()


if __name__ == "__main__":
    main()
