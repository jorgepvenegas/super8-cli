"""Reproducible CLI/FFmpeg command formatting and background render job execution."""

from __future__ import annotations

import math
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

from super8.errors import Super8Error
from super8.ffmpeg import format_command
from super8.filtergraph import build_ffmpeg_command
from super8.models import MediaInfo, RenderOptions, resolution_for_dimensions
from super8.pipeline import render_video
from super8.web.workspace import (
    ClipRecord,
    WorkspaceManager,
    WorkspaceNotFoundError,
    validate_token,
)

_DEFAULT_OPTIONS = RenderOptions()
_DEFAULT_RESOLUTION = resolution_for_dimensions(_DEFAULT_OPTIONS.width, _DEFAULT_OPTIONS.height)


class JobStatus(StrEnum):
    """Lifecycle states of an asynchronous Super 8 render job."""

    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class RenderJob:
    """Snapshot of an asynchronous Super 8 render job."""

    job_id: str
    clip_id: str
    status: JobStatus
    output_filename: str
    output_path: Path
    cli_command: str
    ffmpeg_command: str
    created_at: float
    updated_at: float
    error: str | None = None


def default_output_filename(clip_filename: str, *, preview: bool = False) -> str:
    """Return the default Super 8 output MP4 filename for a clip."""
    suffix = "_super8_preview.mp4" if preview else "_super8.mp4"
    return f"{Path(clip_filename).stem}{suffix}"


def build_cli_command(
    clip_filename: str,
    options: RenderOptions,
    *,
    preview: bool = False,
) -> list[str]:
    """Build an equivalent ``super8`` CLI argv list matching ``super8.cli`` flags."""
    argv: list[str] = ["super8", clip_filename, "--preset", options.stock.value]

    if options.fps != _DEFAULT_OPTIONS.fps:
        argv.extend(["--fps", str(options.fps)])
    if not math.isclose(options.grain, _DEFAULT_OPTIONS.grain, abs_tol=1e-9):
        argv.extend(["--grain", f"{options.grain:g}"])
    if not math.isclose(options.wear, _DEFAULT_OPTIONS.wear, abs_tol=1e-9):
        argv.extend(["--wear", f"{options.wear:g}"])
    if options.splice_flash is not _DEFAULT_OPTIONS.splice_flash:
        argv.extend(["--splice-flash", options.splice_flash.value])
    if not options.border:
        argv.append("--no-border")
    if options.audio is not _DEFAULT_OPTIONS.audio:
        argv.extend(["--audio", options.audio.value])
    resolution = resolution_for_dimensions(options.width, options.height)
    if resolution is not None and resolution is not _DEFAULT_RESOLUTION:
        argv.extend(["--resolution", resolution.value])
    if options.aspect is not _DEFAULT_OPTIONS.aspect:
        argv.extend(["--aspect", options.aspect.value])
    if options.crf != _DEFAULT_OPTIONS.crf:
        argv.extend(["--crf", str(options.crf)])

    if options.preview_seconds is not None:
        argv.extend(["--preview-seconds", f"{options.preview_seconds:g}"])
        if options.preview_start > 0.0:
            argv.extend(["--preview-start", f"{options.preview_start:g}"])
    elif preview:
        argv.append("--preview")
        if options.preview_start > 0.0:
            argv.extend(["--preview-start", f"{options.preview_start:g}"])

    return argv


def format_cli_command(
    clip_filename: str,
    options: RenderOptions,
    *,
    preview: bool = False,
) -> str:
    """Format an equivalent copy-pasteable ``super8`` CLI command string."""
    return format_command(build_cli_command(clip_filename, options, preview=preview))


def format_ffmpeg_dry_run_command(
    clip_filename: str,
    options: RenderOptions,
    media_info: MediaInfo,
    *,
    preview: bool = False,
) -> str:
    """Format the exact FFmpeg command using user-facing input and output filenames."""
    output_filename = default_output_filename(clip_filename, preview=preview)
    return format_command(build_ffmpeg_command(clip_filename, output_filename, options, media_info))


class RenderJobManager:
    """Execute full Super 8 renders in background worker threads and track job status."""

    def __init__(self, workspace: WorkspaceManager, *, max_workers: int = 2) -> None:
        self._workspace = workspace
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="super8-render",
        )
        self._lock = threading.Lock()
        self._jobs: dict[str, RenderJob] = {}

    def submit(self, clip: ClipRecord, options: RenderOptions) -> RenderJob:
        """Enqueue a full-length async render job for ``clip`` and return its initial state."""
        render_options = replace(
            options,
            preview_seconds=None,
            preview_start=0.0,
            overwrite=True,
        )
        display_options = replace(
            options,
            preview_seconds=None,
            preview_start=0.0,
            overwrite=False,
        )

        job_id = uuid.uuid4().hex
        output_filename = default_output_filename(clip.filename, preview=False)
        output_path = self._workspace.allocate_render_output_path(job_id, output_filename)
        cli_command = format_cli_command(clip.filename, display_options, preview=False)
        ffmpeg_command = format_ffmpeg_dry_run_command(
            clip.filename, display_options, clip.media_info, preview=False
        )

        now = time.monotonic()
        job = RenderJob(
            job_id=job_id,
            clip_id=clip.clip_id,
            status=JobStatus.QUEUED,
            output_filename=output_filename,
            output_path=output_path,
            cli_command=cli_command,
            ffmpeg_command=ffmpeg_command,
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self._jobs[job_id] = job

        self._executor.submit(
            self._execute_job,
            job_id,
            clip.source_path,
            output_path,
            render_options,
            clip.media_info,
        )
        return job

    def _execute_job(
        self,
        job_id: str,
        source_path: Path,
        output_path: Path,
        options: RenderOptions,
        media_info: MediaInfo,
    ) -> None:
        self._update_job(job_id, status=JobStatus.RUNNING, error=None)
        try:
            render_video(source_path, output_path, options, media_info=media_info)
        except Super8Error as exc:
            output_path.unlink(missing_ok=True)
            self._update_job(job_id, status=JobStatus.FAILED, error=str(exc))
        except Exception as exc:  # pragma: no cover - defensive guard for unexpected errors
            output_path.unlink(missing_ok=True)
            self._update_job(
                job_id,
                status=JobStatus.FAILED,
                error=f"Unexpected render failure: {exc}",
            )
        else:
            self._update_job(job_id, status=JobStatus.COMPLETED, error=None)

    def _update_job(self, job_id: str, *, status: JobStatus, error: str | None) -> None:
        with self._lock:
            existing = self._jobs.get(job_id)
            if existing is None:
                return
            self._jobs[job_id] = replace(
                existing,
                status=status,
                error=error,
                updated_at=time.monotonic(),
            )

    def get_job(self, job_id: str) -> RenderJob:
        """Retrieve a render job by validated ID."""
        validated = validate_token(job_id, label="job_id")
        with self._lock:
            job = self._jobs.get(validated)
        if job is None:
            raise WorkspaceNotFoundError(f"Unknown job_id: {validated}")
        return job

    def active_clip_ids(self) -> set[str]:
        """Return clip IDs currently queued or actively rendering."""
        with self._lock:
            return {
                job.clip_id
                for job in self._jobs.values()
                if job.status in {JobStatus.QUEUED, JobStatus.RUNNING}
            }

    def shutdown(self, *, wait: bool = True) -> None:
        """Stop accepting new render jobs and wait for running jobs to complete."""
        self._executor.shutdown(wait=wait, cancel_futures=True)
        with self._lock:
            self._jobs.clear()
