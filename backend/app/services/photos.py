"""US-03: store claim photos safely.

The file type is checked from the file's first bytes, not from its name, and files get a
random name on disk, so an upload can never choose where it is written.
"""
import uuid
from pathlib import Path

from app.config import settings

SIGNATURES = {
    b"\xff\xd8\xff": ("image/jpeg", ".jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", ".png"),
}


class PhotoError(ValueError):
    pass


def detect_type(data: bytes) -> tuple[str, str]:
    for signature, kind in SIGNATURES.items():
        if data.startswith(signature):
            return kind
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", ".webp"
    raise PhotoError("Only JPEG, PNG or WebP photos can be uploaded")


def save_photo(claim_id: int, data: bytes) -> tuple[str, str, int]:
    """Check and store a photo. Returns (relative path, content type, size)."""
    if not data:
        raise PhotoError("The file is empty")
    if len(data) > settings.max_photo_bytes:
        raise PhotoError(f"Photos can be at most {settings.max_photo_bytes // (1024 * 1024)} MB")
    content_type, extension = detect_type(data)
    relative = Path(f"claim-{claim_id}") / f"{uuid.uuid4().hex}{extension}"
    target = settings.upload_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return relative.as_posix(), content_type, len(data)


def photo_file(relative_path: str) -> Path:
    path = (settings.upload_dir / relative_path).resolve()
    if settings.upload_dir.resolve() not in path.parents or not path.exists():
        raise FileNotFoundError(relative_path)
    return path
