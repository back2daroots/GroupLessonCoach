# GroupLessonCoach

MVP web app that analyzes a group lesson recording (audio/video) and returns personalized AI feedback for each participant plus a teacher dashboard.

## Tech stack

- **Backend:** Python FastAPI
- **Async jobs:** RQ + Redis
- **DB:** PostgreSQL with SQLAlchemy
- **Storage:** Local filesystem (`media/`) for dev; abstracted for future S3
- **Frontend:** Next.js (App Router) + TypeScript + Tailwind
- **Auth:** Magic link for teacher; signed links for students (no student accounts)
- **Deployment:** Docker Compose (frontend, backend, worker, redis, postgres)

## Environment variables

Create a `.env` at the repo root (or set in shell) for Docker Compose:

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | Required for transcription and reports | — |
| `OPENAI_TRANSCRIBE_MODEL` | Transcription model | `gpt-4o-mini-transcribe` |
| `OPENAI_REPORT_MODEL` | Report generation model | `gpt-4o-mini` |
| `USE_OPENAI_DIARIZATION` | Use OpenAI diarization model | `false` |
| `SECRET_KEY` | Auth/signing secret | (dev default in compose) |
| `DATABASE_URL` | PostgreSQL URL | (set in compose) |
| `REDIS_URL` | Redis URL | (set in compose) |
| `MEDIA_ROOT` | Media storage path | `./media` (backend) |
| `NEXT_PUBLIC_API_URL` | Backend URL (used by Next.js rewrites; in Docker use `http://backend:8000`) | `http://localhost:8000` |

Backend-only (never expose to frontend): `OPENAI_API_KEY`, `SECRET_KEY`.

## Setup and run

### With Docker Compose (recommended)

1. Clone and go to the repo:
   ```bash
   cd GroupLessonCoach
   ```

2. Create `.env` with at least:
   ```env
   OPENAI_API_KEY=sk-...
   ```

3. Build and start:
   ```bash
   docker compose up -d
   ```

4. Run migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```

5. Open:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - Docs: http://localhost:8000/docs

### Local development (no Docker for app code)

1. Start Postgres and Redis (e.g. with Docker):
   ```bash
   docker compose up -d postgres redis
   ```

2. Backend:
   ```bash
   cd backend
   uv sync   # or: pip install -e .
   cp ../.env.example .env   # set OPENAI_API_KEY, DATABASE_URL, REDIS_URL
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

3. Worker (separate terminal):
   ```bash
   cd backend
   uv run python -m app.worker
   ```

4. Frontend:
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

### Makefile

- `make up` — start stack with Docker Compose
- `make down` — stop stack
- `make migrate` — run Alembic migrations
- `make dev-backend` — run backend locally (expects postgres + redis)
- `make dev-worker` — run RQ worker
- `make dev-frontend` — run Next.js dev server
- `make test` — run backend tests

## End-to-end flow

1. **Teacher:** Open `/`, request magic link (or skip to new session).
2. **Teacher:** Go to `/sessions/new` — create session (title, topic, language, focus), upload recording (mp3/mp4/m4a/wav/webm), enter roster (names), click “Set roster & generate feedback”.
3. **System:** Enqueues pipeline: extract audio with ffmpeg → diarization (OpenAI or VAD fallback) → transcription (OpenAI) → metrics → participant + teacher reports.
4. **Teacher:** Open `/sessions/{id}` — see status, roster, speaker mapping table with audio preview per speaker. Map Speaker A/B/C to roster names, then “Save mapping & regenerate reports”.
5. **Teacher:** Open `/sessions/{id}/dashboard` — view teacher report (participation, common issues, next lesson plan) and copy shareable links per student.
6. **Student:** Open shared link (e.g. `/r?participant_id=...&token=...`) — view personalized report (summary, strengths, improvements, practice plan, metrics).

## API endpoints (summary)

- `POST /sessions` — create session
- `POST /sessions/{id}/upload` — upload media (multipart)
- `POST /sessions/{id}/participants` — set roster (JSON body `{ "names": ["Alice", "Bob"] }`)
- `POST /sessions/{id}/process` — enqueue pipeline
- `GET /sessions/{id}` — session status/summary
- `GET /sessions/{id}/speakers` — diarized speakers + mapping
- `POST /sessions/{id}/speakers/map` — map speaker labels to participant IDs; enqueues report regen
- `GET /sessions/{id}/teacher-report` — teacher report JSON
- `GET /sessions/{id}/media?start=0` — stream media (for playback/seek)
- `GET /reports/{participant_id}?token=...` — student report (signed link)
- `GET /sessions/{id}/participants/{participant_id}/share-link` — get signed URL for student
- `POST /auth/magic-link` — request magic link (body `{ "email": "..." }`)

## Pipeline (MVP)

- **Media:** Stored under `media/{session_id}/original.*`; ffmpeg extracts mono 16 kHz WAV for processing.
- **Diarization:** If `USE_OPENAI_DIARIZATION=true`, uses `gpt-4o-transcribe-diarize`; else VAD-based segmentation + heuristic speaker labels.
- **Transcription:** OpenAI Audio Transcriptions (`gpt-4o-mini-transcribe` by default) per segment with retry/backoff.
- **Metrics:** Per participant (when mapped): talk_time_seconds, talk_time_percent, turns_count, avg_turn_length_seconds, wpm_estimate, pause_ratio, questions_count, overlap_count, responsiveness.
- **Reports:** OpenAI (Chat Completions with JSON schema) for ParticipantReport and TeacherReport; Pydantic validation with repair and template fallback if API fails.

## Tests

From `backend/`:

```bash
uv run pytest -v
# or
make test
```

Covers: metrics computation, Pydantic schema validation, token signing/verifying.

## Sample run without OpenAI

If the OpenAI API key is missing or a call fails, the pipeline will mark the job as failed (with error log). Report generators fall back to template reports when the API call fails so you can still test the UI with stub data after a successful pipeline run (e.g. with a small sample audio and diarization fallback).
