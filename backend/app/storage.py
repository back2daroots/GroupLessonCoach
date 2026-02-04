"""
Storage abstraction: local filesystem for dev; can be swapped for S3 later.
"""
from pathlib import Path
from typing import BinaryIO
from app.config import settings


class Storage:
    def __init__(self, root: Path | None = None):
        self.root = Path(root or settings.media_root)
        self.root.mkdir(parents=True, exist_ok=True)

    def session_dir(self, session_id: str) -> Path:
        p = self.root / session_id
        p.mkdir(parents=True, exist_ok=True)
        return p

    def save_original(self, session_id: str, filename: str, content: BinaryIO) -> Path:
        session_path = self.session_dir(session_id)
        out = session_path / f"original{Path(filename).suffix}"
        with open(out, "wb") as f:
            f.write(content.read())
        return out

    def path_audio_wav(self, session_id: str) -> Path:
        return self.session_dir(session_id) / "audio_16k.wav"

    def get_media_path(self, session_id: str, relative: str) -> Path:
        return self.session_dir(session_id) / relative

    def exists(self, path: Path) -> bool:
        return path.is_file()

    def open_read(self, path: Path):
        return open(path, "rb")


storage = Storage()
