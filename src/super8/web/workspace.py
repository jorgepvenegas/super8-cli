"""Isolated temporary workspace storage for uploaded clips, previews, and renders."""

from __future__ import annotations

import asyncio
import re
import shutil
import tempfile
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from super8.batch import SUPPORTED_EXTENSIONS
from super8.errors import Super8Error
from super8.ffmpeg import probe_media
from super8.models import MediaInfo

CHUNK_SIZE = 1024 * 1024
DEFAULT_MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024
DEFAULT_TTL_SECONDS = 3600.0

_TOKEN_RE = re.compile(r"^[0-9a-f]{32}$")
_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9._-]+")
_MAX_STEM_LENGTH = 120


class WorkspaceError(Super8Error):
    """Base error raised by temporary workspace operations."""


class WorkspaceValidationError(WorkspaceError):
    """Raised when an upload, filename, or workspace token fails validation."""


class WorkspaceNotFoundError(WorkspaceError):
    """Raised when a requested clip, preview, or job resource does not exist."""


class AsyncChunkReader(Protocol):
    """Minimal async streaming interface satisfied by FastAPI UploadFile."""

    async def read(self, size: int = -1) -> bytes: ...


@dataclass(frozen=True, slots=True)
class ClipRecord:
    """Metadata and disk location for an uploaded video clip."""

    clip_id: str
    filename: str
    source_path: Path
    directory: Path
    size_bytes: int
    media_info: MediaInfo
    created_at: float


@dataclass(frozen=True, slots=True)
class PreviewRecord:
    """Metadata and disk location for a generated short preview MP4."""

    preview_id: str
    clip_id: str
    path: Path
    created_at: float


def validate_token(token: str, *, label: str = "id") -> str:
    """Validate that an opaque workspace identifier is a 32-char lowercase hex token."""
    if not _TOKEN_RE.fullmatch(token):
        raise WorkspaceValidationError(f"Invalid {label}: {token!r}.")
    return token


def sanitize_filename(raw_name: str | None) -> str:
    """Sanitize an uploaded filename, stripping paths and enforcing supported video extensions."""
    if not raw_name:
        raise WorkspaceValidationError("Uploaded file is missing a filename.")

    basename = Path(raw_name.replace("\\", "/")).name.strip()
    if not basename or basename in {".", ".."}:
        raise WorkspaceValidationError("Uploaded filename is invalid.")

    suffix = Path(basename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise WorkspaceValidationError(
            f"Unsupported video file extension '{suffix or '(none)'}'. Supported: {supported}."
        )

    raw_stem = Path(basename).stem
    safe_stem = _SAFE_STEM_RE.sub("_", raw_stem).lstrip("._-").rstrip("_")
    if not safe_stem:
        safe_stem = "clip"
    safe_stem = safe_stem[:_MAX_STEM_LENGTH]
    return f"{safe_stem}{suffix}"


class WorkspaceManager:
    """Manage isolated temporary directories for uploaded clips, previews, and renders."""

    def __init__(
        self,
        *,
        root_dir: Path | None = None,
        max_upload_bytes: int = DEFAULT_MAX_UPLOAD_BYTES,
        ttl_seconds: float = DEFAULT_TTL_SECONDS,
    ) -> None:
        if root_dir is None:
            self._root = Path(tempfile.mkdtemp(prefix="super8_ui_")).resolve()
        else:
            root_dir.mkdir(parents=True, exist_ok=True)
            self._root = root_dir.resolve()

        self._clips_dir = self._root / "clips"
        self._frames_dir = self._root / "frames"
        self._previews_dir = self._root / "previews"
        self._renders_dir = self._root / "renders"
        for subdir in (self._clips_dir, self._frames_dir, self._previews_dir, self._renders_dir):
            subdir.mkdir(parents=True, exist_ok=True)

        self._max_upload_bytes = max_upload_bytes
        self._ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._clips: dict[str, ClipRecord] = {}
        self._clip_access: dict[str, float] = {}
        self._previews: dict[str, PreviewRecord] = {}
        self._preview_access: dict[str, float] = {}

    @property
    def root(self) -> Path:
        """Absolute path to the workspace root directory."""
        return self._root

    def _ensure_within_root(self, candidate: Path) -> Path:
        resolved = candidate.resolve()
        if not resolved.is_relative_to(self._root):
            raise WorkspaceValidationError("Resolved path escapes workspace root.")
        return resolved

    async def store_upload(
        self,
        filename: str | None,
        reader: AsyncChunkReader,
        *,
        probe_fn: Callable[[Path], MediaInfo] = probe_media,
        protected_clip_ids: set[str] | None = None,
    ) -> ClipRecord:
        """Stream an uploaded clip to disk in chunks, probe it, and clean up on any failure."""
        self.prune_expired(protected_clip_ids=protected_clip_ids)
        safe_name = sanitize_filename(filename)
        clip_id = uuid.uuid4().hex
        clip_dir = self._ensure_within_root(self._clips_dir / clip_id)
        dest_path = self._ensure_within_root(clip_dir / safe_name)

        clip_dir.mkdir(parents=True, exist_ok=False)
        total_bytes = 0
        try:
            with dest_path.open("wb") as handle:
                while True:
                    chunk = await reader.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    total_bytes += len(chunk)
                    if total_bytes > self._max_upload_bytes:
                        raise WorkspaceValidationError(
                            f"Uploaded file exceeds maximum allowed size of "
                            f"{self._max_upload_bytes} bytes."
                        )
                    handle.write(chunk)

            if total_bytes == 0:
                raise WorkspaceValidationError("Uploaded file is empty.")

            media_info = await asyncio.to_thread(probe_fn, dest_path)
        except BaseException:
            shutil.rmtree(clip_dir, ignore_errors=True)
            raise

        now = time.monotonic()
        record = ClipRecord(
            clip_id=clip_id,
            filename=safe_name,
            source_path=dest_path,
            directory=clip_dir,
            size_bytes=total_bytes,
            media_info=media_info,
            created_at=now,
        )
        with self._lock:
            self._clips[clip_id] = record
            self._clip_access[clip_id] = now
        return record

    def get_clip(self, clip_id: str) -> ClipRecord:
        """Look up a stored clip by validated ID and refresh its access timestamp."""
        validated = validate_token(clip_id, label="clip_id")
        with self._lock:
            record = self._clips.get(validated)
            if record is None:
                raise WorkspaceNotFoundError(f"Unknown clip_id: {validated}")
            self._clip_access[validated] = time.monotonic()
        if not record.source_path.is_file():
            raise WorkspaceNotFoundError(f"Clip file is no longer available: {validated}")
        return record

    def delete_clip(self, clip_id: str) -> None:
        """Delete an uploaded clip and any associated preview files."""
        validated = validate_token(clip_id, label="clip_id")
        preview_paths: list[Path] = []
        with self._lock:
            record = self._clips.pop(validated, None)
            self._clip_access.pop(validated, None)
            if record is None:
                raise WorkspaceNotFoundError(f"Unknown clip_id: {validated}")

            matching_previews = [
                pid for pid, preview in self._previews.items() if preview.clip_id == validated
            ]
            for pid in matching_previews:
                removed = self._previews.pop(pid, None)
                self._preview_access.pop(pid, None)
                if removed is not None:
                    preview_paths.append(removed.path)

        shutil.rmtree(record.directory, ignore_errors=True)
        for preview_path in preview_paths:
            preview_path.unlink(missing_ok=True)

    def allocate_preview_frame_path(self) -> Path:
        """Return a unique temporary JPEG path inside the workspace frames directory."""
        frame_id = uuid.uuid4().hex
        self._frames_dir.mkdir(parents=True, exist_ok=True)
        return self._ensure_within_root(self._frames_dir / f"{frame_id}.jpg")

    def allocate_preview_clip_path(self, clip_id: str) -> tuple[str, Path]:
        """Allocate a unique output path for a short MP4 preview belonging to ``clip_id``."""
        self.get_clip(clip_id)
        preview_id = uuid.uuid4().hex
        self._previews_dir.mkdir(parents=True, exist_ok=True)
        path = self._ensure_within_root(self._previews_dir / f"{preview_id}.mp4")
        return preview_id, path

    def register_preview_clip(self, preview_id: str, clip_id: str, path: Path) -> PreviewRecord:
        """Register a rendered preview MP4 so it can be served via ``/api/previews/{id}``."""
        validated_preview = validate_token(preview_id, label="preview_id")
        validated_clip = validate_token(clip_id, label="clip_id")
        safe_path = self._ensure_within_root(path)
        now = time.monotonic()
        record = PreviewRecord(
            preview_id=validated_preview,
            clip_id=validated_clip,
            path=safe_path,
            created_at=now,
        )
        with self._lock:
            self._previews[validated_preview] = record
            self._preview_access[validated_preview] = now
        return record

    def get_preview_clip(self, preview_id: str) -> PreviewRecord:
        """Look up a generated preview MP4 by validated ID."""
        validated = validate_token(preview_id, label="preview_id")
        with self._lock:
            record = self._previews.get(validated)
            if record is None:
                raise WorkspaceNotFoundError(f"Unknown preview_id: {validated}")
            self._preview_access[validated] = time.monotonic()
        if not record.path.is_file():
            raise WorkspaceNotFoundError(f"Preview file is no longer available: {validated}")
        return record

    def allocate_render_output_path(self, job_id: str, output_filename: str) -> Path:
        """Allocate an isolated output MP4 path for an async render job."""
        validated_job = validate_token(job_id, label="job_id")
        safe_name = sanitize_filename(output_filename)
        job_dir = self._ensure_within_root(self._renders_dir / validated_job)
        job_dir.mkdir(parents=True, exist_ok=True)
        return self._ensure_within_root(job_dir / safe_name)

    def prune_expired(self, *, protected_clip_ids: set[str] | None = None) -> int:
        """Remove expired clips and previews while preserving active/protected clip IDs."""
        if self._ttl_seconds <= 0.0:
            return 0

        now = time.monotonic()
        protected = protected_clip_ids or set()
        expired_clip_dirs: list[Path] = []
        expired_preview_paths: list[Path] = []

        with self._lock:
            expired_clips = [
                cid
                for cid, last_seen in self._clip_access.items()
                if cid not in protected and (now - last_seen) >= self._ttl_seconds
            ]
            for cid in expired_clips:
                record = self._clips.pop(cid, None)
                self._clip_access.pop(cid, None)
                if record is not None:
                    expired_clip_dirs.append(record.directory)

            expired_clip_set = set(expired_clips)
            expired_previews = [
                pid
                for pid, preview in self._previews.items()
                if preview.clip_id in expired_clip_set
                or (now - self._preview_access.get(pid, preview.created_at)) >= self._ttl_seconds
            ]
            for pid in expired_previews:
                preview = self._previews.pop(pid, None)
                self._preview_access.pop(pid, None)
                if preview is not None:
                    expired_preview_paths.append(preview.path)

        for clip_dir in expired_clip_dirs:
            shutil.rmtree(clip_dir, ignore_errors=True)
        for preview_path in expired_preview_paths:
            preview_path.unlink(missing_ok=True)
        return len(expired_clip_dirs) + len(expired_preview_paths)

    def cleanup(self) -> None:
        """Remove all temporary files and the workspace root directory."""
        with self._lock:
            self._clips.clear()
            self._clip_access.clear()
            self._previews.clear()
            self._preview_access.clear()
        shutil.rmtree(self._root, ignore_errors=True)
